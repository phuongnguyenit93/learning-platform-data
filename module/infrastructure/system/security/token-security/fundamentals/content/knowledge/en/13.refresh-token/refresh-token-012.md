# Do Not Use Refresh Tokens to Call Resource APIs

Suppose an e-commerce app stores two values: an **access token** and a **refresh token**. When the access token expires, a developer swaps it for the refresh token in the **Authorization: Bearer** header and calls the Orders API again. This practice **misuses token purpose and violates trust boundaries**: a refresh token is a credential for the client to request a new access token from the **Authorization Server**, not a credential to call a **Resource Server**.

This mistake is worse than a failed request. Refresh tokens normally have longer validity to sustain access than access tokens. Sending one to business APIs means gateways, proxies, and unaware components can receive copies of a long-lived credential. If a Resource Server mistakenly accepts a refresh token as an access token, the system can suffer a **token-type confusion/token substitution** vulnerability, bypassing scope, audience, and refresh-lifecycle controls.

This lesson belongs to the **Refresh token** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It clarifies differences among access tokens, refresh tokens, JWTs, opaque tokens, and OIDC ID tokens; checking claims, audience, scope, revocation state, and storage; and measures to reduce credential theft or replay.

After this lesson, you will know **which token goes to which endpoint**, how to design clients that refresh tokens properly, how to configure Resource Servers to accept only appropriate access tokens, how to handle errors safely, and how to test that refresh tokens cannot be used as API keys.

## 1. Fundamental rule: Two credentials, two destinations

In OAuth 2.0, components have separated responsibilities:

| Component | What it receives | What it does |
|---|---|---|
| **Client** | Access token and possibly refresh token issued by Authorization Server | Uses access token to call APIs; when needed, uses refresh token to request a new access token |
| **Authorization Server (AS)** | Authorization requests, code exchanges, refresh tokens, client credentials per flow | Validates grant/client and decides whether to issue new tokens |
| **Resource Server (RS)** | **Access token** intended for the protected API | Validates access token and decides permissions on resources |
| **OpenID Connect client/Relying Party** | May receive an **ID token** per OIDC | Verifies login outcome; never turns an ID token into an access token |

Remember this key pair:

~~~text
Client -- access token --> Resource Server / API
Client -- refresh token --> Authorization Server / token endpoint
~~~

A refresh token is **not a backup access token**. When an access token is no longer valid, the client must refresh through the Authorization Server or restart an appropriate authorization flow, never swap credential types inside an API request.

### Purpose, format, and usage method are not the same thing

- **Access token** describes *purpose*: accessing protected resources. An access token can be a **JWT** or an **opaque token**.
- **Refresh token** describes *purpose*: requesting new tokens from the Authorization Server. Clients need not understand its internal structure; it is typically handled as an opaque secret.
- **Bearer** describes *how a credential is used*: whoever holds a bearer token can use it within its valid scope and lifetime, absent sender-constraining or extra restrictions.
- **JWT/JWS/JWE** describes *format and protection layer*: signed JWTs have readable payloads while JWEs encrypt them; **JWT structure does not allow inferring intended purpose**.
- **OIDC ID token** is identity authentication evidence intended for the client, not a substitute for an access token at a Resource Server.

A refresh token that happens to be formatted as a JWT must still be used only at the **token endpoint**. An opaque access token is still used at the **Resource Server**. Never decide where to send a token based on whether the string contains two dots or looks like random characters.

## 2. Proper flow: Refresh at Authorization Server, then use the new access token

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant AS as Authorization Server
    participant API as Orders API / Resource Server
    U->>C: Use application
    C->>AS: Appropriate authorization flow
    AS-->>C: Access token AT1, possibly Refresh token RT1
    C->>API: Bearer AT1
    API->>API: Validate AT1 + resource policy
    API-->>C: Authorized data
    Note over C: AT1 expires or needs renewal
    C->>AS: POST /token, grant_type=refresh_token, RT1
    AS->>AS: Validate RT1, client, grant, scope, state
    AS-->>C: Access token AT2 and possibly RT2
    C->>API: Bearer AT2
    API->>API: Validate AT2 + resource policy
    API-->>C: Authorized result
~~~

The flow above assumes the Authorization Server **issued a valid refresh token** to the client. Not every flow and client type receives a refresh token.

### Proper request to a Resource Server

~~~http
GET /orders/ord-17 HTTP/1.1
Host: orders.example.org
Authorization: Bearer <access-token-for-orders-api>
~~~

The Resource Server accepts only tokens designed for it. With JWT access tokens, the API verifies signature and claims per profile; with opaque access tokens, it checks via an introspection source or trusted configured mechanism. Only then does the API evaluate scopes and permissions on the specific order.

### Proper request to the token endpoint to refresh

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh-token-value>&client_id=shop-public-client
~~~

This example illustrates a **public client** only. A **confidential client** must authenticate to the token endpoint via its registered method; declaring `client_id` alone is not proof of client authentication. Mechanisms such as refresh token rotation or sender-constraining may be required depending on client type and security profile.

The Authorization Server verifies that the refresh token is valid, matches the client and grant, whether permitted rights changed, and whether reuse signs exist before it may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<new-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read",
  "refresh_token": "<new-refresh-token-if-rotated>"
}
~~~

This is an illustrative response. **A new refresh token is not necessarily issued on every refresh**; when rotation applies, the client must safely replace the old token. `expires_in=900` is an illustrative access token lifetime in seconds, not a universal standard or the refresh token's lifetime.

### Wrong request to avoid

~~~http
GET /orders/ord-17 HTTP/1.1
Host: orders.example.org
Authorization: Bearer <refresh-token-value>
~~~

A proper Resource Server must **reject** this. This bad request also leaks the refresh token to a recipient that has no need to hold it. Never "fix" this by having Orders API forward the refresh token to the Authorization Server on the client's behalf; that scatters credential-holding privileges and breaks boundary design. If the app needs a **Backend for Frontend (BFF)** architecture, the BFF is specifically designed and hardened to hold tokens—not every business API acting as an impromptu token broker.

## 3. Why is sending refresh tokens to APIs dangerous?

### 3.1. Exposing a secret capable of requesting new tokens

Access tokens typically have relatively short lifetimes. Refresh tokens can live longer because their goal is maintaining authorization between access token issuances. If an attacker captures a refresh token, they can attempt to exchange it for new access tokens via the Authorization Server while valid, unless client binding or sender-constraining stops them.

Sending refresh tokens to Resource Servers multiplies the places that see them:

- **API gateways and reverse proxies** receive headers or may log requests.
- **APM, tracing, and crash reports** may capture HTTP payloads if unredacted.
- **Resource Servers, middleware, and forwarding services** may buffer credentials in memory or telemetry.
- **Operations staff, analytics systems, and support tools** may see copies due to log misconfigurations.

With a refresh token, damage can outlast an expired access token because the exposed credential can be used to **sustain** access. Never hand that secret to components that only need to validate access tokens.

### 3.2. Confusing token-issuance rights with resource-access rights

A refresh token is evidence for the Authorization Server to consider **issuing a new token**. It does not by itself prove:

- The token holder may read all orders.
- The token has a valid audience for **`orders-api`**.
- The token carries the necessary **`orders:read`** scope.
- The token represents a user with current tenant membership.
- The Resource Server is permitted to accept that credential type.

The right to refresh and the right to act on resources are **two distinct decisions**. The Authorization Server evaluates refresh grants; the Resource Server evaluates access tokens and business policies.

### 3.3. Token-type confusion: Mistaking a refresh token for an access token

If an Authorization Server uses the same signing infrastructure or JWT format for multiple token types, a validator checking only **valid signature + valid `iss` + unexpired** can mistakenly accept a refresh token. This is a **token substitution** flaw: a credential minted for purpose A is accepted in context B.

Risk is especially severe when a Resource Server:

1. Accepts any JWT from an issuer without checking **token type/profile** and **audience**.
2. Base64url-decodes and trusts unverified **`sub`**, **`roles`**, or **`scope`** claims.
3. Treats a structured string or self-asserted claim as a valid access token.
4. Lets a JWT refresh token lacking the API's audience pass because it has the "same signature."
5. Shares key stores and validation rules across distinct token purposes without reliable differentiation.

**A valid signature does not mean valid purpose.** Resource Servers must enforce a ruleset dedicated to **access tokens**, independent of the ruleset the Authorization Server uses to validate refresh tokens.

## 4. Resource Servers must identify access tokens properly

An API using OAuth Bearer access tokens must build its validation pipeline with server-side **trust configuration**, never letting the request dictate the trusted source. Typical conditions:

| Condition | JWT access token | Opaque access token |
|---|---|---|
| **Trusted source** | Issuer in allowlist, keys/JWKS bound to exact issuer | Configured issuer introspection endpoint or state source |
| **Valid proof** | Signature/MAC with allowed algorithm and key | Protected introspection reporting token still active |
| **Token type** | Access token JWT matching profile, not ID/refresh token | Source verifies handle binding is an access token, not a refresh token |
| **Audience** | **`aud`** contains expected Resource Server per contract | Evidence binding token to the API from introspection or equivalent |
| **Time** | **`exp`**, **`nbf`** (if any), profile rules | Active status, lifetime, and metadata freshness per contract |
| **Granted rights** | Verified scope/entitlements | Scope/entitlements from trusted introspection source |
| **Object permissions** | Current membership, ownership, role, resource state | Same business conditions |

With **JWT Profile for OAuth 2.0 Access Tokens (RFC 9068)**, the profile specifies JOSE **`typ`** (such as **`at+jwt`**) and required claims including **`iss, sub, aud, exp, iat, jti, client_id`**. If a system adopts that profile, the Resource Server must enforce all appropriate checks—not just compare the **`typ`** string. A JWT refresh token declaring **`typ=at+jwt`** without being properly signed/validated as an access token never becomes a valid access token.

With **opaque tokens**, the fact that a string is "unreadable" provides no proof it is an access token. The API must rely on a trusted source confirming **exact type and context**.

### Introspection `active=true` is not enough

Suppose a Resource Server receives:

~~~json
{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1900000800
}
~~~

This is illustrative metadata from **OAuth 2.0 Token Introspection (RFC 7662)**. **`active`** is the core field; other fields depend on Authorization Server policy. The Resource Server needs a **validation contract** to know this is a **valid access token for this API**. Never treat **`active=true`** as permission to proceed if the introspection endpoint can also report **`active=true`** for **refresh tokens** without clearly distinguishing token type.

The **`token_type_hint=access_token`** parameter in an introspection request is only a **lookup hint** for the server; a caller supplying that value does not prove the token is an access token. Similarly, a **`token_type=Bearer`** field indicates bearer usage style per contract, **not a substitute for purpose/access-token profile validation**.

If introspection lacks sufficient information to distinguish token type or prove audience, the Resource Server must use an agreed-upon safe binding mechanism with the issuer, or **reject**. Never default to allowing simply because HTTP status was **200 OK** or **`active=true`**.

### Issuer and audience are distinct boundaries

One issuer can mint tokens for multiple APIs. An access token from the right issuer with **`aud=payments-api`** is unusable at **`orders-api`**. Refresh tokens do not automatically inherit "audience for every API" merely from sharing a grant. **Scope** does not replace audience either: **`orders:read`** does not prove a token was issued for the Orders API without valid recipient binding.

## 5. Workflow protecting APIs from refresh tokens

~~~mermaid
flowchart TD
    A["Resource Server receives Bearer token"] --> B{"Syntactically valid credential?"}
    B -->|No| X["401: no valid access token"]
    B -->|Yes| C["Validator configured to accept access tokens only"]
    C --> D{"Trusted source/signature or introspection?"}
    D -->|No| X
    D -->|Yes| E{"Right access token type/profile?"}
    E -->|No: refresh/ID token| X
    E -->|Yes| F{"Issuer, audience, time, and status pass?"}
    F -->|No| X
    F -->|Yes| G{"Scope sufficient for endpoint?"}
    G -->|No| Y["403: missing granted permission"]
    G -->|Yes| H{"Object/tenant permissions pass?"}
    H -->|No| Y
    H -->|Yes| I["Permit requested operation"]
~~~

Validation pseudocode at Orders API:

~~~text
getOrder(request):
    token = requireBearerToken(request)
    if token missing:
        return 401

    # This configuration must come from the server side, never from token/request.
    validation = trustedAccessTokenValidator.validate(
        token,
        trustedIssuer = "https://auth.example.org",
        expectedAudience = "orders-api",
        expectedTokenKind = "access_token",
        acceptedProfile = configuredProfile
    )
    if validation invalid:
        return 401

    principal = validation.verifiedPrincipal
    if not principal.hasExactScope("orders:read"):
        return 403

    order = loadOrderInValidatedTenant(request.orderId)
    if order missing:
        return 404

    if not currentPolicy.canReadOrder(principal, order):
        return 403

    return 200, allowedOrderFields(order)
~~~

This is **design pseudocode**, not a ready-to-use security library. For JWTs, the validator must check signature, issuer, audience, timestamps, header/profile, algorithm, and trust/key state; for opaque tokens, it must use secure introspection and a token-type distinction mechanism. Never merely read a client-asserted **`token_kind`** claim and permit.

Key implementation steps:

1. **Separate tokens at ingress:** APIs accept no refresh tokens, ID tokens, authorization codes, or client secrets as bearer access tokens.
2. **Pin keys and issuers:** JWTs must be verified with keys from a trusted source; never fetch keys from a URL inside the token.
3. **Check audience:** APIs accept tokens meant for themselves, never tokens for other APIs.
4. **Check least privilege:** exact scope for the action, then resource/tenant policies.
5. **Fail closed:** when the verifier cannot verify a token, never fall back to decode-only or default-allow.

Not every system can separate access/refresh tokens via a single public claim. Proper architecture coordinates the **Authorization Server and Resource Server** to enforce distinct profiles, appropriate token namespaces/formats, or introspection contracts that prevent refresh tokens from being interpreted as access tokens.

## 6. Avoiding pitfalls when both access and refresh tokens are JWTs

A system might sign access tokens and refresh tokens using shared keys, issuers, or mechanisms. Sharing a signature style does not make two tokens interchangeable.

Hypothetical example (learning-only payload):

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "purpose": "refresh",
  "client_id": "shop-web",
  "exp": 1902592800
}
~~~

The **`purpose`** claim here is a **custom illustrative field**, not a standard claim automatically guaranteeing refresh token separation. If Orders API verifies only signature and **`sub`** while ignoring purpose/audience/token profile, a refresh token can pass by mistake. Signatures still prevent tampering when attackers cannot forge signatures; however, **a valid refresh token genuinely signed by the issuer itself** is dangerous against a purpose-blind validator.

**Mitigations**:

- Use an **access-token validator** accepting only structures, claims, headers, and audiences matching the API profile. For RFC 9068 standardized JWT access tokens, verify both **`typ`** and required claims.
- Keep **refresh token validation** inside the Authorization Server/token endpoint with dedicated state, client binding, lifetimes, rotation, and revocation.
- Avoid sharing one generic validator across ID tokens, access tokens, and refresh tokens without strict cross-exclusion rules.
- If tokens share an issuer/key, enforce strong **mutually exclusive** rules across token types with negative tests: every type is rejected at the other type's endpoints.
- Never let an API verify a "refresh token JWT" itself and mint a new access token. **Token issuance belongs exclusively to the Authorization Server** and must go through its flows/controls.

### Do not rely solely on `typ` or `purpose` strings

A **`typ=at+jwt`** header from an unverified token is untrusted data until cryptographically verified. Post-verification, it must still match profile and audience. Likewise, a custom **`purpose=access`** claim does not replace audience, signature verification, or Authorization Server policies. **Token-type separation must be enforced by a complete contract**, not a standalone string check.

## 7. Refresh token sent by mistake: what should APIs and clients do?

If a client accidentally sends a refresh token to a Resource Server, the goal is to **prevent misuse and minimize credential exposure impact**.

### 7.1. Resource Server

The Resource Server should:

- **Reject** the request for lacking a valid access token, typically with **401 Unauthorized** per applicable Bearer token rules.
- **Never** call the refresh endpoint on the client's behalf and never return new access tokens in place of the Authorization Server.
- **Never** include the raw refresh token in responses, logs, tracing, exceptions, analytics, or support alerts.
- Log a safe error code such as **`WRONG_TOKEN_TYPE`** (when determinable safely), request ID, and minimal telemetry; never log actual credentials.
- Consider detecting high-value credentials sent to wrong destinations so ops can assess leak risk, without exposing internal details to the caller.

Example Bearer challenge for an unacceptable token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
~~~

HTTP 401 is a standard response when credentials are invalid for an API; APIs must follow **`WWW-Authenticate`** usage per RFC 6750. If network/JWKS/introspection outages block verification, return **503** or reject per policy—never **accept tokens** just because verification failed.

### 7.2. Client

The client must fix its handling flow:

1. Store **`accessToken`** and **`refreshToken`** in two distinct logical slots; the API client reads only `accessToken`.
2. When the access token expires, call the **token endpoint** with the refresh token per granted authorization.
3. Only after refresh succeeds should API requests swap to the new access token.
4. If the Authorization Server returns a new refresh token due to **rotation**, store the replacement securely and stop using the old token.
5. If refresh fails due to revocation/expiration, delete invalid credentials and switch to an appropriate login/authorization flow.
6. Never infinitely retry API requests with a refresh token and never escalate scope/audience when refreshing.

If a refresh token may have entered logs or been sent to an untrusted endpoint, treat it as a **potential credential leak**, assess exposure scope, and revoke/re-login when needed. Fixing one line of code while keeping a potentially exposed token alive is not enough.

## 8. Safe client flow: Controlled refresh

Clients can refresh **before access token expiration** or when an API rejects an invalid access token, depending on mechanism. Distinguish **401** due to missing/invalid access token from **403** due to valid token lacking permissions.

### 8.1. Avoid using refresh tokens as a fallback inside interceptors

Wrong:

~~~text
onApi401(request):
    request.Authorization = "Bearer " + refreshToken
    retry(request)
~~~

Proper separation of responsibilities:

~~~text
onApi401(request):
    if not eligibleToRefresh(request):
        handleAuthenticationFailure()
        return

    tokens = await singleFlightRefreshAtAuthorizationServer()
    if tokens invalid:
        clearInvalidCredentials()
        requireReauthorizationWhenAppropriate()
        return

    safelyStoreNewTokens(tokens)
    retryOriginalApiRequestAtMostOnceWith(tokens.accessToken)
~~~

This is **pseudocode**, not a recommendation to automatically retry every request. Operations with side effects like payments or refunds must verify **idempotency and server state** before retrying; otherwise a successful refresh could trigger duplicate transactions.

### 8.2. Multiple requests hitting access token expiration together

Suppose a browser has three concurrent API requests detecting an expired access token. If each sends the same **RT1** to refresh while the Authorization Server uses **refresh token rotation**, one request can succeed while the other two look like reuse. That can trigger revocation of the entire token family per policy.

**Single-flight refresh** means requests wait on **one refresh task**, then all use the new access token. Across tabs, workers, or multi-instance backends, add appropriate synchronization. Never solve this by letting old refresh tokens remain infinitely reusable.

### 8.3. Do not refresh tokens when lacking permissions

| Response | Common meaning | Appropriate behavior |
|---|---|---|
| **401 invalid_token** from expired access token | No valid access token | May refresh via Authorization Server if permitted, then controlled retry |
| **403 insufficient_scope** | Access token is valid yet lacks scope | Do not loop refreshes looking for ungranted rights; handle missing permissions / re-authorize via flow |
| **403** from role, tenant, ownership | Business authorization denied | Do not exchange refresh token for access token expecting new permissions |
| **`invalid_grant`** from token endpoint | Refresh token/grant rejected | Stop using credential; prompt re-authentication/re-authorization as needed |
| Transient token endpoint network error | Unknown whether refresh processed | Controlled retry; if rotation already occurred, resending old RT may trigger reuse detection |

Not every 401 is fixable by refreshing (e.g., wrong audience/issuer, revoked token, or client sending wrong token type). Avoid infinite loops and enforce clear retry caps.

## 9. Token rotation, revocation, and risk windows

Refresh tokens may be issued with **rotation**: RT1 is used once to receive AT2 and RT2, then RT1 is invalidated. If RT1 is reused, the Authorization Server can detect suspected duplication.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant API as Orders API
    C->>AS: Valid refresh RT1
    AS->>AS: Check client/grant and consume RT1
    AS-->>C: AT2 + RT2
    C->>API: Bearer AT2
    API-->>C: Result per permissions
    C->>AS: Old RT1 reused
    AS->>AS: Detect reuse, apply policy
    AS-->>C: Reject and potentially revoke token family
~~~

Rotation and concurrency control must be **atomic**, preventing RT1 from spawning multiple valid refresh token branches. A reuse event does not inherently tell which side is the legitimate client and which is the attacker. The AS needs policies for detection, family revocation, alerting, and forcing re-login when appropriate.

### Revoking a refresh token does not invalidate all issued access tokens

Suppose the AS invalidates RT2 at 10:05 while already-issued JWT access token AT2 expires at 10:15. If the Resource Server validates only signature and expiration, AT2 may still be accepted until expiration. If the API uses **opaque access tokens** via introspection, it can see fresher state, though introspection caches still introduce latency.

Therefore distinguish:

- **Revoking refresh tokens**: stops the ability to obtain new access tokens.
- **Revoking access tokens**: stops issued credentials from working at Resource Servers, via introspection/denylist/epoch or equivalent architecture.
- **Revoking keys/issuers**: stops trusting the issuing source when signing keys or the Authorization Server are compromised.

Simply "logging out in the UI" or clearing tokens from one browser tab does not ensure copies leaked outside the system stop working. When revocation is needed, invoke the AS's mechanism—such as **OAuth 2.0 Token Revocation (RFC 7009)** per permitted authorization/flow—and manage still-valid access tokens per system policy.

## 10. Protecting refresh tokens so they never appear at Resource Servers

A good design minimizes how many components **can ever touch refresh tokens**:

| Storage/flow | Risk-reduction strategy | Key understanding |
|---|---|---|
| **Backend/confidential client** | Keep RT server-side, access-controlled secret manager/store, encryption, and log redaction | Copies in backups, tracing, and operational errors still need protection |
| **Web app with BFF** | BFF holds RT; browser mostly holds a protected session cookie | **`HttpOnly; Secure; SameSite`** cookies help keep RT out of JS, yet XSS/CSRF defenses remain necessary |
| **SPA/public client** | Limit JS-accessible tokens, prevent XSS, rotation or sender-constraining per profile | Long-lived localStorage raises impact when malicious scripts run |
| **Native/mobile** | Keychain/Keystore or appropriate secure storage, protect redirect flows and backups | Compromised devices remain a risk |
| **Authorization Server** | High-entropy reference RT, state/rotation/revocation, check client binding | Can store one-way derived token handles if architecture permits |
| **Resource Server** | Accept access tokens only; never store/issue/forward refresh tokens | Prevent logging raw Authorization headers and handle misrouted credentials |

**Never place refresh tokens inside JWT access token or ID token payloads.** Standard signed JWTs have **Base64url-decodable payloads**, so every component seeing the access token can extract an embedded refresh token. Even when encrypted with JWE, mixing two credentials with different intended recipients raises risk and complicates lifecycles.

### Places where tokens accidentally leak

- Authorization headers logged verbatim in reverse proxy access logs.
- HTTP tracing or APM capturing token endpoint request bodies.
- Error handlers shipping full requests to monitoring tools.
- Customer support tools asking users to paste real tokens for debugging.
- Clients putting tokens into URL query strings, history, or analytics.
- API client libraries reusing a single generic **`token`** variable for both access/refresh and attaching it blindly to every request.

Include **tests and redaction rules** to stop credentials from entering logs—not merely encrypting log storage. For audits, log request ID, appropriate client ID, error code, and policy version that **cannot be replayed as credentials**.

## 11. When one API calls another API, a refresh token is not the answer either

Suppose a client calls Orders API with an access token having **`aud=orders-api`**, and Orders API then needs payment info from Payments API.

Avoid:

- Using the client's refresh token as **`Bearer`** for Payments API.
- Forwarding the `orders-api` access token directly to Payments API and skipping audience checks.
- Letting every Resource Server hold refresh tokens to mint tokens for calling downstream services.

Choose an appropriate policy-backed option:

1. **Client Credentials / service identity:** Orders API acquires an access token for Payments API using its own service identity, if the task does not require acting on behalf of the user.
2. **Delegation or OAuth 2.0 Token Exchange (RFC 8693):** when acting on the user's behalf is required and infrastructure supports it, exchange verified authorization evidence per policy for a **new access token with `audience=payments-api`** and bounded scope.
3. **Explicitly designed BFF/token broker:** only an authorized component holds refresh tokens and interacts with the Authorization Server; business Resource Servers never accept refresh tokens as API credentials.

**Token Exchange is not the same as the refresh grant.** Token Exchange obtains tokens scoped to an intended audience/subject/actor per validated authorization; the refresh grant sustains an existing grant to issue new access tokens. Never pass an arbitrary token across services and rename it an access token.

## 12. End-to-end example: Shopping app and Orders API

Suppose the system has:

- Authorization Server: **`https://auth.example.org`**.
- Web app client: **`shop-web`**.
- Resource Server: **`orders-api`**.
- Access token AT1 with audience **`orders-api`**, scope **`orders:read`**, illustrative 15-minute lifetime.
- Refresh token RT1 stored strictly in an authorized client/BFF component, issued by the AS when policy permits.

| Illustrative time | Event | Proper handling |
|---|---|---|
| 09:00 | AS issues AT1 and RT1 | Store both credentials separately; never pass RT1 to API client |
| 09:06 | Client views orders | Send **AT1** to Orders API; API checks issuer, audience, scope, and permissions |
| 09:16 | AT1 expires | Client sends **RT1** to AS token endpoint |
| 09:16 | AS validates and rotates | Returns **AT2** and **RT2**; RT1 is no longer usable |
| 09:17 | Client keeps viewing orders | Sends **AT2** to Orders API; never sends RT2 |
| 09:30 | Admin revokes grant | AS rejects further refreshes; RS handles AT2 per validity/revocation policy |

These are **illustrative timestamps**, not standard TTLs or issuance schedules. Real intervals and latencies depend on issuer, Resource Server, caches, and risk policies.

### Four easily confused scenarios

**Scenario A: API returns 401 because AT1 expired.** Client never attaches RT1 to the Orders API request. Client refreshes with the AS, saves new tokens, and uses only the new access token.

**Scenario B: API returns 403 due to missing `orders:write`.** Refreshing the same grant **never creates write permissions**; the client should not loop refreshes probing permissions. Obtain appropriate authorization or deny the action.

**Scenario C: RT1 is sent to Orders API by mistake.** API must reject and not log the credential; ops evaluates RT1 exposure risk if logging pipelines or intermediaries could have copied it.

**Scenario D: RT1 is stolen after user already rotated to RT2.** Attacker attempts to use RT1; AS detects reuse and can revoke the entire token family, requiring re-authentication. Orders API does not handle that reuse: **that is the AS's responsibility**.

## 13. Test matrix: Resource Servers must never accept refresh tokens

| Test case | Expected outcome |
|---|---|
| Access token with valid issuer/audience, unexpired, sufficient scope and resource rights | **Permit** the specific action |
| Opaque refresh token sent to Orders API as Bearer | **Reject**; never use it to call token endpoint for client |
| Internal JWT-formatted refresh token signed by same issuer as access token | **Reject** for wrong profile/token type or failing access-token contract |
| JWT refresh token with valid `sub` yet missing `orders-api` audience | **Reject** |
| Validly signed OIDC ID token with `aud=shop-web` sent to API | **Reject** for wrong purpose/audience |
| Opaque token introspected `active=true` without proving it is an access token for Orders API | **Reject** or apply designed trust bindings; never Permit by default |
| JWT access token with wrong issuer or audience | **Reject** |
| Expired JWT access token | **Reject**; client may refresh via AS if allowed |
| Valid access token lacking scope | **Deny authorization**; never swap to RT |
| Access token with sufficient scope yet wrong tenant/owner | **Deny authorization** |
| Token endpoint receives revoked or expired RT | **Reject refresh grant** |
| Token endpoint receives already-used RT1 post-rotation | **Reject**, trigger reuse policy |
| Multiple concurrent refresh requests with same RT1 | Must not issue multiple valid branches against policy; client and AS handle concurrency |
| API receives RT with tracing enabled | Logs/traces **contain no raw RT** |
| Introspection/JWKS cannot verify due to outage | **Do not fail open** |
| After revoking RT, old JWT access token stays unexpired | RS outcome matches published revocation/TTL policy, never assuming instant invalidation |

Tests must verify **no protected data is returned and no side effects occur** when an API receives the wrong token type. Never check only that the endpoint returns 401; confirm credentials are not logged, forwarded, or treated as authorization proof in internal calls, background jobs, and message consumers.

### Integration-level test suggestion

In a test environment:

~~~text
Given:
  - Test Authorization Server issues AT(access) and RT(refresh)
  - Orders API accepts only access tokens with aud=orders-api

When:
  - GET /orders/ord-17 with AT -> verify resource permissions
  - GET /orders/ord-17 with RT -> rejected
  - POST /oauth2/token with valid RT -> may issue new AT
  - POST /oauth2/token with rotated RT -> rejected

Then:
  - No API request using RT returns protected data
  - No log/tracing record contains raw credentials
  - New tokens are issued solely by AS per grant/client/policy
~~~

Never use production refresh tokens in tests. Use dummy credentials in authorized environments while testing the **separate validators** of Resource Servers and Authorization Servers.

## 14. Pre-deployment checklist

1. **Right destination:** Do APIs accept only access tokens; do refresh tokens go only to the AS token endpoint?
2. **Right variables/types:** Does the client keep `accessToken` and `refreshToken` separate without a shared variable easily misattached to headers?
3. **Right profile:** Does the Resource Server verify signature or introspection along with token type, issuer, audience, and timestamps, rejecting ID/refresh tokens?
4. **Right scope:** Does the API enforce exact scope per action and resource-level permissions?
5. **Right grant:** Does the AS verify refresh token expiration, exact client, original permissions, and block arbitrary scope/audience expansion?
6. **Anti-replay:** Are refresh token rotation or sender-constraining designed per client type and profile requirements?
7. **Concurrency:** Does the client perform single-flight refresh; does the AS enforce atomic rotation?
8. **Storage:** Are refresh tokens held in the minimal safe component, avoiding JS-accessible storage when risk is unacceptable?
9. **Logging:** Do API gateways, proxies, token endpoints, APM, tracing, and exception handlers redact credentials?
10. **Errors:** Does 401 invalid access token have a separate refresh flow while 403 insufficient permission avoids infinite refreshes?
11. **Revocation:** Are refresh token revocation, access token revocation, key/issuer revocation, and cache latencies clearly distinguished?
12. **Intermediary services:** Do API-to-API calls use appropriately scoped service/delegation tokens rather than forwarding refresh tokens?
13. **Testing:** Are there negative tests directly sending RTs to APIs, testing JWT/opaque RTs, and verifying zero side effects?

## 15. Self-assessment questions

**1. When an access token expires, can the refresh token be sent to the API instead?** No. The client must present the refresh token at the Authorization Server's token endpoint to request a new access token, if the grant remains permitted.

**2. Why does sending a refresh token to a Resource Server increase risk?** Because refresh tokens can sustain issuance of new access tokens and can be leaked via gateways, logs, tracing, or APIs that have no need for that credential.

**3. If a refresh token is JWT-formatted and validly signed, can a Resource Server accept it?** No. A valid signature does not turn a refresh token into an access token. Resource Servers must verify **exact type/profile, audience, and access-token conditions**.

**4. Is introspection `active=true` enough to prove a token is an access token?** Not by default. Resource Servers need a trusted contract distinguishing token types and binding audience; they may need to reject if proof is insufficient.

**5. Can a 403 insufficient-scope error be fixed by continuously refreshing tokens?** No. Refreshing cannot elevate scopes beyond the grant; fix authorization or execute a valid flow requesting new permissions.

**6. Who handles refresh token rotation and reuse detection?** The Authorization Server. Clients must safely store replacement tokens and prevent concurrent refreshes; Resource Servers never rotate refresh tokens.

**7. Does revoking a refresh token immediately expire already-issued access tokens?** Not by default. JWT access tokens can remain valid until `exp` without extra Resource Server revocation mechanisms; opaque access tokens can also be affected by introspection caches.

**8. If Orders API needs to call Payments API on a user's behalf, should it borrow the user's refresh token?** No. Use an appropriately audience-scoped access token via AS-approved service identity/delegation or Token Exchange.

**9. When a client receives a new refresh token via rotation, what must it do?** Replace the old refresh token in secure storage; never send the new refresh token to APIs and never reuse the old token.

**Remember:** **Refresh tokens exist to obtain new access tokens at the Authorization Server; new access tokens exist to access Resource Servers.** Never put refresh tokens in Bearer headers when calling APIs, never forward them across services, and never treat a validly signed JWT as proof of valid token purpose. Clients must isolate credentials, protect refresh tokens, and handle refresh/rotation safely; Resource Servers must reject wrong token types and check issuer, audience, scope, and per-resource permissions.
