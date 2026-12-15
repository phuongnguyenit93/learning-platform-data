# Conditions for Issuing a Token

A user has just entered the correct password. Should the system immediately issue an access token with administrative privileges for every API? **No.** Successful authentication only answers part of the identity question. To issue a token securely, the **Authorization Server** also needs to know which client the request came from, which grant types the client is allowed to use, what subject or delegation has been verified, which resource the token is issued for, what scopes it carries, how long it lives, and what security constraints apply.

This lesson belongs to the **Token issuance** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The focus is on the **pre-issuance conditions** for access tokens, refresh tokens, and OIDC ID tokens across common OAuth 2.0/OpenID Connect (OIDC) flows, while connecting to JWT/opaque formats, claims, scope, audience, storage, revocation, and protection against token theft or replay.

After this lesson, you will be able to break a token issuance request down into verification steps, distinguish the conditions of Authorization Code + PKCE, Client Credentials, and Refresh Token grants, design a least-privilege issuance policy, and identify situations where the system must **deny or narrow privileges**.

## 1. Token Issuance Is a Conditional Trust Decision

**Token issuance** is the act of an Authorization Server creating and delivering a policy-compliant, valid credential to a client. The holder of the token can then perform actions within the boundaries accepted by the relying party. With a **bearer access token**, stealing the raw token string alone can be enough to reuse it during its validity period if no sender-constraining mechanism is in place.

An issuance policy can be summarized by the following expression:

~~~text
Issue token IF
    request is valid per the protocol
    AND client is identified and allowed to use the grant
    AND grant proof is verified, valid, and bound to the right client
    AND subject/delegation is sufficiently trusted per the flow requirements
    AND requested scope/resource falls within permitted privileges
    AND audience, lifetime, and token type constraints are satisfied
    AND keys, issuer, and security controls remain trustworthy
ELSE deny or require additional conditions
~~~

This is a **mental model**, not a standard formula to apply verbatim in every implementation. The final decision also depends on the grant type, client type, profile, risk policy, user consent when required, and the current state of the account/authorization.

**Not every token issuance involves a user logging in.** For example, with the **Client Credentials grant**, a token is issued based on the application/service's own permissions and does not represent a user login session. With the **Refresh Token grant**, the server validates a previously established credential and authorization without requiring a password entry by default on every refresh.

### Components and Responsibilities

| Component | Role in Token Issuance |
|---|---|
| **Client** | Registers with the Authorization Server, selects an allowed flow, sends authorization/token exchange requests, and protects its own credentials |
| **Resource Owner / End User** | When the flow involves a user: authenticates and authorizes access per policy, and may confirm consent |
| **Authorization Server (AS)** | Verifies the client, grant, subject, granted permissions, and resource; issues and manages the token lifecycle |
| **Resource Server (RS)** | Validates the access token upon receipt, verifies audience/scope, and enforces permissions on resources; does not trust a token merely because the client claims a user logged in |
| **Trust/key infrastructure** | Protects signing keys, public keys/JWKS, secrets, state storage systems, and issuer metadata |

Distinguish clearly between **issuance** and **token usage**: the AS is responsible for issuing only appropriate privileges; the RS must still evaluate actual authorization for a specific API and resource. A properly issued access token does not mean the caller can read every order or operate across every tenant.

## 2. Determine the Token Type and Flow Before Setting Conditions

There is no single issuance condition for all tokens. You must identify the **grant** and the **purpose of the token**:

| Flow or Operation | Primary Evidence to Check | Possible Issued Output | Pitfalls to Avoid |
|---|---|---|---|
| **Authorization Code + PKCE** | Authorization code matching the client and redirect URI, PKCE verifier, login/authorization state | Access token; refresh token when policy permits; ID token if using an appropriate OIDC flow | Accepting a reused code, mismatched verifier, or code belonging to another client |
| **Client Credentials** | Identity and authentication of an appropriate confidential client, client permissions for the API/scope | Access token representing the client/service's permissions | Assuming an end user is present or granting permissions on behalf of all users |
| **Refresh Token grant** | Valid refresh token bound to the client, not revoked/improperly reused, original grant still allowed | New access token; possibly a new refresh token per rotation policy | Escalating scope/audience beyond the original grant; continuing issuance when the refresh token is revoked |
| **Token Exchange when deployed** | Exchange permission, trusted subject token/actor token, target recipient, and delegation rights | New token for another Resource Server per policy | Treating the input token as a license to exchange for any audience |

In OIDC, an **ID token** is proof of identity authentication intended for the **client/Relying Party** and has a different set of conditions and claims than an access token. A **refresh token** is used to request new tokens at the AS; it is not a credential sent to a Resource Server. **JWT** and **opaque** describe representation and verification methods, whereas **access/refresh/ID** describe purpose. Issuance privileges must never be inferred merely from the name or string format of a token.

## 3. Conditions of the Authorization Code Flow with PKCE

This is the common flow for applications with users, especially when separating interactive login at the Authorization Server from the client retrieving tokens from the token endpoint.

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Initiate login
    C->>AS: Authorization request + PKCE challenge
    AS->>U: Authenticate, check permissions/consent as needed
    U-->>AS: Complete required steps
    AS-->>C: Authorization code bound to client/redirect
    C->>AS: Token request + code + code_verifier
    AS->>AS: Check code, client, redirect, PKCE, granted permissions
    AS-->>C: Access token and other tokens if permitted
    C->>RS: Bearer access token
    RS->>RS: Verify token, audience, and policy
    RS-->>C: Permitted result
~~~

### 3.1. Checks Before Creating an Authorization Code

The AS must verify that the request uses a registered/accepted **response type and client**; a valid redirect URI under secure matching rules; valid scopes/resources; and that additional requirements such as PKCE, OIDC nonce, or strong authentication are met per profile and policy.

The user must be authenticated at an assurance level appropriate to the action. For sensitive access, this may require **MFA or step-up authentication**, checking authentication recency, account status, and session risk. If resource owner consent/authorization is required, the AS must properly process the approved permissions; **consent is not required by default in every session or every grant type**.

**PKCE** binds the authorization code to a temporary secret generated by the client:

- The client generates a random **code_verifier** with sufficient entropy and sends a derived **code_challenge**, typically using the **S256** method, in the authorization request.
- The client retains the code_verifier and does not include it in the authorization request.
- At the token endpoint, the client sends the code_verifier; the AS verifies that it matches the code_challenge bound to the authorization code.

As a result, **knowing only the authorization code** is typically insufficient to exchange it for a token without the verifier. PKCE mitigates code interception risks but **does not replace** redirect URI validation, client CSRF protection, TLS, client protection, or confidential client authentication when required.

### 3.2. Checks at the Token Endpoint When Exchanging the Code

An authorization code is a **short-lived, single-use** proof bound to the client and redirect URI (if present in the initial request), along with grant attributes. The AS must verify:

1. **Valid grant type:** the client is permitted to use `authorization_code`.
2. **Client binding:** the code was issued to the exact client performing the exchange. Confidential clients must be authenticated as configured; public clients must not pretend to have a confidential secret.
3. **Redirect binding:** the redirect URI matches the URI bound to the authorization code per protocol/profile requirements.
4. **PKCE:** `code_verifier` is valid and matches the stored challenge; failure must result in rejection.
5. **Code validity:** the code has not expired, has not been exchanged previously, and has not been invalidated; a reused code must not issue tokens a second time.
6. **Authorization evidence:** the grant, subject, scope/resource, and authentication conditions remain acceptable under AS policy.

Example of a **simplified token request**:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<one-time-code>&redirect_uri=https%3A%2F%2Fapp.example.org%2Fcallback&client_id=shop-web&code_verifier=<pkce-verifier>
~~~

This is only an illustrative **public client** example. In a real system, a confidential client must authenticate using its registered method; the contents of the token request, redirect URI, and PKCE support depend on the profile in use. Do not log real authorization codes, verifiers, or credentials.

### 3.3. Why "Successful Login" Alone Cannot Issue Every Token

A user may authenticate accurately, yet:

- the client is not authorized to access the requested resource;
- the client attempts to request scopes broader than those approved by the user;
- the request contains an invalid redirect URI;
- the code was issued to a different client;
- the PKCE verifier does not match;
- the user is locked or a step-up authentication step has not been satisfied;
- the session/authorization was revoked before the code exchange.

In these cases, the AS must **deny the request or require the missing conditions to be met**, rather than issuing a broad token and expecting the Resource Server to fix everything.

## 4. Issuance Conditions in the Client Credentials Grant

**Client Credentials** is intended for cases where a client accesses resources using **its own** permissions. It typically applies to backends, batch jobs, or service-to-service communication with an authenticated confidential client. This flow **does not inherently involve an end user, a login screen, or user consent**.

For example, a scheduled reporting service needs to call the Reports API:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <encoded-client-credentials>

grant_type=client_credentials&scope=reports:read
~~~

This example only illustrates client authentication using Basic; implementations may use `private_key_jwt`, mTLS, or other methods per policy. Actual client secret values must be stored in a secret manager or secure channel, never hardcoded or emitted into tracing.

Before issuing a token, the AS must verify:

1. The client is **registered, identified, and authenticated** using the proper method for the grant type.
2. The client is allowed to use **client_credentials** and remains active; its credentials have not been revoked.
3. The requested scope falls within permissions granted to the **client**, not the general permissions of a user who happens to be named in the request.
4. The resource/audience is permitted by the token issuance policy.
5. Token lifetime and binding conditions match the sensitivity of the API.

The issued access token may have a **sub** representing the client or service identity depending on the profile. The Resource Server must recognize it as a **machine principal** and apply machine-level policies. Do not treat `sub` as a logged-in user or allow reading all users' data.

Example: A client has `reports:read` permission and is issued the audience **reports-api**. Such a token does **not** have permission to call **payments-api** or approve refunds merely because it shares the same issuer. With Client Credentials, issuing a refresh token is typically **unnecessary** because the client can re-authenticate to request a new access token; specific profiles/ASs may have their own rules, but do not treat a refresh token as a default output.

## 5. Re-issuance Conditions Using the Refresh Token Grant

A **refresh token** is a longer-lived credential under policy that enables a client to request new access tokens at the Authorization Server, typically without requiring user interaction on each exchange. It is an attractive target for attackers: anyone holding a refresh token can continue requesting tokens if it has not been revoked and is not protected by additional binding mechanisms.

Example request:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh-token-value>&client_id=shop-web
~~~

This is a public client example. A confidential client must authenticate; a public client can be protected by **refresh token rotation** or sender-constraining per profile and policy requirements. Including `client_id` alone in the request is **not sufficient to authenticate a public client**.

The AS must verify at least:

- The refresh token is recognized, has not expired or been invalidated, and has a status permitting use.
- The refresh token is **bound to the correct client** and appropriate client protection mechanisms are satisfied.
- The original permission/authorization remains valid and has not changed in a way that prohibits refreshing; user/account policy still permits it.
- The requested scope does not exceed the scope granted in the original grant. If the scope is narrowed, the new access token reflects the valid scope.
- The newly requested audience/resource falls within the granted permissions and constraints; do not blindly exchange a refresh token for a token targeting an **arbitrary API**.
- If rotation is used, a valid exchange can issue a new refresh token and invalidate the old token **consistently/atomically**.

### Rotation and Reuse Detection

With **refresh token rotation**, each successful exchange can generate a new refresh token and invalidate the previous one. If the old token reappears, the AS must treat it as a suspicious indicator of leakage or a synchronization error, apply a **reuse** detection policy, and potentially revoke the entire **token family** to block the attacker from continuing to refresh.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    C->>AS: Valid RT1 + token exchange request
    AS->>AS: Check client, permissions, RT1 state
    AS->>AS: RT1 -> invalid; create AT2 + RT2
    AS-->>C: AT2 + RT2
    C->>AS: Old RT1 reused
    AS->>AS: Detect reuse and apply policy
    AS-->>C: Deny, potentially revoke entire family
~~~

The AS must handle contention between concurrent token exchange requests according to a defined policy. Simply marking a token as "used" after issuing the new token without concurrency control can allow the same refresh token to be exchanged multiple times.

**Revoking a refresh token does not automatically invalidate already-issued access tokens.** If a JWT access token is verified completely locally by the Resource Server, the token may still be accepted until its expiration time unless an additional revocation mechanism is in place. That is a trade-off of the token lifecycle.

## 6. Scope, Audience, and Granted Permissions: Issuing the Right Privileges for the Right Resource

For a token request, the AS must distinguish between:

- **Requested scope**: what permissions the client asks for.
- **Granted scope**: what the AS is actually allowed to issue based on the client, subject, consent, and policy.
- **Requested resource/audience**: where the client wants to use the token.
- **Approved resource/audience**: which APIs the AS permits the token to be used at.
- **Current business permissions**: what the Resource Server additionally checks for specific records and operations.

Suppose a system has:

| Resource Server | Audience ID | Valid Scopes |
|---|---|---|
| Orders API | orders-api | orders:read, orders:write |
| Payments API | payments-api | payments:read, payments:charge |
| Reports API | reports-api | reports:read |

Client **shop-web** requests **orders:read payments:charge** with audience **orders-api**. The AS must evaluate the request against client and user permissions. It must not assume that a scope belonging to Payments API can be used at Orders API, or that having a read scope entitles a client to add a charge scope. The AS may **narrow the granted scope** per protocol/contract rules, or deny the invalid request; the client must read the actual returned scope, and the API must perform its own verification.

**OAuth 2.0 Resource Indicators (RFC 8707)** provides the **resource** parameter for clients to indicate the intended resource when supported by the AS. This supports issuing access tokens with a restricted audience, reducing the chance of a token being misused at another API. The AS must still decide which resources are permitted; the client's request is **not proof of authorization**.

A good token for Orders API should have **aud=orders-api** and the minimal scope required for the operation, rather than a single token usable across multiple unnecessary APIs. Multi-audience tokens can be valid in certain profiles, but they expand the blast radius if a bearer token is stolen, so they should only be issued with a clear business justification and policy.

**Audience does not replace resource-level authorization.** A token with `aud=orders-api` and `scope=orders:read` still does not automatically allow reading another tenant's orders. The Resource Server must evaluate ownership, membership, roles, order status, and current permissions.

## 7. Issuance Conditions Depending on Token Format

After deciding **whether issuance is allowed**, the AS must decide **what to issue**. Each token format has different creation, signing, protection, and management requirements.

### 7.1. Self-Contained JWT Access Tokens

If the AS issues a JWT access token, it needs a trusted signing key, an allowed algorithm, and an appropriate claims profile. An illustrative payload following the direction of the **JWT access token profile (RFC 9068)**:

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:read",
  "iat": 1899999000,
  "exp": 1900000800,
  "jti": "example-id-847"
}
~~~

This is only illustrative JSON, **not a complete access token**. RFC 9068 specifies required claims and token headers per profile, including **iss, sub, aud, client_id, iat, exp, jti**. Applications with custom profiles must define a compatibility contract, and must never assume any arbitrary JWT is a valid access token.

**A signed token is not encrypted by default.** Compact JWS payloads are usually readable via Base64url decoding, so do not put passwords, refresh tokens, private keys, account numbers, or unnecessary sensitive data into claims. Roles/entitlements inside a JWT can also become **stale** when user permissions change.

If a signing key or issuer is suspected of compromise, the AS must stop issuing tokens from the unsafe source and coordinate so that **Resource Servers stop trusting the affected key/issuer**, even if JWKS is still cached. Simply rotating keys without blocking the old key at verifiers is not enough to resolve private key exposure.

### 7.2. Opaque Access Tokens

The AS can generate an **unpredictable random string using a CSPRNG**, mapping it to token state or an equivalent centralized verification mechanism. It must have sufficiently high entropy to resist guessing, and be bound to the client, subject, scope, audience, lifetime, and revocation status by design.

Resource Servers typically verify opaque tokens via **OAuth 2.0 Token Introspection (RFC 7662)**. The AS must protect the introspection endpoint, authenticate/authorize calling Resource Servers, and return only necessary metadata. An **active=true** response only establishes token status from the authoritative source; the API must still check audience, scope, and resource permissions. Introspection caching can delay the effect of revocation.

Opaque tokens limit direct exposure of claims via the token string, but **do not make a bearer token safe against theft and replay**. Every place holding the token must protect it as a credential.

### 7.3. Refresh Tokens

The AS only issues a refresh token if **the client/flow/policy permits it**, with stateful lifecycle management and an appropriate revocation mechanism. Refresh tokens are not intended for business APIs; they are only used at the AS token exchange endpoint. For public clients, protecting refresh tokens with rotation or sender-constraining is an important mechanism in modern OAuth security guidance.

Longer-lived tokens mean losing a token can create prolonged risk. The AS must consider absolute lifetime, inactivity expiration, client binding, reuse detection, revocability, and re-login experience. Do not issue a refresh token just to "populate all fields" in the response.

### 7.4. OIDC ID Tokens

In an appropriate OIDC flow, the AS/OpenID Provider can issue an ID token to the client. **An ID token proves identity authentication results for the client**, and has no authority to replace an access token at a Resource Server. It typically contains required claims such as **iss, sub, aud, exp, iat** per OIDC, with conditional additions like **nonce** and **auth_time** depending on the flow/requirements.

The audience of an ID token must target the **client ID**, whereas the audience of an access token targets the API. Mixing these two purposes increases the risk of token substitution.

## 8. Lifetime, Sender Constraints, and Session Decisions

A token may be issued with the right permissions and still be unsafe if it lives too long or is stored improperly. The AS must determine:

| Attribute | Pre-Issuance Question |
|---|---|
| **exp / expires_in** | How long should the access token live based on risk level, client type, and revocation capability? |
| **iat / nbf** | Are creation/activation timestamps set properly, with bounded clock skew? |
| **jti or token handle** | Is an identifier needed for auditing/revocation; is the ID sufficiently unique per profile? |
| **Client binding** | Which client is the token/grant issued to, and can it be exchanged across different clients by mistake? |
| **Audience and scope** | Is it issued for the right Resource Server with least privilege and restricted from expansion during refresh/token exchange? |
| **Sender-constraining** | Are DPoP or mTLS required, and can both the client and Resource Server verify the proof? |
| **Revocation** | Who can revoke it, what latency is acceptable, and how are token verification caches handled? |
| **Account/consent state** | Should locked accounts, logouts, or withdrawn authorizations prevent new token issuance? |

**Short-lived access tokens** reduce the window of exposure when a bearer token is leaked, but do not eliminate stolen-token usage while it remains valid. **Refresh token rotation**, secure storage, and sender-constraining (where applicable) address distinct threats.

Do not place tokens in URLs, logs, exceptions, analytics, or storage easily accessed by uncontrolled XSS. For browser applications, a **BFF** architecture and cookies with **HttpOnly, Secure, SameSite** attributes can reduce token exposure to JavaScript where appropriate; corresponding CSRF and XSS protections must be designed. For mobile and backend applications, use secure storage/secret managers per platform capabilities.

**Access token lifetime does not equal user session lifetime.** A session may outlive an access token and be used to request new tokens if policy allows; conversely, logging out or locking a session does not automatically invalidate all already-issued JWT access tokens if Resource Servers only check signatures and `exp`.

## 9. Principles for Enforcing Policy Before Returning a Token

The Authorization Server should have a clear decision path that enforces **deny by default** when essential evidence is missing:

~~~mermaid
flowchart TD
    A["Receive token request"] --> B{"Request and grant type valid?"}
    B -->|No| X["Deny"]
    B -->|Yes| C{"Client valid and permitted?"}
    C -->|No| X
    C -->|Yes| D{"Grant / code / refresh / client proof valid?"}
    D -->|No| X
    D -->|Yes| E{"Subject, consent, and policy still allow?"}
    E -->|No| X
    E -->|Yes| F{"Scope and resource approved?"}
    F -->|No| X
    F -->|Yes| G["Select token type, audience, TTL, key, and binding"]
    G --> H{"Can issue safely and persist state consistently?"}
    H -->|No| X
    H -->|Yes| I["Create and return token over secure channel"]
~~~

Conceptual pseudocode:

~~~text
issueToken(request):
    requireHTTPSAndSupportedRequestFormat(request)
    client = identifyClient(request)
    assertGrantAllowed(client, request.grant_type)

    grant = validateProofForGrantType(
        client, request.grant_type, request.credentials
    )
    assertGrantBoundToClientAndNotReplayed(grant, client)

    subject = resolveSubjectAccordingToGrant(grant)
    assertAccountAndAuthorizationPolicy(subject, grant, client)

    approvedScope = evaluateRequestedScopes(
        client, subject, grant, request.scope
    )
    approvedResource = evaluateRequestedResource(
        client, subject, grant, request.resource
    )
    if noPermittedGrant(approvedScope, approvedResource):
        deny()

    tokenPolicy = chooseTokenTypeLifetimeAndProtection(
        client, subject, approvedScope, approvedResource
    )
    assertIssuerKeyAndStorageAreTrusted(tokenPolicy)
    result = atomicallyConsumeGrantAndCreateTokenState(
        grant, tokenPolicy
    )
    return sendTokenResponseOverTLS(result)
~~~

The code above is **not a directly usable OAuth implementation**. It simply illustrates the required checks. Depending on the flow, certain conditions vary: Client Credentials has no user consent; Refresh Token grant must focus on state/rotation; Authorization Code must prove PKCE and single-use code. Checks and consumption of codes/refresh tokens must be performed **consistently under concurrent load** to avoid issuing multiple tokens from single-use evidence.

In real applications, use a maintained OAuth/OIDC Authorization Server/framework configured according to standards/profiles; do not roll your own tokens by concatenating JSON with Base64url or writing custom signature algorithms. Issuance must have auditing and clear policies for pre-issuance failures.

## 10. When Denying Issuance: Do Not Turn Errors Into Privileges

Situations requiring specific handling:

| Request / Evidence | Violated Condition | Expected Behavior |
|---|---|---|
| Authorization code already exchanged once | Code replay | Do not issue a new token; investigate/revoke related tokens if needed |
| Valid code but wrong PKCE verifier | Fails to prove code redeemer possesses the verifier | Deny |
| Code issued to client A, exchanged by client B | Wrong client binding | Deny |
| Redirect URI does not match URI bound to code | Wrong redirect binding | Deny |
| Client not permitted to use `client_credentials` | Grant type not allowed | Deny |
| Client credentials revoked | Client no longer trusted | Deny |
| Scope requested exceeds grant or policy | Privilege not approved | Deny or issue narrowed scope per protocol/policy |
| Target resource is Payments but client only has Orders permission | Audience not approved | Deny/do not issue token for Payments |
| Refresh token invalidated | No longer in valid state | Deny |
| Old refresh token reused after rotation | Indicator of replay or sync error | Deny and apply reuse/token family detection policy |
| User locked or permissions withdrawn | Original authorization no longer accepted | Do not issue tokens representing revoked permissions |
| Signing key/issuer suspected of compromise | Root of trust unsafe | Stop issuing from affected source; handle incident |

At the OAuth 2.0 token endpoint, errors can be represented by codes such as **invalid_grant**, **invalid_client**, **invalid_scope**, **unauthorized_client**, and **unsupported_grant_type**, depending on the cause per standard and profile. Do not return stack traces, client secrets, real tokens, or sensitive metadata in error messages.

Example of a simple error response:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
~~~

**Not all errors use HTTP 400.** For example, failed client authentication has specific HTTP/challenge rules depending on the authentication method. Avoid using a single error example to infer rules for the entire token endpoint.

## 11. Issuance Results and Post-Issuance Responsibilities

When all conditions are satisfied, the AS issues a **token with the actually granted scope and audience**, usually accompanied by necessary metadata:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<opaque-or-JWT-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

The response is illustrative. Depending on the grant and profile, the AS may additionally issue **refresh_token** or **id_token** when conditions are met; not every response includes them. **expires_in=900** is only an example of a 15-minute lifetime, not a mandatory standard value.

At issuance time, the AS should record a **secure audit trail**: issuer, client, grant type, appropriate subject identifier, granted audience/scope, policy/key version, timestamp, and issuance/denial reason code. Do not log raw access tokens, refresh tokens, authorization codes, `code_verifier`, private keys, or passwords.

After receiving an access token, the Resource Server must still:

- Verify the issuer, signature/JWKS if using JWT, or introspection if using an opaque token.
- Check the correct **audience**, token type, expiration, and scope of permissions.
- Enforce policies for **specific resources** such as tenant, ownership, and business state.
- Reject revoked tokens by design and not blindly trust stale caches during a security incident.

**A validly issued token can still be rejected at usage time**: resource permissions may have changed, scope may be insufficient for the endpoint, the token may have the wrong audience, or the Resource Server may have received a key/issuer revocation command.

## 12. Design Exercise: Shopping App and Internal Services

Suppose there are three components:

| Component | Permitted Privileges | Appropriate Client/Flow Type |
|---|---|---|
| Shopping web app | Call Orders API, read user's orders | Authorization Code + PKCE, audience `orders-api` |
| Report aggregation service | Read Reports API under service permissions | Client Credentials, audience `reports-api` |
| Refund job | Call Payments API under internal policy | Client Credentials/service identity, audience `payments-api` |

**Scenario A – user logs in successfully but requests refund permission:** the web client is only registered for `orders:read` and is not allowed `payments:charge`; the AS must deny or only issue permitted privileges. Do not add permissions merely because the user is authenticated.

**Scenario B – Authorization Code is intercepted on the redirect path:** the attacker has the code but lacks the **code_verifier**. The token endpoint must reject the exchange due to PKCE mismatch while also verifying client and redirect bindings.

**Scenario C – reporting service uses a Reports API access token to call Payments API:** Payments API must reject it due to audience mismatch; the service must request a separate token if policy permits.

**Scenario D – refresh token has been revoked, but an old JWT access token is still unexpired:** the AS refuses to issue new access tokens; the Resource Server may still accept the old token until `exp` unless immediate revocation is implemented. The design must explicitly define acceptable latency.

**Scenario E – user is removed from a tenant:** the AS can block new tokens or narrow privileges; the Resource Server still needs to check current membership for sensitive actions, as previously issued JWTs may contain stale permissions.

## 13. Checklist Before Enabling a Token Issuance Path

1. **Flow:** Is this `authorization_code`, `client_credentials`, `refresh_token`, or another supported flow? Is the client permitted to use it?
2. **Client:** Is the client identified and authenticated appropriately for its type? Is a public client being confused with a confidential client?
3. **Proof:** Is the authorization code unexpired, single-use, and bound to the right client/redirect/PKCE? Is the refresh token still valid and not replayed?
4. **User:** Does the flow involve a user? Are authentication, recency, MFA, and account status met when required by policy?
5. **Authorization:** Is there valid consent/delegation when needed, have granted permissions not been withdrawn, and is the client staying within bounds?
6. **Scope:** Is the granted scope as minimal as possible without exceeding the original grant or client permissions?
7. **Resource/Audience:** Which API is the token for? Does the AS have authority to issue for that API?
8. **Format:** JWT or opaque? Are claims/keys/introspection defined according to the profile?
9. **Lifetime:** Are TTL, refresh, expiration, clock skew, and logout/revocation policies clear?
10. **Credential protection:** Do the client/AS/Resource Server prevent leaks, token logging, token replay, and grant reuse?
11. **Consistency:** Are code exchange and refresh token rotation handled atomically to resist two concurrent requests?
12. **Observability:** Can issuance/denial decisions be audited via secret-free logs, metrics, and audit trails?
13. **Testing:** Are there negative tests for wrong client, wrong grant, missing PKCE, wrong audience/scope, refresh reuse, and revoked keys?

A complete system must test **both the issuance side and the consumption side**. Do not judge security solely by whether the token endpoint returns well-formed JSON.

## 14. Self-Check Knowledge Questions

**1. Is successful user authentication sufficient to issue an access token for every API?** No. The AS must also check the client, grant, scope, resource/audience, granted permissions, and security conditions.

**2. What risk does Authorization Code + PKCE control?** The code is bound to a verifier held by the client, helping prevent someone who only possesses the authorization code from exchanging it for a token; client, redirect, single-use code, and other conditions must still be verified.

**3. Does Client Credentials require user login?** Not by default. The client authenticates and receives a token according to the service/client's own permissions.

**4. Can a valid refresh token be used to request scopes broader than the original grant?** No. The AS must restrict scopes to the original and currently active authorization and policy.

**5. Once the AS issues a JWT access token, can the Resource Server skip checking `aud` and `scope`?** No. The Resource Server must verify that the token is intended for it and has sufficient permissions for the action/resource.

**6. Does revoking a refresh token immediately invalidate old JWT access tokens?** Not by default. Self-contained JWT access tokens may still be accepted until `exp` unless an additional revocation mechanism is implemented.

**7. Are opaque tokens inherently immune to theft?** No. An active opaque bearer token can still be used by someone else; secure storage, HTTPS, short TTL, and replay mitigation mechanisms are required where appropriate.

**8. Why must issuing a new refresh token be paired with invalidating the old token?** To avoid having multiple valid token branches from the same credential and to improve reuse/leak detection.

**Key takeaway:** **Token issuance is not an automatic reflex after login or receiving a syntactically valid request.** The Authorization Server should only issue a token after verifying **client, grant, subject/delegation, scope, audience, lifetime, and trust state** appropriate for the flow. Issued tokens must have least privilege, be protected, and have a revocation mechanism; the Resource Server continues to verify tokens and evaluate permissions on each resource at usage time.
