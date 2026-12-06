# Distinguishing API Keys, Passwords, Access Tokens, and Certificates

## 1. Four types of credentials, four different roles in an API contract

An e-commerce service needs to synchronize orders with a shipping partner. The partner asks: "Should we send an **API key**, a **password**, an **access token**, or a **digital certificate** when calling the API?" The answer cannot simply be "use whichever is most secure," because each serves a different purpose, authenticates a different subject, and has a distinct usage pattern and lifecycle.

For example:

- An **API key** is usually a secret string issued by the provider to an **application or integration account** to identify/authenticate the caller and apply quotas and access policies.
- A **password** is typically a secret known by a **user** to prove account control during login; it should not be turned into a credential carried on every integration request.
- An **access token** is a credential for accessing resources, usually carrying **permission scopes, target audience, and an expiration time**; it may represent a user or an application depending on the token-issuance flow.
- A **digital certificate** is public data binding a **public key to an identity/name** under a trust model; in TLS, the participating party proves possession of the corresponding **private key**. A certificate **is not** the private key itself and is normally **not** a bearer secret.

The goal of the **Identity, Authentication, and Secrets** chapter is to understand when each mechanism fits, what it protects, what the API provider must verify, and what remains unguaranteed. This is foundational knowledge for designing APIs as **communication contracts between systems**, balancing security, reliability, performance, and evolvability.

### 1.1. Do not mix up the four security questions

| Question | Common term | Example |
| --- | --- | --- |
| **Who or which system is calling?** | Identity | Shipping app `carrier-app-17`, user `USR-42` |
| **How does the caller prove its identity?** | Authentication | API key, password login, signature/private key in mTLS |
| **What can the caller do with which resources?** | Authorization | Read only shipments assigned to the partner, cannot cancel other orders |
| **Is data protected in transit?** | Transport security | TLS authenticates the server and encrypts HTTP traffic over the TLS hop |

A valid credential **does not automatically grant all permissions**. A request with a validly signed access token can still be rejected if the token is not for this API, has expired, lacks permissions, or targets another tenant's resource. An HTTPS connection that verified the server certificate likewise does not prove the caller is allowed to view orders.

## 2. Quick comparison table

| Criterion | API key | Password | Access token | X.509 certificate and private key |
| --- | --- | --- | --- | --- |
| Commonly associated subject | Application/partner/integration project | User or login account | Authorized user and/or client application | Server, client application, or workload |
| Typical artifact | Hard-to-guess string issued by the service | User-created/managed secret | Token string issued by an authorization system | Certificate holding public key; prover holds private key |
| Common usage | Custom header or published authentication scheme | Login step over a protected channel | `Authorization: Bearer ...` or other token scheme | TLS server authentication; mTLS client authentication |
| Sent on every API request? | Optionally, per contract | Usually **should not** be sent repeatedly as a business API credential | Usually yes for token-protected APIs | Certificate is exchanged during TLS handshake, not as a normal JSON field |
| Lifetime | Provider-dependent; can be long if poorly managed | Until changed/revoked or account locked | Typically relatively short; depends on token issuer | Per certificate validity, plus trust/revocation checks per policy |
| Permission scope | Permissions may be attached, though not inherently | Authenticates the account; permissions evaluated separately | Usually includes scope/audience or attached permissions | Authenticates peer; API permissions mapped/checked separately |
| Exposure risk | Others use the key to call the API | Account takeover, password reuse elsewhere | Reused as a bearer credential while still valid | Public certificate is not secret; leaking the **private key** is a severe incident |
| Revocation/rotation | Disable key, rotate key per policy | Reset password, lock sessions/login | Expiration, revocation, permission change, token rotation by design | Reissue certificate/key, distrust old key, certificate revocation mechanisms |

**There is no "always best" ranking for every situation.** A permission-scoped, strictly managed API key may fit a simple service; access tokens fit time-bounded or delegated authorization; mTLS helps when workload authentication is needed at the connection layer. A system can combine mechanisms, provided it specifies **which boundary each mechanism protects**.

## 3. API key: identifying and controlling integration applications

### 3.1. What is an API key actually?

An API key is typically a value generated by the API provider and bound to a registered application/partner record. It should be sufficiently unpredictable and handled as a **secret** if anyone possessing it can authenticate with it. The provider can use the key to:

- Identify the **calling application** and key owner.
- Enforce quotas, rate limits, and allow/block policies per application.
- Attach read/write permissions or granted endpoint scopes.
- Track usage at the consumer level.

An API key **does not inherently represent the acting user's identity**. For example, two employees using the same order-management app may call with the same application key; from that key alone, the receiver cannot tell which employee initiated a request. If per-user auditing or authorization is needed, a separate user identity mechanism is required.

### 3.2. Illustrative request using an API key

```http
GET /v1/carriers/CAR-17/shipments HTTP/1.1
Host: logistics.example.test
Accept: application/json
X-API-Key: <partner-api-key>
```

`X-API-Key` is a **header name defined by this example API**, not a mandatory HTTP header for all API keys. Some services use `Authorization` with a custom authentication scheme; clients must follow the provider's contract.

Conceptual flow:

```mermaid
sequenceDiagram
    participant A as Partner App
    participant G as API Gateway
    participant S as Business Service
    A->>G: GET /shipments + API key
    G->>G: Verify key, status, and quota
    G->>S: Forward verified application identity
    S->>S: Check permissions on each shipment
    S-->>G: Permitted list returned
    G-->>A: 200 + data
```

This diagram assumes the gateway genuinely verifies the key and **transmits identity over a protected channel**. External clients must never be able to send a header like `X-Verified-Client-Id` and have it trusted as an authenticated identity; the gateway must strip/overwrite sensitive headers and the backend must trust only verified sources.

### 3.3. Limitations of API keys

A key may:

- Be shared across multiple workers, obscuring **who** performed an operation.
- Live too long and be difficult to revoke if deployed widely.
- Leak through code, logs, CI, mobile apps, or browsers if stored improperly.
- Lack built-in **user delegation**, unless the system builds a separate permission layer.

Therefore, **never embed a server secret API key in browser JavaScript, extractable mobile apps, URLs, query strings, or public docs** assuming it will stay hidden. Browser applications need proper user authentication and a backend intermediary, or a token mechanism designed for public clients.

API keys are not inherently less secure than all tokens. If well protected, issued per application with least privilege, expiration, rotation, and monitoring, they can be a practical choice. What matters is **management discipline and lifecycle**, not just the name.

### 3.4. An API key is not always complete authentication

A provider may use an API key **solely to identify a project/quota**, while also requiring an access token or request signature for actual authentication. In other cases, the key itself is the primary credential. Clients must not guess from the word "key"; the contract must state **whether the key is used for authentication, quota identification, or both**.

## 4. Passwords: proving account control at login

### 4.1. What do passwords serve?

A password is usually a **secret used to log into** an account. The user provides the password during authentication; the server checks it and can then create a **login session** or issue tokens for subsequent requests. A password is not an identifier; multiple people might accidentally pick the same password string, and someone can change their password without changing their account identity.

Conceptual interaction example:

```mermaid
sequenceDiagram
    participant U as User
    participant C as Login App
    participant I as Identity Provider
    participant R as Resource API
    U->>C: Enter login credentials
    C->>I: Authenticate over protected channel
    I->>I: Verify credentials + policy
    I-->>C: Appropriate session or token
    C->>R: Call API with API-specific credential
    R-->>C: Result per permissions
```

This diagram illustrates **separating login from API calls**, not a requirement that every app follow this exact sequence. With OAuth/OIDC, recommended flows for the client type should be used—such as **Authorization Code with PKCE** for public clients where appropriate—rather than designing APIs that force third parties to collect user passwords.

### 4.2. Do not turn user passwords into "permanent API keys"

Risky example:

```http
GET /v1/orders/ORD-5831 HTTP/1.1
Host: orders.example.test
X-Username: user@example.test
X-Password: <user-password>
```

Sending passwords on every request exposes a high-value secret to more components. When the password changes or MFA is added, the integration breaks. The header format in the example is non-standard; the core issue is **a design that requires third-party clients to hold raw user passwords**.

HTTP Basic authentication can carry a username/password pair in `Authorization`; the Basic payload is only Base64-encoded, **not encrypted**. If used, it must be protected by TLS and risk-assessed, though modern integrations needing delegation or narrow scopes generally prefer token or appropriate workload credentials.

### 4.3. How should the server store and verify passwords?

Servers **must not store passwords in plaintext** or write them to logs. Typically, authentication systems store password verifiers using a **per-password salted** key derivation / password-hashing function with appropriately tuned computational cost, such as **Argon2id** or other accepted specialized algorithms depending on the environment. Never substitute a fast plain hash like SHA-256 without proper password hashing.

Passwords also need supporting controls:

- MFA / strong authentication when risk warrants it.
- Rate limiting login attempts and detecting brute-force/stuffing attacks.
- Secure recovery/reset policies and session management.
- Keeping passwords out of query strings, logs, analytics, and crash reports.
- Avoiding forwarding user passwords across downstream services just to "authenticate on their behalf."

**A password hash is not an access token.** It is verification data for the authentication system; never expose it to clients for reuse in place of a password.

## 5. Access tokens: credentials for accessing resources within granted permissions

### 5.1. Who can a token represent?

An access token is a credential issued by an **authorization server** (or equivalent issuing component) allowing a client to access an API. Depending on the flow:

- **With a user:** the user logs in/authorizes; the token represents the permissions granted to the application to access resources on their behalf.
- **Without an interactive user:** a server-to-server application can use the **OAuth 2.0 Client Credentials** flow to obtain a token for itself with configured permissions.

In both cases, the **resource API** must verify that the token is valid **for that specific API** and evaluate granular permissions. A token does not automatically grant access to every system sharing the same token issuer.

### 5.2. Request using a bearer access token

```http
GET /v1/orders/ORD-5831 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

With a **bearer token**, anyone holding a valid token can generally use it within its validity scope without proving possession of an additional private key. Hence, a bearer token **is a secret** and must be protected in transit, storage, and logs.

Never place tokens in query strings like `?access_token=...`; URLs are readily logged in server logs, browsing history, and intermediaries. Never pass a bearer token meant for API A to API B just because both APIs have similar hostnames. **Intended audience and scope** must be verified.

### 5.3. How are tokens verified?

Depending on format and implementation, an API can:

1. Validate the token via **introspection / status lookup** with the issuing system; or
2. Verify the **signature and claims** of a self-contained token, such as a JWT, using a trusted library, key set, and algorithm allowlist per the security contract.

An illustrative decoded JWT payload might contain:

```json
{
  "iss": "https://identity.example.test",
  "sub": "USR-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1795777200
}
```

This is only an **example of claims**, not a complete JWT and not a mandatory template for every access token. `exp` in JWT is a **NumericDate**, seconds since the Unix epoch; specific numbers are for structural illustration. Never use sample values as real credentials.

APIs must apply checks appropriate to the token format:

| Check | Why it is needed |
| --- | --- |
| Signature or status at the issuer | Reject forged or tampered tokens |
| `iss` (issuer) or trusted source | Reject tokens from unauthorized issuers |
| `aud` (audience) | Tokens issued for another API are not valid here |
| `exp` and time constraints | Expired tokens must not continue to be accepted per policy |
| Granted scopes/permissions | `orders:read` does not imply `orders:cancel` |
| Subject/client identity and tenant policy | Prevent using one tenant's permissions to read another tenant's data |
| Revocation or invalidated session state | Mechanism depends on token model; a valid signature does not guarantee continued authorization |

**JWTs are not encrypted by default.** A standard signed JWT's payload can be decoded and read; signatures provide integrity and issuer verification, **not confidentiality from token holders**. Never put secrets or unnecessary personal data in the payload.

**Access tokens do not have to be JWTs.** An *opaque* token string can be verified by the API via introspection. Never write clients that assume splitting tokens by dots, reading payloads, or guessing algorithms will work.

### 5.4. Scope does not replace per-object authorization

Suppose a token has `scope = orders:read` while the application may only read orders for `ACC-091`. Request:

```http
GET /v1/orders/ORD-OTHER-TENANT HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
```

The API must still reject the request if the order belongs to another account. Permissions may derive from **scope, roles, subject–resource relationships, and business policies**. A valid token is only one condition, not proof that all orders are readable.

### 5.5. Access tokens, refresh tokens, and ID tokens differ

| Token type | Primary role | Should it be used to call a resource API? |
| --- | --- | --- |
| **Access token** | Grants API access within permitted scope | Yes, if issued for the target API and satisfies policy |
| **Refresh token** | Obtains new access tokens per issuer policy | **Never** send to a resource API as an access token |
| **OpenID Connect ID token** | Conveys authentication event and subject info to an OIDC client | **Never** use in place of an access token just because it is signed |

Refresh tokens generally require **strict** protection and may use rotation or client binding depending on the system. Not every OAuth flow issues refresh tokens; in particular, **Client Credentials** typically do not need refresh tokens because the client can directly request a new access token.

### 5.6. Bearer tokens vs. sender-constrained tokens

Bearer tokens carry the risk of reuse if stolen. Models like **mTLS-bound access tokens** or **DPoP** can bind token usage to a key/proof of possession when properly supported across the system, reducing the ability to reuse a standalone token elsewhere.

These are **conditional additional mechanisms**, not automatically enabled simply by using HTTPS or JWTs. You must verify the entire chain of token issuance, request transmission, and proof-of-possession validation.

## 6. Certificates: public data, private keys, and trust models

### 6.1. What does a digital certificate contain?

An X.509 certificate typically contains a **public key**, the identity/name bound to that key, **issuer** information, serial number, validity period, and the issuer's signature. It allows a verifier to validate that **a public key is bound to an identity under a specific trust policy**.

A certificate **does not contain the corresponding private key**. The person/device holding the private key can prove possession in a protocol such as TLS via cryptographic operations. Sharing a public certificate with partners for verification is normal; **giving a private key to a partner or committing a private key to a repository** is a severe risk.

| Component | Secret? | Role |
| --- | --- | --- |
| **Certificate** | Normally **no** | Publishes public key, name/identity, and trust chain |
| **Public key** | No | Verifies signatures or performs protocol cryptography |
| **Private key** | **Yes** | Proves possession, signs, or participates in handshakes |
| **CA trust store** | Contains public trust data | Defines which issuers/CAs are accepted |
| **CA private key** | **Yes, extremely sensitive** | Signs issued certificates; distinct from individual server/client private keys |

### 6.2. HTTPS and server certificates

When a client calls `https://api.example.test`, during the TLS handshake the client typically:

1. Receives the certificate / certificate chain presented by the server.
2. Verifies the trust path to a configured trust anchor, validity period, and key constraints.
3. Checks that the intended hostname matches an identity in the certificate, typically in **Subject Alternative Name (SAN)**.
4. Verifies TLS steps proving the peer can use the matching private key and negotiates session keys.
5. After a successful handshake, sends HTTP traffic over the **protected TLS channel**.

```mermaid
sequenceDiagram
    participant C as API Consumer
    participant S as HTTPS Server
    C->>S: Initiate TLS handshake
    S-->>C: Certificate + handshake data
    C->>C: Verify chain, hostname, validity/policy
    C->>S: Cryptographic exchange, confirm handshake
    S-->>C: Complete TLS handshake
    C->>S: HTTP request over TLS
    S-->>C: HTTP response over TLS
```

**HTTPS does not automatically authenticate the calling application.** In standard TLS, the server presents a certificate so the client authenticates the **server**; the server still may not know which application is calling if the HTTP request lacks credentials. TLS protects data **per TLS hop**; if a gateway decrypts and calls a backend over a separate connection, the second hop must be protected as well.

**Never disable certificate or hostname verification "just to make it work" in production.** Skipping verification undermines assurance that you are talking to the intended server. For systems using internal CAs, configure the appropriate trust store/trust mechanism rather than disabling TLS verification.

### 6.3. Mutual TLS: both sides prove identity at the connection layer

With **mTLS (mutual TLS)**, in addition to the client verifying the server certificate, the server requests a client certificate and verifies proof of private key possession from the client. This is useful for **workload-to-workload** communication or B2B partners managing certificates.

```mermaid
sequenceDiagram
    participant A as Partner App
    participant G as mTLS Gateway
    participant B as Backend API
    A->>G: TLS handshake; verify server certificate
    G->>A: Request client certificate
    A->>G: Client certificate + private key proof
    G->>G: Verify chain/policy, map client identity
    G->>B: Request + verified client identity over trusted channel
    B->>B: Check resource permissions
    B-->>G: Response
    G-->>A: Response over TLS
```

A client certificate **trusted for identity is not automatically permitted to read every resource**. You must map the certificate or workload identity to a **principal**, policies, and specific permissions. An access token may still be required when user delegation or scopes must be represented.

### 6.4. TLS termination boundaries at gateways

If a gateway performs TLS termination:

```text
App --mTLS--> Gateway --separate TLS--> Backend
                  |
                  +-- verified client identity
```

The backend cannot directly observe the initial handshake. If it needs to use the identity verified by the gateway, a **clear trust boundary** is required:

- Allow the backend to accept requests only from trusted gateways/channels.
- The gateway must strip/overwrite client-supplied identity headers.
- Propagate identity/authorization context via an integrity-protected mechanism.
- The backend must continue enforcing **resource permissions**, never trusting a valid certificate alone.
- If the gateway and backend sit in different trust zones, control encryption and authentication on the **downstream hop**.

Never trust a raw `X-Client-Cert` header set by an Internet client as proof of mTLS unless infrastructure verifies and forwards it securely.

### 6.5. Certificate expiration and revocation

Certificates have `notBefore`/`notAfter`, yet **not being expired does not guarantee continued trust**. Depending on policy, revocation checks via CRL/OCSP or other trust management mechanisms may be necessary. Environments choose between *fail-open/fail-closed* when revocation checks are unavailable; decide based on risk, and never promise "having OCSP means instant revocation at all times."

Operating certificates requires planning for **issuance, private key distribution, pre-expiry renewal, key rollover, distrusting old keys, and leak response**. With mTLS, both systems must also agree on trusted CAs, certificate identities, and transition windows during replacement.

## 7. Comparing authentication flows in integration architectures

### 7.1. Server-to-server connection using an API key

```text
Partner Server
  -- HTTPS + API key -->
API Gateway [verifies key, quota]
  --> Business API [checks permissions on orders and shipments]
```

**Suitable when:** consumers are cleanly managed, requirements are straightforward, and the provider actively issues/revokes keys and scopes per key. Keys must be protected, rotated, and never shared across partners.

### 7.2. User logs in and app calls API using an access token

```text
User -- login --> Auth / Authorization System
App <-- access token --
App -- HTTPS + Bearer access token --> Resource API
Resource API: verifies token, scope, tenant, and resource permissions
```

**Suitable when:** users or applications require distinct permissions, time limits, audiences, or delegation policies. For public clients such as SPAs/mobile apps, use OAuth flows designed for public clients, protect tokens/sessions appropriately, and avoid embedding unprotectable client secrets.

### 7.3. Two workloads authenticate each other via mTLS

```text
Partner Workload [private key + client cert]
     == mTLS ==
Gateway [verifies client cert, maps workload]
     -- TLS and trusted context -->
Resource API [business authorization]
```

**Suitable when:** certificate lifecycle management exists, strong mutual connection authentication is desired, and network/trust controls are solid. mTLS can be combined **with access tokens** when scope/user delegation or certificate-bound tokens are needed.

### 7.4. A single request may require multiple proofs

For example, a financial API might require:

- HTTPS/mTLS authenticating the client at the connection layer.
- An access token with `aud = payments-api` and `scope = payments:create` representing granted permission.
- Business authorization on `accountId` plus amount/limit checks during execution.
- `Idempotency-Key` to prevent duplicate side effects on retries.

**`Idempotency-Key` is not an authentication credential.** It links retries of **the same intent**; it does not prove identity. Similarly, `X-Request-Id` supports tracing, not authorization.

## 8. Trust boundaries required in every request

Consider a shipment creation request:

```http
POST /v1/shipments HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: create-SHP-9027

{
  "orderId": "ORD-5831",
  "carrierId": "CAR-17",
  "recipient": {"name": "Nguyễn An"},
  "packages": [{"weightGrams": 800}]
}
```

Even with a valid token, the server must distinguish these steps:

| Step | Question | If it fails |
| --- | --- | --- |
| Channel authentication | Has TLS been established with the right peer? | Handshake/connection error, possibly **no** HTTP response |
| Credential extraction | Is a token/key/certificate present per contract? | `401` or appropriate auth error |
| Credential verification | Is token/key valid, right issuer/audience, trusted certificate? | Reject credential |
| Action permission | Does the principal have `shipments:create`? | Typically `403` when authenticated yet unauthorized |
| Object permission | Is caller allowed to create shipments for `ORD-5831` and `CAR-17`? | `403` or `404` hidden per policy |
| Data validation | Does `packages` match schema and business preconditions? | `400`/`422` or `409` depending on cause |
| Duplicate side-effect prevention | Does a retry match a previously recorded intent? | Return/reconcile outcome per idempotency contract |

**Never choose a credential mechanism in place of object-level authorization checks** (BOLA/IDOR). A token with the right scope or a certificate with a trusted subject still does not prove that `orderId` in the body belongs to the caller.

## 9. Lifecycle of secrets: from issuance to revocation

### 9.1. Which items truly must be kept secret?

| Data | Must protect like a secret? | Notes |
| --- | --- | --- |
| Bearer-style API key | **Yes** | Anyone holding it can generally call the API |
| Password or recovery secret | **Yes** | Never log, never store in plaintext |
| Bearer access token | **Yes** | Short lifetimes do not eliminate theft risk |
| Refresh token | **Yes, strictly** | May allow obtaining new access tokens |
| Public TLS certificate | Normally **no** | Can be shared for verification; no need to hide public keys |
| TLS private key / mTLS client private key | **Yes** | Never print to logs or commit to repos; use protected key stores |
| Authorization server token signing key | **Yes, extremely sensitive** if private/symmetric | Key leak can compromise many tokens, not just one request |
| Public key/JWKS for signature verification | Normally **no** | Publishing public keys can be part of verification |

Hence, "hide certificates at all costs" misdirects focus. **Protect private keys and trust paths**, rather than mistaking public certificates for passwords.

### 9.2. Dedicated issuance, least privilege, expiry, and easy replacement

A solid secret-management process should include:

1. **Issue per application/partner/environment** whenever possible; avoid sharing one credential across production, staging, and all consumers.
2. **Restrict permissions** to necessary APIs, actions, and data; never grant admin permissions by default.
3. **Store in a secret manager or proper key store**, granting access only to required runtimes; never embed in source code, committed config files, container images, or logs.
4. **Transmit over protected channels** and contracted headers; never send secrets in URLs/queries or public emails/chats.
5. **Enforce lifetimes/rotation** and a way to provision new tokens/certificates before old ones expire.
6. **Monitor usage**: anomalies in caller source, scope, rate, location, or behavior; log enough to investigate without logging raw secrets.
7. **Revoke rapidly on incidents** and verify old credentials are no longer accepted.
8. **Remove from unnecessary locations** (developer machines, caches, old CI systems) while managing retention per operational obligations.

### 9.3. Rotation should not break integrations

For API keys, a practical approach is **allowing two keys to be active temporarily**:

```mermaid
flowchart LR
    A["Issue new key"] --> B["Distribute to secret manager"]
    B --> C["Gradually switch workers to new key"]
    C --> D["Confirm traffic works with new key"]
    D --> E["Revoke old key"]
    E --> F["Verify old key is rejected"]
```

Overlap periods must be bounded; if the old key is **already compromised**, immediate revocation may be needed instead of waiting for a gradual transition. For certificates, key rollover and renewal require managing trust chains and dual-side configs. For tokens, clients can fetch a new token before the old one expires; a compromised refresh token needs proper detection and revocation mechanisms.

**Never put real credentials into lesson content, example code, tests, or commits.** Examples here use placeholders like `<access-token>`; they are not usable keys.

### 9.4. Server-side API key storage differs from password hashing

For randomly generated API keys with sufficient entropy, providers can store a **one-way hash/verifier** server-side to avoid storing raw keys, optionally paired with a public key ID for lookup. The mechanism depends on lookup design and deployment policy. Because API keys are randomly generated, storage goals differ from human-chosen passwords; do not mechanically apply the same storage approach to both.

For human passwords, use salted password hashing with appropriate cost; for TLS private keys, you cannot replace a private key with a hash and still run a TLS handshake—private keys must be **used securely** inside an HSM, KMS, or suitable key store.

## 10. HTTP errors: distinguishing missing credentials, insufficient permissions, and other errors

When an API is protected by an authentication scheme, responses should match the failure category:

| Symptom | Common code/behavior | What to understand |
| --- | --- | --- |
| Missing or invalid HTTP credential | `401 Unauthorized`, with appropriate `WWW-Authenticate` | Client needs to provide or fix authentication |
| Expired token | Typically `401` with appropriate challenge info | Obtain a new token via authorized flow; do not loop endlessly with the old token |
| Valid credential lacking endpoint permission | `403 Forbidden` | Not solved by retrying the exact same request |
| Lacks permission to see a specific object | `403` or `404 Not Found` per hiding policy | Do not infer from `404` that the object never existed |
| TLS client certificate rejected | May fail at TLS handshake **before HTTP** | Do not assume a `401` and JSON body will always arrive |
| Body fails schema validation | `400` or `422` per contract | Not an "expired token" |
| Resource state conflict | `409 Conflict` or appropriate code | Business precondition handling needed |
| Exceeded key/token quota | `429 Too Many Requests` | Throttle calls and check `Retry-After` |
| Dependent API temporarily unavailable | `503 Service Unavailable` or appropriate infrastructure error | Do not confuse with auth; retries must consider operation safety |

### 10.1. Bearer challenge example

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Content-Type: application/json

{
  "error": {
    "code": "INVALID_ACCESS_TOKEN",
    "message": "Invalid access credential"
  }
}
```

`WWW-Authenticate` is the HTTP mechanism for advertising authentication challenges; bearer tokens have specific parameter conventions. An HTTP `401` response should carry a challenge appropriate for the requested resource. **Never leak raw tokens, private keys, passwords, or sensitive internals** in responses "to help debugging."

If a token authenticates validly yet lacks a required scope, a resource server using the Bearer scheme can return `403` with appropriate `insufficient_scope` info, rather than pretending it is a JSON schema error. Contracts should maintain consistency across status codes, headers, and bodies.

### 10.2. Refresh and retry must not create login loops

When encountering `401` due to an expired access token, the client can use a **supported token-refresh mechanism** and retry the request if permitted by the contract. However, you must bound refresh/retry attempts, prevent multiple workers from thundering-herding token requests simultaneously, and avoid infinite loops when new tokens keep getting rejected.

For write requests like `POST /payments`, if the response is lost or a gateway returns `5xx`, automatically retrying with a new token can **cause duplicate side effects**; idempotency and state reconciliation must be considered. **Authentication handling and retry safety are two separate concerns.**

## 11. Common misconceptions

| Misconception | More accurate understanding |
| --- | --- |
| "API keys, passwords, and access tokens are all strings so they are interchangeable." | String shape reveals nothing about **issuer, usage scope, lifecycle, or permissions**. |
| "Having an API key identifies which user clicked the button." | Keys typically identify the application; per-user identity/auditing needs its own mechanism. |
| "API keys cannot restrict permissions." | Many providers attach permissions to keys; just never **assume** keys have standard scopes or permissions. |
| "Passwords are the best credential to send on every request." | Broadly sending raw passwords expands secret exposure and hinders narrow delegation. |
| "JWTs are always encrypted." | Signed JWTs normally only **Base64URL-encode** the payload; contents remain readable. |
| "All access tokens are JWTs." | Tokens can be **opaque**; resource APIs verify them via the published mechanism. |
| "Having `scope: orders:read` allows reading orders of any tenant." | Must still check **per-object permissions**. |
| "Refresh tokens and ID tokens can replace access tokens." | They serve different purposes; never send them arbitrarily to resource APIs. |
| "Certificates are secrets so even public certificates must be hidden." | Certificates are normally public; **private keys** are the critical secrets. |
| "HTTPS also authenticates the client." | Standard TLS authenticates the **server**; mTLS or other credentials authenticate the client by design. |
| "mTLS completely replaces business authorization." | mTLS proves peer identity, not permission on every order or shipment. |
| "A valid token means every API accepts it." | Must check audience, issuer, scope, and policy of the target API. |
| "Disable certificate checks in production to get things running." | Skipping hostname/chain verification risks connecting to the wrong peer and leaking secrets. |
| "`401` always means wrong password." | Could be a missing/invalid access token or another authentication scheme. |
| "Having an idempotency key authenticates the client." | Idempotency keys prevent duplicate intent processing; they **do not prove identity**. |

## 12. Identity and credential contract test matrix

| Test ID | Condition | Expectation |
| --- | --- | --- |
| K01 | Active API key for the right application | Gateway/identity layer resolves the exact app principal |
| K02 | Revoked API key | Request rejected per contract; business logic not executed |
| K03 | Partner A's API key used on Partner B's resource | Rejected at object/tenant level, despite valid key |
| K04 | API key sent in query string instead of required header | Not accepted by default; key not leaked in redirects/logs |
| K05 | Key rotated, new key active | Workers switch to new key cleanly, old key revoked on schedule |
| P01 | Wrong password during login | No authenticated session created, no credential details leaked |
| P02 | Too many failed password attempts | System applies brute-force protections per policy |
| T01 | Valid access token with matching `aud` and scope | Proceeds to resource permission checks |
| T02 | Expired access token | `401` or appropriate challenge; old token rejected |
| T03 | Validly signed token with wrong `aud` | Rejected; tokens for other APIs not accepted |
| T04 | Token missing required scope | `403`/`insufficient_scope` per mechanism and contract |
| T05 | Token has `orders:read` but order belongs to another tenant | Rejected per object-level permissions |
| T06 | Client sends ID token instead of access token | Rejected as an access token even if signature is valid |
| T07 | Refresh token sent as Bearer on resource request | Rejected by design; refresh tokens misused here fail |
| T08 | JWT with tampered payload whose signature is no longer valid | Rejected |
| C01 | Valid server certificate matching hostname | TLS handshake succeeds per policy |
| C02 | Server certificate does not match hostname | TLS client rejects without disabling verification |
| C03 | Expired certificate or untrusted CA | TLS handshake rejected per policy |
| C04 | mTLS client presents certificate without proving private key | Authentication fails |
| C05 | mTLS certificate authenticates, yet lacks API permissions | Request denied at authorization layer |
| C06 | Backend receives self-declared identity header from Internet client | Spoofed header ignored; gateway must verify/overwrite |
| S01 | Secret appears in application logs | Detection/redaction tests catch it; no secret leaked |
| S02 | Retrying write after lost response | No duplicate side effects when idempotency contract requires |
| S03 | Missing credentials on auth-protected API | Appropriate response/challenge; private data not processed |

**Write tests at the right boundary:** TLS handshake failures may **produce no HTTP response**. Do not write a rigid contract test saying "bad mTLS must return HTTP `401`" if the connection drops during the handshake. Likewise, a `403` test requires a **validly authenticated** principal lacking permissions, not merely a tampered token.

## 13. Case-study exercises: choosing mechanisms for three scenarios

### 13.1. Scenario A: shipping partner syncing shipments

A partner runs two servers, each running a sync worker. They need to read assigned shipments and do not need end-user identity. The provider wants per-partner quotas and rapid revocation if a key leaks.

**Questions:**

1. Could a provider-issued API key work here? How should the key bind to the app/partner and scope?
2. Can both workers share one key; what are the benefits of issuing separate keys per workload?
3. If a key leaks, how can it be rotated and revoked without keeping the old key forever?
4. If the partner sends another company's `carrierId` in the query, may the API trust that value as authorization?

Hint: An API key can suffice for simple application authentication combined with HTTPS and **object-level authorization**. Separate keys per workload narrow tracing and revocation if management overhead allows; never use keys to infer user identity.

### 13.2. Scenario B: users logging into cross-platform apps

Web and mobile apps allow users to view their own orders. The integration team debates sending passwords on every request vs. using time-limited, scoped access tokens.

**Questions:**

1. Why should every microservice not receive raw user passwords?
2. Access tokens represent API access rights; why verify audience, scope, and per-order permissions?
3. May a refresh token be sent in `Authorization: Bearer` to Orders API "to save a step"?
4. Does using JWT automatically encrypt user information inside the token?
5. If an access token expires mid-write, how should the client separate authentication from retry/idempotency?

Hint: The authentication system verifies passwords and issues sessions/tokens via proper flows; resource APIs accept only credentials intended for them, **never accepting raw passwords or refresh tokens arbitrarily**.

### 13.3. Scenario C: B2B connection requiring mTLS and OAuth

A financial partner stores private keys in an HSM, holds a client certificate issued by a trusted CA, and uses an access token for `payments:create`. The gateway verifies mTLS; the backend processes payments.

**Questions:**

1. How do a certificate and a private key differ? Is the private key sent to the gateway?
2. Is peer verification via mTLS enough to know which account the client may transfer funds from?
3. Why should the backend not trust an `X-Client-Cert` header from the Internet?
4. If the gateway returns `503` after the backend may have committed a transaction, do tokens and mTLS automatically prevent duplicate payments?
5. When the certificate nears expiration, what must both sides prepare?

Hint: mTLS proves workload identity at the connection layer; tokens and policies express API permissions; business checks protect accounts/transaction values; **idempotency** handles duplicate intents. No single credential replaces all defense layers.

## 14. Design and handoff checklist for authentication contracts

**API Provider:**

1. Publish the **exact authentication scheme**: header, token type, mTLS requirements, how credentials are obtained, and supported environments.
2. Define whether the **principal** is an application, user, workload, or delegated combination.
3. Publish **scopes/permissions**, audiences, tenant boundaries, and per-resource checks.
4. Establish **provisioning, expiry, rotation, revocation, and leak response** for API keys, tokens, and certificates.
5. Never store plaintext passwords or log bearer tokens or private keys.
6. For TLS/mTLS, verify certificates, identities, trust chains, and trust boundaries through gateways.
7. Return accurate error codes/challenges; never mix auth errors with schema, rate-limit, or business errors.
8. Test cross-tenant access, wrong-audience tokens, revoked keys, expired certificates, and gateway behavior.

**API Consumer:**

1. Choose the mechanism suited to the **actual client type**; never put server secrets in public frontends.
2. Store credentials in a proper secret store with restricted human/runtime access.
3. Send credentials via the **correct channel/location**, never via query strings or logs.
4. Never disable TLS verification or share private keys across services.
5. Fetch/rotate tokens or keys before expiration, with bounded retries on `401`.
6. Preserve **idempotency and authorization semantics** when retrying write requests.
7. Maintain an incident plan to detect leaked keys/tokens, revoke, reissue, and verify recovery.

## 15. Summary

An **API key** typically identifies and can authenticate an integration application; a **password** proves account control during login; an **access token** grants resource access within a specified scope and lifetime; and an **X.509 certificate** publishes a public key and bound identity under a trust model, while its corresponding **private key** proves possession in TLS/mTLS.

These mechanisms **are not interchangeable merely because all relate to "security."** A reliable API contract must specify **who is calling, how they prove identity, what they are permitted to do, how the transport channel is protected, and how credentials are renewed/revoked**. Combining authentication, authorization, TLS, secret management, and behavioral testing keeps integrations secure without tightly coupling consumers to a provider's internal structure.
