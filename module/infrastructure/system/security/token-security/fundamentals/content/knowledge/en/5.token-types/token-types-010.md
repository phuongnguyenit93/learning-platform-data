# How does an API key differ from an authentication token?

## 1. Core question: what do the two credential types solve?

In the **Token types** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, we need to distinguish **API keys** from credentials commonly called **authentication tokens**, especially **OAuth 2.0 access tokens**, **OpenID Connect (OIDC) ID tokens**, and **refresh tokens**. Both API keys and tokens can appear in API requests, yet **they typically represent different trust relationships and lifecycles**.

Suppose a system has two scenarios:

- A **data sync service** calls a provider's API to fetch nightly metrics. The provider issues an API key tied to project `project-analytics`. The key indicates the request is permitted to use the service within the registered project scope and quota.
- **User Alice** signs into an order management app. The app obtains an access token issued by an Authorization Server via an OAuth 2.0 flow, then sends the token to Orders API to read orders Alice is authorized to view.

Both requests require authentication. However, in the first scenario, the provider usually needs to identify the **application, technical account, or project owning the key**. In the second scenario, Orders API also needs to know **which client the token was issued to, under which subject/actor's permissions, for which resource server, and with what scopes**.

**Key point:** in a broad sense, an API key is also **a type of secret/credential used to authenticate API calls** and is sometimes called a token. Therefore, "API key" and "authentication token" **are not two completely disjoint sets**. The most useful distinction is by **purpose, subject, issuance protocol, security properties, and how the API enforces permissions**.

After this lesson, you should be able to:

1. Explain who an API key identifies and who/what an OAuth 2.0 access token represents.
2. Distinguish API keys from access tokens, ID tokens, and refresh tokens; distinguish **token purpose** from **JWT/opaque format**.
3. Choose the appropriate mechanism for server-to-server calls, user-facing apps, public frontends, and automated jobs.
4. Design storage, issuance, authorization checks, revocation, rotation, and monitoring for each credential.
5. Spot common mistakes such as putting API keys in frontends, skipping audience checks, using ID tokens to call APIs, or treating an API key as access to all data of a tenant.

## 2. What is an API key?

An **API key** is typically a secret string issued by a service/API provider and linked to a provider-side record. When a client sends the key, the provider uses it to **identify and authenticate the caller per product policy**, then decides which endpoints, features, projects, quotas, or data the client may access.

Illustrative example:

~~~http
GET /v1/weather/current?city=Hanoi HTTP/1.1
Host: data.example.com
X-API-Key: <API_KEY>
~~~

`X-API-Key` here is **one way to transmit a key per the example API's contract**; the header name is not a mandatory standard across all providers. Another API may use `Authorization: ApiKey ...` or another mechanism. Never assume every API supports the same transmission method.

In a common design, the provider stores info such as:

~~~json
{
  "key_id": "ak_41b7",
  "project_id": "project-analytics",
  "principal_type": "application",
  "allowed_actions": ["weather:read"],
  "allowed_resources": ["weather-public"],
  "expires_at": "2027-02-01T00:00:00Z",
  "revoked": false
}
~~~

This is an **illustrative metadata record**, **not the contents of an API key** and not a standard schema. The actual secret value must be protected separately, never stored or logged alongside metadata in plaintext. Production policies may include tenant restrictions, IPs, environments, quotas, key owners, and last-used timestamps.

### 2.1. API keys usually identify a client, project, or technical account

The provider can answer: "This request carries a key issued to `project-analytics` and is permitted to read weather data." From that alone, **it cannot automatically infer a logged-in end user**.

Some API providers issue keys **per user**, bind keys to **service accounts**, or design **scoped, short-lived API keys**. Hence, there is no absolute rule that "API keys always belong to apps and never to users." What holds true is that **the meaning of a key is determined by the provider and API contract**.

### 2.2. API keys are typically bearer credentials

If knowing the secret string alone suffices to call the API, the key acts as a **bearer credential**: anyone possessing it can exercise the permissions granted to the key while it remains valid.

This introduces risks:

- Keys exposed in repositories, logs, URLs, screenshots, or frontend configs.
- Someone obtaining the key reuses it from another device.
- One key shared across multiple apps makes it hard to pinpoint the source of abuse.
- Keys issued with overly broad permissions, no expiration, or no rotation.

Some systems add **mTLS, IP allowlists, workload binding, or signed-request authentication**. Those controls can restrict use of leaked keys, yet **are not default properties of every API key**.

## 3. What is an OAuth 2.0 access token?

An **access token** is a credential a client uses to access a **resource server** according to permissions granted by an Authorization Server in an OAuth 2.0 flow. The resource server verifies the token and applies policies to decide whether the request is permitted.

Example:

~~~http
GET /api/orders/order-721 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <ACCESS_TOKEN>
~~~

With a JWT access token, the payload may look like:

~~~json
{
  "iss": "https://login.example.com/realms/shop",
  "sub": "alice-123",
  "aud": "https://orders.example.com",
  "client_id": "shop-web",
  "scope": "orders:read",
  "iat": 1790000000,
  "nbf": 1790000000,
  "exp": 1790000900,
  "jti": "at-2871"
}
~~~

This is **illustrative decoded JSON**, without a complete JWT header/signature and unusable as a real token. Exact fields depend on the issuer's profile/token contract; not every access token contains all of these claims.

| Claim | Meaning in example | What must the resource server do? |
|---|---|---|
| `iss` | Issuer that minted the token | Accept only preconfigured trusted issuers |
| `sub` | Subject/principal described by the token | Interpret within issuer and grant type scope; do not automatically infer rights to all orders |
| `aud` | Orders API is the intended recipient | Match audience against the current API |
| `client_id` | Receiving client is `shop-web` | Interpret per profile; do not conflate with subject |
| `scope` | Token was granted scope `orders:read` | Verify action and permissions on individual orders |
| `iat`, `nbf`, `exp` | Issuance, validity start, expiration times | Enforce time boundaries |
| `jti` | Token identifier when provided by issuer | Can assist audit/denylisting; does not inherently prevent replay |

**Access tokens do not have to be JWTs.** An Authorization Server can issue an **opaque access token**, a string the resource server need not decode to obtain claims. The resource server then normally uses **token introspection** or a trusted status-checking mechanism per contract.

### 3.1. OAuth 2.0 can represent users or applications

OAuth 2.0 is not limited to user logins. Two common cases:

- **Authorization Code + PKCE:** a client can request permissions on behalf of a user after authentication/authorization. The access token lets the client call APIs within the granted scope.
- **Client Credentials:** a backend/service requests an access token under **the client's own permissions** for server-to-server tasks. No end user or runtime consent is required.

Therefore, saying "API keys are machine-to-machine while OAuth tokens are always users" is **wrong**. OAuth access tokens are also widely used for machine-to-machine calls, with different issuance protocols and verification/permission-scoping mechanisms depending on implementation.

## 4. Direct comparison: API keys vs. token types

| Aspect | Typical API key | OAuth 2.0 access token | OIDC ID token | OAuth 2.0 refresh token |
|---|---|---|---|---|
| **Primary purpose** | Identify/authenticate an API caller, manage service usage rights | Call resource servers within granted scope | Client verifies user login information | Client requests new access tokens at token endpoint |
| **Who issues?** | API provider, key management system | Authorization Server | OpenID Provider | Authorization Server |
| **Who uses/receives?** | Client sends to API per contract | Client sends to resource server | Client receives and validates | Client sends to Authorization Server |
| **Typical principal** | Project, app, technical account, sometimes user | User or client/service principal per grant | Authenticated user | Tied to grant/client and session policy |
| **Representation** | Typically an opaque secret | JWT or opaque | JWT per OIDC | Typically an opaque string, optional |
| **Lifetime** | Defined by provider; may be long or short | Typically configured with a relatively short lifetime | Lifetime for verifying authentication event | Typically longer lifecycle than access token, policy-dependent |
| **Scope/audience** | May have custom limits; no mandatory OAuth structure | Scope, audience/resource, and issuer/resource server policy | Audience targeted at client; not an API access token | Bound to granted permissions/grant; not sent to resource servers |
| **Verification** | Lookup metadata/secret/key hash or provider mechanism | JWT validation or opaque introspection | OIDC ID token validation at client | Token endpoint validates per grant/client policy |
| **Revocation/rotation** | Provider manages keys, may support revoke/rotate | Token lifetime, revocation, introspection/blocking per design | Expiration; session management per OIDC rules | Revoke, rotate, reuse detection when implemented |

**This table describes common patterns, not absolute boundaries.** Providers can implement per-user keys, scoped expiring keys, or short-lived token-like mechanisms. Some systems also expose a value called an "API token" that functionally acts as a long-lived API key. **Product naming alone does not define the security model.**

### 4.1. Two classification axes that must not be mixed

**Axis 1 — purpose/authorization workflow**

- API key: credential whose semantics are defined by the API provider.
- OAuth access token: credential for resource servers per OAuth permissions and policies.
- OIDC ID token: authentication result info for the client.
- Refresh token: credential for renewing access at the Authorization Server.

**Axis 2 — format and verification method**

- **JWT:** has `header.payload.signature` structure (for signed JWTs), recipient verifies signature, issuer, audience, and claims; signed JWTs **do not automatically encrypt** payloads.
- **Opaque:** string not requiring the recipient to understand structure; requires lookup/checking via a trusted source if status/permissions are needed.

An OAuth access token can be JWT or opaque. A typical API key is an opaque string. Never conclude "API keys are opaque, tokens are JWTs" or "JWTs are always access tokens."

## 5. Two API call flows illustrating the difference

### 5.1. Backend service using an API key

Suppose a company has an `analytics-worker` job calling a data API:

~~~mermaid
sequenceDiagram
    participant W as analytics-worker
    participant V as Secret store
    participant API as Provider API
    participant K as API key registry
    W->>V: Fetch API key using workload identity
    V-->>W: Protected secret
    W->>API: GET /v1/metrics + X-API-Key
    API->>K: Look up key/secret, status, project, scope
    K-->>API: Project-analytics, metrics:read, active
    API->>API: Check policy, quota, and resource
    API-->>W: Permitted data or error
~~~

Assume the key lives in the backend's secret store. The provider authenticates the key, identifies the project, and checks permissions. If the key were embedded in a browser JavaScript app, any end user could read the key and call the API with the entire project's permissions.

### 5.2. User logs in and client uses an access token

~~~mermaid
sequenceDiagram
    actor U as Alice
    participant C as Client: shop-web
    participant AS as Authorization Server / OIDC Provider
    participant RS as Orders API
    U->>C: Request to view order
    C->>AS: Authorization Code + PKCE
    AS->>U: Authenticate and handle consent/policy when needed
    AS-->>C: Authorization code via valid redirect URI
    C->>AS: Exchange code with code_verifier
    AS-->>C: Access token (ID/refresh token if issued)
    C->>RS: GET /orders/order-721 + Bearer access token
    RS->>RS: Verify issuer, aud, expiry, scope
    RS->>RS: Check Alice is permitted to read order-721
    RS-->>C: Order or 403/404 per policy
~~~

**One architectural difference:** in OAuth, the Authorization Server is dedicated to issuing tokens; Orders API is a resource server accepting tokens for its audience and evaluating resource permissions. With API keys, the same provider usually issues keys, validates keys, and enforces quotas via a key-management database; there is no rule requiring a separate OAuth authorization server.

### 5.3. Machine-to-machine without a user

If `analytics-worker` calls an internal API with OAuth 2.0, it can use the **Client Credentials Grant**:

~~~text
analytics-worker --(client authentication + grant_type=client_credentials)-->
Authorization Server
    --(access token with aud=metrics-api, scope=metrics:read)-->
analytics-worker
    --(Bearer access token)-->
Metrics API
~~~

This issues an access token with audience/scope/expiry tailored to the target API. The **client secret** or private key used to authenticate the client at the token endpoint is a credential for **requesting access tokens**; it must not be confused with the **access token** sent to resource servers.

## 6. Is an API key proof of a logged-in user?

**Normally no.** An API key tied to a company or project proves the request knows a project credential; it does not tell which end user performed the operation.

For example, a backend uses an API key with `invoices:read` to call Billing API and build a report for Alice. Alice is permitted to view invoice `A-100` but not `B-900`. If the backend uses its broad key to fetch `B-900` simply because Alice passed that ID, the backend can become a **confused deputy**: a privileged service manipulated into executing a request beyond the user's authority.

Neither API keys nor access tokens **replace authorization on specific resources**. Even a JWT access token with `scope=invoices:read`, `sub=alice` is insufficient to allow reading every invoice.

An appropriate authorization model:

~~~text
ALLOW = credential valid for the current API
    AND action permitted by credential/policy
    AND caller/delegation valid for this action
    AND principal authorized on the specific resource
    AND tenant, state, and business constraints satisfied
~~~

If an API accepts both API keys and access tokens, normalizing them into an internal principal object must preserve **credential type, client/project, issuer or auth source, principal type, scopes, and provenance**. Never assign an application API key to a user `sub` or trust caller-supplied `X-User-Id` headers.

## 7. Issuance, storage, and transmission of credentials

### 7.1. Secure API key issuance workflow

1. **Identify owner and purpose:** each app, environment, and workload should have its own identity/key when feasible; bind the key to a specific account/project/tenant.
2. **Generate a sufficiently random secret:** use a cryptographic random generator (CSPRNG) so the key has high entropy and is unpredictable; never use emails, timestamps, or sequential IDs as secrets.
3. **Display the full key only at creation if policy allows:** administrators store it in a secret manager; afterward, UIs show only a prefix/suffix for identification, never displaying the secret again.
4. **Store metadata and appropriate verifier:** for high-entropy random keys, the provider can store a safe lookup hash/HMAC and separate the secret from display data. Protect HMAC keys in a KMS/secret manager when that design applies.
5. **Restrict permissions by default:** scope/action, project, resource, tenant, expiration, quota; avoid "all-permission" keys for simple integrations.
6. **Prepare rotation and revocation:** new keys can overlap briefly with old keys for zero-downtime migration; then revoke the old key.
7. **Audit:** record creator, assigned application, usage timestamps, and permission changes, without logging raw secrets.

When verifying keys in a database, use a **non-secret key ID/prefix** to locate the record, then verify the secret against the verifier using constant-time comparison. For sufficiently high-entropy keys, cryptographic hashing/HMAC can fit; avoid blindly copying user-password storage or unnecessary two-way encryption without evaluating the threat model.

### 7.2. Where may API keys be kept?

| Usage location | Recommendation |
|---|---|
| **Backend server / worker** | Secret manager or infrastructure secrets mechanism, least-privilege read access per workload |
| **CI/CD** | Pipeline secret store, environment and permission restrictions; never print in build logs |
| **Mobile app or browser SPA** | Never embed **high-privilege secret API keys** in bundles or apps distributed to users because they can be extracted |
| **Repositories / sample configs** | Placeholders only; never commit real keys |
| **Logs, telemetry, exceptions, URLs** | Mask or strip raw keys, especially in query strings and logged headers |

If a service uses a **public** key to identify a project and apply simple quotas (such as systems explicitly designed for public clients), that key must be treated as a **public identifier**, not a strong authentication secret. The provider must rely on additional restrictions and never grant sensitive privileges purely from knowing a public value.

### 7.3. Where to keep OAuth tokens

- **Access token:** issue with right audience, narrow scope/lifetime; transmit over HTTPS. Storage depends on client architecture; frontends face XSS risks, while backend/BFF can reduce credential exposure if sessions/cookies are designed properly.
- **Refresh token:** sensitive because it can mint new access tokens; issue per policy, protect storage, bound lifecycle, and use rotation/reuse detection where appropriate. Never send refresh tokens to resource servers.
- **ID token:** client validates per OIDC (issuer, audience, expiry, nonce, and related conditions); never use to call business APIs.
- **Client credentials at token endpoint:** client secrets or private keys must stay on components capable of protecting secrets; public clients use flows like Authorization Code + PKCE instead of embedding client secrets.

**The same secret-protection rules apply to both API keys and bearer access tokens:** keep out of URLs, never log verbatim, never send over unencrypted HTTP, and never use for recipients outside the authorized scope.

## 8. How do APIs verify credentials?

### 8.1. Verifying an API key

An API key request can be checked in order:

1. Accept the key only in the published location/protocol, e.g., the `X-API-Key` header; reject ambiguous inputs like multiple keys in one request.
2. Locate the key record by ID/prefix and verify the secret against the protected verifier.
3. Verify the key is active, unexpired/unrevoked, and matches the configured environment and owner.
4. Establish the application/project/tenant principal and granted permission boundaries.
5. Evaluate actual **action and resource**, then apply separate quotas/rate limits.
6. Write safe audit metadata; never log the secret.

**API keys lack mandatory JWT `iss/aud/exp` standards.** Providers must design equivalent constraints when needed, such as project identity, environment, endpoint set, tenant, and expiration. Matching a key against a record does not mean every API resource is permitted.

### 8.2. Verifying an OAuth access token

For **JWT access tokens**, the resource server must:

1. Restrict accepted signing algorithms; verify signature using keys from a trusted issuer.
2. Match `iss` against the configured issuer; never trust a key-fetching URL specified by an unverified token.
3. Verify `aud` contains the current resource server and matches the accepted token type/profile.
4. Check `exp`, `nbf`, and applicable timing constraints; handle clock skew within tight limits.
5. Check scope/action, principal type, tenant, and resource policies.
6. Handle revocation/denylist state when design requires immediate effect.

For **opaque access tokens**, the resource server can call a trusted introspection endpoint, verifying `active`, client, audience, scope, expiry, and contract-defined issuer metadata. `active=true` only states token status as defined by the issuer; **it does not automatically grant access to every resource**.

### 8.3. Why must the two verification paths never be confused?

Suppose an API accepts both:

~~~http
X-API-Key: <APPLICATION_KEY>
~~~

and:

~~~http
Authorization: Bearer <OAUTH_ACCESS_TOKEN>
~~~

If a service grabs an arbitrary string, tries verifying it as a JWT, and upon failure automatically falls back to checking it as an API key, it can create **credential confusion/downgrade**: a request uses a less-constrained credential type to bypass checks intended for a sensitive token type.

A secure design should:

- Configure **accepted credential types per endpoint**.
- If supporting both, separate authentication mechanisms and principal construction cleanly, avoiding ambiguous fallbacks.
- Reject when a caller sends multiple credentials simultaneously against rules.
- Map scopes/roles independently per auth source; never grant user permissions to an application key.
- Enforce resource/action policies independently of which header carried the credential.

## 9. Illustrative Java/Spring implementation

The following snippets are **pseudocode** showing responsibility boundaries; `ApiKeyRegistry`, `VerifiedCaller`, and `PermissionPolicy` are custom application components, not default Spring Security APIs.

### 9.1. Verifying an API key to obtain an application principal

~~~java
VerifiedCaller authenticateApiKey(String presentedKey) {
    if (presentedKey == null || presentedKey.isBlank()) {
        throw new UnauthenticatedException();
    }

    ApiKeyRecord record = apiKeyRegistry.findAndVerify(presentedKey);
    if (record == null || record.isRevoked() || record.isExpired()) {
        throw new UnauthenticatedException();
    }

    return VerifiedCaller.application(
        record.projectId(),
        record.tenantId(),
        record.allowedActions()
    );
}
~~~

`findAndVerify` must perform safe secret checking against a trusted metadata source, avoid hardcoding/comparing secrets in code, and never log keys. A production implementation also needs configuration limits, request validation, brute-force protection, and consistent rejection behavior.

### 9.2. Validating a JWT access token with resource server

In Spring Security, **OAuth2 Resource Server** configuration can automatically verify JWTs or introspect opaque tokens depending on config. When using JWTs, ensure the API's **audience validator** is configured per requirements; never assume setting an issuer alone validates every business audience.

~~~java
// Pseudocode controller: token conditions have already been checked by the security layer.
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
@GetMapping("/api/orders/{orderId}")
public OrderDto readOrder(
        @PathVariable String orderId,
        Authentication authentication) {

    VerifiedCaller caller =
        principalFactory.fromVerifiedAuthentication(authentication);

    return orderService.readAuthorizedOrder(caller, orderId);
}
~~~

With bearer access tokens, `SCOPE_orders:read` is an authority commonly mapped from the scope claim, depending on config. An endpoint scope annotation **does not replace** checking whether Alice is authorized to read that specific `orderId`.

### 9.3. Regardless of credential type, still check action/resource

~~~java
OrderDto readAuthorizedOrder(VerifiedCaller caller, String orderId) {
    Order order = orderRepository.findById(orderId)
        .orElseThrow(NotFoundException::new);

    boolean allowed = permissionPolicy.canPerform(
        caller,
        "order:read",
        order
    );
    if (!allowed) {
        throw new ForbiddenException();
    }

    return orderMapper.toDto(order);
}
~~~

`permissionPolicy` must consider **principal type, tenant, owner, scopes, relationships, and policies** of the resource. If the caller is a sync job's API key, policy may allow reading data of the granted project; if the caller is a user access token, policy must check user permissions. Never assume a `metrics:read` key equals personal `orders:read` rights.

## 10. Lifecycle: issuance, rotation, expiration, and revocation

| Stage | API key | OAuth access token | Refresh token |
|---|---|---|---|
| **Issuance** | Provider creates secret/metadata after identifying owner, app, and permissions | Authorization Server issues via appropriate flow/grant and policy | Authorization Server issues when policy permits |
| **Storage** | Client keeps in secret manager or suitable protected store | Client keeps per architecture and lifetime; minimize frontend exposure | Strictly protected; typically needs rotation/reuse detection per policy |
| **Verification** | Provider verifies key record/secret and policy | Resource server verifies JWT or introspection, audience/scope/resource | Token endpoint verifies to issue new credentials |
| **Time limits** | Provider-defined; may lack expiry if poorly designed | Typically has fixed lifetime; revocation strategy still needed | Has lifetime/idle lifetime/absolute lifetime per policy |
| **Rotation** | Issue new key, migrate client, revoke old key | Client obtains new token via permitted flow | May rotate on every use per policy |
| **Revocation** | Key registry invalidates key, accounting for verification caches | Offline JWT can stay valid until expiry without extra state checks; opaque introspection can reflect revocation sooner | Revoke to stop new access token issuance; does not erase unexpired access tokens |

### 10.1. Zero-downtime API key rotation workflow

Suppose `analytics-worker` currently uses key `K-old`:

1. Create a **new key `K-new`** with the exact scope, environment, and project.
2. Put the new key into the secret manager and update the workload to use it.
3. Verify in metadata logs that requests switched to the new key and no valid tasks remain on the old key.
4. Revoke `K-old` after the defined transition window.
5. Confirm the old key is rejected and delete obsolete secret copies.

When **key compromise** is suspected, prioritize immediate revocation/restriction per incident response plan instead of keeping a normal overlap window. Splitting keys per environment and workload reduces blast radius during emergency revocations.

### 10.2. Can a leaked access token be revoked immediately?

Not necessarily. With **JWTs verified offline by resource servers**, changing passwords or revoking refresh tokens does not automatically invalidate old access tokens. They may remain accepted until `exp`, unless resource servers also check sessions, `jti` denylists, or additional revocation mechanisms. With opaque tokens/introspection, status can change faster, though caches and provider design still matter.

The required immediacy of revocation must be driven by the **threat model** and business requirements; no single token option solves everything automatically.

## 11. Threats and mitigations

| Risk | Example | Mitigation |
|---|---|---|
| **API key leaked on frontend** | Admin key embedded in SPA | Move sensitive calls behind backend/BFF, keep keys in secret manager |
| **Key/token leaked via logs** | Logging raw `Authorization` or `X-API-Key` headers | Redaction, log only key ID/metadata and trace IDs |
| **Key placed in URL query** | `?api_key=secret` lands in history/proxies/referrers | Transmit via API-designated headers and HTTPS |
| **One key shared across many apps** | Cannot tell which workload used the key | One key per app/environment, least privilege, and auditing |
| **Long-lived keys without rotation** | Old secrets persist for years | Expiry/rotation/revocation and incident response procedures |
| **Wrong-audience access token accepted** | API A's token used to call API B | Resource server validates `aud`, token type, issuer, and signature/active status |
| **Sending ID token to API** | Backend accepts ID token as bearer access token | Separate token types and intended recipients |
| **Token stolen or replayed** | Another party uses valid bearer token/key | Shrink scope/lifetime, prevent secret leaks, consider sender-constrained tokens |
| **Over-privileged key** | Reporting key reads data of every tenant | Resource/action policies, tenant boundaries, least privilege |
| **Confused deputy** | Backend uses broad key on behalf of a user | Bind caller permissions on resources; separate app permissions from delegated permissions |
| **Over-trusting scopes** | Having `orders:read` allows reading any order | Check owner/tenant/share/status on every resource |
| **Not rechecking revoked permissions** | Membership changed while JWT remains unexpired | Current data policy or suitable cache/invalidation mechanisms |

### 11.1. How do DPoP and mTLS relate?

Bearer credentials share the risk that **whoever holds them can use them**. With OAuth 2.0, mechanisms like **DPoP (RFC 9449)** or **mTLS certificate-bound access tokens (RFC 8705)** can bind access tokens to a sender's key/certificate to reduce replay of stolen tokens.

**DPoP/mTLS do not automatically apply to arbitrary API keys.** Providers can design equivalent bindings for keys, but that requires dedicated protocols, verification, key management, and policies. Even sender-constrained tokens do not fix giving a legitimate principal overly broad permissions.

## 12. Choosing API keys vs. OAuth tokens in practice

| Scenario | Typically appropriate choice | Reason |
|---|---|---|
| Backend cron job pulling data from a simple provider | **Per-project/workload API key** if provider supports adequate controls | Simple, fits server-to-server integration; needs secret store and least privilege |
| Backend calling org APIs with an existing OAuth Authorization Server | **Client Credentials + access token** | Easy to bind `aud`, scope, lifetime, and AS policy per workload |
| SPA/mobile with logged-in users calling APIs on their behalf | **Authorization Code + PKCE**, access token with right audience | Avoids exposing shared secrets, preserves user identity/permissions |
| Web app with backend/BFF and sessions | **Session cookie for browser + access token at backend** when appropriate | Keeps access tokens out of JavaScript when BFF/session is designed right |
| User granting selective access to third-party apps | **OAuth 2.0 authorization/delegation** | Expresses granted boundaries, consent/policy, per-grant revocation |
| Only identifying public client for quotas | **Public project identifier** per provider contract | Must not be treated as a secret sufficient for sensitive permissions |
| Individual user integrating via "personal API token" | **Depends on provider contract** | Could be a user-scoped API key or access token; check expiry, scope, revoke, resource permissions |

Never decide solely from string length, JWT dots, or header names. Ask **who issues it, which principal it identifies, which API it authorizes, how long it lives, how it can be revoked, and who holds the secret**.

### 12.1. Can an API require both an API key and an access token?

Yes. For instance, a provider may require an **API key to identify the customer/bill quota** alongside an **OAuth access token to prove user permissions**. Both credentials must have distinct meanings and be verified independently:

~~~text
API key             -> project/application/quota principal
OAuth access token  -> user or application principal per grant
Resource policy     -> action + resource + tenant + business conditions
~~~

The system must define policy when the two credentials belong to different projects/tenants or when one credential is missing. Never assume having both automatically escalates permissions, nor use an API key to skip token validation.

## 13. Design and testing checklist

### 13.1. Mandatory questions before issuing credentials

1. Does the credential **authenticate an application, a user, or a delegated grant**?
2. Who owns the credential, who issues it, and who can revoke it? Are workloads and environments separated?
3. Which resource servers/endpoints/actions/tenants are permitted? Where do business data policies live?
4. Where is the credential stored? Can SPA/mobile read it? Does it appear in URLs, repos, or logs?
5. Are expiry, rotation, revocation, auditing, quotas, and leak response in place?
6. Does an OAuth system verify issuer, signature/active status, audience, token type, and scope?
7. If user permissions change while a token remains valid, how does the API react?
8. If accepting multiple credential types, is there any fallback path or principal confusion between API keys and access tokens?

### 13.2. Security test matrix

| Test | Expected result |
|---|---|
| Request missing API key to key-required endpoint | Reject |
| Invalid/revoked/expired key | Reject without exposing real secrets |
| Project-A key accessing project-B resources | Reject unless explicitly delegated |
| Key with only `metrics:read` calling write endpoint | Reject |
| Access token with valid signature but `aud` for another API | Reject |
| Unverified JWT containing `scope=admin` | Do not trust claims |
| ID token used to call Orders API | Reject |
| Refresh token used as bearer access token | Reject |
| Client Credentials token treated as a logged-in user | Reject or handle as service principal, never assign user rights |
| User access token with `orders:read` reading another user's order | Reject per resource authorization |
| Sending API key and bearer token simultaneously with conflicting identities | Reject/apply explicit endpoint rule |
| Old key after rotation/revocation | No longer accepted per revocation SLA |
| Offline JWT access token revoked without RS state mechanism | Test actual behavior and defined acceptance window |
| Authentication/authorization error logs | Contain no raw API keys, access tokens, or refresh tokens |

### 13.3. HTTP 401, 403, and 429

| Code | Typical situation |
|---|---|
| **401 Unauthorized** | Missing or invalid credential when endpoint requires auth; for OAuth bearer, include protocol-appropriate challenge/error |
| **403 Forbidden** | Caller is authenticated yet lacks action/resource permissions or scope per policy |
| **429 Too Many Requests** | Exceeded quota/rate limit; quota is an operational constraint separate from proving permissions |

Exact error codes depend on protocol and API contract. Never let error messages expose key secrets, raw tokens, or unauthorized resource details.

## 14. Self-check scenarios

**Scenario 1.** A company embeds `X-API-Key` inside a JavaScript SPA because every website visitor needs to view data. The key permits reading internal reports across the whole company. Is this fine?

**Answer:** No. Secret keys in a SPA can be extracted; anyone obtaining it can exercise the company-wide permissions. Route sensitive calls through a backend/BFF or use appropriate per-user authorization, while restricting resource permissions.

**Scenario 2.** A system receives an opaque OAuth access token. Seeing no JWT header and payload, can we conclude the token is fake?

**Answer:** No. OAuth access tokens do not have to be JWTs. The resource server must verify the token per its issuer contract, e.g., using token introspection.

**Scenario 3.** A backend uses `client_credentials` and receives an access token with `sub` representing a service account. Can this be treated as a logged-in user token?

**Answer:** No. These are permissions of the client/service principal per that flow. The API must apply service-account policies and never infer end-user rights.

**Scenario 4.** An API key has scopes, expiry, and daily rotation. Does that make it an OAuth access token?

**Answer:** Not necessarily. Providers can implement those features themselves for API keys. Look at the issuance mechanism, protocol, principal, audience/resource, verification, and permission contract.

**Scenario 5.** A JWT has a valid signature, `scope=orders:read`, yet audience is `https://payments.example.com`. May Orders API accept it because of the read-orders scope?

**Answer:** No. The token was not issued for Orders API; audience must match before evaluating any further conditions.

**Scenario 6.** An API provider revokes a leaked API key. Why must logs and data scope still be inspected?

**Answer:** Revocation blocks subsequent usage within the system's enforcement window, but cannot undo data already accessed earlier. You must investigate abuse scope, request outcomes, affected keys/resources, and the root cause of the leak.

**Scenario 7.** A user was removed from a project, yet their access token remains unexpired. The API only checks `scope=documents:read`. Is the token mechanism sufficient?

**Answer:** Not sufficient. The API must check document membership/ownership/policy at the consistency level required by the system. An unexpired token does not guarantee business permissions have not changed.

## 15. Takeaways when evaluating a credential

To decide whether a string used in an API is an API key or a specific token type, follow six questions:

1. **Who issues it?** API provider, Authorization Server, or OpenID Provider?
2. **Who is authenticated or represented?** Project, application, service account, user, or delegated actor?
3. **Where is it used?** Provider API, resource server with defined audience, OIDC client, or token endpoint?
4. **What is it used for?** Identifying a client, calling APIs per scope, proving login result, or renewing access?
5. **How is it verified?** Key registry/secret verifier, JWT signature/claims, opaque introspection, or contract mechanism?
6. **What are its lifecycle and risks?** Expiry, rotation, revocation, storage, logging, replay, and resource/action permission boundaries?

**An API key is typically a credential tied to a client/project and API provider permissions; an OAuth access token is a credential for accessing resource servers within Authorization Server-granted boundaries; an ID token serves clients verifying logins; a refresh token requests new tokens.** All require proper lifecycle protection, and **none replaces authorization decisions on specific resources, actions, and tenants**.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, access tokens, refresh tokens, and client credentials.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): passing access tokens via headers, bearer token errors.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, issuer, audience, and validation rules.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): claims and typing of JWT access tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque access token status.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): verifying JWTs for right issuer/audience/algorithm.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting access tokens, refresh tokens, and OAuth flows.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained OAuth tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound access tokens.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): storing, distributing, rotating, and protecting secrets.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): protecting specific resources against valid requests.
