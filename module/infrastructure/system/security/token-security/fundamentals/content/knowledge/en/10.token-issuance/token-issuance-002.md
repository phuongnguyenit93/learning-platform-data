# Client Authentication Before Token Issuance

In OAuth 2.0, **client authentication** is the step where the Authorization Server (AS) verifies whether an application or service calling the token endpoint is genuinely a **registered client**, **when that client is capable of and required to authenticate**. This step is especially critical for **confidential clients** such as web backends, batch jobs, or service-to-service workloads, because tokens can grant API access under the service's identity or under permissions delegated by a user.

This lesson belongs to the **Token issuance** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The topic connects directly to the trust model and token lifecycle: Authorization Code + PKCE, OAuth 2.0/OIDC, access tokens, refresh tokens, JWT/opaque tokens, claims, scope, audience, key protection, revocation, and preventing token theft or replay.

**Clarify from the start:** client authentication is **not** user authentication, `client_id` is **not** a password, and **not every OAuth client can hold a secret to authenticate**. For **public clients**, the AS must rely on appropriate constraints such as PKCE, redirect URI validation, client registration, and grant policies; it must never pretend that a client secret embedded in JavaScript or a mobile app is confidential.

## 1. What Does the AS Want to Prove Before Issuing a Token?

Suppose the application `orders-bff` needs to exchange an authorization code for an access token to call the Orders API. The AS already knows a client is registered with ID `orders-bff`, but that does not mean any request stating `client_id=orders-bff` was sent by the real backend.

**Client authentication** answers: *"Does the caller of the token endpoint prove it is the registered client using an authentication mechanism trusted by the AS, when such a mechanism is required?"*

Related yet independent concerns include:

| Check | Question | Example |
|---|---|---|
| **Client identification** | Which client does the request claim to be? | `client_id=orders-bff` |
| **Client authentication** | Does the caller prove the right to use that client identity? | Secret, private key JWT signature, or mTLS |
| **Grant validation** | Is the authorization code/refresh token/grant valid and bound to this client? | Unused code, matching `redirect_uri` and PKCE |
| **User authentication** | Has the user been authenticated per policy? | Login/MFA at the AS |
| **Authorization decision** | What permissions are granted to the client or on behalf of the user? | `orders:read`, Orders API audience |
| **Token issuance** | Are the appropriate token type, scope, lifetime, and constraints issued? | 10-minute access token; refresh token only when policy permits |

A request can **successfully authenticate the client yet still be denied token issuance** because the code expired, the refresh token was revoked, or the scope is not permitted. Conversely, a public client can be issued tokens under a valid flow **without secret-based client authentication**.

> **Principle:** do not treat "client authenticated" as a license to issue any token; the AS must satisfy all grant, subject, audience, scope, and policy constraints before issuance.

## 2. Trust Model: Client, AS, User, and API

~~~mermaid
flowchart LR
    U["User / Resource owner"]
    B["Browser / User agent"]
    C["Client backend: orders-bff"]
    AS["Authorization Server"]
    RS["Resource Server: Orders API"]

    U -->|"Login/MFA when needed"| AS
    B -->|"Authorization request"| AS
    AS -->|"Authorization code via redirect"| B
    B -->|"Callback code"| C
    C -->|"Token request + client authentication + PKCE"| AS
    AS -->|"Verify client, code, scope, audience"| AS
    AS -->|"Access token and ID token if OIDC"| C
    C -->|"Bearer or sender-constrained access token"| RS
    RS -->|"Verify token + data permissions"| RS
~~~

With a **Backend-for-Frontend (BFF)** browser application, the backend holds credentials and tokens; the browser typically holds only an application session cookie. Secrets/private keys **must not be passed into JavaScript**. Another model is a native/public SPA application: the app may send token endpoint requests directly per AS configuration, but cannot protect a client secret embedded in its distribution bundle.

Three boundaries must be kept separate:

1. **Browser ↔ AS:** the user authenticates and may approve a grant per policy; this is not backend secret-based client authentication.
2. **Client ↔ AS token endpoint:** the AS determines the client type, authenticates if required, validates the authorization grant, and issues tokens.
3. **Client ↔ Resource Server:** the API verifies the **access token** issued specifically for that API, along with scope and resource permissions. The API should not accept the client's client secret as a substitute credential for an access token.

A client can be compromised even when the user authenticated properly. Therefore, securing the token endpoint and protecting client credentials are independent control layers from user MFA.

## 3. Client Registration Before Talking About Authentication

The AS needs **client registration** or an equivalent trusted configuration source. Example of logical metadata:

~~~json
{
  "client_id": "orders-bff",
  "client_type": "confidential",
  "allowed_grant_types": ["authorization_code", "refresh_token"],
  "redirect_uris": ["https://app.example.test/callback"],
  "token_endpoint_auth_method": "private_key_jwt",
  "registered_jwks_uri": "https://app.example.test/keys/client-jwks.json",
  "allowed_scopes": ["openid", "profile", "orders:read"],
  "allowed_audiences": ["https://orders-api.example.test"]
}
~~~

This is an **illustrative configuration model**, not JSON from a specific client registration API. Field names like `allowed_*` may be product-defined and differ from standard metadata. The value `registered_jwks_uri` must come from a trusted registration/administration process; the AS must not fetch an arbitrary key URL supplied by the assertion sender and blindly trust it.

**Minimum information the AS needs to know** depending on the method:

- Exact `client_id`, client type, allowed grants, redirect URIs, and restricted permissions/audiences.
- **Registered token endpoint authentication method**, such as `client_secret_basic`, `private_key_jwt`, or `tls_client_auth`.
- Secrets stored under an appropriate mechanism, or public keys/certificates/trust chains needed to verify credentials.
- Credential lifecycle policy, rotation, disabled/revoked status, permission limits, auditing, and rate limiting.
- Organization/tenant context if the system is multi-tenant and clients are resource-scoped.

`client_id` is typically a **public identifier** that can appear in authorization request URLs; knowing a client ID does not prove one is the client. Similarly, knowing a `kid` or JWKS path **does not** prove possession of the private key.

### Client ID and Client Credential Are Two Different Things

~~~text
client_id          -> "I am the orders-bff application"
client credential  -> "I prove I possess the secret/key/certificate
                       of orders-bff"
authorization code -> "The AS authorized a specific authorization
                       transaction; bindings still need to be checked"
access token       -> "API access privilege with audience/scope/lifetime"
~~~

Do not embed a client secret inside `client_id`, do not use `client_id` as a secret API key, and do not use an existing access token to self-authenticate a client at the token endpoint unless a protocol/profile explicitly allows a dedicated token exchange mechanism.

## 4. Confidential Clients vs. Public Clients

| Criterion | Confidential Client | Public Client |
|---|---|---|
| Environment | Backend servers, services controlled by the organization | Browser SPAs, distributed mobile/desktop apps |
| Can it keep credentials secret? | Yes, if implemented and operated properly | Cannot treat secrets embedded in code/binaries as trustworthy secrets |
| Typical client auth methods | Shared secret, private key JWT, mTLS | Usually `none` at the token endpoint |
| Key constraints when using authorization code | Client authentication **and** PKCE per policy | PKCE S256, redirect URI, code/client binding |
| Primary risks | Secret/private key leakage, service spoofing, TLS/JWKS misconfiguration | Code/token theft, XSS/malware, redirect interception |
| Can receive access tokens? | Yes, if grant and policy are valid | Yes, if grant and policy permit |
| Can receive refresh tokens? | Only when policy permits | Only when policy permits, requiring additional protection such as rotation or sender constraints |

**Public ≠ insecure and confidential ≠ automatically secure.** Their protection models differ. A public client cannot hold a global secret distributed identically to everyone who installs the app. The AS should not treat a public client sending a "client_secret" extracted from its bundle as client authentication with security value.

In OAuth 2.0, some clients have multiple components with differing abilities to hold secrets. Classification must be based on **the component performing the token request and where credentials are stored**, not merely on a label like "web app" or "mobile app".

## 5. Common Client Authentication Methods

| Method | Evidence Sent to AS | Advantages | Requirements and Risks |
|---|---|---|---|
| `client_secret_basic` | Client ID and secret in HTTP Basic header | Broad support, simple configuration | Symmetric secret must be protected; always use TLS; Basic Base64 is **not encryption** |
| `client_secret_post` | Client ID and secret in form body | Compatible with legacy systems | Secret easily leaks into body logging; use only when permitted by AS and justified |
| `client_secret_jwt` | JWT client assertion signed with shared HMAC key | Time-bounded assertion | Managing shared secret, algorithm, audience, and replay |
| `private_key_jwt` | JWT client assertion signed with client's private key | AS only needs registered public key to verify; independent key rotation | Protecting private key, verifying signature/issuer/audience/jti/time, managing JWKS |
| `tls_client_auth` | Client certificate via mutual TLS (mTLS) | Proves private key possession in the TLS channel | PKI/trust chain, cert identity, proxy/TLS termination, and rotation |
| `self_signed_tls_client_auth` | **Registered** self-signed client certificate via mTLS | Does not strictly require a public CA | Must match exact registered cert or key |
| `none` | No client credential | Suitable for public clients | **Not client authentication**; still requires grant bindings and policy |

The list above reflects common methods in OAuth 2.0/OIDC and extensions; not every AS supports all of them. **Only accept methods that are registered and configured on the AS.** A client choosing a weaker method in a request must never create an unintended "fallback" that bypasses client authentication.

When key management capabilities exist, asymmetric methods such as `private_key_jwt` or mTLS can reduce reliance on shared secrets distributed between the AS and client. Regardless of the choice, the AS still needs rate limiting, auditing, token endpoint protection, and method-specific replay prevention.

## 6. Authentication with Client Secret and HTTP Basic

A confidential backend client can be issued a sufficiently random client secret securely stored and verified by the AS. With `client_secret_basic`, the token request uses HTTP Basic over **HTTPS**.

Example authorization code exchange:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <BASE64_OF_ENCODED_CLIENT_ID_AND_SECRET>

grant_type=authorization_code&code=<AUTHORIZATION_CODE>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<ORIGINAL_CODE_VERIFIER>
~~~

Keep clearly in mind:

- HTTP Basic credentials are represented using **plain Base64**, **not secret encryption**. The token endpoint must use TLS to protect the request in transit.
- Per OAuth 2.0, `client_id` and `client_secret` are form-urlencoded per protocol rules before being concatenated into the Basic value; standards-compliant OAuth libraries should handle this detail rather than building strings manually.
- The `Authorization` header contains the secret and must be **redacted from access logs, tracing, error reports, and debug output**.
- Confidential clients should store secrets in a server-side secret store (secret manager/vault or equivalent), never committed to a repository, public file, environment variable printed to logs, or frontend bundle.
- If using `client_secret_post`, the body contains the secret and must be protected similarly. The AS should discourage passing secrets in URLs/query strings.
- Do not send two client authentication methods in the same request. For example, sending both Basic and `client_secret` in the body is invalid under the OAuth model.

A client secret only proves the right to use the client identity at the AS; it **does not prove the user gave consent or that the code/refresh token is valid**. The AS must still check grant type, scope, audience, redirect URI, PKCE, and grant state.

### Why Do Static Secrets Need a Lifecycle Policy?

If a secret leaks, an attacker can impersonate the client until the secret is revoked/replaced, though the actual blast radius also depends on grants and other bindings. For example, with `client_credentials`, a leaked secret can directly enable requesting access tokens belonging to the service's permissions.

Mitigations include issuing high-entropy secrets, separating clients per environment, least privilege, verified rotation procedures, anomaly detection, rate limiting, and immediate revocation upon suspected exposure. Do not share a single client secret across multiple services or multiple tenants without a very specific design requirement.

## 7. Client Authentication with `private_key_jwt`

With `private_key_jwt`, the client creates a **JWT client assertion** digitally signed using a **private key** held only by the client. The AS uses the **registered public key** to verify that the request comes from the client possessing the corresponding key.

This is a JWT used to **authenticate the client at the token endpoint**, **not** an access token or ID token for APIs/users.

Example JWT header:

~~~json
{
  "alg": "PS256",
  "typ": "JWT",
  "kid": "orders-bff-key-2026-11"
}
~~~

Example claims for the assertion:

~~~json
{
  "iss": "orders-bff",
  "sub": "orders-bff",
  "aud": "https://auth.example.test/oauth2/token",
  "iat": 1800000000,
  "exp": 1800000060,
  "jti": "assertion-unique-7a1c"
}
~~~

The data above is only an illustrative header/payload, **without a real signature**. In the OIDC/OAuth `private_key_jwt` profile, `iss` and `sub` identify the client, `aud` must match the audience required by the AS (typically the token endpoint), `exp` has a short lifetime, and `jti` is an assertion identifier helping prevent replay when the AS enforces single-use checks. Some profiles require or allow additional claims; clients must follow the contract with the AS.

Token request:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<AUTHORIZATION_CODE>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<VERIFIER>&client_id=orders-bff&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&client_assertion=<SIGNED_CLIENT_ASSERTION_JWT>
~~~

Here `client_assertion_type` is form-encoded for media type `application/x-www-form-urlencoded`. The request cannot succeed without a **real signed assertion** and valid grant bindings.

### How Must the AS Verify the Assertion?

1. Identify the correct client registration via allowed `client_id`/claims; do not blindly trust an unverified `iss` string.
2. Retrieve the public key **from registered metadata or a trusted source**, selecting via `kid` in a controlled manner; do not fetch any arbitrary key URL embedded inside the JWT.
3. Verify the signing algorithm is permitted (e.g., PS256 per registration) and verify the digital signature.
4. Match `iss` and `sub` against the registered client ID per profile, and `aud` against the accepted token endpoint/AS audience.
5. Check that `exp` is still valid, `iat`/`nbf` if present, clock skew, and maximum TTL per policy.
6. Prevent replay using `jti`/nonce or an equivalent anti-replay mechanism within the validity window, per profile/policy.
7. Verify client status, grant permission, scope/audience, and token request conditions before issuing tokens.

**Note:** `client_assertion` can be copied if leaked in logs; the signature protects the assertion's origin, not against replay on its own. Assertions must be short-lived, use `jti`, and be checked by the AS per policy; never write raw assertions into audit logs.

### Private Key Rotation

Rotation needs to keep both old and new keys active during a controlled transition window: the client signs with the new key, the AS already knows the corresponding public key, tests pass before cutover, and then trust in the old key is removed. `kid` assists key selection, but is not proof of trust. Private keys should reside in a secret manager/HSM or appropriate key store, with restricted signing permissions and usage auditing.

## 8. Client Authentication with Mutual TLS (mTLS)

With **mTLS client authentication**, the client and AS establish TLS where the client presents a **client certificate** and proves possession of the private key during the TLS handshake. The AS checks the certificate or certificate identity according to the client's registration.

Two common methods per RFC 8705:

| Method | How the AS Matches | What to Avoid |
|---|---|---|
| `tls_client_auth` | Validates certificate against trust chain and registered certificate identity info (e.g., subject DN or SAN matching profile) | Simply seeing any valid certificate and assuming it is the client |
| `self_signed_tls_client_auth` | Matches the specific certificate/key registered with the AS | Accepting any self-signed cert merely because the TLS handshake succeeded |

Illustrative mTLS token request (the certificate is verified at the TLS layer and is not fully visible in HTTP):

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=inventory-service&scope=inventory:read
~~~

The AS must not accept a certificate merely as a string in the body. If a reverse proxy or gateway terminates TLS, **the trust chain forwarding the certificate identity to the AS** must be strictly protected; never accept an `X-Client-Cert` header sent from the public Internet by a user.

### Client Authentication Differs from Certificate-Bound Access Tokens

RFC 8705 also describes **certificate-bound access tokens**. The two are related but distinct:

- **mTLS client authentication at the token endpoint:** proves the client's identity when requesting a token.
- **mTLS sender-constrained access token at the Resource Server:** binds the token to a certificate/key; the API caller must prove possession of the corresponding key.

An AS may implement both, or only one mechanism per contract. A bound token may contain a `cnf` claim with the certificate thumbprint (such as `x5t#S256`) or equivalent binding information; the Resource Server must verify proof of key possession on the request, not just the AS's JWT signature.

Expired certificates or misconfigured rotation can cause token requests to fail. Therefore, transition periods, TLS error monitoring, trust store management, and key/certificate compromise procedures are required.

## 9. PKCE and DPoP Do Not Replace Client Authentication

Multiple protection layers may appear on the same request, yet they serve different goals.

| Mechanism | What It Proves/Binds | Primary Protection | Is It Client Authentication per Registration? |
|---|---|---|---|
| **Client secret** | Caller knows the confidential client's secret | Client identity at the AS | **Yes**, when registered with the AS |
| **`private_key_jwt`** | Caller possesses the client's private key | Client identity at the AS | **Yes** |
| **mTLS client authentication** | Caller possesses the client cert's private key | Client identity at the AS | **Yes** |
| **PKCE S256** | Code redeemer knows the `code_verifier` matching the initial challenge | Prevents interception/code injection in code exchange | **No**: does not verify registered client identity |
| **OAuth `state`** | Callback belongs to the initiated authorization transaction | Binds response, prevents CSRF/mix-up when combined appropriately | **No** |
| **DPoP** | Request sender possesses the proof-signing key | Sender-constrains token or proves key possession on appropriate requests | **Not automatically** authentication for client registration |
| **User MFA** | User proves identity/assurance level | Protects user account and consent | **No** |

**PKCE is not a "client password."** Public clients cannot keep a secret, yet still use PKCE to protect code exchange. Confidential clients should also implement PKCE per modern security best practices; client authentication adds a layer of protection, rather than replacing PKCE where the design needs it.

**DPoP (RFC 9449)** uses a JWT proof signed by the sender's key to mitigate misuse of a standalone copied token. This proof contains attributes like HTTP method/URI, timestamp, `jti`, and potentially nonce. It **does not automatically confirm the key owner is the registered `orders-bff` client**, unless a profile or AS policy explicitly binds that key to the client identity.

A JWS-signed access token can still be a **bearer token**, meaning anyone holding a copy of the token can use it within its validity window without a sender constraint. Authenticating the client at issuance does not automatically stop an attacker from using a stolen access token later at the API.

## 10. Complete Flow: Authorization Code + PKCE + Confidential Client

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant C as orders-bff
    participant AS as Authorization Server
    participant API as Orders API

    B->>C: Open application
    C->>C: Generate state, nonce, and PKCE verifier
    C-->>B: Redirect to AS with code_challenge
    B->>AS: /authorize (client_id, scope, state, PKCE)
    AS->>U: Authenticate/MFA if needed
    AS->>AS: Check client, redirect, grant/consent
    AS-->>B: Redirect code + state
    B->>C: Callback code + state
    C->>C: Verify state and transaction
    C->>AS: /token: code + PKCE verifier + client authentication
    AS->>AS: Verify client credential
    AS->>AS: Verify code, PKCE, redirect, client binding, grant
    AS->>AS: Evaluate scope, audience, TTL, and risk policy
    AS-->>C: Access token (+ ID token/refresh token if eligible)
    C->>C: Verify ID token if OIDC; create app session
    C->>API: Call API with access token
    API->>API: Verify issuer, audience, time, scope, object policy
    API-->>C: Data per permissions
~~~

**These are two distinct authentications:**

- At the authorization endpoint, the user authenticates per AS policy; the AS permits an authorization grant.
- At the token endpoint, the confidential client authenticates to exchange the code issued by the AS. The AS also binds the **code to the exact client** and verifies PKCE.

If an attacker steals the code from the browser without the `code_verifier` and without the confidential client's credential, a compliant token endpoint must reject the request. If an attacker steals the client secret without a valid code/grant, the AS must also refuse to issue tokens for a nonexistent code or one belonging to another client.

**There is no single "universal password" replacing these checks.** Bindings and scopes must be enforced simultaneously.

## 11. What Does the Token Endpoint Check per Grant?

### Authorization Code Grant

The AS must simultaneously verify:

1. Request over TLS, correct token endpoint, valid parameters, no overlapping multiple client authentication methods.
2. `client_id` and client registration, **authenticating confidential clients** via the registered method; for public clients, identifying the client per contract without imagining a secret exists.
3. `grant_type=authorization_code` is permitted for the client.
4. Authorization code exists, is unexpired, unused, issued by this AS, and bound to the right client.
5. `redirect_uri` matches the value bound when issuing the code per applicable rules.
6. `code_verifier` satisfies the authorization transaction's PKCE S256 challenge.
7. Grant/consent, user/account, scope, and audience are not blocked by policy.
8. Mark the code as used **atomically/race-safely** before it can be exchanged a second time.
9. Only then issue the access token, ID token if OIDC, and refresh token if eligible; write safe audit logs without logging raw credentials.

For **confidential clients**, `client_id` is taken from the client authentication context or matched against the authenticated identity. Never trust a different `client_id` in the body to arbitrarily "select" a client. With multiple ASs, prevent authorization-server mix-up by ensuring codes are exchanged at the token endpoint of the expected issuer.

### Client Credentials Grant

This is a flow **with no authorizing user**; the token reflects the client/service's permissions:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <CLIENT_CREDENTIALS_PLACEHOLDER>

grant_type=client_credentials&scope=inventory%3Aread
~~~

The AS must **authenticate the client** and verify whether it is allowed to use `client_credentials`, as well as the permitted scope and resource/audience. A bare client ID or a secret embedded in a public app is not a basis for issuing a trusted service token.

Example response:

~~~json
{
  "access_token": "<ACCESS_TOKEN_FOR_INVENTORY_API>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "inventory:read"
}
~~~

The AS normally does not issue a refresh token in the Client Credentials flow per OAuth recommendations; the service can re-authenticate to obtain a new access token. The API must check the token and **service/client permissions**, not assume the token represents a user merely because it has a `sub` or uses JWT.

### Refresh Token Grant

A refresh token does not replace client authentication:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <CLIENT_CREDENTIALS_PLACEHOLDER>

grant_type=refresh_token&refresh_token=<REFRESH_TOKEN_VALUE>
~~~

For confidential clients issued a credential, the AS must verify client authentication as required and check **whether the refresh token belongs to that grant/client**, is still valid, has not been rotated/revoked, whether newly requested scopes stay within grant limits, and whether current account/client policy still permits it.

When an AS issues a refresh token to a public client, it must use appropriate replay protection mechanisms such as rotation or sender-constrained tokens per modern security profiles/policies. Public clients do not prove identity with a client secret; the AS still binds the refresh token to the issued client and can enforce additional technical constraints.

> **Dangerous flaw:** The AS successfully authenticates confidential client A, yet accepts a refresh token issued to client B. Checking "correct secret" is not enough; the refresh token must also be bound to the right client and grant.

## 12. Safe Verification Order at the Token Endpoint

Pseudocode illustrating the AS's reasoning, **not a Java library API or production code**:

~~~text
function issueToken(request, trustedTransportContext):
    requireTlsAndTrustedTokenEndpoint(request)

    parsed = parseAndValidateTokenRequest(request)
    if parsed.invalid or parsed.usesMultipleClientAuthMethods:
        return oauthError("invalid_request")

    registration = lookupRegisteredClient(parsed.clientIdentifier)
    if registration missing or disabled:
        return oauthError("invalid_client")

    if registration.isConfidential:
        authenticatedClient = authenticateUsingRegisteredMethod(
            registration,
            parsed,
            trustedTransportContext
        )
        if authenticatedClient invalid:
            auditAuthFailureWithoutSecrets()
            return oauthError("invalid_client")
    else:
        requireConfiguredPublicClientPolicy(registration)
        authenticatedClient = publicClientIdentificationOnly(registration)

    if parsed.grantType not in registration.allowedGrantTypes:
        return oauthError("unauthorized_client")

    grant = validateGrantAndBindToClient(
        parsed,
        authenticatedClient,
        checkPkceAndRedirectWhenApplicable = true,
        checkRefreshBindingAndRotationWhenApplicable = true
    )
    if grant invalid:
        return oauthError("invalid_grant")

    grantDecision = authorizeRequestedScopeAndAudience(
        authenticatedClient,
        grant,
        currentPolicy
    )
    if grantDecision.invalidScope:
        return oauthError("invalid_scope")
    if grantDecision.denied:
        return oauthErrorForPolicyDenied()

    tokens = createTokensFor(
        verifiedClient = authenticatedClient,
        grant = grant,
        scopes = grantDecision.allowedScopes,
        audience = grantDecision.allowedAudience,
        lifetime = grantDecision.allowedLifetime,
        senderConstraint = grantDecision.tokenBindingPolicy
    )

    atomicallyConsumeOneTimeInputsAndPersistTokenState(tokens, grant)
    auditSuccessfulIssuanceWithoutRawSecretsOrTokens()

    return oauthTokenResponseNoStore(tokens)
~~~

Specific check steps and error return order may vary to avoid **leaking information about clients or grants**, but every necessary condition must be satisfied **before releasing a valid token**. Specifically, "atomic" denotes the goal of preventing races with authorization codes/rotation; implemented via database transactions, locking/compare-and-swap, or appropriate durable mechanisms.

When `client_credentials` has no user authorization grant, `validateGrantAndBindToClient` in the pseudocode corresponds to verifying the **valid grant type and service permissions**. Do not force a machine-to-machine flow into an authorization code flow with a fake user.

## 13. Token Response and Classifying Client Authentication Errors

When the AS successfully issues an access token, the response typically includes `Cache-Control: no-store` and `Pragma: no-cache`:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<OPAQUE_OR_JWT_ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

**Client authentication is only one part of the issuance decision.** A successful response here does not imply the token is a JWT, nor does it imply a refresh token was issued. If the API uses JWT access tokens, it must check signature/issuer/audience/exp/scope; if opaque, it must use introspection or a trusted state mechanism. ID tokens only exist in appropriate OIDC flows, and APIs must not accept ID tokens in place of access tokens.

### Common OAuth Error Categories

| Error | Meaning | Investigation Focus |
|---|---|---|
| `invalid_client` | Client authentication failed or client identity is unacceptable | Wrong secret, invalid assertion signature/aud/exp, cert mismatch, client disabled |
| `unauthorized_client` | Client is not permitted to use the requested grant type | Client only permitted `authorization_code` but sent `client_credentials` |
| `invalid_grant` | Invalid grant/code/refresh token | Code expired/used, wrong PKCE, refresh token not bound to client, grant revoked |
| `invalid_scope` | Requested scope is invalid or not permitted by the AS | Requesting unregistered or out-of-bounds privilege |
| `invalid_request` | Request missing parameters, malformed, or uses multiple client auth mechanisms | Invalid body or duplicate credentials |

When a client uses an HTTP Authorization header to authenticate and fails, OAuth 2.0 specifies handling `invalid_client` with HTTP `401` and an appropriate `WWW-Authenticate` header. Do not assume every token endpoint error is `401`; status codes and errors must follow the protocol/method in use. Do not return sensitive details such as "secret almost matched", private key names, or another client's grant to an unauthorized requester.

Minimal error example:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
WWW-Authenticate: Basic realm="auth-server"
Cache-Control: no-store

{
  "error": "invalid_client"
}
~~~

Internal audit records can distinguish `INVALID_CLIENT_SECRET`, `ASSERTION_REPLAY`, or `CERTIFICATE_MISMATCH`, while public responses should limit information that helps attackers enumerate clients/credentials.

### Authorization Error vs. Authentication Error

A client with a valid `private_key_jwt` requesting `orders:admin` outside its permissions must still be denied at the **policy/authorization** layer, rather than issuing a token and hoping the API handles it. Conversely, if a client fails to prove its identity per registration, the AS must block it even if a stolen authorization code looks valid.

## 14. Credential Management and Token Lifecycle

### Storing Secrets/Private Keys

- **Keep on a trusted backend:** server vault, secret manager, HSM, or appropriate key management system; never embed in mobile apps, SPAs, public Docker images, or repositories.
- **Environment separation:** dev/staging/prod use distinct client registrations and credentials; do not allow dev clients to request prod tokens.
- **Least privilege:** a client's credential should only allow necessary grants, scopes, and audiences. Do not share a single secret across multiple clients just for operational convenience.
- **No secret logging:** redact the `Authorization` header, `client_secret`, `client_assertion`, tokens, authorization codes, PKCE verifiers, and cookies.
- **Rate limiting and anti-abuse:** limit credential attempts, detect abnormal authentication, monitor JWT/cert errors, and protect the token endpoint against DoS.
- **Rotation/revocation:** maintain schedules and emergency procedures, store history by reference, and do not keep revoked credentials active indefinitely. With public key rotation, AS and client configurations must include a safe transition window.

### Issued Tokens Must Have Boundaries

Even after the AS authenticates the client, the access token must have the correct audience/resource, granted scope, reasonable lifetime, and clear subject/client context. With JWTs, the AS protects tokens via signature or encryption per profile and APIs must verify them; with opaque tokens, the AS manages state and provides introspection when needed.

**Client auth does not guarantee a token cannot be stolen after issuance.** Additional protections are needed: secure token storage, HTTPS, log prevention, refresh rotation/reuse detection, revocation, short-lived tokens, and sender-constrained tokens like DPoP/mTLS when matching the threat model.

### What Should Audits Record?

A minimal audit log at the token endpoint should record **timestamp, client reference, registered auth method, grant type, audience, granted scopes, outcome, reason code, and safe token/transaction references**, while avoiding storing raw credentials or tokens.

Illustrative event example:

~~~json
{
  "event_type": "token.issuance.decided",
  "occurred_at": "2026-11-23T10:11:12Z",
  "client_id": "orders-bff",
  "client_auth_method": "private_key_jwt",
  "grant_type": "authorization_code",
  "audience": "https://orders-api.example.test",
  "granted_scopes": ["orders:read"],
  "decision": "ALLOW",
  "reason_code": "CLIENT_AND_GRANT_VERIFIED",
  "grant_ref": "grant-pseudo-81",
  "token_ref": "token-pseudo-721"
}
~~~

These references are **pseudonyms/system-assigned IDs**, not real secrets/tokens. Both the AS and RS must protect logs from tampering, limit retention per policy, restrict read access, and correlate token events with grants/revocations for investigation.

## 15. Practical Scenario: Web Backend and Mobile App

Suppose the Orders platform has two clients:

| Client | Type | Token Endpoint Mechanism | Allowed Grants |
|---|---|---|---|
| `orders-bff` | Confidential backend | `private_key_jwt` + PKCE on code exchange | `authorization_code`, `refresh_token` |
| `orders-mobile` | Public native app | `none` + PKCE S256 for code | `authorization_code`, refresh if policy permits |

Same AS, yet **client authentication works differently**:

1. User logs in and the AS issues an authorization code to `orders-bff`. The backend exchanges the code using a PKCE verifier **and** a JWT assertion signed with its private key. If the assertion is invalid, the request fails even with a valid code.
2. User logs in on `orders-mobile` and the AS issues a code to the mobile client. The app exchanges the code using `client_id` and the PKCE verifier, **with no client secret**. If the app sends a fake hardcoded secret, the AS must not treat it as strong evidence.
3. Attacker steals the mobile authorization code without the verifier: the AS must reject the code exchange if PKCE is properly enforced.
4. Attacker knows the backend's client ID without the private key: cannot authenticate as `orders-bff` with a valid `private_key_jwt`.
5. Attacker obtains the backend's private key without a valid grant: the AS must still reject invalid code exchange/refresh requests, though risks around `client_credentials` or other grants must be assessed per registration.
6. Backend accidentally sends an access token meant for Orders API to Billing API: Billing API must reject it if the audience does not match, even though the token originated from an authenticated confidential client.
7. User revokes the grant: possessing valid client credentials does not allow the client to regenerate access tokens using a revoked refresh token.
8. Backend has `orders:read` but the user lacks permission to view another person's order: Orders API must still check ACL/tenant before returning data.

### Quick Knowledge Check

**Q1.** `client_id` appears publicly in the authorization URL. Is it a client secret? **No.** It is an identifier; it does not prove possession of credentials.

**Q2.** `client_secret_basic` contains Base64. Is that sufficient encryption for the secret? **No.** Base64 is only encoding; HTTPS and secret protection are required.

**Q3.** A confidential client authenticates successfully but sends a code issued to another client. Should the AS issue a token? **No.** The code must be bound to the exact client.

**Q4.** A public mobile client completes PKCE S256 successfully. Has it performed confidential client authentication? **No.** PKCE protects code exchange; it does not authenticate a client via a registered secret.

**Q5.** Does a valid DPoP proof mean the client authenticated using `private_key_jwt`? **No.** DPoP proof-of-possession and client authentication are two distinct mechanisms.

**Q6.** Does successful mTLS client authentication make APIs automatically accept the access token? **No.** The API must still verify the right token, audience, scope, lifetime, and resource permissions.

## 16. Implementation and Security Review Checklist

1. **Classify client type accurately:** confidential or public based on the component executing the token request and its ability to protect credentials.
2. **Register the right method:** appropriate `client_secret_basic`, `private_key_jwt`, `tls_client_auth`, or `none`; no unintended downgrade paths.
3. **Do not treat client ID as a secret:** client ID is an identifier; only verifiable credentials perform client authentication.
4. **Transmit credentials only over secure channels:** HTTPS/TLS, log redaction, no query strings, never store in public bundles.
5. **For shared secrets:** high entropy, vault management, rotation, standards-compliant Basic encoding, no leaks via body logging.
6. **For `private_key_jwt`:** registered public keys, algorithm allowlist, issuer/subject/audience checks, `exp` and `jti`, replay prevention, and rotation.
7. **For mTLS:** match certificate/identity against registration, protect TLS termination, manage certificates and trust stores.
8. **Use PKCE in its proper role:** S256 for appropriate Authorization Code flows; check `state`/redirect and prevent mix-up; do not call PKCE client authentication.
9. **Bind grants to clients:** single-use code, right client and redirect; refresh token bound to right client/grant, rotation and revocation per policy.
10. **Restrict permissions at issuance:** permitted grant type, valid scope/audience/resource, appropriate TTL, profile-compliant token type and claims.
11. **Handle errors per protocol:** `invalid_client`, `unauthorized_client`, `invalid_grant`, `invalid_scope`, and `invalid_request` not conflated or leaking sensitive details.
12. **Do not confuse tokens with client credentials:** access tokens for APIs, refresh tokens for the token endpoint, ID tokens for OIDC clients; JWT/opaque are formats verified accordingly.
13. **Protect tokens after issuance:** storage, TLS, revocation, refresh reuse detection, sender constraints if needed; client authentication alone does not stop bearer replay.
14. **Test allow/deny paths:** wrong secret, expired/replayed assertion, unknown cert, code issued to another client, wrong verifier, revoked grant, out-of-bounds scope/audience, and multi-method errors.
15. **Audit and monitor:** log client auth/issuance decisions via safe references, rate limit the token endpoint, alert on anomalies, and protect audit logs.

**Key takeaway:** before issuing a token, the AS must distinguish **which client is requesting**, **whether that client needs to and actually can authenticate**, **whether the grant belongs to the client and remains valid**, and only then decide **scope, audience, subject, and token lifetime**. **Client authentication is a necessary trust layer for confidential clients, but it does not replace user authentication, PKCE, grant validation, or API authorization.**

### Standard Reference Documents

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Sections 2.3 and 3.2.1 on client authentication, token endpoint, and grants.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): OAuth security practices, PKCE, and refresh tokens.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): binding codes with verifiers.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): JWT client assertions.
- [OpenID Connect Core 1.0 — Client Authentication](https://openid.net/specs/openid-connect-core-1_0.html#ClientAuthentication): `client_secret_basic`, `private_key_jwt`, and related methods.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client auth and token binding.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): preventing misuse of copied tokens via proof of key possession.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): metadata helping clients discover the token endpoint and supported AS methods.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662) and [RFC 7009 — Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): checking token state and revoking tokens.
