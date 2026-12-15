# Bearer token context: from access token to API authorization decisions

In a SaaS application, Lan logs into tenant `T1` and calls `GET /tenants/T1/documents/D42` using an access token in the HTTP `Authorization: Bearer ...` header. The API may verify the JWT's signature and conclude the token is valid, yet that **does not mean** Lan has permission to read document `D42`. The document might belong to tenant `T2`, have been transferred to another owner, be marked `restricted`, or Lan's role might have been revoked since the token was issued.

**Bearer token context** is the set of information the API **verifies and normalizes** from a bearer access token and trusted server sources to determine which person or application is calling, which API the token was issued for, which scopes apply, which tenant is involved, and what other conditions must be checked. This context is an **input** to authorization, not a blank ticket allowing whatever operation the client requests.

This lesson belongs to the **API authorization** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. We apply the **subject – action – resource – context** model, distinguish authentication from authorization decisions, combine RBAC, ABAC, object-level and tenant permissions; all decisions are server-enforced, policy-managed, audited, and tested against unauthorized access paths.

> **Principle:** Possessing a valid bearer token only proves the request presents an **access credential** that the API can accept under its profile. Permission to execute an operation must evaluate **issuer, audience, token type, scope, current principal, action, tenant, resource, policy, and context**; never rely solely on a `role=admin` or `tenantId=T1` claim.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the **bearer token** mechanism: anyone holding the token can use it without sender constraints; recognize token leakage and replay risks.
2. Distinguish **OAuth access token**, **ID token**, **refresh token**, and **API key**; understand that access tokens may be **JWTs or opaque tokens**.
3. Validate tokens on the server by **issuer, audience, signature or introspection, expiration, not-before, token kind/profile, scope**, and configured constraints.
4. Build a trusted **request authorization context** for **user tokens** and **service/client-credentials tokens**, avoiding confusing clients with users or platform admins with tenant admins.
5. Combine token scopes with **RBAC/ABAC**, membership, resource owner/ACL, and server-side state; prevent BOLA/IDOR and BFLA.
6. Write TypeScript/PEP examples for multi-tenant APIs, verify permissions before side effects, handle revocation, caching, TOCTOU, auditing, and test matrices.

## 2. What is a bearer token?

HTTP commonly transmits access tokens as:

```http
GET /tenants/T1/documents/D42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

The word `Bearer` describes **how the token is presented**: under the standard bearer mechanism, anyone who obtains a valid token value can **replay** it without additionally proving possession of a private key. Consequently, securing tokens **at rest, in transit, in logs, and upon revocation** is a direct part of API security.

### 2.1. A token is neither an ordinary session nor a final permission

An access token helps the API verify **which authority issued it, for which resource server, representing which user/client, and with which scopes**. The API must then evaluate business permissions.

| Component | Question answered | What it does not prove alone |
| --- | --- | --- |
| **Authentication/token validation** | Is the access token valid for this API? | Subject can read every object |
| **Token scope** | Which coarse API capabilities was the client granted? | Has role/ACL on a specific record |
| **User membership/role** | What rights does the user hold in the current tenant? | Can access objects outside owner/ACL relations |
| **Object/field policy** | Which objects/fields may the user read/update/export? | Token has not been revoked |
| **Server-side PEP** | Does it actually block if conditions fail? | Client-side UI hid the button |

For example, a token carries scope `documents:read` yet the user cannot read document `D99` in another tenant. That request has **sufficient token scope but lacks object authorization**.

### 2.2. Token or credential types easily confused

| Type | Primary purpose | What should the API do? |
| --- | --- | --- |
| **OAuth access token** | Access designated resource API within granted permissions/scopes | Validate per access-token profile; proceed to authorization checks |
| **OpenID Connect ID token** | Attest login event and identity to the client/RP | **Do not accept in place of an access token** at resource APIs |
| **Refresh token** | Obtain new access tokens from the authorization server | **Never use to call business APIs** |
| **API key** | Application/integration credential under a separate design | Do not treat as an OAuth bearer access token without a contract |
| **Delegation/support token** | Scoped and time-bounded delegated/impersonation access | Must bind actor, represented subject, grant, action, and dedicated policy |

An API **must not** accept every JWT merely because they share three dot-separated segments. ID tokens typically target the **client application** in `aud`, whereas access tokens target the **resource server/API**. Confusing audiences can cause **token substitution** bugs.

### 2.3. JWT and opaque access tokens

Access tokens commonly take two forms:

| Form | What the API must do | Characteristics |
| --- | --- | --- |
| **JWT access token** | Verify signature/structure, issuer, audience, timestamps, token profile, and required claims | API can verify locally, yet claims can become **stale** until expiry or revocation checks run |
| **Opaque access token** | Call introspection/look up in a trusted token store to verify `active`, client, subject, scope, audience, and expiry | Depends on lookup source/freshness; never treat an opaque string as a user ID |

**Not every OAuth access token is a JWT**; token format depends on the authorization server and its contract with the resource server. Clients should not decode access tokens to drive display or authorization decisions.

### 2.4. JWTs are not encrypted data by default

A JWT may have the structure:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

The payload of a **signed JWS** is typically **readable** via Base64URL decoding; the signature protects integrity and issuer authenticity, **not payload confidentiality**. Never put passwords, other access tokens, sensitive account numbers, or unnecessary personal data inside a JWT. JWTs can also be encrypted under a different profile (JWE), yet you must never assume standard access tokens are encrypted.

## 3. What information forms the bearer token context?

A verified token might contain:

```json
{
  "iss": "https://identity.example.test/",
  "sub": "usr_lan",
  "aud": "https://api.example.test/",
  "exp": 1796151600,
  "nbf": 1796148000,
  "iat": 1796148000,
  "jti": "at_2f8e",
  "client_id": "app_portal",
  "scope": "documents:read documents:update",
  "tenant_id": "T1"
}
```

**This is an illustrative payload, not a real token.** Claims like `client_id`, `scope`, and `tenant_id` depend on the authorization server's profile; not every JWT includes them. Time values are **Unix seconds**, not JavaScript milliseconds.

### 3.1. Core claim groups

| Claim/field | Typical meaning | Required control |
| --- | --- | --- |
| `iss` | Token issuer | Match **fixed, configured trusted issuer** |
| `aud` | Resource server/API permitted to accept the token | **Current API must be in accepted audience** |
| `sub` | Subject of the token | Identifies user/service per token profile, not a role by itself |
| `exp` | Token expiration timestamp | Accept before expiry, never permit expired tokens |
| `nbf` | Not-before timestamp | Reject tokens before validity, except controlled clock tolerance |
| `iat` | Issued-at timestamp | Can bound token age if policy requires; does not replace expiry |
| `jti` | Token ID, if present | Supports investigation/revocation/replay per design; does not prevent replay on its own |
| `client_id` / `azp` | Client/authorized party per profile | Verify under exact token-profile semantics |
| `scope` / `scp` | API boundary granted to the token | Parse per profile; scope does not replace object ACLs |
| `tenant_id` | Tenant hint/boundary in token when present | Trust only after validation; still check resource/membership |

An application may also need `auth_time`, `acr`, `amr`, `sid`, `act`, or sender-constraint details, yet their meanings must be **defined in a trusted profile**. APIs must never take identically named claims from multiple issuers and assume identical semantics.

### 3.2. Which claims are evidence vs. data needing extra checks?

- **Issuer/audience/signature/expiry/token type** determine whether the API may **accept the token**.
- **Subject/client/scope/tenant binding** establish the **verified request context**.
- **Role/membership/ACL/owner/classification/status** may live in the token or another system, yet final permissions must rely on **authoritative sources with appropriate freshness**.
- **Risk/MFA/session context** can change after token issuance; old claims do not prove current device or session posture.

For instance, a validly signed token contains `roles=["tenant_admin"]`, yet Lan's current membership in `T1` was revoked. The API must act per its revocation policy; never let stale claims reopen access.

### 3.3. A tenant in the token does not grant all resources in that tenant

Suppose `tenant_id=T1` is signed and verified. This may bind token usage to **T1**, yet **does not** prove the user may read any record in T1. You still must evaluate:

1. Is the user still an active member of T1?
2. Is the API action allowed by both token scope and business role/permission?
3. Does the real document belong to T1, and does the user have valid owner/ACL/relationship rights?
4. Are classification, resource status, MFA/approval, or deny rules blocking access?

For users belonging to multiple tenants, two models exist:

- **Tenant-bound token:** token binds to one tenant; switching tenants requires a new token or an authoritative tenant-selection step.
- **Multi-tenant token:** token is not locked to a single tenant or carries a well-defined broad scope; the API must select the tenant via **server-confirmed membership** and per-object policy.

In either model, `X-Tenant-Id` or the path `/tenants/T2` serves only as the **requested tenant**, **not proof of access in T2**.

## 4. Processing chain: from Authorization header to PEP

```mermaid
flowchart TD
    C[Client sends Authorization Bearer] --> E[API/Edge: TLS, parse token]
    E --> V[Verifier/introspection per API profile]
    V --> K{Valid signature/active, iss, aud, exp, nbf, type?}
    K -->|No or error| X[401 / block, do not read resources]
    K -->|Yes| A[Verified principal + client + scopes context]
    A --> R[PIP: role, membership, ACL, resource, session]
    R --> P[PDP: subject action resource context]
    P --> D{PERMIT and obligations met?}
    D -->|No| F[403/404 or fail-closed]
    D -->|Yes| W[PEP executes scoped and guarded read/write]
    W --> L[Audit actual outcome]
```

These are **two separate boundaries**: verifying the **credential** and then evaluating **business permissions**. Middleware that verifies JWTs and lets every endpoint proceed is **authentication-only**, not API authorization.

### 4.1. Step A: extracting the bearer token properly

APIs commonly receive tokens in a header:

```http
Authorization: Bearer <access-token>
```

Enforce a contract-strict parser: one supported authorization scheme, one well-formed token, reject duplicate or ambiguous headers, and never read values from query strings or bodies if the API does not define them there. Behind proxies/load balancers, verify header forwarding and strip untrusted identity/client claim headers.

**Never** place access tokens in URLs such as `GET /document?access_token=...`: URLs appear in browser history, referers, access logs, analytics, and shared links. Always transmit tokens over **HTTPS/TLS**; never log raw tokens verbatim in logs or error messages.

### 4.2. Step B: verifying credential and token profile

For **JWT access tokens**, at minimum:

1. Trust only **preconfigured issuers**; never trust an unverified `iss` to grant access or pick arbitrary JWKS.
2. Use a reputable JWT verification library, **pin the allowed algorithm list** for the profile; reject `alg=none`/algorithm confusion and mismatched key types.
3. Load signing keys from the issuer's **trusted** JWKS/configuration; handle key rotation and bounded caching, never fetching attacker-specified `jku`/`x5u` URLs.
4. Require the token to match the API's `aud`, `iss`, `exp`, and `nbf` per profile; verify the signature before trusting any claim.
5. Distinguish the **access-token profile** from ID tokens/refresh tokens; for dedicated JWT access token formats, verify `typ`/token-use/required claims per issuer agreement.
6. Verify `scope`/`scp`, client/authorized party, and sender constraints if required by profile; never turn unknown claims into business permissions.

For **opaque tokens**, the API calls authenticated server-to-server introspection/token store and checks `active`, `audience/resource`, client, subject, scope, expiry, and profile-required claims. An `active=true` response does not grant permission to read document D42; the API still needs a PDP.

**Clock skew:** a token verifier may allow a small tolerance on `exp`/`nbf` to handle clock drift after risk assessment. Tolerance is **not** a mechanism to indefinitely extend delegations, approvals, or business tenant grants; those lifetimes need their own semantics.

### 4.3. Step C: normalizing the verified context

After verifying the token, the application can construct a server-side structure:

```ts
type VerifiedTokenContext = Readonly<{
  issuer: string;
  audience: readonly string[];
  tokenSubject: string;
  clientId: string;
  tokenKind: "user" | "service";
  scopes: readonly string[];
  boundTenantId: string | null;
  expiresAtMs: number;
  tokenId: string | null;
}>;
```

**Important:** this structure may be constructed only after the credential verification library returns success under the profile. Never accept JSON of the same shape from the frontend as `VerifiedTokenContext`. The field `boundTenantId` expresses a **verified binding**, not an arbitrary tenant claim lacking semantics.

### 4.4. Step D: enriching with live data and deciding permission

```text
Verified token context
  + current principal (active, membership, tenant scope)
  + fixed action from API route
  + authoritative resource from repository (tenant, owner, status, classification)
  + current ACL/relationship and field policy
  + session/MFA/risk/policy epoch
  -> PDP: PERMIT or DENY
  -> PEP: block or execute with obligations
```

Never let the client choose `action="read"` in the body and use it to authorize a `DELETE` endpoint. **Actions must be mapped on the server** from the real business operation.

## 5. How do token scope, RBAC, ABAC, and object permissions combine?

A clear design uses conditions such as:

```text
ALLOW(subject, action, resource, context) if:
  accessToken is valid for this API
  AND token scope covers action
  AND current principal is active
  AND principal's membership + role/permission match tenant
  AND resource belongs to permitted tenant scope
  AND object/field ACL or relationship fits
  AND ABAC (status, classification, MFA, policy...) passes
  AND no deny rule or unmet obligation applies
OTHERWISE DENY
```

### 5.1. Access token scope differs from user role

| Situation | Token scope | Current role/ACL | Outcome |
| --- | --- | --- | --- |
| Lan reads shared D42 | `documents:read` | T1 member, has read on D42 | May **PERMIT** |
| Lan reads D42, missing scope | Only `documents:write` | Has read on D42 | **DENY** because token lacks read scope |
| Lan reads D99 in T2 | `documents:read` | Has permissions only in T1 | **DENY** cross-tenant |
| Lan edits D42 while only viewer | `documents:write` | Viewer, lacks update permission | **DENY** |
| Lan edits D42 after editor revocation | `documents:write` | Role/ACL revoked | **DENY** per revocation contract |
| Service token calls user-only API | `documents:read` | No user principal | **DENY** if operation requires a user |

**Scope is not an object permission** and is not synonymous with a `role` claim. Scope reflects **the token capability granted** under OAuth; role/ACL reflects the **subject's business rights** on the tenant/resource. Both must pass when policy requires them.

### 5.2. User tokens differ from service tokens

A **user-delegated access token** normally carries a user `sub` and client details per profile; the API can evaluate user rights on resources. A **client-credentials access token** typically represents a **client/service** with no logged-in user; `sub` may be the client identity per issuer profile.

Never invent a fake `admin` user for all service tokens. Service accounts require a separate **machine principal** policy: which actions, tenants, resources, and purposes the client is allowed, and whether on-behalf-of/delegation is needed. mTLS authenticating calling services **does not mean** possessing an end-user's business permissions.

### 5.3. On-behalf-of and impersonation must not swap actors

When an intermediate API calls downstream on behalf of a user, it must preserve both the **real actor/client** and the **represented subject** under a trusted token exchange/delegation profile. Never let an internal service mint a JWT with `sub=usr_lan` solely from an `X-User-Id=usr_lan` header. Downstream must know who the caller is, what audience the token targets, which scopes the grant holds, and whether acting for the user is permitted.

### 5.4. Multi-tenant: a valid token in T1 is not a ticket into T2

```http
GET /tenants/T2/documents/D99 HTTP/1.1
Authorization: Bearer <valid-access-token-for-T1>
```

The server must compare the token's tenant (if tenant-bound), actual membership, and `document.tenantId`. Whether D99 exists or its ID is guessable does not allow using T1's `documents:read` scope to read it. Even sharing a tenant is insufficient if a private document requires owner/ACL rights.

## 6. TypeScript: verifying bearer access tokens at the API boundary

The example configures **asymmetrically signed JWT access tokens** issued by a trusted issuer. For systems using opaque tokens, replace JWT verification with introspection; **never** try to parse opaque strings as JWTs. The verification library must be trustworthy; **never re-implement cryptographic algorithms** or merely call `decodeJwt()` to trust claims.

### 6.1. Extracting the bearer header and verifying per profile

```ts
// Pseudocode/TypeScript with jose; issuer/audience/JWKS are
// pinned via server config (never read from the JWT or query).
import { createRemoteJWKSet, jwtVerify } from "jose";

const ISSUER = "https://identity.example.test/";
const AUDIENCE = "https://api.example.test/";
const JWKS = createRemoteJWKSet(
  new URL("https://identity.example.test/.well-known/jwks.json")
);

function extractBearerAuthorization(header: unknown): string | null {
  if (typeof header !== "string") return null;
  // Illustrative strict parser; production must handle duplicate headers and
  // standard HTTP syntax at the gateway/framework.
  const result = /^Bearer ([A-Za-z0-9\-._~+/]+=*)$/i.exec(header);
  return result ? result[1] : null;
}

type VerifiedAccessContext = Readonly<{
  issuer: string;
  audience: readonly string[];
  subjectId: string;
  clientId: string;
  tokenKind: "user" | "service";
  scopes: readonly string[];
  tenantBinding: string | null;
  issuedAtMs: number | null;
  expiresAtMs: number;
  tokenId: string | null;
}>;

async function verifyJwtBearerForApi(
  authorizationHeader: unknown
): Promise<VerifiedAccessContext> {
  const token = extractBearerAuthorization(authorizationHeader);
  if (!token) throw new Error("MISSING_OR_MALFORMED_BEARER");

  const { payload, protectedHeader } = await jwtVerify(token, JWKS, {
    issuer: ISSUER,
    audience: AUDIENCE,
    algorithms: ["RS256"],
    clockTolerance: "30s",
  });

  // Accept only the JWT access-token profile specified for this API.
  // If the issuer uses another profile, adapt per approved contract.
  if (protectedHeader.typ !== "at+jwt" &&
      protectedHeader.typ !== "application/at+jwt") {
    throw new Error("WRONG_TOKEN_TYPE");
  }
  if (typeof payload.sub !== "string" || !payload.sub ||
      typeof payload.exp !== "number" ||
      !Number.isSafeInteger(payload.exp) ||
      typeof payload.client_id !== "string" ||
      !payload.client_id || typeof payload.iat !== "number") {
    throw new Error("MISSING_REQUIRED_ACCESS_TOKEN_CLAIMS");
  }

  // Token kind is defined by the issuer contract;
  // never infer user solely from presence of sub.
  const kind = payload.token_kind;
  if (kind !== "user" && kind !== "service") {
    throw new Error("UNSUPPORTED_TOKEN_KIND");
  }
  const scopeValue = payload.scope;
  if (typeof scopeValue !== "string") {
    throw new Error("INVALID_SCOPE_FORMAT");
  }
  const scopes = scopeValue.split(" ").filter(Boolean);
  const tenantValue = payload.tenant_id;
  if (tenantValue !== undefined &&
      (typeof tenantValue !== "string" || !tenantValue)) {
    throw new Error("INVALID_TENANT_CLAIM");
  }

  return {
    issuer: ISSUER,
    audience: [AUDIENCE],
    subjectId: payload.sub,
    clientId: payload.client_id,
    tokenKind: kind,
    scopes,
    tenantBinding: typeof tenantValue === "string" ? tenantValue : null,
    issuedAtMs: typeof payload.iat === "number" ? payload.iat * 1000 : null,
    expiresAtMs: payload.exp * 1000,
    tokenId: typeof payload.jti === "string" ? payload.jti : null,
  };
}
```

**Limitations of the example:** `token_kind` is a **custom claim in this hypothetical profile**, not a standard claim present in every OAuth issuer. The code demonstrates a contract accepting **only** `scope` as a string; if an issuer uses array `scp`, a reviewed profile and dedicated parser are needed. Configuring `RS256` applies only when the issuer agreed on that algorithm; never accept whatever `alg` the token proposes.

The verification library must genuinely verify signatures and temporal claims; the API must still validate **issuer/audience/required claims/token type** per profile. In production add: token size limits, duplicate header protection, JWKS timeout/cache/key rotation, client allowlists when needed, token revocation, and safe error logging. On an unknown `iss`, unverifiable `kid`, or verifier/JWKS error, **never construct `VerifiedAccessContext`**.

### 6.2. Do not let the client decide token type

If an API must support both JWT and opaque tokens, classify them by **issuer/endpoint configuration or a security-reviewed mechanism**. Never use logic like:

```ts
// WRONG: skips signature verification whenever string decodes.
const claims = decodeJwt(token);
return { subjectId: claims.sub, scopes: claims.scope };

// WRONG: when JWT verify fails, falls back to weaker auth and still PERMITs.
try {
  return await verifyJwt(token);
} catch {
  return { subjectId: "anonymous", role: "admin" };
}
```

For opaque tokens, introspection must be called over an authenticated channel with a clear response contract; any token the issuer does not recognize as `active` must be rejected. In multi-issuer environments, segregate trust configuration and profiles so test/other-tenant tokens cannot be accepted in production.

### 6.3. Status codes when tokens fail authentication boundaries

If the bearer header is missing, malformed, wrong audience, or expired, the API typically returns `401 Unauthorized` with a challenge per contract, for example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="documents-api", error="invalid_token"
Content-Type: application/json

{"error":"invalid_token"}
```

Never return raw JWTs, claim lists, or signing key details in responses. `401` states the API **has not accepted the credential**; `403` is typically used when the access token is valid yet the principal **lacks permission** for the operation. For out-of-scope objects, `404` may be returned under a consistent contract to limit existence disclosure.

## 7. TypeScript: PDP combining token context with current object permissions

The next example considers only **user access tokens**. Other APIs handle service tokens with machine-principal policies; never fabricate users from client credentials.

### 7.1. Actor, tenant membership, document, and relations

```ts
type Action = "document:read" | "document:update" | "document:export";
type Role = "viewer" | "editor" | "tenant_admin";
type Relation = "viewer" | "editor";

const REQUIRED_SCOPE: Readonly<Record<Action, string>> = {
  "document:read": "documents:read",
  "document:update": "documents:write",
  "document:export": "documents:export",
};

type User = Readonly<{
  id: string;
  active: boolean;
  restrictedClearance: boolean;
}>;

type Membership = Readonly<{
  userId: string;
  tenantId: string;
  active: boolean;
  roles: readonly Role[];
  version: number;
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  status: "draft" | "published" | "archived";
  classification: "standard" | "restricted";
  locked: boolean;
  version: number;
}>;

type ObjectGrant = Readonly<{
  tenantId: string;
  documentId: string;
  userId: string;
  relation: Relation;
  active: boolean;
  version: number;
}>;

type AuthzEnvironment = Readonly<{
  nowMs: number;
  mfaVerifiedAtMs: number | null;
  policyVersion: string;
}>;

type Decision =
  | { effect: "PERMIT"; basis: string }
  | { effect: "DENY"; reason: string };

function recentMfa(verifiedAt: number | null, now: number): boolean {
  return verifiedAt !== null && Number.isFinite(verifiedAt) &&
    Number.isFinite(now) && verifiedAt <= now &&
    now - verifiedAt <= 5 * 60_000;
}
```

The verified token context is passed into the PDP **without the raw bearer token**. The PIP must load `User`, `Membership`, `Document`, and `ObjectGrant` from authoritative stores with version/revocation mechanisms meeting business requirements.

### 7.2. Decision function by token + user + action + tenant + resource

```ts
function authorizeDocumentRequest(
  token: VerifiedAccessContext | null,
  user: User | null,
  membership: Membership | null,
  document: Document,
  objectGrant: ObjectGrant | null,
  action: Action,
  env: AuthzEnvironment,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!token || token.tokenKind !== "user" ||
      !Number.isFinite(env.nowMs) || !env.policyVersion) {
    return deny("INVALID_USER_TOKEN_CONTEXT");
  }
  // Check expiry as defense in depth; verifier already checked token.
  if (!Number.isFinite(token.expiresAtMs) ||
      env.nowMs >= token.expiresAtMs) {
    return deny("ACCESS_TOKEN_EXPIRED");
  }
  if (!user?.active || user.id !== token.subjectId) {
    return deny("SUBJECT_NOT_CURRENT");
  }
  if (!Object.prototype.hasOwnProperty.call(REQUIRED_SCOPE, action)) {
    return deny("UNKNOWN_ACTION");
  }
  if (!token.scopes.includes(REQUIRED_SCOPE[action])) {
    return deny("TOKEN_SCOPE_MISSING");
  }
  // Tenant-bound access tokens must not be used in another tenant.
  if (token.tenantBinding !== null &&
      token.tenantBinding !== document.tenantId) {
    return deny("TOKEN_TENANT_MISMATCH");
  }
  if (!membership?.active || membership.userId !== user.id ||
      membership.tenantId !== document.tenantId) {
    return deny("NO_ACTIVE_TENANT_MEMBERSHIP");
  }

  // Mandatory ABAC applied to all actions.
  if (document.status === "archived") return deny("RESOURCE_ARCHIVED");
  if (document.classification === "restricted" &&
      !user.restrictedClearance) {
    return deny("CLASSIFICATION_DENIED");
  }

  const relation = objectGrant?.active &&
    objectGrant.userId === user.id &&
    objectGrant.tenantId === document.tenantId &&
    objectGrant.documentId === document.id
      ? objectGrant.relation : null;
  const owner = document.ownerId === user.id;
  const canRead = owner || document.visibility === "tenant" ||
    relation === "viewer" || relation === "editor";

  if (action === "document:read") {
    return canRead ? { effect: "PERMIT", basis: "read-policy" }
      : deny("READ_OBJECT_PERMISSION_MISSING");
  }
  if (action === "document:update") {
    if (!membership.roles.includes("editor")) {
      return deny("EDITOR_ROLE_MISSING");
    }
    if (!owner && relation !== "editor") {
      return deny("UPDATE_OBJECT_PERMISSION_MISSING");
    }
    if (document.status !== "draft" || document.locked) {
      return deny("RESOURCE_NOT_EDITABLE");
    }
    return { effect: "PERMIT", basis: "update-policy" };
  }
  if (action === "document:export") {
    // Example: export is more sensitive than read; only T1 admins who can
    // read the exact object and have fresh MFA may export.
    if (!membership.roles.includes("tenant_admin") || !canRead) {
      return deny("EXPORT_ROLE_OR_OBJECT_PERMISSION_MISSING");
    }
    if (!recentMfa(env.mfaVerifiedAtMs, env.nowMs)) {
      return deny("FRESH_MFA_REQUIRED");
    }
    return { effect: "PERMIT", basis: "export-policy" };
  }

  return deny("UNKNOWN_ACTION");
}
```

**Key takeaways:**

1. `scope=documents:read` in the token **never** overrides ACL/owner; the `editor` role **never** crosses tenants; owners are also blocked by resource state/classification.
2. `token.tenantBinding`, if present, must match the **loaded resource's tenant**; membership must also match user and tenant.
3. `document:export` requires a **dedicated scope + object permission + tenant admin + fresh MFA**. Having read permission does not imply export.
4. The API does not read `role` from the request body or assume every `sub` is a human user.
5. Token claims can become stale; membership/ACLs and mutable attributes must be read from sources with appropriate freshness.

**Limitations:** the example does not cover every policy type (legal holds, departments, field-level masking, separate deny rules, service principals, external guests). The owner/editor/tenant_admin rules are **illustrative policies**. Token expiration at the PDP is checked strictly; token verifiers may allow small clock tolerance per profile, yet business permissions must still satisfy their committed lifetimes.

### 7.3. Testing valid tokens with insufficient permissions

```ts
const now = Date.parse("2026-12-01T03:00:00Z");
const tokenContext: VerifiedAccessContext = {
  issuer: "https://identity.example.test/",
  audience: ["https://api.example.test/"],
  subjectId: "usr_lan",
  clientId: "app_portal",
  tokenKind: "user",
  scopes: ["documents:read", "documents:write"],
  tenantBinding: "T1",
  issuedAtMs: now - 60_000,
  expiresAtMs: now + 10 * 60_000,
  tokenId: "at_2f8e",
};
const lan: User = {
  id: "usr_lan", active: true, restrictedClearance: false,
};
const member: Membership = {
  userId: "usr_lan", tenantId: "T1", active: true,
  roles: ["editor"], version: 8,
};
const doc: Document = {
  id: "D42", tenantId: "T1", ownerId: "usr_lan",
  visibility: "private", status: "draft",
  classification: "standard", locked: false, version: 7,
};
const env: AuthzEnvironment = {
  nowMs: now, mfaVerifiedAtMs: null,
  policyVersion: "documents-authz-v4",
};

authorizeDocumentRequest(
  tokenContext, lan, member, doc, null, "document:update", env
);
// PERMIT: token has write scope; Lan is still T1 editor and owner of D42.

authorizeDocumentRequest(
  tokenContext, lan, member, { ...doc, tenantId: "T2" },
  null, "document:read", env
);
// DENY: TOKEN_TENANT_MISMATCH, T1 token cannot be used in T2.

authorizeDocumentRequest(
  tokenContext, lan, { ...member, active: false }, doc,
  null, "document:read", env
);
// DENY: NO_ACTIVE_TENANT_MEMBERSHIP even though token has not expired.

authorizeDocumentRequest(
  tokenContext, lan, member, { ...doc, ownerId: "usr_binh" },
  null, "document:update", env
);
// DENY: UPDATE_OBJECT_PERMISSION_MISSING.

authorizeDocumentRequest(
  tokenContext, lan, member, doc, null, "document:export", env
);
// DENY: TOKEN_SCOPE_MISSING because access token lacks export scope.

authorizeDocumentRequest(
  tokenContext, lan, member, doc, null, "document:read",
  { ...env, nowMs: tokenContext.expiresAtMs }
);
// DENY: ACCESS_TOKEN_EXPIRED.
```

These TypeScript snapshots **do not prove the underlying data is trustworthy on their own**. In a real API, `VerifiedAccessContext` is emitted solely from the verifier/introspection, while `User`, `Membership`, `Document`, and ACLs are fetched solely from verified PIPs/repositories.

## 8. Binding bearer context to HTTP APIs without bypassing the PEP

### 8.1. Separating token authentication middleware from resource authorization

```ts
// Pseudocode illustrating the pipeline; services must be implemented by the app.
app.get("/tenants/:tenantId/documents/:documentId",
  requireVerifiedBearerAccessToken, async (req, res) => {
    try {
      // Middleware already verified JWT or introspection and attached
      // read-only accessContext to the request, never from client body.
      const token = req.auth.accessContext as VerifiedAccessContext;
      if (token.tokenKind !== "user") return res.sendStatus(403);

      const user = await directory.currentUser(token.subjectId);
      const document = await documents.findWithinTenant(
        req.params.tenantId, req.params.documentId
      );
      if (!document) return res.sendStatus(404);

      const membership = await memberships.currentFor(
        token.subjectId, document.tenantId
      );
      const objectGrant = await documentGrants.currentFor(
        token.subjectId, document.tenantId, document.id
      );
      const env = await authorizationContext.currentFor(req.auth);
      const decision = authorizeDocumentRequest(
        token, user, membership, document, objectGrant,
        "document:read", env
      );

      // Audit obligation if required must execute before release.
      await audit.recordDecision({
        subjectId: token.subjectId,
        clientId: token.clientId,
        tenantId: document.tenantId,
        resourceId: document.id,
        action: "document:read",
        decision,
      });
      if (decision.effect !== "PERMIT") return res.sendStatus(403);

      // Field filtering: being allowed to read the object does not mean viewing all fields.
      return res.json(serializeAuthorizedDocumentFields(document, user));
    } catch (error) {
      reportAuthenticationOrPolicyDependencyFailure(error);
      return res.sendStatus(503); // Never return document when PIP/PDP fails.
    }
  });
```

**This is pseudocode**, not a standalone runnable app. `requireVerifiedBearerAccessToken` must reject invalid tokens with `401` **before the handler runs**, while authorization or dependency errors afterward are handled per contract; never swallow exceptions and call `next()`.

### 8.2. PATCH routes require field policies and commit-time checks

```ts
// Pseudocode for the same service; actor/resource fetched on the server.
app.patch("/tenants/:tenantId/documents/:documentId",
  requireVerifiedBearerAccessToken, async (req, res) => {
    try {
      const token = req.auth.accessContext as VerifiedAccessContext;
      const user = await directory.currentUser(token.subjectId);
      const doc = await documents.findWithinTenant(
        req.params.tenantId, req.params.documentId
      );
      if (!doc) return res.sendStatus(404);
      const membership = await memberships.currentFor(user?.id, doc.tenantId);
      const acl = await documentGrants.currentFor(user?.id, doc.tenantId, doc.id);
      const env = await authorizationContext.currentFor(req.auth);
      const decision = authorizeDocumentRequest(
        token, user, membership, doc, acl, "document:update", env
      );
      if (decision.effect !== "PERMIT") return res.sendStatus(403);

      // Parser and field allowlist must reject unknown/forbidden fields.
      const changes = parseStrictEditableFields(req.body);
      const expectedVersion = parseIfMatch(req.headers["if-match"]);
      if (expectedVersion === null) return res.sendStatus(400);

      const result = await documents.updateDraftConditionally({
        actorId: token.subjectId,
        tenantId: doc.tenantId,
        documentId: doc.id,
        changes,
        expectedVersion,
        membershipVersion: membership!.version,
        aclVersion: acl?.version ?? null,
        policyVersion: env.policyVersion,
      });
      if (!result.updated) return res.sendStatus(409);
      return res.sendStatus(204);
    } catch (error) {
      reportAuthorizationOrUpdateFailure(error);
      return res.sendStatus(503);
    }
  });
```

**Warning:** the PATCH snippet does not define the parser, repository, DB transaction, or audit outbox. In production, you must:

- Disallow clients from sending `tenantId`, `ownerId`, `acl`, `role`, or `classification` as editable fields of this operation.
- Never call `Object.assign(document, req.body)` and save; construct a map of verified fields.
- Ensure the repository **genuinely** enforces role/ACL/tenant/state/policy conditions at commit per the consistency contract; passing `membershipVersion` to a nicely named function **does not create a guardrail on its own**.
- Record audits per obligations and preserve true transaction state across retries/exceptions.

### 8.3. Tenant-scoped SQL queries are an additional defense layer

```sql
-- Example for owner editing title of a draft document:
UPDATE documents
SET title = :authorized_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND owner_id = :authenticated_user_id
  AND status = 'draft'
  AND locked = FALSE
  AND version = :expected_version;
```

Check the updated row count; if `0`, do not report a successful change. This is only **one owner-update branch** and cannot be reused verbatim for editor collaborators. Tenant/status/version SQL conditions also **do not verify token scopes or roles revoked** in an external store.

### 8.4. API gateways do not replace service-level authorization

A gateway can verify bearer tokens, apply rate limits, and block coarse routes. Yet it usually does not know `document.ownerId`, collaborator relations, or DB versions. If downstream services expose direct APIs or have dedicated workers, each enforcement point must perform appropriate business authorization rather than trusting an `X-Authenticated-User` header from an internal network.

In a proxy model that validates tokens and forwards internal context, you must **protect the integrity and provenance** of that context (mTLS/service auth, stripping forged headers, signing or re-checking per architecture). Never allow public requests to send JSON `verifiedClaims` and skip the token verifier.

## 9. Protecting bearer tokens from theft, misuse, and replay

A bearer token's most dangerous trait is that **anyone holding a valid token can present it** unless sender constraints apply. Thus **accepting only valid tokens** and **protecting tokens from copying** are inseparable duties.

### 9.1. Common token leakage paths

| Location | Risk scenario | Defense |
| --- | --- | --- |
| **URL/query string** | Token appears in referer, history, access logs | Never place bearer access tokens in URLs |
| **Browser apps** | XSS reads tokens accessible to JavaScript | Mitigate XSS, consider BFF/protected cookies and short lifetimes |
| **Local storage** | Malicious JS on the same origin reads token | Never treat localStorage as secure secret storage against XSS |
| **Logs/traces/errors** | Middleware logs raw `Authorization` header | Redact headers/tokens, log only needed metadata |
| **Proxies/CDNs** | Forwarding headers or caching private responses improperly | TLS, forwarding config, never cache private responses in shared caches |
| **Mobile/device** | Unprotected token storage or backup leaks | Platform secure credential storage, lifecycle/revocation |
| **Service-to-service** | Token appears in queues/jobs/leaked secret configs | Secret management, narrow scopes, avoid arbitrary reuse |
| **Dev/test** | Production tokens appear in test logs or support tools | Separate issuers/audiences/environments, credentials, and privileges |

APIs should not echo tokens in exceptions, analytics, crash reports, or queue messages. When event correlation is needed, record a **non-credential** token identifier or an access-controlled reference/hash; never log raw bearer strings.

### 9.2. HTTPS is necessary, not sufficient

TLS protects tokens in transit between secured endpoints. It **does not** prevent XSS in the browser, token logging after TLS termination at a proxy, account compromise, or insecure storage. Token protection must span the entire lifecycle: issuance, storage, presentation, verification, revocation, and disposal.

### 9.3. BFF, cookies, and CSRF

In web applications, a **Backend for Frontend (BFF)** pattern can keep access tokens on the server and use session cookies marked `Secure`, `HttpOnly`, and appropriate `SameSite`. This reduces direct exposure of access tokens to client JavaScript, yet **does not automatically eliminate XSS or CSRF**: operations relying on ambient cookies still require CSRF protection per the threat model and XSS prevention so sessions are not abused.

Conversely, when an API accepts bearer tokens solely in an **Authorization header** actively attached by JavaScript/clients, ambient-cookie CSRF behaves differently; you must still review token provenance, CORS, XSS, and any accompanying cookies. **CORS is not authorization** and does not protect APIs from non-browser clients.

### 9.4. Sender-constrained tokens reduce stolen-token replay

Some systems use **sender-constrained access tokens** such as **DPoP** or **mTLS certificate-bound access tokens** instead of pure bearer tokens. The resource server must then verify that the caller **possesses the key or certificate** bound to the token.

| Approach | Idea | Additional API checks |
| --- | --- | --- |
| **Standard Bearer** | Simply present the token value | Valid token, scope, policy, and replay risk |
| **DPoP** | Token bound to a public key; request carries signed DPoP proof | Verify proof, HTTP method/URL, token hash, timestamps, replay protection, and binding |
| **mTLS-bound access token** | Token bound to client certificate | Verify TLS client certificate and match token confirmation binding |

For example, DPoP uses a **different authorization scheme/profile** from standard bearer:

```http
GET /tenants/T1/documents/D42 HTTP/1.1
Authorization: DPoP <sender-constrained-access-token>
DPoP: <signed-proof-jwt>
```

Merely having a `cnf` claim in the token **is not enough** if the API fails to validate the proof or certificate. DPoP must validate method/URI, token binding, freshness, and replay prevention; mTLS must validate the exact certificate-bound confirmation. These measures reduce the risk of replaying a copied token **alone**, yet **do not replace RBAC/ABAC/object/tenant authorization** and are not immune to compromised client devices or apps.

### 9.5. Least-privilege scopes and short-lived access tokens

Limit blast radius if a token leaks by:

- Issuing **minimal scopes**: e.g., `documents:read` instead of `documents:*` when a client only reads.
- Binding **specific audiences**: a token for API A cannot be used at API B.
- Limiting **lifetimes** and expiration of delegation/support sessions; avoid issuing long-lived tokens without revocation mechanisms.
- Never stuffing other credentials into claims; never letting clients self-grant scopes/roles.
- Requiring **fresh MFA** and re-evaluating current permissions before sensitive actions.

Never treat "the token only lives 5 minutes" as a substitute for ACL checks: a token valid for 5 minutes still causes immediate leaks if the API skips object permissions.

## 10. Revocation, token freshness, caching, and TOCTOU

### 10.1. An unexpired token does not guarantee permissions were not revoked

A validly signed JWT may carry roles from issuance time. When a user leaves a tenant or loses a role, the token can remain cryptographically valid until `exp`. The system must define an **authorization freshness contract**:

```text
08:00  Authorization server issues Lan's access token.
08:10  Lan is granted editor permission on D42.
08:20  Admin revokes editor role and D42 object grant.
08:21  Lan sends PATCH D42 with the still-unexpired access token.

If revocation has taken effect: PDP must DENY,
even though token, signature, iss, aud, and exp are all valid.
```

Technical options depending on requirements include:

1. **Look up current role/membership/ACL** at the PIP before sensitive operations.
2. **Permission/session epochs**: token or context carries a version checked against an authoritative version by the API to detect revocation.
3. **Token introspection/active status**: for systems with introspection and clear cache/revocation contracts.
4. **JTI denylist/token revocation store** or token status service if per-token revocation is needed.
5. **Short-lived access tokens** combined with restricted refresh/token rotation and re-authorization when needed.

No single solution fits every system. What is mandatory is **never claiming immediate revocation** while the PEP still honors cached permits or stale JWT roles for long intervals.

### 10.2. Token cache and decision cache are two separate layers

| Cache | What may be cached | When dangerous |
| --- | --- | --- |
| **Key/JWKS cache** | Public keys used to verify JWTs | Trusting wrong key/issuer, mishandling rotation |
| **Token validation/introspection cache** | Whether token has valid active/iss/aud/exp/scope | Caching active past token expiry or ignoring revocation |
| **Authorization decision cache** | `PERMIT` for specific subject/action/resource/context | Reusing permit in another tenant, after role/ACL change, or under old policy |
| **Response/data cache** | API data already authorized to return | Leaking data across users/tenants or bypassing field-level policy |

A cached `isValidToken=true` **does not** mean `canReadD42=true`. And a cached `canReadD42=true` **does not** mean `canExportD42=true` or `canReadD99=true`.

Decision cache keys/invalidation must reflect at least the factors affecting the decision, such as:

```text
issuer + audience + token/client/subject identity
+ action + tenantId + resourceId
+ membershipVersion/ACLVersion + policyVersion
+ resourceStateVersion + session/MFA context + expiry
```

TTLs must not exceed token, grant, or required session lifetimes; if a role/ACL is revoked earlier, invalidation/version checks or matching consistency mechanisms are required. Private response caches must also partition properly by user/tenant/authorization rather than defaulting to public CDN caches.

### 10.3. Time-of-check to time-of-use in APIs

```text
t1: JWT valid; Lan is editor of D42 -> PDP PERMIT.
t2: Admin removes Lan's ACL or locks D42.
t3: Repository writes changes based on the permission snapshot from t1.

If policy requires revocation to take effect before t3,
the operation at t3 is TOCTOU and must not commit.
```

Combine **conditional updates**, optimistic concurrency on resources, transactions, and/or **authorization fences/versions** across memberships, grants, and policies. Checking `document.version` alone is insufficient when **roles reside in another table**. The API must guard conditions at point of use in line with its consistency contract.

### 10.4. Streaming, WebSockets, and asynchronous work

Token privileges can change while a **stream** or WebSocket connection stays open. Authenticating once at handshake does not implicitly permit all subsequent subscriptions and messages. For sensitive data, verify scope/action/tenant/resource upon subscribing and design re-evaluation on revocation.

A background export job is enqueued at `t1` when the token had scope/permission, yet the worker runs at `t2` after permissions were revoked. The worker must **re-evaluate at execution time** or use an explicitly issued execution lease carrying action/tenant/resource/expiry and revocation mechanisms. Never trust `authorized=true` flags or expired access tokens placed in queues.

### 10.5. PDP/PIP or issuer failures must fail closed

- If the verifier cannot fetch trusted JWKS and holds no valid verified key, reject new tokens.
- If introspection times out, never turn `active=unknown` into `active=true`.
- If membership/object ACL cannot be verified, never fall back to token scopes to overlook missing facts.
- If the policy version is unclear, never fall back to an older, broader policy.

**Fail closed** means causing zero unauthorized data disclosures or side effects, whether the response is `401`, `403`, or `503` depending on the failure point. Never write `catch { return true; }` in middleware or a PDP.

## 11. Auditing and observability of bearer token context

An audit event might log:

```json
{
  "event": "api.authorization_decision",
  "requestId": "req_6001",
  "issuer": "https://identity.example.test/",
  "clientId": "app_portal",
  "subjectId": "usr_lan",
  "tokenReference": "at_ref_2f8e",
  "action": "document:update",
  "tenantId": "T1",
  "resourceId": "D42",
  "tokenScope": ["documents:read", "documents:write"],
  "membershipVersion": 8,
  "policyVersion": "documents-authz-v4",
  "decision": "DENY",
  "reason": "UPDATE_OBJECT_PERMISSION_MISSING",
  "enforcement": "NO_WRITE"
}
```

`tokenReference` in the example is a **reference unusable as a bearer credential**, not the raw token. Log only the scopes/metadata genuinely needed for investigation and retention compliance; some environments restrict logging scope lists or subject identifiers too. Never log verbatim bearer tokens, refresh tokens, ID tokens, cookies, or signed proofs.

Audits should distinguish:

- **Token rejected:** invalid signature, issuer, audience, expired, wrong token type, introspection inactive.
- **Token valid but lacking permission:** missing scope, inactive membership/ACL, wrong tenant, object classification.
- **PDP PERMIT yet execution failed:** resource version changed, transaction conflict, grant revoked before commit.
- **Actually read/written:** what data was returned, which side effects committed, and which audit/filtering obligations applied.

Never report "DENY, no side effects" solely because the final HTTP response returned an error if the DB committed earlier. For mandatory audit obligations, use transactions/outboxes or equivalent durable mechanisms and handle real outcomes.

### 11.1. Monitoring anomalous signals

Track counts of `invalid_audience`, `invalid_issuer`, `expired` tokens, unusual token reuse, clients calling APIs outside their audience, misuse of broad scopes, cross-tenant access rates, PDP/introspection timeouts, stale caches, service tokens hitting user-only endpoints, and retried requests after permission revocation.

Metrics and traces must never become a credential leak channel. When tracking the same token, use only safely engineered reference identifiers with restricted read access.

## 12. Bearer token context test matrix

Tests should cover **two layers**:

1. **Credential/token validation:** does the API actually enforce issuer, audience, token type, signature/introspection, timestamps, and configuration?
2. **Business authorization:** given a valid token, does the principal hold the right scope, membership, role, object permission, and context on that **exact resource**?

For rejected requests, do not merely assert HTTP `401/403`. Verify **no unauthorized payloads/metadata leaked, no database updates occurred, no jobs were enqueued, no artifacts were emitted**, and audits reflect the true outcome.

| Test case | Input/scenario | Expected outcome |
| --- | --- | --- |
| Missing header | No `Authorization` header | **401**, no business processing |
| Wrong scheme | `Authorization: Basic ...` on Bearer route | **401** per contract |
| Malformed header | `Bearer` without token, invalid characters | **401**, no fallback principal |
| Duplicate/ambiguous headers | Multiple Authorization headers via proxy | Reject or safely canonicalize, never pick arbitrarily |
| Valid JWT | Matching issuer/audience/type/expiry | Passes authentication, **does not auto-PERMIT action** |
| Decode-only JWT payload | Payload claims `sub=admin` with invalid signature | **401**, never trust claims |
| Tampered payload | Modified `tenant_id` or `scope` without valid re-signing | **401**, ignore forged data |
| `alg=none` | Unsigned JWT violating profile | **401** |
| Algorithm confusion | Token uses algorithm outside allowlist | **401** |
| Unknown issuer | Validly signed token from another system | **401**, do not trust unknown issuers |
| Test environment issuer | Staging token calling production API | **401** if issuer not in trust config |
| Wrong audience | Token for API A calling API B | **401**, reject mismatched token |
| ID token as access token | OIDC ID token sent in Bearer header | **401** per access-token profile |
| Refresh token as access token | Refresh token sent to business API | **401**, cannot invoke resources |
| Wrong token profile | JWT `typ` mismatches API profile | **401** per contract |
| Missing required claim | Missing `sub`/`exp`/`client_id` per profile | **401** |
| `exp` reached | Current time equals or exceeds expiry | Reject per validation/tolerance contract |
| Future `nbf` | Token not yet valid | **401** outside approved tolerance |
| Anomalous `iat` | Future issued-at or overly old token per profile | Reject if violating token-age policy |
| Unknown `kid`/JWKS failure | No trusted key available to verify | **Fail closed**, never auto-PERMIT |
| Spoofed embedded `jku` | Token key URL points to attacker server | Never fetch/trust keys from arbitrary token claims |
| Active opaque token | Introspection returns active and valid metadata | Passes validation, proceeds to PDP |
| Inactive opaque token | Introspection returns `active=false` | **401** |
| Introspection timeout | Cannot verify opaque token | **Fail closed**, do not proceed to business logic |
| Token in URL | `?access_token=...` on header-only API | Reject, never log token |
| Token leaked in logs | Middleware/trace logs raw Authorization | Test catches it; must redact |
| Valid read scope | Token `documents:read`, user has D42 ACL | May **PERMIT** read |
| Missing read scope | User has ACL yet token only has `documents:write` | **DENY** |
| Write scope, insufficient role | Write token, viewer user | **DENY** update |
| Read scope cannot imply export | Read-only token calls export | **DENY** |
| Service token on user-only API | Token `tokenKind=service`, no user | **DENY** |
| User token claiming service admin | Client injects `role=platform_admin` in body | Principal and permissions unchanged |
| Token subject differs from user | Token `sub` is Lan while PIP user is Binh | **DENY** |
| Tenant-bound T1 calls T2 | `tenant_id=T1`, requests T2 document | **DENY**, do not expose resource |
| Forged tenant header | Client sends `X-Tenant-Id:T1` for T2 object | Does not grant tenant access |
| Same tenant, wrong object | Editor of D42 accesses private D99 | **DENY** BOLA/IDOR |
| Revoked membership | Token unexpired, inactive membership | **DENY** per revocation contract |
| Revoked ACL | Editor role yet document grant removed | **DENY** object update |
| Archived document | Valid token and role yet status archived | **DENY** per sample policy |
| Restricted classification | User lacks clearance, valid token scope | **DENY** |
| Stale MFA | Export token + valid role yet MFA expired freshness | **DENY/step-up** |
| Stale JWT role claim | Token carries old role, store removed it | Do not let stale claim override PIP |
| Token revoked via jti/epoch | Valid signature/exp yet denylist/newer epoch | **DENY** per revocation policy |
| Cache across actions | Cached read permit reused for update/export | **DENY**, never collide keys |
| Cache across tenants | T1 response/permit served for T2 | Never leak data across tenants |
| Cached expired token | Cache still holds `active=true` after expiry | Reject expired token |
| Role revoked before commit | PDP PERMIT then role removed | Transaction/fence blocks unauthorized write |
| Document state changed before commit | Draft moves to archived after check | Conditional update rejects |
| GraphQL route skips PEP | Alternate resolver returns document by ID | Integration test detects/blocks |
| Batch mixing two tenants | List contains D42/T1 and D99/T2 | Never return/modify out-of-scope items |
| WebSocket subscription wrong scope | Valid handshake token yet private topic | **DENY** subscription |
| Job runs after revocation | Enqueued while token valid, worker runs after revocation | Do not execute outside current permissions |
| DPoP missing proof | Sender-constrained token lacking proof | **DENY** |
| DPoP proof replay | Same proof/jti reused outside policy | Reject replay per profile |
| Wrong mTLS binding | Token bound to cert A, caller presents B | **DENY** |
| Mandatory audit fails | Cannot guarantee audit before returning sensitive data | Block or use appropriate durable mechanism |
| PDP/PIP timeout | Valid token yet ACL cannot be verified | **Fail closed**, do not execute |
| Client changes action in body | Sends `action=read` to update route | PEP uses server action, not fooled |
| Unmapped new permission | New endpoint lacks policy declaration | **DENY by default** |

**Unit tests** exercise parsers/validators and PDP functions across timestamps and claims. **Integration tests** must traverse the HTTP gateway, verifier/introspection, PIP, DB, GraphQL, workers, caches, and audits across distinct actors/tenants/resources. For write actions, always verify the DB **remained unchanged** after a `DENY`.

### 12.1. Testing exact time boundaries

For JWT `exp` and `nbf` in Unix seconds, e.g., `exp=1_800_000_000`:

```text
now < exp          : token may still be within lifetime
now == exp         : expired, unless explicitly allowed by verifier tolerance
now > exp          : expired
now < nbf          : not yet valid, unless explicitly allowed by tolerance
now >= nbf         : satisfies nbf condition
```

Test **seconds vs. milliseconds** to avoid unit-conversion bugs (multiplying/dividing by `1000`), and test clock skew alongside business session/role bounds. Never use JWT clock tolerance to silently extend an expired support grant.

### 12.2. Testing the right cause and right side effects

For example, a wrong-audience token must be blocked **before querying documents**; a right-audience token targeting an out-of-tenant object must be blocked **before disclosing the resource**; a valid token and object whose role was revoked must be blocked **before commit**. In internal logs, reason codes should distinguish all three failures while public responses avoid revealing sensitive object details.

## 13. Scenario exercise and solutions

A SaaS application has two tenants:

- `T1`: Lan is an active member with role `editor` and owns private document `D42` in `draft`.
- `T2`: Binh owns private document `D99`.
- The API accepts only access tokens with issuer `https://identity.example.test/`, audience `https://api.example.test/`, and matching access-token profile.

Lan holds a validly verified token `AT1`:

```json
{
  "sub": "usr_lan",
  "aud": "https://api.example.test/",
  "client_id": "app_portal",
  "scope": "documents:read documents:write",
  "tenant_id": "T1",
  "token_kind": "user"
}
```

**Assume** issuer/signature/expiry/other required claims have passed the verifier; the JSON above shows only the claims needed to solve the exercise, **not a full token**.

Lan makes these requests:

1. `GET /tenants/T1/documents/D42` with AT1.
2. `PATCH /tenants/T1/documents/D42`, updating `title` via a field allowlist.
3. `GET /tenants/T2/documents/D99` with AT1.
4. `POST /tenants/T1/documents/D42/export` with AT1.
5. After an admin revokes Lan's editor role, Lan calls PATCH D42 using the **exact same unexpired token AT1**.
6. Client replaces the access token with a validly signed login ID token from the same issuer.

**Question:** Which requests may execute and why?

**Solutions:**

| Request | Result | Cause |
| --- | --- | --- |
| (1) Read D42 | May **PERMIT** | Token has read scope, Lan is active T1 member and owner, valid resource |
| (2) Update D42 | May **PERMIT** | Token has write scope, Lan is editor/owner, draft, valid payload fields; DB still needs conditional update |
| (3) Read D99/T2 | **DENY** | Token bound to T1, lacks rights in T2 tenant/object; knowing ID grants nothing |
| (4) Export D42 | **DENY** | Missing `documents:export` scope and no other export permission proved |
| (5) Update after revocation | **DENY** per revocation contract | Still-valid JWT does not prove current role/ACL remains active |
| (6) Use ID token | **Reject at validation** | ID token is not an API access token, even from the same issuer |

### Additional scenario: service acting on behalf of a user

A worker holds a client-credentials token for `report-service` with scope `documents:read`, then receives a job from Lan containing `{"userId":"usr_lan","tenantId":"T2","documentId":"D99"}`. The service must not treat `userId` in the queue as proof of user delegation. It must enforce **service authorization for the operation**, **tenant/resource scope**, and a verified on-behalf-of/delegation flow if acting under Lan's permissions. If the job runs after the grant expires or is revoked, the worker must handle it under a governed re-evaluation/lease contract.

## 14. Implementation checklist and key takeaways

Before shipping API bearer authentication/authorization to production, verify:

1. **Token source:** accept only the defined Authorization header/scheme and profile; prevent header ambiguity, never accept tokens in URLs.
2. **Trust configuration:** issuer, JWKS/introspection, audience, algorithms, and token types come from reviewed server configuration.
3. **Token validation:** signature/active, `iss`, `aud`, `exp`/`nbf`, required claims, client, and sender binding (if any) are verified; never just decode JWTs.
4. **Context:** subject, client, token kind, scopes, and tenant binding are normalized **after validation**, never accepting client-supplied `verifiedClaims`.
5. **Action:** route/service selects the exact action, never trusting a client `action` field; token scope must cover the action.
6. **Live authorization:** verify active principal, membership/role, object/field ACLs, tenant, status, and policy/MFA with required freshness.
7. **Server enforcement:** `DENY` or dependency failures block **before reading data/writing DB/enqueueing jobs**; no fallback permit branches.
8. **Consistency:** conditional updates and version/revocation fences protect changes between PDP check and commit.
9. **Token hygiene:** TLS, header redaction, bounded lifetimes, secure storage, replay protection, and risk-appropriate sender constraints.
10. **Every entry point:** REST, GraphQL, WebSocket, gRPC, workers, batch, search, and files/signed URLs enforce the same boundaries.
11. **Audit:** never log raw bearer tokens; store actor/client/tenant/action/resource/policy and real execution outcomes.
12. **Tests:** wrong issuer/audience/type tokens, expired tokens, wrong tenant/object, role revocation, stale cache, replay, and zero side effects on denial.

**Core takeaways:**

- **A bearer token is an access credential**, not a permanent authorization decision. Anyone obtaining a bearer token can replay it unless sender constraints and additional defenses exist.
- **Access tokens differ from ID tokens/refresh tokens**, and access tokens can be **JWTs or opaque**; resource APIs must verify against **their own profile and audience**.
- **Scope, role, and object permission are three distinct layers**. A `documents:read` scope is only a necessary condition and does not grant reading every document in a tenant.
- **Token context must be verified on the server**; never trust user ID, role, tenant, action, MFA, or session state from the client.
- **Users, clients/services, and represented actors must be distinguished**. Client-credentials tokens do not inherit user permissions, and impersonation/on-behalf-of requires explicit grants.
- **Revocation, caching, TOCTOU, and all entry points affect effective permissions**. Whenever credentials or policies cannot be verified, the PEP must **deny by default / fail closed** and cause zero unauthorized side effects.
