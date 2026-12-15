# Client ID and Authorized Party

In a retail system, the `shop-web` application sends users to an OpenID Provider to log in, receives an ID token and an access token, and then calls the `orders-api` API. The tokens may contain fields such as `client_id`, `azp`, `aud`, and `sub`. All of them look like identifiers, yet **they refer to different parties and serve different checks**.

- `client_id` identifies the **OAuth client**, i.e., the application registered with the Authorization Server.
- `azp` (*authorized party*) in an **OIDC ID token** identifies **the client to which the ID token was issued**.
- `aud` identifies the **token recipient**: for ID tokens this is typically the OIDC Client, while for access tokens it is typically the Resource Server (API).
- `sub` identifies the **subject the token refers to**: this may be a human user or a service principal, depending on token type/grant.
- `scope` describes the **authorization scope**, yet the API must still verify specific permissions on resources.

Notably, **a matching client ID or authorized party does not mean the request is permitted**. The recipient must still verify that the token comes from the right issuer, has the right purpose, is unexpired, has the right audience, and satisfies authorization policy.

This lesson belongs to the **Claims** chapter in the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, connecting these fields to issuing and verifying JWT/opaque access tokens, access/refresh tokens, OAuth 2.0/OpenID Connect, scope, audience, revocation, and the risks of stolen or replayed tokens.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain when a client ID is issued, who manages it, and why a client ID is not a secret.
2. Interpret `azp` accurately per OIDC, especially when an ID token has multiple audiences.
3. Distinguish `client_id`, `azp`, `aud`, `sub`, `iss`, `scope`, and actor in authorization mechanisms.
4. Design ID token checks at the OIDC Client and access token checks at the Resource Server.
5. Build policies allowing or restricting clients after verifying tokens without bypassing user, tenant, and data-object permissions.
6. Analyze token substitution, client impersonation, audience confusion, and bearer token replay.

## 2. Each Identifier Belongs to a Distinct Role

An OAuth 2.0/OIDC flow involves these components:

| Role | Example | Function |
|---|---|---|
| **End User / Resource Owner** | `user-742` | The logging-in user or resource owner depending on grant and system. |
| **OAuth Client** | `shop-web` | The application requesting tokens with a registered `client_id`. |
| **Authorization Server (AS)** | `https://login.example.com` | Processes grants, issues access tokens, and may issue refresh tokens. |
| **OpenID Provider (OP)** | `https://login.example.com` | Authenticates users under OIDC and issues ID tokens to clients; often doubles as the AS. |
| **Resource Server** | `orders-api` | Protects APIs, verifies access tokens, and decides request authorization. |
| **API-calling service** | `inventory-worker` | May be a separate OAuth client using an application/service grant. |

Example of five separate identifiers:

~~~text
issuer         https://login.example.com
subject        user-742
client_id      shop-web
API audience   orders-api
tenant         tenant-beta
~~~

`client_id=shop-web` does not answer who the logged-in user is, which tenant has access, and certainly does not prove the machine currently sending the bearer token is an instance of `shop-web`.

## 3. What Is `client_id`?

An **OAuth Client Identifier** (`client_id`) is an identifier assigned by the AS to a client upon registration. The AS uses it to look up configuration and enforce policies for the application, such as valid redirect URIs, permitted grants, client authentication requirements, scopes, and audience access rights.

Illustrative authorization request:

~~~http
GET /authorize?response_type=code&
  client_id=shop-web&
  redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback&
  scope=openid%20profile%20orders%3Aread&
  state=opaque-state&
  code_challenge=pkce-challenge&
  code_challenge_method=S256
Host: login.example.com
~~~

The request above is wrapped across lines for readability; in practice it must be properly URL-encoded on one line over HTTPS. **The AS does not issue a token merely because a request declares `client_id`**. It must still verify the redirect URI, code/PKCE, user state, and grant conditions. For confidential clients, the token endpoint also applies client authentication where appropriate.

### 3.1. A Client ID Is Not a Password

| Component | Is It Secret? | What Is It Used For? |
|---|---|---|
| `client_id` | **No**; often public | Identifies the application to the AS and in token metadata. |
| `client_secret` | **Yes** if issued to a confidential client | One way to authenticate a client at the token endpoint, per configured method. |
| `code_verifier` in PKCE | Must be protected for a single flow execution | Binds authorization code exchange to the party that initiated the flow. |
| Bearer access token | **Yes**; anyone holding it can try to use it | Presented to the Resource Server per audience/scope/permissions. |
| Refresh token | **Yes**; usually requires strict protection | Requests new access tokens at the AS; never sent to business APIs. |

An SPA or mobile application is a **public client**: secrets embedded in code distributed to users cannot be treated as trustworthy secrets. For a **confidential client** running on a backend, the AS may require `client_secret`, `private_key_jwt`, or mTLS. Both client types still have a `client_id`.

**Client authentication** proves the token endpoint caller matches the registered client; `client_id` alone is only a registration name. Never treat an API caller-supplied `X-Client-Id: shop-web` header as authentication evidence.

### 3.2. Client IDs Are Scoped to an Issuer

Two Authorization Servers can both have a client named `shop-web`, yet those are two separate registrations:

~~~text
https://login.example.com       + shop-web
https://login.partner.example    + shop-web
~~~

Policies should consider the **(issuer, client_id) pair**, especially in systems federating multiple identity providers. Identical client IDs do not imply identical privileges. Compare values according to the issuer's identifier rules rather than arbitrarily lowercasing or normalizing without justification.

### 3.3. Client IDs Across Grants

- **Authorization Code + PKCE:** the client exchanges a code issued in a user flow; the token may represent delegated authority on behalf of the user.
- **Client Credentials:** the token is issued under the application/service's own authority, potentially with no end user.
- **Refresh Token Grant:** the client presents a refresh token to the AS to obtain a new access token; this process does not necessarily require the user to log in again.

Therefore, the same `client_id` claim can appear in either user tokens or service tokens. **Never infer that `sub` is definitely a human user solely from the client ID.**

## 4. `azp`: Authorized Party in OIDC

In **OpenID Connect Core**, the `azp` (*Authorized Party*) claim in an **ID token** describes **the client to which the ID token was issued**. It is an OAuth 2.0 client identifier, typically the `client_id` of the OIDC Client receiving the token.

ID token example:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "shop-web",
  "azp": "shop-web",
  "iat": 1893452400,
  "exp": 1893453000
}
~~~

- `iss` is the issuing OP.
- `sub` is the authenticated subject.
- `aud` indicates which OIDC Client the ID token is intended for.
- `azp`, when present, identifies the authorized party to which the ID token was issued.

**`azp` is not a role, not a scope, not proof the client is authorized to perform a business transaction, and does not turn an ID token into an API access token.**

### 4.1. ID Token with a Single Audience

An ID token with `aud=shop-web` and **no `azp`** can still be valid if all other OIDC conditions hold. Do not write a validator that assumes every ID token must contain `azp`.

When `azp` is present, the client should verify its value equals **its own client ID**. If `aud=shop-web` yet `azp=another-client`, treat it as a recipient mismatch and reject per your ID token validation policy.

### 4.2. ID Token with Multiple Audiences

OIDC allows an ID token's `aud` to contain multiple values. In that case, OIDC Core **recommends (`SHOULD`)** including `azp`; the OIDC Client **should also check** that `azp` is present and matches its client ID when present.

Example:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": ["shop-web", "partner-web"],
  "azp": "shop-web",
  "iat": 1893452400,
  "exp": 1893453000
}
~~~

For `shop-web`, the audience/authorized party check can pass if signature, issuer, and other conditions are valid. `partner-web` **should not accept this token as its own ID token**, because `azp` does not match `partner-web`'s client ID even though it appears in `aud`.

If a multi-audience ID token omits `azp`, the application applies OIDC rules and its agreed security policy. A **strict policy** typically chooses to reject multi-audience tokens missing `azp`. Distinguish **`SHOULD`** in the specification from **`MUST`**; do not describe a recommended rule as a universal mandatory requirement.

### 4.3. `azp` May Appear in Access Tokens, Subject to Profile

Some identity providers place `azp` into JWT **access tokens** to represent a client concept. However, **the standard semantics described above apply to OIDC ID tokens**. OAuth 2.0 does not mandate that every access token contain `azp` with uniform meaning.

If a Resource Server wishes to use `azp` in access tokens, a clear contract with the issuer is required: which token profile, which client this field denotes, whether it can differ from `client_id`, and how validators check it. **Do not write fallback logic automatically treating `azp` as `client_id` across all issuers.**

## 5. Comparing Related Claims

| Field | Question Answered | What Must Not Be Inferred |
|---|---|---|
| `iss` | Who issued the token? | Matching issuer string is insufficient; must still verify token with trusted keys/metadata. |
| `sub` | Which subject does the token describe? | That the subject is always a human user or has rights across all tenants. |
| `aud` | Which party is intended to receive the token? | That a valid audience provides sufficient business permissions. |
| `client_id` | Which OAuth client is associated with requesting/issuing the token per profile? | That the current bearer token sender is definitely that client. |
| `azp` | In an OIDC ID token, which client was the token issued to? | That an API can accept an ID token, or that the subject has admin rights. |
| `scope` | Which scopes were granted? | Access to all data objects or organizations. |
| `iat` | When was the token issued? | That the user just authenticated/performed MFA at that instant. |
| `exp` | When does the token expire? | That the token was never revoked prior to expiry. |
| `auth_time` | When did the OP authenticate the user? | That the authentication method was necessarily strong enough without checking policy. |
| `act` | Who is the actor in token exchange/delegation per profile? | Synonymous with `azp` or `client_id`. |

Example when the AS issues an access token on behalf of a user:

~~~text
iss       https://login.example.com
sub       user-742
client_id shop-web
aud       orders-api
scope     orders:read
~~~

Here `sub` is the user, `client_id` is the application, and `aud` is the API. If the AS issues via **client credentials**, the principal may be `inventory-worker` and `sub` may represent the client itself per profile, with no human user directly involved.

**Do not conflate an ID token's authorized party with Resource Server authorization.** A client being issued a token does not mean the token permits all actions.

## 6. ID Token and Access Token from the Same Login

### 6.1. ID Token Sent to the OIDC Client

Illustrative payload:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "shop-web",
  "azp": "shop-web",
  "auth_time": 1893452340,
  "iat": 1893452400,
  "exp": 1893453000
}
~~~

**Recipient:** `shop-web`. The client must check issuer, signature/algorithm, audience, authorized party if present, timestamps, and flow-specific OIDC conditions such as `nonce`.

### 6.2. JWT Access Token Sent to the Resource Server

Illustrative payload:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": ["orders-api"],
  "client_id": "shop-web",
  "scope": "orders:read",
  "iat": 1893452400,
  "nbf": 1893452400,
  "exp": 1893456000,
  "jti": "access-a12f"
}
~~~

**Recipient:** `orders-api`. The API checks that it is an access token matching the profile, issuer, signature, audience, lifetime, scope, record permissions, and tenant. `client_id` can support an additional client allowlist policy if the application needs one.

**RFC 9068** defines the JWT Profile for OAuth 2.0 Access Tokens, including the `client_id` claim per profile requirements. However, non-RFC-9068 JWT access tokens or provider-specific tokens may follow different conventions; verify strictly based on the selected profile and issuer contract.

### 6.3. Opaque Access Tokens and Introspection

If the access token is opaque, the Resource Server typically queries the AS via OAuth 2.0 Token Introspection:

~~~json
{
  "active": true,
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

`client_id` in RFC 7662 is metadata that may be returned, identifying the client that requested the token. Not every introspection response contains all fields beyond `active`. The API must trust the exact AS endpoint, enforce TLS, authenticate the introspection caller per policy, and check required audience/scope/state.

### 6.4. Refresh Tokens Serve a Different Role

Refresh tokens are sent from the client to the **Authorization Server's token endpoint** to exchange for new access tokens. They must not be sent to `orders-api`, whether formatted as JWT or opaque. The AS must verify that the refresh token belongs to the proper grant/client, is still valid, and has not been revoked or reused outside rotation policies.

## 7. Trust Flow Diagram and Verification Responsibilities

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as OIDC Client (shop-web)
    participant AS as OP / Authorization Server
    participant API as Resource Server (orders-api)
    U->>C: Choose sign in
    C->>AS: Authorization request + client_id + PKCE + state
    AS->>AS: Validate client registration and authenticate user
    AS-->>C: Authorization code
    C->>AS: Exchange code + code_verifier (+ client auth if needed)
    AS-->>C: ID token + access token (+ refresh token if any)
    C->>C: Verify ID token: iss, aud, azp if present, exp, nonce...
    C->>API: Bearer access token
    API->>API: Verify access token: iss, aud, exp, scope
    API->>API: Check client policy if needed, plus user/tenant/resource rights
    API-->>C: Allow or deny
~~~

From the diagram:

1. **AS/OP** knows the registered client and determines who each token is issued to.
2. **OIDC Client** verifies the ID token for itself, especially `aud` and `azp` per OIDC.
3. **Resource Server** verifies the **access token** for its API, never using an ID token as permission evidence.
4. Anyone holding a copy of a **bearer token** can try to resend it; `client_id` and `azp` do not bind the sender by themselves.

## 8. Validating ID Tokens: Audience and Authorized Party

The pseudocode below expresses a **strict OIDC verification policy**. It is a model, not a complete library:

~~~text
function validateIdToken(token, issuer, ownClientId, expectedNonce):
    claims = trustedOidcLibrary.verifyIdToken(
        token = token,
        issuer = issuer,
        allowedAlgorithms = clientConfig.algorithms,
        trustedKeys = clientConfig.issuerKeys
    )
    if claims.invalid:
        reject

    if ownClientId not in claims.aud:
        reject

    if claims.aud contains multiple values AND claims.azp is missing:
        reject  # strict policy choice, aligned with OIDC recommendation

    if claims.azp is present AND claims.azp != ownClientId:
        reject

    if claims.exp is expired:
        reject

    if expectedNonce is required AND claims.nonce != expectedNonce:
        reject

    validateRemainingOidcConditions(claims)
    return trustedIdentityContext
~~~

Checks such as `nonce`, `auth_time`, `acr`, `at_hash`/`c_hash`, and response-token handling details depend on the flow, response type, and OIDC requirements; use a reputable OIDC library. **Base64URL-decoding the JWT and seeing `azp` match is never enough**: an attacker can fabricate JSON if the validator skips signature/issuer checks.

**Subtle point:** OIDC permits single-audience tokens without `azp`. For multi-audience tokens, the specification uses **`SHOULD`** for `azp`, so the example above is a **strict application policy**, not a statement that every IdP must always emit `azp` in all tokens.

## 9. How Does a Resource Server Check `client_id`?

An API can enforce a policy allowing only tokens issued to specific clients to perform an action, e.g.:

~~~yaml
resourceServer:
  trustedIssuer: https://login.example.com
  acceptedAudience: orders-api
  acceptedTokenPurpose: access_token

routes:
  "GET /orders/{id}":
    requiredScope: orders:read
    allowedClients: [shop-web, inventory-worker]
    requiredChecks: [resourceOwnership, tenantPolicy]

  "POST /orders/{id}/archive":
    requiredScope: orders:archive
    allowedClients: [inventory-worker]
    requiredChecks: [servicePolicy, tenantPolicy]
~~~

This is an **illustrative policy template**, not configuration loadable verbatim into Spring Security. If an API uses a client allowlist, required steps are:

1. Verify the access token first: valid issuer/keys or introspection, audience, token purpose, expiry, and profile.
2. Read `client_id` from **verified claims/metadata**, never from a caller-supplied `X-Client-Id` header.
3. Compare against an allowlist **bound to the configured issuer and policy**.
4. Check scope, role, tenant, resource permissions, and all business conditions.
5. If you want to verify that **the current caller** holds the client's key, use sender-constrained tokens such as DPoP/mTLS with properly verified proof, rather than relying on the `client_id` string.

### 9.1. Request Validation Pseudocode

~~~text
function getOrder(request, orderId):
    access = validateAccessToken(
        bearer = request.Authorization,
        trustedIssuer = "https://login.example.com",
        audience = "orders-api",
        requiredTokenPurpose = "access"
    )

    if access.invalid:
        return 401

    if access.client_id not in approvedClientsForIssuer:
        return 403

    if "orders:read" not in access.scopes:
        return 403

    order = repository.findByTenantAndId(access.trustedTenant, orderId)
    if order is missing:
        return 404

    if not policy.canReadOrder(access.subject, access.trustedTenant, order):
        return 403

    return 200 with allowed order fields
~~~

This snippet assumes trusted tenant context and policy access checks are already in place. Whether tenant is stored in the token or looked up in the backend is an implementation detail. A `client_id` allowlist is **only an additional condition**; general endpoints may not need a separate allowlist if access token and permission policies are already complete.

### 9.2. Using Spring Security in Its Proper Role

Spring Security OAuth2 Resource Server can verify JWTs or perform opaque token introspection. When using JWTs, `client_id` can be read from the `Jwt` **after the decoder/validator has verified it**. Annotations like `hasAuthority('SCOPE_orders:read')` only check mapped scopes—they do not validate `aud` unless a validator is configured, nor do they automatically check ownership/tenant.

Keep client ID and record-permission policies in reusable service or authorization layers rather than scattering client ID checks across controllers and missing batch/export paths.

## 10. Multi-Client and Multi-Service Scenarios

### 10.1. SPA Calling an API Directly

~~~text
OAuth client    shop-spa
client type     public
access aud      orders-api
access sub      user-742
client_id       shop-spa
~~~

Because an SPA is a public client, `client_id=shop-spa` does not prove the current HTTP request truly came from authentic client code. A leaked bearer token can be replayed by someone else. The Resource Server still needs full token and permission checks.

### 10.2. Backend-for-Frontend

~~~text
OAuth client    shop-bff
client type     confidential
access aud      orders-api
access sub      user-742
client_id       shop-bff
~~~

Users interact with a browser UI, yet the actual OAuth client may be the **BFF server**. The API sees `client_id=shop-bff`, not necessarily the JavaScript app name. The BFF may store tokens server-side and issue session cookies to the browser per its policy.

### 10.3. Client Credentials

~~~text
OAuth client    inventory-worker
grant type      client_credentials
access aud      orders-api
access sub      inventory-worker  (per illustrative profile)
client_id       inventory-worker
scope           orders:sync
~~~

No end user is authenticated in this example. The Resource Server must apply **service principal permissions**, never assigning a human user's role by inferring from the client ID.

### 10.4. Token Exchange and Actor

In an architecture where service A calls service B **on behalf of a user**, the Authorization Server may support OAuth 2.0 Token Exchange (RFC 8693). The new token may carry subject/actor and client ID per profile.

~~~text
sub       user-742
client_id service-a
act       { sub: service-a }   # illustrative actor per contract
aud       service-b-api
scope     invoice:read
~~~

**`act`, `azp`, and `client_id` are not three interchangeable names.** Actor reflects the acting entity in a delegated token context per standard/contract; client ID describes the client that requested/received the token; `azp` carries OIDC ID token semantics. API B must check audience B, the proper delegation chain, scope, and data permissions.

### 10.5. Multiple Issuers and Tenants

If a system trusts multiple IdPs, two tokens sharing `client_id=shop-web` can still belong to two distinct clients. The API must check `iss` and profile before mapping client IDs to policies. In multi-tenant apps, **client ID is not tenant ID**; permissions must be checked against the principal–tenant pair and the actual resource.

### 10.6. Provider-Specific Claims

Some providers use `appid`, `cid`, `azp`, or custom claim names inside access tokens for application identity. There is no universal rule like "if `client_id` is missing, grab `azp`." Explicitly document **issuer, token version, profile, claim name, semantics, and consumer** before implementation.

## 11. Common Vulnerabilities from Misunderstanding These Claims

| Mistake | Impact | Prevention |
|---|---|---|
| Treating `client_id` as a secret | Caller supplies another app's name to impersonate it | Use proper client authentication; client ID alone is only an identifier |
| Trusting client-sent `X-Client-Id` | Request can impersonate a privileged application | Only trust verified token metadata or authenticated internal gateways |
| Decoding JWT and trusting claims directly | Attacker sets arbitrary `client_id`/`azp`/`sub` | Verify signature, issuer, keys, algorithm, time, and token profile |
| Checking `client_id` but skipping `aud` | Token intended for another API is accepted | Verify audience includes the current Resource Server |
| Accepting ID tokens as access tokens | Token has matching `azp` yet grants no API access | Separate ID-token validators from access-token validators |
| Skipping `azp` check on multi-audience ID tokens | Confusing which client was issued the token | Follow OIDC rules; apply strict policy when appropriate |
| Treating `azp` as a role/scope | Granting admin rights because authorized party matched | Enforce privileges via access tokens and business policy |
| Assuming `sub` is always a human user | Client credentials tokens receive human user permissions | Distinguish principal type, grant, and token profile |
| Checking scope without checking resources | IDOR/BOLA, cross-tenant data leaks | Enforce ownership/tenant in services and scope data queries |
| Client disabled while old token remains valid | API keeps accepting JWT based on signature/`exp` | Apply TTLs, status checks, or revocation as required |
| Assuming `client_id` prevents token replay | Attacker reuses leaked bearer token | Protect tokens, use DPoP/mTLS when needed, revoke, and monitor |

### 11.1. A Stolen Token Retains the Exact Same Client ID

Suppose `shop-web` receives a valid access token, yet the token appears in an access log and is stolen by someone else. If the attacker sends the exact bearer token to `orders-api`, every claim—including `client_id=shop-web`—remains intact. The JWT signature still verifies; an opaque token may still introspect as active.

Therefore, **`client_id` describes the token's issuance context**, not proof of the current sender. Combine controls:

- HTTPS and secure token storage appropriate to the client type;
- Never put tokens into URLs, logs, analytics, or crash reports;
- Short access token TTLs, minimal scopes and audiences;
- Refresh token rotation and reuse detection;
- Revocation or status checks upon suspected compromise;
- DPoP/mTLS sender-constrained tokens with proof/binding actually verified by the Resource Server;
- Resource, tenant, and business authorization checks on every request.

`jti`, if present, only identifies the token; **it does not prevent replay by itself** without corresponding state/anti-replay enforcement.

## 12. Lifecycle of Client ID Across Access and Refresh Tokens

### 12.1. Issuance

The AS checks the registered client, permitted grant, involved subject, audience/scope, and token lifetime. In OIDC, the OP decides which client receives the ID token and populates `aud`/`azp` per rules. For access tokens, the issuer sets `client_id` and claims per the Resource Server's profile.

### 12.2. Refresh

The client uses a refresh token at the AS. The AS verifies binding to the client/grant, status, and rotation policy before issuing a new access token. A newly refreshed access token has a new `iat`, yet **does not mean the user just logged in or re-completed MFA**; nor does it guarantee role/tenant permissions still hold unless the system checks updates.

### 12.3. Disabling a Client or Revoking Access

If `shop-web` is disabled at the AS, the AS can block minting new tokens. However, already-issued access JWTs may still be accepted locally by APIs until `exp` without additional state checks. Depending on rapid-revocation needs, APIs/ASs use short TTLs, token revocation, denylists, introspection, or client/grant status checks.

**Revoking a refresh token stops minting new tokens, yet does not by default invalidate unexpired access JWTs.** Introspection caching can also delay visibility when an opaque token is revoked.

## 13. Decision Scenario Table

Assume the OIDC Client is `shop-web` and the API is `orders-api`, requiring scope `orders:read`.

| Token or Request | Verifier | Conclusion |
|---|---|---|
| ID token with `aud=shop-web`, `azp=shop-web`, valid signature/issuer | `shop-web` | Acceptable if all remaining OIDC checks pass |
| ID token with only `aud=shop-web`, no `azp` | `shop-web` | Do not reject solely because `azp` is absent |
| ID token with `aud=["shop-web","partner-web"]` and `azp=shop-web` | `shop-web` | Passes aud/azp check if token is otherwise valid |
| Same ID token sent to `partner-web` | `partner-web` | Reject because `azp` does not match client |
| ID token `aud=shop-web` sent to `orders-api` as an access token | API | Reject: wrong purpose and audience |
| Access JWT with `aud=orders-api`, `client_id=shop-web`, and read scope | API | Still must check issuer, timestamps, and resource permissions |
| Access JWT with `aud=billing-api` yet `client_id=shop-web` | Orders API | Reject: wrong audience |
| Access token with right client/scope but order belongs to another user | Orders API | Reject: insufficient object permissions |
| Active opaque token with `client_id=shop-web`, missing required audience/scope metadata | API | Reject if insufficient evidence to grant access |
| Copied bearer token with `client_id=shop-web` | API | Still vulnerable to replay until expiry/revocation unless sender-bound |
| Client credentials token with `sub=inventory-worker` | API | Apply service principal policy; never assume an end user |

## 14. Practice Exercises

### Exercise 1 — Analyzing Two Tokens

**Token A (ID token):**

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": ["shop-web", "partner-web"],
  "azp": "shop-web",
  "iat": 1893452400,
  "exp": 1893453000
}
~~~

**Token B (access token):**

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:read",
  "iat": 1893452400,
  "exp": 1893456000
}
~~~

Questions and hints:

1. **Who should receive Token A?** OIDC Client `shop-web`, after completing full OIDC validation; `partner-web` should not accept it because `azp` does not match.
2. **Should `orders-api` accept Token A as a Bearer token?** No, it is an ID token intended for the client.
3. **Does Token B allow `DELETE /orders/42`?** No, it lacks the delete scope; record permissions are also needed.
4. **Does `client_id=shop-web` prove the request is currently being sent by `shop-web`'s code?** No, bearer tokens can be copied.
5. **Is `sub=user-742` a client ID?** No, it is the subject per token/profile semantics.

### Exercise 2 — Choosing the Right Validator

~~~text
OIDC Client receiving ID token:
  verify signature/algorithm and trusted issuer
  check own client_id in aud
  check azp when present; handle multiple aud under OIDC policy
  check exp, nonce and all flow-specific conditions

Resource Server receiving JWT access token:
  verify access token type/profile, issuer, signature, keys
  verify aud for this API and exp/nbf
  apply client_id allowlist only if policy requires it
  check scope, tenant and resource-level permissions

Resource Server receiving opaque access token:
  introspect via trusted AS with protected connection
  verify active, audience, scope and required metadata
  check tenant and resource-level permissions
~~~

Try removing one line and identifying the resulting flaw: dropping `aud` risks accepting another API's token; dropping `azp` in multi-audience flows risks confusing the authorized party; dropping resource policy leads to IDOR/BOLA.

### Exercise 3 — Negative Test Cases

1. HTTP request merely sends `client_id=admin-app` with no token.
2. JWT payload `client_id` edited without re-signing.
3. Access token with matching `client_id` but untrusted issuer.
4. Multi-audience ID token with `azp` pointing to another client.
5. Valid ID token sent to a Resource Server.
6. Access token with right client ID but wrong audience.
7. Client credentials token granted human user privileges.
8. API allows a registered client without checking scope or tenant.
9. Stolen bearer token replayed.
10. Client disabled while JWT remains unexpired; verify actual revocation policy.

## 15. Implementation Checklist

- [ ] Clearly identify OAuth client, issuer, Resource Server, and principal; never mix roles.
- [ ] Use `client_id` as an **identifier**, never as a secret or proof the caller legitimately holds the token.
- [ ] Distinguish public/confidential clients, PKCE, and client authentication methods.
- [ ] For ID tokens, verify `aud` contains your client ID and check `azp` when present; handle multi-audience tokens per OIDC and explicit policy.
- [ ] Never assume every ID token must contain `azp`.
- [ ] Never apply OIDC ID token `azp` semantics blindly to all access tokens.
- [ ] For access tokens, verify issuer, signature/JWKS or introspection, audience, expiry, token type, and scope.
- [ ] If applying a client allowlist, use verified `client_id` alongside issuer; never trust caller-sent headers/bodies.
- [ ] Enforce roles, tenant, and resource permissions even when client ID is in the allowlist.
- [ ] Never use ID tokens or refresh tokens in place of API access tokens.
- [ ] Maintain policies for revoked clients, refresh token rotation, TTLs, and stale claims.
- [ ] Protect bearer tokens from leaks and replay; use sender-constrained tokens when needed.
- [ ] Test multiple issuers, multiple clients, multi-audience tokens, wrong `azp`, wrong `aud`, wrong scope, and BOLA/IDOR.

**Key takeaway:** `client_id` identifies the **OAuth client**, `azp` in an **OIDC ID token** identifies the **authorized party issued the ID token**, `aud` is the **token recipient**, `sub` is the **subject**, and `scope` is the **granted scope**. Only trust claims after verifying the token and context. A valid client ID or authorized party does not by itself prove resource access rights and does not stop stolen/replayed bearer tokens.

### Reference Standards

- **RFC 6749** — The OAuth 2.0 Authorization Framework: client registration, `client_id`, grants, scopes, and access/refresh tokens.
- **RFC 7636** — Proof Key for Code Exchange (PKCE).
- **OpenID Connect Core 1.0** — ID tokens, audience, `azp`, and OIDC validation rules.
- **RFC 7519** — JSON Web Token (JWT), `iss`, `sub`, `aud`, and time claims.
- **RFC 9068** — JWT Profile for OAuth 2.0 Access Tokens, including `client_id`.
- **RFC 7662** — OAuth 2.0 Token Introspection.
- **RFC 8693** — OAuth 2.0 Token Exchange, actor/delegation.
- **RFC 8725** — JSON Web Token Best Current Practices.
- **RFC 6750** — OAuth 2.0 Bearer Token Usage.
- **RFC 9449** — OAuth 2.0 Demonstrating Proof of Possession (DPoP).
- **RFC 9700** — Best Current Practice for OAuth 2.0 Security.
