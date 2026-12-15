# Client or Subject Validation When Required

## 1. The problem: a valid token is not enough to know *who* is permitted to do what

A **resource server** (API) receives an access token with a valid signature, trusted issuer, matching audience, and unexpired timestamp. Should the API permit the request immediately? **Not necessarily.** Some APIs also need to know:

- Which **client application** was the token issued to?
- Does the token represent a **user** or a **workload/service** itself?
- Does that subject still exist, remain active, belong to the right tenant, or hold permission for the current resource?
- Is the client part of the approved group allowed to call sensitive functionality?
- Is the request performed **on behalf of a user**, by a service directly, or across a delegation chain?

Suppose the AS issues an access token for an order management application:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "https://orders-api.example.com",
  "client_id": "orders-web",
  "scope": "orders:read",
  "exp": 1900000900
}
```

The Orders API may require:

1. The token has been **verified** under the right profile and audience.
2. Client `orders-web` belongs to the set of clients allowed to use the feature.
3. User `user-123` is authorized to view the **requested order**.
4. The user is still a tenant member and the account is not disabled if policy requires checking current status.

Yet for another endpoint serving only non-user-specific statistics, the API may **not need to query user records in the database on every request**. The problem is **checking client or subject when the API's policy requires it**, rather than skipping unconditionally or querying everything unconditionally.

> **Principle:** An access token can carry client/subject identity as trustworthy claims *after token validation*. Those claims supply **identity context**, not automatic access rights. Client or subject checks must follow endpoint policy, grant, and token type.

This lesson belongs to the **Token validation** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, connecting directly to JWT/opaque tokens, OAuth 2.0/OIDC, scopes, audiences, token issuance–usage–revocation lifecycles, and controls against token theft or replay.

## 2. Distinguishing client, subject, resource owner, and actor

### 2.1. Roles are not synonymous

| Concept | Meaning in OAuth/API context | Example |
| --- | --- | --- |
| **Client** | Software requesting/receiving access tokens and calling APIs | `orders-web`, `reporting-job` |
| **Client ID** | Client identifier assigned/managed by the AS; usually **not a secret** | `orders-web` |
| **Subject** (`sub`) | Entity the token/claim refers to, per issuer and profile | `user-123` or a client/workload |
| **Resource owner** | Party able to authorize access to a protected resource in the OAuth model | User or authorized party |
| **Resource server** | API receiving and verifying access tokens | Orders API |
| **Actor** | Party acting on behalf of a subject within a defined delegation model | Orders Service calling Payments on behalf of user |
| **Authorization server** | Party authenticating clients/grants and deciding token issuance | `https://auth.example.com` |

**Client is not implicitly the subject.** In a user-interactive authorization code grant, the client is the app while the subject normally represents the user. In a client credentials grant, the token may represent **the client/workload itself**, because no user login occurred.

**Subject does not automatically mean "active user account."** The `sub` value carries meaning only relative to its issuer and token type. To map it to an internal user, the API needs a trusted identity contract.

### 2.2. Examples of two different tokens

**Token with user context:**

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "client_id": "orders-web",
  "aud": "https://orders-api.example.com",
  "scope": "orders:read",
  "exp": 1900000900
}
```

**Token for workload via client credentials (illustrative):**

```json
{
  "iss": "https://auth.example.com",
  "sub": "reporting-service",
  "client_id": "reporting-service",
  "aud": "https://reports-api.example.com",
  "scope": "reports:read",
  "exp": 1900000300
}
```

In certain profiles, notably RFC 9068 JWT access tokens, `sub` under client credentials reflects the client identifier as specified by the profile. **Do not deduce from `sub == client_id` that every token is client credentials**, nor conversely that these two values must always match across all grants/profiles.

These JSON snippets are **illustrative payloads only**, not validly signed tokens ready for use.

## 3. Token validation prerequisites must come first

**Checking client/subject does not replace access token validation.** Before trusting any claim, the API must establish that the token was properly issued and remains valid.

A typical sequence:

1. **Receive the right credential type** in the appropriate location (e.g., `Authorization: Bearer`; or DPoP/mTLS for sender-constrained profiles).
2. **Verify the token**: signature and allowed algorithm/key for JWTs; or status via trusted introspection for opaque tokens.
3. **Check issuer** (`iss`) belongs to an API-approved issuer.
4. **Check audience** (`aud`) contains the exact identifier of the resource server.
5. **Check timestamps** like `exp`, `nbf` per profile; handle revocation/status per design.
6. **Check token type/profile**: access token; never accept ID tokens or refresh tokens to call APIs.
7. **Extract client/subject** from verified claims or metadata **per issuer/profile rules**.
8. **Enforce endpoint policy**: scope, client allowlist, user/workload identity, tenant, record permissions, and current status.

```mermaid
flowchart TD
    A["Request + access token"] --> B{"Token syntactically and cryptographically valid?"}
    B -- "No" --> X401["Reject authentication"]
    B -- "Yes" --> C{"iss, aud, exp, token type valid?"}
    C -- "No" --> X401
    C -- "Yes" --> D["Build verified context: client, sub, scope"]
    D --> E{"Does endpoint require client check?"}
    E -- "Yes" --> F{"Client matches policy?"}
    F -- "No" --> X403["Deny authorization"]
    F -- "Yes" --> G{"Does endpoint need active subject?"}
    E -- "No" --> G
    G -- "Yes" --> H{"Subject + status + data permissions pass?"}
    H -- "No" --> X403
    H -- "Yes" --> I["Execute business operation"]
    G -- "No" --> I
```

This diagram is a **conceptual framework**, not a rigid function order inside libraries. Missing a **profile-mandatory** claim is a validation error even when an endpoint needs no extra user lookup. "When required" refers solely to **additional policy checks**, never permitting skipping `iss`, `aud`, or mandatory token profile claims.

### 3.1. Do not use claims before verification

Payload data in a signed JWT can normally be Base64url-decoded **without verifying the signature**. Thus:

```text
Wrong:
  parse JWT -> read sub/client_id -> permit by ID
  -> verify signature afterward

Right:
  verify JWT + issuer + audience + time + token profile
  -> create verified principal context
  -> decide whether client/subject/ACL checks are needed
```

Never use `client_id`, `sub`, or `roles` sent by the client in headers/bodies in place of verified claims.

## 4. When must the **client** be checked?

### 4.1. Endpoints restricted to specific applications

Some APIs serve **approved internal applications only**, even though multiple clients hold access tokens from the same AS.

For example: Orders API has `POST /orders/bulk-import`, callable only by `warehouse-sync`. Beyond a valid access token and matching scope, policy may require:

```text
token.client_id == "warehouse-sync"
AND "orders:bulk-import" in token.scope
AND token.aud == Orders API
```

If the token belongs to `orders-web`, the API can reject it even if the client's user holds broad privileges. This is **application-identity control**, complementing subject permissions.

However, a client ID **is not a password**. Seeing `client_id = warehouse-sync` inside an AS-signed token only proves **the AS asserts the token was issued to that client**. It does not prove the current caller holds the client secret or private key if the token is a **bearer** token that could have been stolen.

### 4.2. Workload/service-to-service APIs

For endpoints operating under the client credentials grant, the API may require a **workload** identity:

```text
aud:       https://reports-api.example.com
client_id: nightly-reports
scope:     reports:generate
principal: workload, not end user
```

The API should:

- Restrict which clients/services are permitted to invoke the feature.
- Check workload-specific scopes.
- Avoid fabricating a "fake user" with admin privileges out of `sub`.
- Audit with an explicit principal kind: **client/workload** instead of "user."
- If sender binding is needed, apply mTLS/DPoP with real PoP verification.

**Do not check for a "logged-in user" in client credentials grants** where no end user exists in the protocol. A user-only API can **reject workload tokens** by token/grant/principal-type policy.

### 4.3. Restricting clients across flows and policies

Checking `client_id` or equivalent application identity is commonly useful when:

- Privileged endpoints are restricted to internal clients.
- One resource server serves both third-party and first-party clients with different privileges.
- Multi-tenant workloads control **which clients** may access which tenants/resources.
- Token exchange/on-behalf-of requires identifying the delegated actor or client.
- Audits must distinguish the **application issued the token** from the **subject of the token**.

**Do not assume every API needs a hard-coded `client_id` allowlist.** Public APIs serving many apps may rely on registration/policy and proper scopes. Policies should be explicit per endpoint rather than adding gratuitous checks that break valid new clients.

## 5. When must the **subject** be checked?

### 5.1. Endpoints accessing the user's own data

Example:

```http
GET /users/user-123/profile HTTP/1.1
Host: profile-api.example.com
Authorization: Bearer <access_token>
```

If the API is designed so "only the user views their own profile," policy may require the verified subject to match the accessed profile.

However, **do not blindly compare** `path.userId == token.sub` if `sub` is an external identifier while `userId` in the path is an internal ID. Perform controlled mapping:

```text
principalKey = (verifiedIssuer, verifiedSubject)
internalUser = trustedIdentityMapping.lookup(principalKey)
allow only if internalUser.id == requestedProfile.ownerId
```

In systems with customer support roles, another policy branch might allow authorized staff to view other users' profiles. This must be **explicitly specified**, never assuming `sub` matches the path across all use cases.

For `GET /me` endpoints, the API can **derive the user from the verified token** and query the corresponding record without requiring the client to supply a user ID.

### 5.2. Locked, deleted, or de-privileged accounts

A token with a cryptographically valid `sub` **does not guarantee** the account remains active. After token issuance, a user may:

- Be disabled or locked during incident response.
- Leave a tenant or organization.
- Have roles or financial permissions revoked.
- Lose access to a specific resource.
- Change email/phone number or display profile.

If high-risk endpoints require current permissions, the resource server must have a way to **check live status/ACL** or receive trusted revocation signals. Short-lived access tokens shrink how long stale tokens work, yet **never update signed claims automatically**.

### 5.3. Not every request requires querying the user store

An API reading public data that still requires tokens for quota tracking may only need to:

- Verify the token and client/workload accurately.
- Verify audience/scope.
- Enforce quota per principal/client appropriately.

Querying live subject state on every request adds latency and dependencies. Yet **when policy requires verifying an active user**, never skip that step merely because the database is temporarily unreachable; **fail closed** per policy.

## 6. `sub` is an issuer-scoped identifier, not a global string

### 6.1. Do not equate subjects across multiple issuers

Two ASs can both issue `sub = "123"` to two completely different people.

```text
Issuer A: https://auth-a.example.com
sub:      123

Issuer B: https://auth-b.example.com
sub:      123
```

If an API uses `sub` alone as a global key, it can merge two accounts mistakenly. For OIDC/user identities, the **(`iss`, `sub`)** pair is typically a much safer linking key, alongside tenant/realm context if required by your system.

The token's `iss` must be validated against **trusted configured issuers** before forming any identity key. Never let clients send arbitrary issuers to select databases or roles.

### 6.2. Do not use email as an immutable subject

Emails can:

- Change when users update accounts.
- Be recycled and assigned to someone else.
- Be unverified or carry stale `email_verified` status.
- Collide in display forms or differ under Unicode normalization.

Using email for display/contact hints can be reasonable. Using email as an authorization key **without an explicit identity contract** risks account confusion. Issuer subjects and authoritative identity mappings should anchor permissions.

### 6.3. Pairwise subjects in OIDC

OIDC defines ways to represent subjects that hinder correlating users across clients, including **pairwise subject identifiers**. The same user can receive different `sub` values per sector identifier under OIDC rules.

Consequently, a multi-client/multi-issuer system should never assume two different `sub` values are different people, or that identical `sub` values across issuers are the same person. Identity linking must follow **issuer models and identity-mapping policies**, not casual string comparisons.

## 7. Distinguishing `client_id`, `azp`, and `aud`

These three fields often appear together yet serve distinct functions.

| Field | Typical role | Must not be inferred |
| --- | --- | --- |
| `client_id` | Identifies OAuth client issued the token per profile/metadata | Not a secret; does not prove the current sender holds credentials |
| `aud` | Identifies resource server/recipient of token | Does not specify what the user/client is permitted to do |
| `azp` | Authorized party in OIDC ID tokens under OIDC rules | Not a substitute for access token `aud` |
| `sub` | Token subject per issuer/profile | Not always an end user; not every client's ID |

**In RFC 9068**, JWT access tokens define profile semantics for `client_id` alongside other mandatory claims. APIs using this profile should validate strictly per profile rather than treating `client_id` as an arbitrary field identically defined by every issuer.

**In OpenID Connect**, ID tokens typically set `aud` to the **OAuth client ID** and apply specific rules for `azp`. Resource servers **must never** accept an ID token as an access token merely because signature/issuer verify or `aud` holds a recognizable value.

Example:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "orders-web",
  "azp": "orders-web",
  "exp": 1900000900
}
```

This is an example **ID token targeted at OIDC client `orders-web`**, not proof the token is meant for `https://orders-api.example.com`. Orders API must enforce its own **access token** validator.

### 7.1. Do not treat client ID as current client authentication

At the **token endpoint**, the AS may authenticate a confidential client via secret, private-key JWT, mTLS, or another registered method. As a result, the AS decides to issue a token to the authenticated client.

At the **resource server**, upon receiving a **bearer access token**, the API sees the AS-confirmed `client_id` claim. Yet a **copied token** can be presented by someone else. Therefore, checking `client_id` **is not equivalent** to re-authenticating the connecting client via proof of key possession.

When the threat model requires mitigating copied-token reuse, consider **sender-constrained access tokens** via DPoP or mTLS verified at the resource server.

## 8. JWT and opaque tokens: where are client/subject found?

### 8.1. JWT access tokens

A resource server can verify the JWT signature locally and read integrity-protected claims. Example:

```json
{
  "iss": "https://auth.example.com",
  "aud": "https://orders-api.example.com",
  "sub": "user-123",
  "client_id": "orders-web",
  "scope": "orders:read",
  "iat": 1900000000,
  "exp": 1900000900
}
```

The API may use `sub` and `client_id` **only after**:

- Verifying signature and allowlisted algorithm.
- Binding keys to a trusted issuer; never trusting client-specified key sources.
- Verifying API audience and expiration.
- Verifying access token profile, type, and mandatory claims.
- Enforcing revocation/denylist where required by architecture.

**Readable JWTs do not mean verified data.** Base64url decoding is purely a representation step. Signed JWTs also do not encrypt claims; avoid putting unnecessary personal data into tokens.

### 8.2. Opaque access tokens and introspection

Opaque tokens have no public format for the API to read claims. The API can query the AS via **OAuth 2.0 Token Introspection (RFC 7662)**:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://orders-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1900000900
}
```

Some metadata fields are optional depending on profile/implementation. The resource server must:

1. Authenticate/secure the connection to the trusted introspection endpoint per contract.
2. Verify the token is `active` in the **resource server's context**.
3. Check issuer/audience and mandatory profile metadata.
4. Use `client_id`/`sub` only if the AS guarantees their identity semantics per contract.
5. Check live status/permissions if required by the endpoint, respecting TTL and cache bounds.

**`active: true` does not prove the client or subject is allowed to perform every action.** It is only part of determining the token is active; authorization attributes still require policy verification.

### 8.3. JWTs are not always staler than opaque tokens

Self-contained JWTs capture claims at issuance time. Opaque tokens via introspection can reflect fresher state **if the AS updates promptly**. However, introspection may be cached, replicas may lag, and APIs might skip policy checks.

Hence, **freshness of client/subject status and permissions** depends on policy sources, synchronization, and caching—not solely on JWT vs. opaque format.

## 9. Applying policy by endpoint type

An API should not impose the exact same "user required" rule on every route.

| Route type | Example | Client check when needed | Subject check when needed |
| --- | --- | --- | --- |
| User self-service data API | `GET /me/orders` | Can restrict to first-party clients if policy requires | Needs verified user mapping, membership, and data permissions |
| Partner API | `POST /partner/orders` | Partner client allowlist/registration, quota, scope | May have no end user; check workload/tenant |
| Batch service | `POST /imports/run` | Only permitted `warehouse-sync`/service | Never require end user under client credentials |
| Sensitive transaction approval | `POST /payments/42/approve` | Possibly approved clients only | Active user, live permissions, specific transaction, step-up |
| Accessing another user's profile | `GET /users/456` | Per policy | Match owner or authorized support path |
| Non-user-bound read API | `GET /catalog/public` with token | Possibly client/quota only | Not necessarily querying user table |
| AS token endpoint | `POST /token` | **AS** authenticates client/grant per protocol | Authenticates/consents user per grant when applicable |

**Do not confuse** an endpoint needing only client checks with "dropping all `sub` validation." If a profile requires `sub`, the token still must have valid structure and claims. It simply means the API need not **make user-account authorization decisions** for that endpoint.

## 10. Combined model: who, via which app, may do what, on which data?

Suppose a CRM system lets employees manage customers through an internal app. Access decisions may depend simultaneously on:

- **Issuer:** which trusted AS issued the token?
- **Audience:** is the CRM API the target resource?
- **Client:** is the app allowed to call this route?
- **Subject:** which employee is acting?
- **Scope:** was the access token granted `customers:write`?
- **Tenant:** which organization does the employee belong to?
- **Resource:** which tenant owns the customer, and what is the data state?
- **Current policy:** have roles/delegations been revoked?
- **Sender constraint:** if the token requires DPoP/mTLS, does the request carry valid proof?

The decision can be modeled as:

```text
allow(request) =
    validAccessToken(request.token)
    AND trustedIssuerAndAudience(request.token)
    AND allowedClientIfRequired(request.client)
    AND allowedSubjectTypeIfRequired(request.principal)
    AND sufficientScope(request.token)
    AND currentPermissionsPermitAction(request.principal, resource)
    AND resourcePolicySatisfied(resource, action, tenant)
    AND senderConstraintSatisfiedIfRequired(request)
```

An allowlisted `client_id` **does not** replace `scope`. The right `sub` **does not** replace resource permissions. The right action `scope` **does not** replace `aud`. Each safeguard serves an independent function.

### 10.1. Two levels of authorization decisions

**Token/grant level:** the AS issued the token to the client/subject under grant and policy.

**Resource/request level:** the API evaluates permissions **at the moment the request is processed**. This may require live user/client status, ACL checks, record ownership, tenant, and business rules. Because a client/user can lose rights **after token issuance**, claims are never guaranteed to be up to date.

## 11. How OAuth grants affect client/subject semantics

### 11.1. Authorization Code + PKCE

A client interacts with a user via the AS:

1. Client initiates authorization request per registration and PKCE.
2. AS authenticates user and evaluates grant/consent/policy.
3. Client exchanges valid authorization code for tokens.
4. Token may carry user `sub` and application `client_id`.
5. API uses verified details to enforce user permissions **and** client restrictions when needed.

**PKCE does not replace client or subject checks at the API.** It protects authorization code exchange against certain code-interception attacks. Issued access tokens still require independent verification when used.

### 11.2. Client Credentials

In the client credentials grant:

- The AS authenticates and issues tokens to a **client/workload** per policy.
- No user logs in to authenticate under this grant.
- The API checks principal type, client/workload, and granted resource permissions.

Never infer a "current user" from a client ID. If an API needs to act on behalf of a user, bare client credentials may **lack sufficient delegation context**.

### 11.3. Refresh Token

When a client uses a refresh token to obtain a new access token, the **AS** must verify the refresh token, client/grant binding, and matching policy. Never use a refresh token directly as an access token at a resource server.

An API receiving the new access token must still validate `client_id`/`sub` per profile and policy. Revoking a refresh token **does not necessarily immediately invalidate** already issued unexpired access tokens; appropriate revocation/status mechanisms are needed.

## 12. Token exchange and multi-hop delegation

Suppose a user calls Orders API via client `orders-web`. Orders API needs to call Billing API for payment status.

The initial token may carry:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "client_id": "orders-web",
  "aud": "https://orders-api.example.com",
  "scope": "orders:read"
}
```

**Do not** forward this token verbatim to Billing API if Billing is not in the audience. Orders API may need a dedicated token for Billing under an appropriate grant or **OAuth 2.0 Token Exchange (RFC 8693)** if supported by the AS.

A downstream token in an explicit delegation model can carry both:

- **Subject:** the user on whose behalf the action is executed.
- **Actor:** the service actually calling downstream.
- **Audience:** Billing API.
- **Scope:** only the permissions needed for the operation.
- **Client context:** client identifier per the token exchange/profile rules used.

```mermaid
sequenceDiagram
    participant W as Web Client
    participant O as Orders API
    participant AS as Authorization Server
    participant B as Billing API
    W->>O: Access token aud=Orders, sub=user-123
    O->>O: Verify token and permissions at Orders
    O->>AS: Token exchange (if permitted)
    AS->>AS: Evaluate actor, subject, resource, delegation
    AS-->>O: New token aud=Billing, narrow scope
    O->>B: Downstream access token
    B->>B: Verify token, subject/actor/client if policy requires
    B-->>O: Result
```

RFC 8693 defines the `act` claim in appropriate contexts to represent the actor. **Do not use `act` if the issuer/profile does not support it or if the token is unverified.** `sub` alone cannot tell which service called on the user's behalf. The API must know precisely whom the downstream token represents and under which delegation policy it was issued.

### 12.1. Confused deputy and privilege escalation

A service holding broad inherent privileges can be tricked into calling another API **on a user's behalf** without checking the user's permissions. This is a *confused deputy* risk.

Before calling downstream or accepting token exchange, ask:

- Did the user actually authorize / hold permission for the action?
- Which operations is the service/actor permitted to perform on the user's behalf?
- Does the new token restrict audience and scope properly?
- Are actor/subject properties preserved and audited?
- Is a service credential prevented from **elevating user privileges** beyond policy?

A client-supplied `sub=user-123` string **is not** proof of delegation on the user's behalf.

## 13. Sender-constrained tokens: client claims differ from key possession

**Bearer access tokens** can be reused if someone steals the token string. For high-risk endpoints, checking `client_id` in claims cannot detect whether the presenter is the original client.

Two common mechanisms:

| Mechanism | What the sender must prove | Verification at resource server |
| --- | --- | --- |
| **Bearer** | Possession of the token value | Token, issuer, audience, expiration, scope; no extra key proof |
| **DPoP** (RFC 9449) | Possession of private key matching token binding | Proof signature, `cnf.jkt`, method/URI, `ath`, freshness/replay/nonce |
| **mTLS certificate-bound token** (RFC 8705) | Possession of private key for bound client certificate | Actual mTLS certificate matches `cnf["x5t#S256"]` fingerprint |

**Client authentication at the AS** and **sender constraining at the RS** are related yet distinct. A confidential client that proved its secret during token exchange can still receive a bearer token. If that bearer token leaks, the API cannot rely on `client_id` to conclude the caller holds the secret.

DPoP/mTLS hinder abusing **a copied token alone**, without replacing ACLs, scopes, audience, or active subject checks.

## 14. Pseudocode for policy-driven client/subject validation

Consider an Orders API with both user routes and workload routes. All claims used below must come from **verified token context**, never from unverified JWT payloads or caller-supplied headers.

```text
function authorizeRequest(request, route):
    verified = tokenVerifier.verifyAccessToken(
        request.token,
        trustedIssuer = AUTH_ISSUER,
        expectedAudience = ORDERS_API,
        requiredTokenProfile = ACCESS_TOKEN_PROFILE
    )

    if not verified.valid:
        return denyAuthentication()

    if verified.senderConstrained:
        verifyBoundProofForThisRequest(verified, request)

    principal = verified.principal
    scopes = verified.scopes

    if not scopes.contains(route.requiredScope):
        return denyInsufficientScope()

    if route.allowedPrincipalType == "WORKLOAD":
        if principal.kind != "WORKLOAD":
            return denyForbidden()

        if verified.clientId not in route.allowedClientIds:
            return denyForbidden()

        workload = trustedClientRegistry.lookup(
            issuer = verified.issuer,
            clientId = verified.clientId
        )
        if workload.unavailable:
            return failClosedServiceError()
        if not workload.active:
            return denyForbidden()

        return evaluateWorkloadResourcePolicy(
            workload, request.resource, request.action
        )

    if route.allowedPrincipalType == "USER":
        if principal.kind != "USER":
            return denyForbidden()

        if route.requiresAllowedClient:
            if verified.clientId not in route.allowedClientIds:
                return denyForbidden()

        # Never use bare sub as a global ID.
        identity = trustedIdentityStore.lookup(
            issuer = verified.issuer,
            subject = verified.subject
        )
        if identity.unavailable:
            return failClosedServiceError()
        if not identity.active:
            return denyForbidden()

        resource = loadResource(request.resourceId)
        if not currentPolicy.canAct(
            user = identity,
            action = request.action,
            resource = resource,
            tenant = request.tenant
        ):
            return denyForbiddenOrNotFoundByPolicy()

        return allow()

    return denyForbidden()
```

**Note:** `principal.kind` is an attribute **determined by the application/AS from trusted profiles and grants**, never read directly from query strings or user-crafted payloads. If a token profile lacks a reliable way to identify principal kind, the API needs an explicit contract from the AS or policy source—never guess from `sub` alone.

The pseudocode deliberately separates **valid token evidence** from **route-specific client/subject policies**. Production code must integrate verification libraries, error handling, timeouts, caching, atomicity, and auditing suited to the environment.

### 14.1. Java snippet illustrating verified identity checks

Assuming middleware supplies a `VerifiedAccessToken` **that cannot be fabricated by callers from unverified data**:

```java
import java.util.Set;

record VerifiedAccessToken(
        String issuer,
        String subject,
        String clientId,
        String audience,
        Set<String> scopes
) {}

public final class RoutePolicy {
    private static final String TRUSTED_ISSUER =
            "https://auth.example.com";
    private static final String ORDERS_AUDIENCE =
            "https://orders-api.example.com";

    // This is ONLY a policy check AFTER the token verification library.
    public static boolean mayStartBulkImport(
            VerifiedAccessToken token
    ) {
        return TRUSTED_ISSUER.equals(token.issuer())
                && ORDERS_AUDIENCE.equals(token.audience())
                && "warehouse-sync".equals(token.clientId())
                && token.scopes().contains("orders:bulk-import");
    }
}
```

This snippet is **not a complete JWT validator**. It does not verify signatures, `exp`, `nbf`, array audiences, revocation, key bindings, or resource permissions. In production, use the **verified token context from your security library** and profile-aligned policy engine; never deserialize `VerifiedAccessToken` from a JSON request body.

## 15. Checks that must not be misplaced

### 15.1. AS authenticates clients; RS evaluates tokens and policies

The **Authorization server** authenticates clients or checks client bindings when issuing/refreshing tokens per client type and grant. That responsibility belongs at the **token endpoint**.

The **Resource server** receives access tokens, checks issuer/audience/claims/status, and evaluates permissions. The RS **may** require sender-constrained proofs or restrict client IDs, yet should not routinely demand an OAuth client's **`client_secret`** on every API request.

Do not send `client_secret` to Orders API just to "prove it is the right client." That expands secret distribution and increases credential exposure risk.

### 15.2. Token types must still be checked

An OIDC **ID token** can contain a user `sub` and client ID `aud`. It does not become an access token merely because the API recognizes `sub`.

A **refresh token** is a credential for obtaining new access tokens at the AS, not a business API token.

A **client assertion** or DPoP proof is likewise not an access token granting data access. Each must be verified under its own profile.

### 15.3. Never trust client names based on surface appearance

A `client_id` can be an AS-assigned string without guaranteed structure or trustworthy prefixes. For instance, `admin-portal` does not imply admin privileges. The API needs server-controlled **registrations/policies/allowlists**, never rules like:

```text
Wrong:
  if client_id.startsWith("internal-"): allowAdmin()

Right:
  verified client_id matched against trusted policy
  + token scope
  + subject/workload permissions
  + resource permissions
```

## 16. Error handling without leaking identity

Do not reveal to arbitrary clients whether account `user-123` exists, which tenant it belongs to, or detailed lock reasons. Separate internal results from public responses.

| Situation | Typical suitable HTTP response | Reason |
| --- | --- | --- |
| Missing access token | `401 Unauthorized` and Bearer challenge | No API authentication credential |
| Invalid signature/issuer/audience/token type | `401 invalid_token` | Token invalid for the API |
| Valid token, client not in endpoint allowlist | `403 Forbidden` | Denied by application policy |
| Valid token, missing scope | `403 insufficient_scope` with Bearer when appropriate | Granted permissions insufficient |
| Valid token, user unauthorized for resource | `403` or `404` per existence-hiding policy | Insufficient record permissions |
| Valid token, user disabled per live policy | Reject; specific code per API contract | Denied due to subject status |
| Mandatory policy store unreachable | Reject, appropriate `5xx` service error | Never infer bad credentials when a dependency fails |

Illustrative response for an invalid access token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
Content-Type: application/json

{"error":"invalid_token","message":"Authentication credentials are invalid."}
```

If a token is **valid yet rejected by client or subject policy**, a generic `403 Forbidden` is usually better than disclosing `"user-123 has been disabled"` or listing allowed internal clients.

Internal logs may record reason codes like `client_not_allowed`, `subject_inactive`, or `tenant_mismatch` alongside `requestId` and minimal controlled details. **Never log complete JWTs, opaque access tokens, refresh tokens, DPoP proofs, or client secrets.**

## 17. Common implementation mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Treating `sub` as a global user ID | Identity collision across issuers | Key mappings by `(iss, sub)` and required context |
| Assuming `sub` is always a user | Client credentials misread as users | Model principal types per profile/grant |
| Treating `client_id` as a secret | Confuses identifier with proof of key possession | Authenticate clients at AS; use DPoP/mTLS if needed |
| Skipping client checks on app-restricted routes | Other clients with same issuer/scope can call | Route-level client policies |
| Requiring a user on every route | Breaks workload flows or invents fake users | Separate user vs. service policies |
| Trusting `sub`/`client_id` from JSON requests | Callers spoof identities | Use only verified claims/metadata |
| Treating `scope` as access to all records | Leaks other users'/tenants' data | Enforce ACL/ownership and live status |
| Checking client ID before JWT signature | Lets untrusted claims affect policy | Validate token before authorization |
| Accepting ID tokens because `sub` matches | Token type confusion | Dedicated access token validator |
| Checking signature and `exp` while skipping `aud` | Tokens from other APIs replayed | Validate audience |
| Relying solely on stale roles in tokens | De-privileged users still act | Live policy checks/versioning/revocation when needed |
| Checking only `active=true` in introspection | Skips client/audience/subject policies | Evaluate metadata and permissions |
| Relying on `client_id` alone to stop token theft | Stolen bearer tokens still work | Protect tokens and use PoP where appropriate |
| Not distinguishing actor in delegated tokens | Workloads abused to act as users | Token exchange/actor profiles; verify delegation |
| Letting policy service errors pass | Fail-open on sensitive data | Fail-closed at required assurance level |
| Caching permissions without tenant/resource keys | Authorization decisions leak across data | Multi-dimensional cache keys (principal/tenant/action/resource) |
| Verifying at gateway while backend stays public without checks | Protection boundary bypassed | Protect all access paths |

## 18. Client and subject validation test matrix

Assume Orders API trusts issuer `https://auth.example.com` and audience `https://orders-api.example.com`. A user route to read orders requires `orders:read` plus owner/tenant checks; a workload import route requires `orders:bulk-import` and client allowlist `warehouse-sync`.

| Test | Expected outcome | Guarantee |
| --- | --- | --- |
| Valid user token, right issuer/audience/scope, reading own order | **Allow** | Basic end-to-end validation |
| Valid user token reading someone else's order without permission | **Reject** | Subject does not replace ACL |
| Two issuers sharing `sub` for different users | No cross-mapping | Keyed by `(iss,sub)` |
| Valid subject locked after issuance | Reject when endpoint requires live status | Do not treat claims as perpetually fresh |
| Workload token calling user-only route | **Reject** | Principal type |
| User token calling workload-only route | **Reject** | Principal type |
| `warehouse-sync` client token, import scope, valid policy | **Allow** if workload status valid | Client allowlist |
| `orders-web` client token, import scope, fails client policy | **Reject** | Additional client check |
| Token with matching client ID but forged signature | **Reject** | Never trust unverified claims |
| Valid user token with wrong `aud` | **Reject** | Audience remains mandatory |
| Revoked/expired token | **Reject** | Token lifecycle |
| OIDC ID token with matching user `sub` | **Reject** at API | Never accept wrong token type |
| Refresh token sent as `Authorization: Bearer` | **Reject** | Proper token purpose |
| Opaque token `active=true` with disallowed client | **Reject** | Introspection + client policy |
| Active opaque token, user removed from tenant | **Reject** | Live subject status |
| DPoP-bound token missing proof despite valid client ID | **Reject** | Real sender constraining |
| Delegated token with right subject but unauthorized actor | **Reject** | Delegation chain validation |
| Policy store unavailable during mandatory check | **Fail closed** | No security downgrade |
| User A cache entry reused for User B on same client | **Must never happen** | Multi-dimensional cache keys |

For architectures with gateways and backends, also test **direct backend paths**, tokens swapped across routes, and principal info passed via internal headers. Never allow Internet clients to supply `X-User-Id` or `X-Client-Id` and have the backend accept them as authentication results.

### 18.1. Testing client and subject separation

A strong test scenario:

1. AS issues **Token A** to client `orders-web`, subject `user-123`, scope `orders:read`.
2. AS issues **Token B** to client `partner-app`, **same subject `user-123`**, scope `orders:read`.
3. User views own order via a route permitting both clients → **both A and B** may succeed if policy allows.
4. Restricted route permitting only `orders-web` → **A succeeds, B is rejected** despite identical `sub`.
5. Switch subject on the same client → "my profile only" route must return **the new subject's data**, never mis-cached by client.
6. Lock `user-123` while Token A is unexpired → route requiring live status must reject per revocation target.
7. Send forged/unverified token containing `client_id=orders-web` → blocked before reading policy.

Test with **synthetic tokens** or test-environment credentials. Never put production access tokens into CI logs, screenshots, or issue trackers.

## 19. Validation design checklist

1. **Profile:** Is the token a JWT access token, opaque access token, ID token, or refresh token? Does the validator distinguish them clearly?
2. **Trust source:** Are issuer and keys/introspection endpoint configured reliably?
3. **Baseline:** Has the token passed signature/active, `iss`, `aud`, `exp`, `nbf`, and profile constraints?
4. **Client identity:** How is `client_id` defined in the profile? Does the endpoint genuinely need a client allowlist or client status check?
5. **Subject identity:** Does `sub` represent a user or a workload? Is there a trusted way to determine principal kind?
6. **Mapping:** For users, are `(issuer, subject)` and identity mapping used instead of guessing user IDs/emails?
7. **Live permissions:** Should account status, groups, tenant, ACL, or resource state be checked at request time?
8. **Delegation:** If using on-behalf-of/token exchange, are actor/subject/client preserved and checked per contract?
9. **Scope/audience:** Could matching client or subject accidentally grant default access ignoring scope/audience?
10. **PoP:** To mitigate copied-token replay, are sender constraining and proof verification implemented where used?
11. **Freshness:** Do TTLs, revocation, caches, and policy services meet permission-revocation timing goals?
12. **Safe failures:** When mandatory policy checks fail to connect, does the API deny access without leaking sensitive details?
13. **Audit:** Do logs distinguish user/client/actor while keeping secrets and tokens out?
14. **Testing:** Have same-client/different-subject, same-subject/different-client, workload vs. user, and wrong-token-type cases been tested?

**Conclusion:** Token validation does not stop at "JWT signature is valid" or "opaque token `active=true`." **Client** identifies the application/workload issued the token by the AS; **subject** identifies the entity the token describes per issuer and profile; **actor** may be required when delegation is used. For each route, the API must decide **which client identity, subject type, live status, and resource permission checks are mandatory**, after thoroughly validating the token, audience, and scope. This avoids leaving trust gaps while not forcing every endpoint into a single user-only model.

## Standard references

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** clients, resource owners, grant types, scopes, and access/refresh tokens.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** `client_id`, `sub`, `aud` claims and JWT access token verification rules.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `sub`, `aud`, `exp` semantics and registered claims.
- **RFC 7662 — OAuth 2.0 Token Introspection:** opaque token verification and `client_id`, `sub`, `active` metadata.
- **RFC 8693 — OAuth 2.0 Token Exchange:** subject tokens, actor tokens, and delegation context.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** binding access tokens to keys and replay protection.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** client authentication and certificate-bound access tokens.
- **RFC 8725 — JSON Web Token Best Current Practices:** validating by token type, issuer, and audience.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** hardening measures for tokens and clients.
- **OpenID Connect Core:** ID token validation, `sub`, `aud`, `azp`, and pairwise subject identifiers.
