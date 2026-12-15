# Token audience: determining which API is allowed to accept a token

## 1. What is token audience and what problem does it solve?

In a multi-API system, a user may log in once and then call `document-api`, `billing-api`, and `admin-api`. All three services might trust the same Identity Provider (IdP) and receive tokens with valid signatures. However, **a valid signature does not mean the token was issued for the specific API currently receiving it**.

**Audience** answers the question: **"Who was this token issued for?"** In a JSON Web Token (JWT), the standard `aud` claim lists one or more intended recipients. A resource server/API processing a JWT must verify that **its own configured audience identity** is present in `aud`. If it does not match, the API must reject the token, even if the signature, expiration, and user identity are all valid.

This is a critical boundary in `SECURITY_AUTHORIZATION_FUNDAMENTALS`: authorization always requires **subject + action + resource + context**. Audience confirms the token is being presented to **the right destination**; it does not replace RBAC, ABAC, per-object permissions, tenant checks, or decisions for a specific action.

### Common failure example

1. The IdP issues an access token for `document-api` with `aud = "urn:api:documents"`.
2. A client or an attacker who obtained the token sends that same token to `billing-api`.
3. `billing-api` only verifies signature and `exp`, so it accepts the token even though `aud` is not meant for it.
4. If subsequent permission checks are also weak, the token is used outside its intended purpose, enabling **cross-service token replay** or a **confused deputy** scenario.

**Correct behavior:** `billing-api` configures its own audience (e.g. `urn:api:billing`) and rejects tokens intended for `urn:api:documents`. Obtaining a token for one API should never automatically grant access on another API.

## 2. Where does `aud` live? Distinguishing key claims

An illustrative JWT access token has the following payload (sample data only, not a usable token):

```json
{
  "iss": "https://identity.example.test/",
  "sub": "user-104",
  "aud": "urn:api:documents",
  "exp": 1830000000,
  "iat": 1829996400,
  "scope": "document:read document:list",
  "tenant_id": "tenant-A",
  "jti": "token-abc-123"
}
```

| Claim or concept | Question answered | Should not be misunderstood as |
|---|---|---|
| `iss` (issuer) | Who issued the token? | Which API receives the token or what the user is allowed to do. |
| `sub` (subject) | Which subject does the token refer to? | A role or permission to read all resources of the subject. |
| `aud` (audience) | Which recipient is the token intended for? | A permission list or a tenant ID. |
| `exp`, `nbf`, `iat` | When does the token expire, become valid, or get issued? | Proof that permissions were not revoked after token issuance. |
| `scope` / `scp` | Permission scopes granted to the token per IdP/API contract. | Permission on every object or across every tenant. |
| `client_id` / `azp` | Client application identified/authorized per IdP format. | The resource server the token is permitted to call. |
| `tenant_id` / `tid` | Tenant information per the issuing system's convention. | Implicit proof that the subject may access resources in that tenant. |
| `jti` | Token identifier, useful for tracing/revocation depending on architecture. | Audience or an automatic replay prevention mechanism. |

Note: the names and semantics of `scope`, `scp`, `tenant_id`, `tid`, and `client_id` depend on the IdP/token contract; **`aud`, `iss`, and `sub` are standard defined JWT claims**. Do not infer guarantees for a claim not committed by the IdP. `scope` may be a space-separated string of scopes; some systems use other representations.

### `aud` can be a string or an array

Per JWT representation, audience can be a **string** when there is a single recipient, or an **array of strings** when there are multiple recipients. For example:

```json
{ "aud": "urn:api:documents" }
```

```json
{ "aud": ["urn:api:documents", "urn:api:search"] }
```

The `documents` API may accept either **if** `urn:api:documents` is genuinely issued by the IdP for this API and validation rules properly support the format. However, multi-audience tokens expand the number of parties that can accept the same bearer token; issuance scope should be restricted and separate tokens per resource server considered.

**Exact match:** do not use `includes("documents")`, prefix checks, domain guessing, or accept any value starting with `urn:api:`. Allowed audiences must be specific identifiers agreed upon with the IdP, compared via exact string matching per contract. A URL appearing in `aud` serves solely as an **identifier** if defined as such by the contract; merely sending an HTTP request to that URL does not make an audience valid.

## 3. Distinguishing access token and ID token audiences

When using OAuth 2.0/OpenID Connect (OIDC), distinguish the purpose of each token:

| Token | Purpose | Typical audience |
|---|---|---|
| **ID token** (OIDC) | Informs the client application of the authentication event and identity details per OIDC contract. | `client_id` of the application receiving the ID token. |
| **Access token** | Allows the client to call one or more APIs/resource servers within granted scope. | Resource server/API identifier per the authorization server's contract. |
| **Refresh token** | Used by the client at the authorization server to request new tokens under permitted conditions. | Not a bearer token to send to resource APIs; format and constraints defined by the authorization server. |

**Critical mistake:** an API accepts a frontend's ID token simply because the ID token carries a valid IdP signature. ID tokens typically have `aud` set to the **frontend's client ID**, not the resource API's identifier. APIs need an **access token intended for themselves**, must verify token type according to the IdP-supported profile/format, and must enforce authorization based on actual permissions.

Even if `aud` happens to match an identifier, the server must validate **token type or profile** so an ID token is not mistaken for an access token. For instance, a JWT access token under a profile may use the protected header `typ = "at+jwt"`; apply this requirement when it matches the **chosen token contract**, rather than assuming every IdP issues identical claims/headers. Having the right `aud` alone is still not enough to distinguish token types.

### Login and API call flow example

```mermaid
sequenceDiagram
    participant U as User
    participant C as Web client
    participant I as Authorization Server / IdP
    participant D as Document API
    participant B as Billing API
    U->>C: Log in
    C->>I: OAuth/OIDC authorization flow
    I-->>C: ID token (aud = web-client)
    I-->>C: Access token (aud = documents)
    C->>D: Bearer access token
    D->>D: Verify issuer, signature, time, type, aud=documents
    D->>D: Evaluate scope + RBAC/ABAC + tenant/object
    D-->>C: Authorized response
    C->>B: Same access token (aud=documents)
    B->>B: Verify aud=billing -> mismatch
    B-->>C: 401 invalid_token
```

In the diagram, `401` means the token is invalid **for the Billing API**; not that the user inherently lacks billing permissions. If the client holds a valid access token for the Billing API yet lacks required permissions, the response is typically `403` (or `404` to avoid disclosing resource existence, per API contract).

## 4. What must a resource server verify?

**Checking `aud` is mandatory, but it is not the entire token verification process.** For a JWT access token, an API typically needs to:

1. **Extract the token from the proper channel** (e.g., `Authorization: Bearer ...` over HTTPS), enforce length limits, and reject malformed input; do not take identity from client body/query.
2. **Verify the signature** using trusted keys bound to the configured issuer, allow only appropriate algorithms, and reject unsigned tokens when the API requires signed JWTs.
3. **Verify `iss`** matches the exact trusted issuer; fetch JWKS from a configured source, never from an arbitrary key URL self-declared in the token.
4. **Verify `aud`** matches this API's exact identifier; handle both strings and arrays properly per library/standard, rejecting if missing or mismatched.
5. **Verify token type and timestamps** (`exp`, `nbf`, contract-required claims, reasonable clock skew limits); handle revoked tokens per system-supported mechanisms.
6. **Verify scope and actual permissions** by subject + action + resource + context on the server: roles, attributes, ownership, tenant, object state, MFA requirements, etc. A token with the right audience can still receive `DENY`.

For **opaque access tokens**, the resource server does not read JWT claims directly; it must use a mechanism supported by the authorization server, such as token introspection, to obtain token status and trusted metadata, including audience/resource restrictions if applied by the system. **Do not skip audience checks just because a token is not a JWT**; verification mechanics depend on the authorization server's contract.

### TypeScript example using the `jose` library

Suppose the IdP issues **RS256-signed JWT access tokens** for the Document API with a fixed issuer and audience. The following example illustrates the **server-side access token verification layer**, after which business authorization logic must still be invoked.

```ts
import { createRemoteJWKSet, jwtVerify } from "jose";

const ISSUER = "https://identity.example.test/";
const DOCUMENT_API_AUDIENCE = "urn:api:documents";

// JWKS endpoint must be configured, controlled, and accessed over HTTPS.
const jwks = createRemoteJWKSet(
  new URL("https://identity.example.test/.well-known/jwks.json")
);

type VerifiedPrincipal = {
  userId: string;
  scopes: Set<string>;
};

async function verifyDocumentAccessToken(
  rawToken: string
): Promise<VerifiedPrincipal> {
  // jwtVerify checks signature, issuer, audience, expressed time constraints,
  // and JWT syntax according to the supplied options.
  const { payload, protectedHeader } = await jwtVerify(rawToken, jwks, {
    issuer: ISSUER,
    audience: DOCUMENT_API_AUDIENCE,
    algorithms: ["RS256"]
  });

  // Example: this IdP commits to issuing JWT access tokens under the at+jwt profile.
  // If the IdP uses another profile, verify token type per that contract.
  if (protectedHeader.typ !== "at+jwt") {
    throw new Error("Unexpected token type");
  }

  // Require essential claims even if the library only checks them when present.
  if (typeof payload.sub !== "string" || !payload.sub ||
      typeof payload.exp !== "number") {
    throw new Error("Missing required token claims");
  }

  if (typeof payload.scope !== "string") {
    throw new Error("Missing scope claim");
  }

  return {
    userId: payload.sub,
    scopes: new Set(payload.scope.split(/\s+/).filter(Boolean))
  };
}

async function getDocument(rawToken: string, documentId: string) {
  const principal = await verifyDocumentAccessToken(rawToken);

  // Scope is a necessary condition, not proof of permission on a specific document.
  if (!principal.scopes.has("document:read")) {
    throw new ForbiddenError("Insufficient scope");
  }

  // Load metadata from a trusted source; do not use client-sent tenant/owner.
  const resource = await documentRepository.getAuthorizationMetadata(documentId);
  if (!resource) throw new NotFoundError();

  const allowed = await policyEngine.canReadDocument({
    subjectId: principal.userId,
    resource
    // Include verified tenant/context per actual production policy.
  });
  if (!allowed) throw new ForbiddenError("Access denied");

  // Repository must continue enforcing resource/tenant boundaries on read.
  return documentRepository.readAuthorized(principal.userId, documentId);
}
```

**Limitations of the example:** adapters `documentRepository`, `policyEngine`, and `ForbiddenError` are unimplemented; `getDocument` assumes every access token has `sub` as a user and `scope` as a string. In real systems, **client credentials** tokens may represent service accounts with different claims and authorization rules. Configure issuer, keys, algorithms, token type, and permission structure per IdP, and use middleware that maps invalid token errors to `401` without leaking tokens or stack traces.

Checking audience at the API gateway **does not automatically replace backend checks** if the backend accepts tokens directly, has alternative internal call paths, or if the gateway does not forward tamper-proof authentication assertions. A gateway-trusted design requires network boundaries, service-to-service mTLS/identity, and explicit anti-header-spoofing controls.

## 5. How does audience differ from scope, role, and tenant?

Consider a token with:

```json
{
  "aud": "urn:api:documents",
  "scope": "document:read",
  "sub": "user-A",
  "tenant_id": "tenant-1"
}
```

This token proves (once fully verified) that Document API is the intended recipient and that the token carries `document:read` scope. It **does not prove** that `user-A` is allowed to read `doc-99` belonging to `tenant-2` or read all documents in `tenant-1`.

Server-side authorization must still answer:

- **RBAC:** does `user-A`'s current role/permission allow reading this document type?
- **ABAC:** is the document classified as sensitive requiring MFA, workflow status, or time-based conditions?
- **Object-level:** is `user-A` the owner, a shared member, or validly related to `doc-99`?
- **Tenant boundary:** does the authenticated/authorized subject's tenant match the resource's tenant per policy?
- **Context:** are the device, authentication session, MFA level, policy, and resource status still valid?

For example, `POST /invoices/888/approve` requires a token intended for the Billing API; afterward it must still check `invoice:approve`, approver role, invoice tenant, and `PENDING` status. The right audience is only the **first checkpoint**, not an automatic license to approve invoices.

### Do not use audience as a tenant name or authorization mechanism

In a SaaS system, multiple tenants can share `urn:api:documents`. Audience identifies **the service receiving the token**, whereas tenant is **the data/permission scope**; the two values usually differ. Do not accept `tenant_id` in the request body simply because the token has the right `aud`. Validate tenant claims per issuer rules and server-side membership, then constrain queries with `WHERE tenant_id = ...` or an equivalent mechanism. If each tenant has a separate issuer, verify that the issuer/audience pair is configured as trusted for that tenant, rather than accepting tokens from any issuer that specifies the same `aud`.

## 6. Multiple APIs, gateways, and service-to-service calls

A microservice architecture often includes `api-gateway`, `document-service`, `search-service`, and `billing-service`. The question is: **which API actually receives and processes the bearer access token?**

```mermaid
flowchart LR
  C[Client] -->|Token A: aud=documents| G[Gateway]
  G -->|Token A| D[Document API]
  D -->|Token exchange / internal credential| I[Authorization Server]
  I -->|Token B: aud=search| D
  D -->|Token B| S[Search API]
  G -.->|Token A sent directly| S
  S -.->|Reject: wrong audience| X[401]
```

If downstream `search-service` is a **separate** resource server, it should receive a token/credential meant for it or a clearly defined service-to-service authentication mechanism. Do not simply forward a token meant for `document-api` to `search-service` and let `search-service` skip checking `aud`.

Appropriate patterns depending on architecture:

| Pattern | How audience is handled | What must be protected |
|---|---|---|
| **Separate token per API** | Client requests an access token with the target API's audience. | Never reuse token A when calling API B. |
| **Token exchange / on-behalf-of** | Upstream service exchanges the token at the authorization server for a new token with the downstream audience. | Bind actor/subject, scope, tenant, lifetime, and prevent privilege escalation during exchange. |
| **Workload identity / client credentials** | Service uses its own identity and a token with the downstream's audience. | Separate service permissions from user permissions; do not infer user rights from a service token. |
| **One logical resource server across multiple endpoints** | Components genuinely share a single resource identifier per IdP design. | Trust boundaries must be agreed; every endpoint still checks action, object, and tenant. |

**Multi-audience tokens** are only appropriate when the authorization server and resource servers are designed to accept those audiences. Using a single token `aud = [documents, billing, admin]` across all APIs increases the blast radius if a bearer token is stolen. Prefer scoping audience, scopes, and lifetimes per task.

If the gateway verifies tokens on behalf of backends, backends must receive **tamper-resistant internal assertions/identities**, authenticate the gateway as a trusted principal, and clearly establish which API is ultimately responsible for object-level/tenant authorization. Client-supplied `X-User-Id` headers cannot substitute for verified tokens.

## 7. Misuse cases and how to prevent them

| Mistake | Consequence | Fix |
|---|---|---|
| Only `decode()` JWT without verifying signature | Client can tamper with `aud`, `sub`, `scope`. | Verify signature/issuer/audience with an appropriate library. |
| Skipping `aud` check because signature is valid | Token for service A is accepted by service B. | Each API configures its own audience and verifies exact match. |
| Accepting any audience with the same prefix | Tokens meant for unrelated APIs slip through. | Match complete audience identifiers against an allowlist. |
| Accepting ID tokens at a resource API | Confuses login token with resource access token. | Distinguish token types/profiles; APIs accept only proper access tokens. |
| Checking only `aud` and `scope` | BOLA/IDOR, cross-tenant access, or bypassing object state. | Enforce RBAC/ABAC/object/tenant on the server and data layer. |
| Fetching JWKS dynamically from untrusted `jku` header | Attacker can redirect verification key source. | Pin issuer/JWKS endpoint from trusted config, restrict algorithms. |
| Taking expected audience from client parameter | Client picks `aud`, rendering checks meaningless. | Audience must be configured by the API/resource server. |
| Forwarding API A's token to API B internally | Cross-service token replay and unclear permission boundaries. | Token exchange or separate credentials for downstream services. |
| Caching `ALLOW` results keyed only by `sub` | Reuses permissions for wrong action/resource/tenant/audience. | Cache keys and invalidation must reflect all dependencies. |
| Logging full bearer tokens on audience mismatch | Leaks credentials usable on another API. | Log error codes, validated issuer/audience, request ID; never log raw tokens. |

**Confused deputy** vulnerabilities occur when a privileged service acts on behalf of a client without verifying that the token was issued for the proper recipient and authorized scope. Audience mitigates recipient confusion; actor-to-resource authorization controls remain essential.

## 8. How should the API respond and log on audience mismatch?

For bearer access tokens, missing tokens, bad signatures, expired tokens, wrong issuers, wrong types, or **audience mismatches** are generally treated as **invalid tokens** and answered with `401 Unauthorized`. The API may include a `WWW-Authenticate: Bearer ...` header per protocol contract; do not leak details about keys, token contents, or internal policies. Tokens with the right audience that lack scope or action permissions are typically denied with `403 Forbidden` (in some APIs, `404` is used to hide resource existence).

Separate these event types:

- **Authentication/token validation event:** `INVALID_AUDIENCE`, `INVALID_ISSUER`, `EXPIRED_TOKEN`, `INVALID_SIGNATURE`, `WRONG_TOKEN_TYPE`. Do not treat these as resource-specific authorization decisions.
- **Authorization decision event:** `ALLOW`, `DENY`, and `ERROR` based on subject/action/resource/context after token validity; reasons such as `TENANT_MISMATCH`, `ROLE_MISSING`, `OWNER_MISMATCH`.
- **Business audit event:** document actually read/downloaded/exported or invoice approved after authorization `ALLOW`.

Example of a minimal failed token validation event without the bearer token:

```json
{
  "event_type": "ACCESS_TOKEN_VALIDATION_FAILED",
  "occurred_at": "2026-11-28T12:00:00Z",
  "service": "billing-api",
  "request_id": "req-91a",
  "failure_code": "INVALID_AUDIENCE",
  "expected_audience": "urn:api:billing"
}
```

Never log tokens, refresh tokens, cookies, or data from **unverified** JWTs as trusted identities. If tracking issuers/audiences from invalid tokens for metrics, clearly label them as **untrusted input**, truncate lengths, and restrict fields and query access to prevent log injection and leaks. Monitor spikes in audience-mismatch errors: causes may include misconfigured OAuth clients, new service deployments, or deliberate cross-service token replay attempts.

## 9. Required integration tests

Audience tests must run against **the real API receiving the token**, not just a JWT decode helper or the UI.

| Scenario | Expected outcome |
|---|---|
| Access token with `aud = documents` calls Document API | Passes audience validation; proceeds to scope/role/object/tenant checks. |
| Same token calls Billing API (`aud = billing`) | Rejected with `401`; no business operation executes. |
| Validly signed token missing `aud` | Rejected; no default audience assumed. |
| Token with wrong `aud`, or only prefix/substring match | Rejected; exact match enforced. |
| `aud` is an array containing the right audience | Handled per contract/library; accepted if token type and policy allow multiple audiences. |
| `aud` is an array not containing the API's audience | Rejected. |
| Token has right `aud` but wrong `iss` | Rejected; do not trust arbitrary issuers. |
| Frontend ID token sent to API | Rejected despite valid signature, due to wrong token type/audience. |
| Expired token / invalid signature or algorithm | Rejected; never enters business authorization. |
| Valid token but user reads object from another tenant | Denied per object/tenant policy and logged as authorization `DENY`. |
| Service A calls service B using token meant only for A | B rejects; with token exchange, B accepts only the new token with B's audience. |
| Client attempts to set `expectedAudience` in body/header | Does not alter the audience the API uses for verification. |

### Practice exercise: investigating an audience bug

Suppose three components have the configuration:

```text
Web client ID: app-web-123
Document API audience: urn:api:documents
Billing API audience: urn:api:billing
```

A client sends a JWT with a trusted `iss`, valid signature, `sub = user-7`, `aud = app-web-123`, `scope = invoice:approve` to `POST /invoices/888/approve` on the Billing API.

**Question:** Should the Billing API accept the token? If the audience is changed to `urn:api:billing`, is invoice approval guaranteed to be permitted?

**Solution hints:** A token with `aud = app-web-123` is not intended for the Billing API; if this is an ID token, it also has the wrong **token type**. The API must return `401` at token verification. Even when the client obtains an **access token** with the Billing API audience and all other token checks pass, the server must still verify the `invoice:approve` scope, approver role, per-invoice permissions, tenant, and business status. If permissions are missing, return `403`/`404` per contract and log authorization `DENY`; the right audience only advances the request to **the next authorization check**.

## 10. Checklist for production systems

1. **Assign explicit audiences** for each managed resource server or logical API, aligned with the authorization server.
2. **Fully verify JWTs/tokens:** trusted signature/key source, `iss`, `aud`, token type, algorithm, and lifetime; never just decode the payload.
3. **Separate token types:** resource APIs accept purpose-built access tokens; client ID tokens and refresh tokens must not be substituted.
4. **Authorize on the server:** after token verification, check scope, RBAC/ABAC, object-level, tenant, and context on every sensitive path.
5. **Protect internal calls:** use token exchange or workload credentials with downstream audiences; never forward bearer tokens indiscriminately.
6. **Test negative cases:** validly signed tokens with wrong audience, issuer, type, or expired, plus valid-audience tokens lacking permissions.
7. **Audit securely:** distinguish token failures from `DENY` decisions; log request ID, error codes, and metrics without exposing tokens.

Audience sets the boundary for **who the token is intended for**, while authorization checks **what the subject can do to which resource in which context**. Enforcing both on the server reduces cross-API token misuse and prevents access vulnerabilities when systems share an IdP, sessions, or tokens across multi-service architectures.
