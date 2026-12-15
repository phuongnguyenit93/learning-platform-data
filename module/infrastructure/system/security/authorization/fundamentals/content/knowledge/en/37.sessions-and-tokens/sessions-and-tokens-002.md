# Token claims: from token data to safe authorization decisions

## 1. Lesson objectives

After this lesson, learners can:

- Explain what a **claim** is, where claims come from, and why a claim is only trustworthy once the token has been properly verified.
- Distinguish claims related to identity, token validity, delegated scope, and business context; distinguish **access token**, **ID token**, and **refresh token**.
- Read and validate common claims such as `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti`, `scope`, and custom claims such as `tenant_id` and `roles`.
- Translate claims into inputs for **subject – action – resource – context** decisions, combining RBAC, ABAC, per-object permissions, and tenant boundaries.
- Design handling for stale claims, permission changes, revoked tokens, or a valid token used for the wrong purpose.

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, token claims bridge **authentication** (who is making the request, whether the token is trustworthy) and **authorization** (whether this subject is allowed to perform a specific action on a specific resource in the current context). Both decisions must be executed separately, especially on the server side.

## 2. What is a claim and where does it live?

A **claim** is a structured statement about a subject, token, or context, typically formatted as a *name–value* pair. For example:

```json
{
  "sub": "user_42",
  "tenant_id": "tenant_A",
  "scope": "documents:read documents:write"
}
```

These values may indicate *who* is calling the API, *which API* the token was issued for, and *what permission scope was granted*. They **do not by themselves prove** that the access request is allowed. The API must still verify the token issuer and apply policy against the actual resource.

A common access token format is **JWT** (JSON Web Token). A signed JWT, usually a JWS, contains three parts joined by dots:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

```mermaid
flowchart LR
    A[JWT received from client] --> B[Verify signature and token constraints]
    B --> C[Verified claims]
    C --> D[Read trusted resource and context]
    D --> E{Policy allows?}
    E -->|Yes| F[Execute action]
    E -->|No| G[Deny]
```

- **Header** describes how the token is protected, such as `alg` and `kid`; these values are untrusted inputs until validated against server configuration.
- **Payload** holds the claims. Base64URL is merely a representation encoding; anyone holding a standard JWT can read its payload. **A signed JWT is not encrypted for confidentiality by default.**
- **Signature** allows the recipient to verify integrity and signing source according to configured algorithms, keys, and trust relationships. Splitting the payload or decoding Base64URL **is not** token verification.

Not every access token is a JWT. An **opaque token** is typically a string that does not carry readable claims itself; the API looks up or introspects the token at the issuing service to retrieve metadata and validity status. Regardless of format, verification results must become controlled inputs before authorization.

## 3. Example of a verified access token

The illustrative payload below assumes an access token issued for a document management API. Unix timestamps are used solely to illustrate structure, not as a real token.

```json
{
  "iss": "https://identity.example.com",
  "sub": "user_42",
  "aud": "https://documents-api.example.com",
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456900,
  "jti": "token_7b29c0",
  "client_id": "portal-web",
  "scope": "documents:read documents:write",
  "tenant_id": "tenant_A",
  "roles": ["editor"]
}
```

The server may only use this payload after verifying the signature and associated conditions. Custom claims like `tenant_id` and `roles` derive their meaning **from a contract agreed upon by the token issuer and the API**; they are not universal authorization claims applicable across all identity providers.

### 3.1. Claims determining whether a token is valid for the API

| Claim | Meaning | API check |
| --- | --- | --- |
| `iss` (issuer) | Party that issued the token | Exact match against configured trusted issuer. |
| `aud` (audience) | Intended recipient(s) of the token; may be a string or an array | Must contain the current API's audience identifier per library rules and configuration; reject tokens meant for other APIs. |
| `exp` (expiration) | Time when the token expires | Reject expired tokens; allow only small, controlled clock skew. |
| `nbf` (not before) | Earliest time the token may be accepted | Reject tokens before their effective time. |
| `iat` (issued at) | Issuance timestamp | Sanity check and enforce max token age if required by policy; `iat` does not replace `exp`. |
| `jti` (JWT ID) | Unique identifier for a token | Supports tracking, replay detection, or revocation lists **if** the server actually maintains corresponding state. |

`iss`, `aud`, `exp`, `nbf`, and `iat` are registered claim names in JWT; not every claim is mandatory in all raw JWTs by specification. **The API must define the required set of claims for the token type it accepts**, rather than assuming a token missing `aud` or `exp` is still usable. For OAuth 2.0 JWT access tokens under a given profile, specific requirements also depend on the profile and issuer.

### 3.2. Claims describing subject and permission scope

| Claim | Common usage | Limitations to remember |
| --- | --- | --- |
| `sub` (subject) | Identifier of the subject the token refers to | May be a user or a service depending on token type; do not assume it is always a user. Value must be interpreted within the issuer scope. |
| `client_id`, `azp` | Identifier of the authorized application/client per profile | Not synonymous with user; does not prove the client holds all permissions of `sub`. |
| `scope` or `scp` | Granted scopes, e.g. `documents:read` | Representation convention depends on issuer; scope is a limit granted to the token, **not** proof of permission on every document. |
| `roles`, `permissions` | System-defined roles or permissions | Must know which tenant/resource and policy version the role applies to; never accept a generic `admin` string globally. |
| `tenant_id`, `org_id` | Tenant or organization for which the token was issued | Must be checked against the resource's actual tenant and active membership. |
| `auth_time`, `acr`, `amr` | Authentication time and level/methods, depending on profile | Useful for policies requiring recent or strong authentication; does not replace resource permission checks. |
| `cnf` | Information binding the token to a key or sender in certain profiles | Only prevents misuse of copied tokens when the API enforces the corresponding sender-verification mechanism. |

Names like `scope`, `scp`, `roles`, `permissions`, and `tenant_id` do not carry identical semantics across all systems. Before coding, the token-issuing team and the API team must agree on **schema, data types, authorization sources, tenant scope, lifetimes, and update rules**. If collision-resistant custom claim names are needed, use a defined namespace convention.

### 3.3. Three commonly confused token types

| Token type | Primary purpose | Intended consumer | Pitfall to avoid |
| --- | --- | --- | --- |
| **Access token** | Call resources/APIs within granted scope | Resource server/API matching `aud` | Treating scope as access to all objects. |
| **ID token** | Convey authentication session info to an OAuth/OIDC client | Client application specified in `aud` | Sending an ID token to an API instead of an access token. |
| **Refresh token** | Request a new access token from the authorization server | Client and token endpoint in authorized flows | Using a refresh token to call resource APIs or logging it. |

An API must distinguish **token type**, issuer, audience, and intended usage according to profile/configuration. The fact that an ID token is also a JWT with `sub`, a valid signature, and an unexpired `exp` does not make it a valid access token for that API.

## 4. From claims to authorization decisions

In an authorization system, a request typically has four components:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY
```

Suppose `user_42` calls `GET /documents/doc_91` with an access token for `tenant_A`:

| Component | Where does it come from? | Example |
| --- | --- | --- |
| **Subject** | Principal created from a **verified** token, combined with required account data | `issuer=https://identity.example.com`, `sub=user_42` |
| **Action** | Route and operation defined by the server | `documents:read` |
| **Resource** | Record looked up by the server from `doc_91` and ownership relations | `doc_91`, `tenant_id=tenant_A`, `owner_id=user_88` |
| **Context** | Current tenant membership, resource status, time, policy | Active membership; document not locked |

The decision may simultaneously require:

1. Token valid for the current API with the `documents:read` scope.
2. Subject holds active membership in the tenant containing the document.
3. Tenant in the token matches the resource's tenant (if access tokens are tenant-scoped).
4. Current RBAC/ABAC policies allow the action; potentially additional per-object or owner permission checks.

**Having `roles: ["editor"]` is not enough to conclude `ALLOW`.** An `editor` of `tenant_A` is not automatically permitted to read `tenant_B`'s documents; an editor may also be restricted to reading documents belonging to projects they participate in. Global permissions and tenant- or object-scoped permissions must be explicitly defined.

### 4.1. Server-side pseudocode example

The following example illustrates how to structure checks. `verifyAccessToken` represents a verification library with fixed configuration; database operations and permission checks are pseudocode, not standalone runnable code.

```ts
async function readDocument(bearerToken: string, documentId: string) {
  // 1. Authentication: verify token, token type, and API audience.
  const claims = await verifyAccessToken(bearerToken, {
    issuer: "https://identity.example.com",
    audience: "https://documents-api.example.com",
    allowedAlgorithms: ["RS256"],
    requiredClaims: ["sub", "iss", "aud", "exp", "tenant_id"]
  });

  if (!claims.sub || !claims.tenant_id) throw unauthorized();

  // 2. Resource: fetch real object from server, do not trust tenant_id from URL/body.
  const document = await db.documents.findById(documentId);
  if (!document) throw notFound();

  // 3. Tenant boundary and active membership.
  if (claims.tenant_id !== document.tenantId) throw forbidden();
  const member = await db.memberships.findActive({
    subjectId: claims.sub,
    issuer: claims.iss,
    tenantId: document.tenantId
  });
  if (!member) throw forbidden();

  // 4. Token scope bounds permissions; policy checks actual authorization.
  if (!hasExactScope(claims.scope, "documents:read")) throw forbidden();
  const allowed = await policy.can({
    subject: member,
    action: "documents:read",
    resource: document,
    context: { tenantId: document.tenantId }
  });
  if (!allowed) throw forbidden();

  return document;
}
```

`hasExactScope` must check a **complete scope element** after parsing according to the issuer's published format. Never use substring matching like `scope.includes("read")`: `documents:read:anything` or `not-documents:read` could be falsely matched. If the schema is invalid, claims are missing, or data types are unexpected, the system must reject the request.

This flow also demonstrates that **token verification in middleware does not replace authorization in handlers/services**. When an API lists multiple records, policy must be applied to the query or filtered at the data layer; never load all documents and return them based on a broad scope check. For updates/deletes, check permissions immediately before the action and handle concurrency appropriately to mitigate TOCTOU.

### 4.2. RBAC, ABAC, and object-level authorization

- **RBAC:** `roles` can serve as input to look up permissions for `editor`, `viewer`, or `tenant_admin`. The server must know which tenant the role is attached to and whether it is still active.
- **ABAC:** policies also evaluate document attributes such as `classification`, `status`, `owner_id`, and environmental attributes such as whether a strong authentication session is recent. Attributes must only come from appropriate trusted sources.
- **Object-level:** even if a token carries `documents:write`, `PATCH /documents/{id}` still needs to verify that `id` belongs to the managed scope. Missing this check easily leads to BOLA/IDOR.
- **Tenant isolation:** single-object read APIs, list queries, reports, exports, and background jobs must all enforce tenant limits on the server side. A tenant claim is only one constraint; it must not serve as the sole proof of tenant data access.

## 5. Verification rules before trusting claims

Recommended processing sequence for an API receiving an access token:

1. **Receive the token over a protected channel:** use HTTPS; with bearer tokens, anyone possessing the token can use it during its validity period unless additional bindings exist. Avoid storing tokens in URLs, logs, and uncontrolled locations.
2. **Select the API's trust configuration:** know in advance the accepted issuer, audience, token type, allowed algorithms, and how to obtain trusted keys. Never take `iss`/`jku`/JWKS URLs self-declared by the token and fetch them arbitrarily to trust immediately.
3. **Verify cryptographic protection:** verify the signature with the appropriate key, an allowlisted algorithm, and controlled key selection rules. Never accept `alg: none`, confuse symmetric/asymmetric keys, or switch algorithms based on unvalidated header values.
4. **Validate registered claims:** `iss`, `aud`, expiration `exp`, `nbf` condition, and other required fields; handle small, bounded clock skew. Support key rotation and safe JWKS caching.
5. **Verify purpose and schema:** token must be the right type (e.g., access token), claims must have expected data types, length limits, and values; reject malformed tokens or values violating the contract.
6. **Check additional state when needed:** session revocation, account status, tenant membership, and sensitive permissions may require querying current sources or introspection.
7. **Run authorization policy:** use verified claims, resource details, and server-controlled context; default to `DENY` if sufficient conditions cannot be confirmed.

For standard or provider-specific tokens, use a maintained JWT/OAuth/OIDC library and comply with the applicable profile. Never write custom signature verification algorithms or cryptographic parsers. If using opaque tokens, replace local signature verification with introspection or an agreed verification mechanism, while checking that the token is `active` and meets corresponding audience/scope constraints.

**Distinguishing errors:** missing tokens, invalid signatures, wrong issuer/audience, not-yet-valid, or expired tokens typically result in `401 Unauthorized` (despite the HTTP name, it expresses an authentication issue); valid tokens rejected by policy typically result in `403 Forbidden`. `404 Not Found` may be intentionally used to avoid disclosing resource existence, provided permission checks remain consistent.

## 6. When claims change or become stale

Claims in a self-contained JWT are a **snapshot at issuance time**. For example, at 09:00 a token carries `roles: ["tenant_admin"]`; at 09:05 the user's role is revoked, yet the token does not expire until 09:15. If the API relies solely on the role in the JWT, the user can retain privileges during that window.

Mitigation approaches must be chosen according to risk:

| Approach | Effect | Trade-off |
| --- | --- | --- |
| Short-lived access tokens | Shortens the stale-privilege window | Does not revoke immediately; requires an appropriate refresh flow. |
| Look up current membership and permissions | Reflects account lockouts and role/tenant changes faster | Costs queries; caches need appropriate expiration, versioning, and invalidation. |
| Introspection or server-side stateful tokens | Checks whether the token is still active during processing | Depends on the issuing service and its availability. |
| Revocation list by `jti` / session | Can reject specific tokens before `exp` | Must store, synchronize, and look up state; `jti` alone does not revoke anything. |
| `permissions_version` or custom change epoch | Detects tokens carrying an older permission version | API must compare against the current version at a trusted source. |

Refreshing an access token can generate new claims, but **does not guarantee** that terminated sessions or recently revoked permissions are reflected immediately. Refresh tokens must be protected and have their own lifecycle management, including revocation/rotation if required by design. For sensitive operations (such as exporting data, changing roles, or bulk deletion), prefer checking current permissions directly on the server; if re-authentication is required, verify `auth_time`/`acr` per the issuer contract and step-up policy.

### Data security in claims

- Do not place passwords, API secrets, keys, other tokens, or sensitive personal data inside standard JWTs; payloads can be read by anyone holding the token.
- Include only data genuinely needed by the recipient, keeping sizes bounded; do not use JWTs as a full user profile.
- Do not log raw access tokens or refresh tokens. When auditing, prefer `sub`, issuer, action, resource/tenant, policy decision, and request ID; include `jti` or token traces only when needed and handled safely.
- Never derive permissions from client-editable content (`user.role` in request body, tenant parameters in URL, or unverified JWT payloads).

## 7. Common failure scenarios

**Scenario A – tampering with role claims.** A user changes `roles: ["viewer"]` to `roles: ["admin"]` in the JWT payload and sends it to the API. The signature is no longer valid: the API must reject the token before reading roles. If the system only Base64URL-decodes the payload, this is a critical vulnerability.

**Scenario B – valid signature but wrong audience.** A token signed by the same issuer for the billing API is sent to the documents API. If the documents API skips checking `aud`, it may accept a token not meant for it. Checking issuer and signature alone is insufficient.

**Scenario C – crossing tenant boundaries.** A token for `tenant_A`, role `editor`, scope `documents:read` is used to call `GET /documents/doc_B` in `tenant_B`. Resources must be loaded/queried by the authorized tenant, or the record's tenant and active membership must be checked; the request must be denied.

**Scenario D – revoked permissions.** An unexpired token still carries `roles: ["tenant_admin"]` despite the role being removed. For administrative actions, current permissions must be verified or the designed invalidation mechanism applied; `exp` does not solve immediate revocation.

**Scenario E – confusing an ID token with an access token.** A client sends an ID token to an API, and the API only checks `sub` and `exp` before granting access. APIs must validate token purpose and audience for accepted token types rather than inferring access from an identity claim.

**Scenario F – overly broad scope.** A token with `documents:read` does not mean the subject can read the entire database. Lists, ID lookups, exports, attachments, and download paths all require permission rules over real data.

## 8. Practice exercise and testing

A document management system has `tenant_A` and `tenant_B`. `user_42` is an active editor in `tenant_A` and not a member of `tenant_B`. A verified access token has `sub=user_42`, `tenant_id=tenant_A`, `scope="documents:read documents:write"`, and an unexpired `exp`. `doc_A` belongs to `tenant_A`, `doc_B` belongs to `tenant_B`; policy allows editors to read and edit unlocked documents within their own tenant.

Predict the outcome and identify the responsible check layer:

| Request / condition | Expected outcome | Check layer |
| --- | --- | --- |
| `GET /documents/doc_A`, unlocked document | `ALLOW` if all constraints pass | Token validation + scope + tenant + policy |
| `PATCH /documents/doc_A`, locked document | `DENY` | Object `status` attribute in ABAC/policy |
| `GET /documents/doc_B` | `DENY` | Tenant boundary and membership/object access |
| `GET /documents/doc_A` with token having wrong `aud` | `401` | Access token verification |
| `GET /documents/doc_A` with expired token | `401` | `exp` check |
| `GET /documents/doc_A` with scope containing only `documents:write` | `403` | Action-based scope check |
| `GET /documents/doc_A` after account removed from tenant | `403` (or `404` per existence-hiding policy) | Current membership |
| Client modifies `tenant_id` in signed JWT | `401` | Signature verification |

When implementing tests, include cases for missing `iss`/`aud`/`exp`, wrong type for `roles`, tokens from a different issuer, misused ID tokens, rotated keys, `nbf` in the future, similarly named scopes, and document access paths via list/search/export. Inspect logs to confirm requests are rejected at the right processing layer without **leaking tokens or data from other tenants**.

## 9. Principles to carry into subsequent lessons

Token claims provide **bounded evidence and inputs**, not the final authorization decision. Use claims only after properly verifying **issuer – audience – token type – validity – signature/status**. Permissions are decided by combining `sub`, scopes, and appropriate claims with **action**, **resource**, **tenant**, membership relationships, and policies at processing time. Place checks on the server, deny by default, protect the token lifecycle, and audit access decision outcomes.

### References

- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 9068 – JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 7662 – OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [OWASP – Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
