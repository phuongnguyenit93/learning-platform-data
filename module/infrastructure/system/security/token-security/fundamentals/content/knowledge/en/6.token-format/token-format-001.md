# Structured tokens vs. random string tokens

Suppose two applications both receive an access token after an OAuth 2.0 sign-in:

- System A returns a string with three dot-separated parts. When decoding the middle part, the developer sees `sub`, `aud`, `scope`, and `exp`.
- System B returns a hard-to-guess string of characters with no readable information. The API must query the token-issuing server or look up a storage repository to know whom the string represents and what it is allowed to do.

Both tokens **can be valid and secure access tokens when designed and used properly**. The core difference lies in **how data is represented and how the recipient verifies it**. Structured tokens allow information and integrity proof to be carried directly inside the token; random reference tokens are typically just a **secret lookup key** pointing to server-side state.

In the **Token format** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this lesson helps distinguish JWT, opaque token, access token, and refresh token; and understand issuance, issuer/claims/scope/audience validation, storage, revocation, and protection against theft or replay in OAuth 2.0 and OpenID Connect (OIDC).

## 1. Learning objectives

After this lesson, you can:

1. Distinguish **structured tokens** from **random reference tokens**; understand why "opaque" does not necessarily mean "random".
2. Explain JWT, JWS, JWE, claims, signatures, verification keys, reference tokens, and introspection.
3. Identify **access token / refresh token / ID token** by *intended purpose* rather than inferring from string appearance.
4. Design issuance and validation flows for a JWT access token or an opaque access token at the Resource Server.
5. Choose how to store and revoke tokens; recognize the limitations of self-contained JWTs, introspection caching, randomness, and token length.
6. Assess risks of token tampering, leakage, replay, audience misuse, or token type confusion.

## 2. Two classification axes that must be kept separate

Ask two different questions:

- **How is the token represented?** Does it have a self-describing structure with signature/encryption, or is it just a reference string that cannot be interpreted directly?
- **What is the token used for?** Accessing an API, exchanging for a new token, or communicating an authentication result to an OIDC Client?

| Axis | Category | Meaning |
|---|---|---|
| **Format / representation** | Structured JWT | Components are defined according to JWT/JOSE standards; can carry claims directly inside the token. |
| **Format / representation** | Opaque token | The token holder **cannot or should not self-interpret** the string under the protocol contract; a designated verification method is required. |
| **Opaque implementation** | Random reference token | High-entropy random string used as a lookup key pointing to a server-side token state record. |
| **Purpose** | Access token | Authorization credential sent by a client to a **Resource Server** to call protected resources. |
| **Purpose** | Refresh token | Secret sent by a client back to the **Authorization Server** to request new access tokens under the appropriate grant. |
| **Purpose** | ID token in OIDC | Authentication token issued by an **OpenID Provider** to an **OIDC Client**, not an API access token. |

Common combinations:

- **JWT access token:** The API verifies the signature and claims locally using trusted keys.
- **Opaque random access token:** The API looks up a record or queries the Authorization Server via token introspection.
- **Opaque refresh token:** The client holds a secret string and sends it to the token endpoint; the AS checks state, client binding, and rotation.
- **JWT ID token:** The OIDC Client checks the issuer, audience matching its own client, signature, and OIDC rules.

**Do not infer that "seeing three dot-separated segments definitely means an access token"**. A three-part string could be an unverified JWT, an ID token, a JWT from another issuer, or forged content. Conversely, an opaque access token can be completely valid even though it cannot be decoded into JSON.

### 2.1. "Opaque" does not always mean a random string

A **random reference token** is usually opaque: it only has meaning when looked up in the right state store. However, an opaque token **can also contain internal structure**, such as an encrypted blob or a proprietary-formatted string that the Resource Server must not interpret. "Opaque" describes **the interface and expectation of the recipient**, not a commitment to a specific string-generation algorithm.

Even when an Authorization Server issues JWT access tokens, the client **should treat the access token as opaque to the client itself**: do not depend on internal claims not guaranteed by the API contract. The Resource Server is the party that applies the corresponding token profile.

## 3. JWT: structured tokens and claims

JWT (JSON Web Token, RFC 7519) defines a set of claims represented in JSON along with protection mechanisms in the JOSE ecosystem. A very common form is **JWS Compact Serialization** consisting of three segments:

~~~text
BASE64URL(protected_header).BASE64URL(payload).BASE64URL(signature)
~~~

Truncated display example, **not a valid token for real use**:

~~~text
eyJhbGciOiJSUzI1NiIsImtpZCI6ImtleS0yMDI2In0.
eyJpc3MiOiJodHRwczovL2xvZ2luLmV4YW1wbGUuY29tIn0.
<signature-bytes-base64url>
~~~

In actual transmission, the three parts appear on **one continuous line**, without inserted line breaks or `< >` markers.

### 3.1. The header specifies how to verify cryptographic protection

Example protected header:

~~~json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "signing-key-2026"
}
~~~

- `alg`: the signature algorithm declared by the token. **The Resource Server must still check that this algorithm belongs to the allowlist** configured for the issuer; do not arbitrarily trust an unverified header.
- `typ`: token type hint. `at+jwt` is used in the JWT Profile for OAuth 2.0 Access Tokens (RFC 9068), helping reduce type confusion when validated by the validator according to the profile.
- `kid`: identifier to **select a key from an already trusted key set**; it is not proof that the key or issuer itself is trustworthy.

Do not let a token control loading keys from an arbitrary URL in the header, such as `jku`/`x5u`, and then trust that key. Metadata/JWKS discovery must be **bound to a configured issuer** and use a protected connection.

### 3.2. The payload contains claims

Example JWT access token issued for the orders API:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": ["orders-api"],
  "client_id": "shop-web",
  "scope": "orders:read orders:create",
  "iat": 1893452400,
  "nbf": 1893452400,
  "exp": 1893456000,
  "jti": "at-7f93"
}
~~~

| Claim | Role | Notes |
|---|---|---|
| `iss` | Issuer that issued the token | The API compares against a list of trusted issuers. |
| `sub` | Subject the token refers to | Can be a user **or a client/service**, depending on grant and profile. |
| `aud` | Intended Resource Server(s) for the token | Must contain the audience of the **current API**. |
| `scope` | Authorization scope | Does not replace permission checks on individual endpoints and resources. |
| `iat` | Issued-at timestamp | Not the time of the most recent login or MFA. |
| `nbf` | Not-before timestamp when validity begins | Must be checked if the token uses this claim. |
| `exp` | Expiration timestamp | The API rejects after this point according to clock and reasonable leeway. |
| `jti` | Token identifier | Used in audit/revocation if implemented by the system; **does not prevent replay on its own**. |
| `client_id` | Client bound to the token by the AS | Not a mandatory claim in every JWT profile. |

Specific claims vary by token profile and the AS–Resource Server contract. **Being able to decode JSON does not prove the claims are genuine.** Claims may only be trusted after verifying the signature or appropriate protection mechanism, issuer, audience, timestamps, token type, and policy.

### 3.3. Signed JWS and encrypted JWE are not the same

- **JWS** provides proof of **integrity and signing origin** (according to key, algorithm, and trust config). A JWS Compact JWT payload is usually readable after Base64URL decoding. **Signing does not mean encryption**.
- **JWE** protects confidentiality of encrypted content for a party holding the decryption key, with a corresponding integrity protection mechanism. Compact JWE typically has **five** parts, not three.
- **Nested JWTs** can exist (signed then encrypted, or other structures). A library and profile must specify the exact decryption, signature verification, and processing order steps.

Therefore, do not store passwords, API keys, sensitive personal information, or unnecessary internal data inside a **signed-only JWT** payload. A JWT is not a secret vault.

## 4. Random reference token: just a lookup key

One way to issue an opaque token is:

1. The AS uses a **CSPRNG** (cryptographically secure pseudorandom number generator) to generate a string with sufficiently large entropy.
2. The AS stores a **token record**: token identifier or hash, subject, client, scope, audience, expiry, status, and policy.
3. The AS returns the **secret token value** to the client; the client sends this value in the `Authorization: Bearer ...` header to the API.
4. The Resource Server **does not self-interpret the string**, but looks up the information at the AS (e.g., introspection) or at a delegated store.

Model:

~~~mermaid
flowchart LR
    AS[Authorization Server] -->|Generate random token| T[Secret token string]
    AS -->|Store hash + metadata| DB[(Token state store)]
    T -->|Issue to| C[Client]
    C -->|Bearer token| API[Resource Server]
    API -->|Trusted introspection / lookup| AS
    AS -->|Match state| DB
    AS -->|Active + minimal metadata| API
~~~

Key point: **the string itself does not need to carry claims**. The token's authority comes from the server-side record and validation policy, not from the API parsing characters in the string.

### 4.1. Randomness and unpredictability

When creating reference tokens, the critical requirements are **entropy** and **unpredictability**, not a string that "looks complex".

- Use the platform's CSPRNG; do not use `Math.random()`, `java.util.Random`, timestamps, sequential IDs, or a simple hash of an email/user ID.
- A common choice for a bearer reference token is **32 random bytes = 256 bits of entropy**, then encoded with unpadded Base64URL (about **43 characters**). This example illustrates a design with a wide safety margin; specific policy also depends on threat model and system standards.
- A minimum of 128 bits of entropy is often used for many randomly generated secrets; length selection must consider the number of issued tokens, lifetime, guessing feasibility, and rate-limiting controls.
- Base64URL, hex, or UUID **are just representations**. Encoding does not increase the entropy of the underlying data.
- A token must be freshly generated for each issuance. Avoid concatenating `userId + timestamp + secret` and assuming a long string is hard to guess without explicit cryptographic guarantees.

Approximate collision probability per the birthday problem:

\[
P(\text{collision}) \approx \frac{n(n-1)}{2^{k+1}}
\]

Where `n` is the number of independently generated tokens and `k` is the number of uniformly random bits. With `k=256`, collision probability is negligible at normal issuance scale; a **unique** constraint can still be designed in the store to detect anomalies.

### 4.2. Java example generating a reference token

~~~java
import java.security.SecureRandom;
import java.util.Base64;

public final class ReferenceTokenGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int TOKEN_BYTES = 32;

    public static String generate() {
        byte[] value = new byte[TOKEN_BYTES];
        RANDOM.nextBytes(value);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(value);
    }

    private ReferenceTokenGenerator() {}
}
~~~

This snippet only performs **random string generation**. To become a real access/refresh token, the AS must also manage metadata, issue to the right client/principal, handle expiry, scope, audience, state, abuse prevention, safe logging, and revocation mechanisms. **Never print the token to logs** to prove generation succeeded.

## 5. How is a JWT trusted?

With an **asymmetrically signed JWT access token**, the AS holds the **private key** for signing; the API uses a trusted **public key** for verification. For example, the AS publishes public keys via JWKS, and the API binds that JWKS to a preconfigured issuer. Key rotation must support new keys and a reasonable transition period.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant API as Resource Server
    C->>AS: Valid OAuth grant
    AS->>AS: Determine audience, scope, claims, TTL
    AS->>AS: Sign JWT with issuing key
    AS-->>C: JWT access token
    C->>API: Authorization: Bearer JWT
    API->>API: Select trusted key by issuer/kid
    API->>API: Verify signature, algorithm, typ, iss, aud, exp/nbf
    API->>API: Check scope, principal, resource permissions
    API-->>C: 200 if authorized; otherwise 401/403
~~~

The Resource Server **does not necessarily have to call the AS on every request** once it has the keys and sufficient information for local verification. However, the API may still need state data (locked account, recently revoked permissions, tenant membership, denylist) to make the final decision.

### 5.1. Proper validator workflow

1. Only allow configured **issuers** and key sets; do not infer trust in the issuing source from an unverified `iss`.
2. Restrict **algorithms**/key types, never accept arbitrary `alg=none`, and do not fall into HMAC vs. RSA/ECDSA key-confusion vulnerabilities.
3. Verify the signature using a reputable library; key selection via `kid` must only happen within the valid key set.
4. Check `iss`, `aud`, `exp`, `nbf`, claim structure, bounded clock skew, and token type/profile (`typ` if required).
5. Check `scope`, role/permission, ownership/tenant, and business conditions **after** validation.
6. Enforce revocation/denylist policies or supplemental lookups when risk level requires invalidating tokens before `exp`.

Software frameworks may provide built-in validators, but **never assume every validator is enabled by default**, especially audience and resource-level authorization.

### 5.2. Do not confuse a valid signature with valid authorization

A token with `aud=payments-api` must not call `orders-api` even with the same issuer and a valid signature. A token with `scope=orders:read` must not call an order deletion endpoint. A token reading orders belonging to tenant Alpha must not read Beta's orders just because the user is signed in. **API authorization relies on the Resource Server's policy**, not merely on the presence of claims.

## 6. How is an opaque access token trusted?

With OAuth 2.0 Token Introspection (RFC 7662), the Resource Server asks the AS whether an opaque access token is still active and receives metadata:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant API as Resource Server
    participant AS as Authorization Server
    participant DB as Token Store
    C->>API: Authorization: Bearer opaque_token
    API->>AS: POST /introspect (API authenticates itself)
    AS->>DB: Find token / verify hash, expiry, revocation
    DB-->>AS: Metadata/state
    AS-->>API: active + valid token info
    API->>API: Check active, audience, scope, resource permissions
    API-->>C: Allow or deny
~~~

Example **introspection request** (illustrative values, do not use real tokens):

~~~http
POST /introspect HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <resource-server-credentials>

token=<opaque-access-token>&token_type_hint=access_token
~~~

`token_type_hint` is only a *hint* to help the server optimize lookup; it does not replace the AS verifying what kind of token it actually is. How the Resource Server authenticates to the AS (Basic, private_key_jwt, mTLS, etc.) depends on deployment configuration. TLS must be used, credentials protected, and who may introspect tokens restricted.

Example metadata response when active:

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

Metadata beyond `active` depends on the AS and contract. For `{"active": false}`, the API **must reject**; do not guess an "approximately valid" token or self-grant permissions from expired cached information. For `active=true`, the API still needs to check audience, scope, permission state, and tenant/resource policy. If metadata is insufficient to make a safe decision, **fail closed** or perform an additional trusted lookup.

### 6.1. Why is introspection not complete authorization?

Introspection answers whether a token is active and returns relevant metadata within the scope of what the AS provides. The AS usually does not know **which order, belonging to which user, which tenant, or whether locked** the Resource Server is currently processing. The API must perform object-level authorization against its own business data.

### 6.2. Availability dependency and caching

With online introspection, the API depends on the network and the AS. Results can be cached to reduce latency, but **caching "active=true" delays revocation taking effect**. Choose a cache TTL aligned with risk limits, expiry, and permission-update requirements. When the AS is unavailable and there is no policy-valid cached state, the API should **fail closed**, not accept every bearer token.

Some architectures use an API Gateway as a centralized introspection point, but downstream services should only trust results/gateway systems **that have been authenticated**, not `X-User-Id` or `X-Scope` headers that an external client could spoof.

## 7. Comparison table of formats and verification mechanisms

| Criterion | Self-contained JWT access token (typically JWS) | Random reference access token (opaque) |
|---|---|---|
| Wire string | Has header/payload/signature; payload can be decoded | Non-self-describing CSPRNG string |
| Metadata on subject/scope/audience | Resides in claims, if placed there by the issuer | Resides in state store / introspection metadata |
| API authenticity verification | Signature + issuer/audience/timestamps/token type | Lookup or introspection from a trusted source |
| Per-request AS dependency | Not strictly required once keys are obtained | Typically yes if introspected online; caching/other architectures can reduce |
| Early revocation | Requires additional state or waiting for token expiry | Server-side state changes can be visible early, depending on cache |
| Metadata exposure when client sees token | Signed, unencrypted JWT: payload is readable | Random string typically does not expose claims |
| Key / storage management | Requires managing signing keys, JWKS, rotation | Requires CSPRNG, token store, lookup/index, secret management |
| Multi-API scale | Convenient distributed verification if key distribution is solid | Incurs central lookup/state cost |
| Replay risk if token stolen | Yes if used as a bearer token | Yes if used as a bearer token |
| Prominent configuration risks | Wrong `alg`/`kid`/`aud`, token substitution, stale claims | Poor token entropy, store leak, lookup missing audience, stale cache |
| Rapidly changing permission data | Old claims may remain valid until `exp` | Metadata can update quickly if the API does not use stale cache |

No format is "automatically completely secure". **Signed JWTs can still be stolen**; random opaque tokens can also be guessed if entropy is poor or leaked in logs. Self-verification capability, revocation behavior, metadata confidentiality requirements, and operational costs are real architectural trade-offs.

### 7.1. To what extent is "Stateless JWT" true?

JWTs carry claims allowing local verification, but **actual authorization decisions** may still require a database or policy service. If immediate revocation, session state, or current membership checks are needed, a JWT system must also include an additional state component. "JWT = completely stateless" is an oversimplification that easily leads to flawed designs.

### 7.2. Does "Opaque" mandate introspection?

No. Standard OAuth introspection is one common approach. If the Resource Server and AS share a trusted token store, the API can look up records directly under an internal contract. Opaque tokens can also be handled by a dedicated gateway. What is mandatory is **a trusted verification source and clear policy**, not necessarily a specific network endpoint.

## 8. Token issuance and storage lifecycle

### 8.1. With JWT access tokens

A typical workflow:

1. The AS validates client/grant, identity/authorization, audience, and scope.
2. The AS selects minimal claims, short TTL, and policy-compliant key/algorithm.
3. The AS signs the token (or applies the appropriate protection profile) and returns it over a TLS channel.
4. The client stores the token according to environment risk (browser, mobile, server) and sends the bearer token to the API.
5. The API verifies the JWT, checks permissions, and processes the request; may rely on `exp` and supplemental state.
6. The AS rotates keys using trusted JWKS/metadata; the API updates keys properly.

**Do not distribute the private signing key to Resource Servers** when using asymmetric signatures: the API only needs the public key for verification. With HMAC, every party holding the shared secret can forge valid signatures, making the issuance/verification boundary harder to separate.

### 8.2. With random reference tokens

The AS may store data as follows:

~~~text
token_records
  token_lookup_hash    # HMAC-SHA-256 or SHA-256 per secure design
  token_type           # access / refresh
  subject_id
  client_id
  audience
  scopes
  issued_at
  expires_at
  revoked_at
  status
  token_family_id      # if refresh rotation needs to track families
~~~

**It is not necessary to store the raw token in plaintext**. For a random string with sufficient entropy, a **hash** or **HMAC** can be stored as a lookup key. When the client presents the token, the server computes the same value and matches it against the index/record. HMAC with an independent secret key adds defense-in-depth if the data store is compromised. The HMAC key must be properly managed, protected, and rotated.

Unlike user-chosen passwords, a 256-bit random token has high entropy; using a fast cryptographic hash can be appropriate for lookup. Do not mechanically apply "every secret must use bcrypt/Argon2" while ignoring efficient lookup requirements and the threat model. Conversely, if a "token" is built from a short ID, timestamp, or predictable data, **hashing cannot fix the underlying entropy problem**.

Pseudocode example of the store model:

~~~text
function issueOpaqueAccessToken(principal, client, audience, scopes, ttl):
    raw = base64url(cryptoSecureRandomBytes(32))
    key = HMAC_SHA256(serverLookupKey, raw)
    database.insert(
        lookupHash=key,
        type="access",
        principal=principal,
        client=client,
        audience=audience,
        scopes=scopes,
        expiresAt=now() + ttl,
        revoked=false
    )
    return raw

function introspectPresentedToken(raw):
    key = HMAC_SHA256(serverLookupKey, raw)
    record = database.findByLookupHash(key)

    if record is missing or record.revoked or now() >= record.expiresAt:
        return { active: false }

    return authorizedMetadataForCallingResourceServer(record)
~~~

This is pseudocode; real implementations need transactions/unique constraints, race condition protection, introspection endpoint authorization, secure secret key storage, timing-sensitive comparison considerations, rate limiting, monitoring, and error handling. Do not return excessive metadata to a Resource Server not authorized to introspect that token.

### 8.3. Client-side token storage

- **Backend/confidential client:** keep tokens in an access-controlled secret/session store, avoiding logs, unprotected backups, and telemetry.
- **Browser application:** consider a backend-for-frontend (BFF) pattern or `HttpOnly`/`Secure`/`SameSite` session cookies as appropriate to reduce token exposure to JavaScript; CSRF and XSS still need to be addressed per the threat model.
- **Mobile/native client:** use the platform's secure secret storage when available, limiting token appearances in logs or deep links.
- **Authorization header over TLS:** prefer `Authorization: Bearer <token>`; do not place bearer tokens in URLs/query strings because they easily leak into browser history, access logs, or referrers.

No storage mechanism provides absolute protection on an already compromised device or application; TTL, scope, anomaly detection, and revocation remain necessary.

## 9. Token format does not determine access vs. refresh

An AS may issue:

| Token | Possible formats | Where used |
|---|---|---|
| Access token for API | JWT or opaque reference | Client sends to **Resource Server** |
| Refresh token | Usually an opaque secret string; may be designed differently per profile | Client sends to **AS token endpoint** |
| ID token in OIDC | JWT per OIDC profile | **OIDC Client** verifies to process authentication result |

**A refresh token must not be accepted by a Resource Server** even if it appears structured like a JWT. A valid signature from the same AS does not turn an ID token into an access token either. Audience, token purpose/profile, and recipient-specific policies must be enforced.

### 9.1. Refresh token rotation and reuse detection

Refresh tokens typically have a longer lifetime than access tokens and must be strictly protected. When using **refresh token rotation**, the AS can:

1. Receive an active refresh token and check client binding/session/grant.
2. Invalidate the old token and issue a new refresh token along with a new access token.
3. Record the token family or grant relationship to detect reuse of old tokens.
4. When suspicious reuse is detected, apply policy to revoke the family/session, require re-authentication, or investigate.

**Issuing a new access token after refresh does not mean the user just re-authenticated with MFA**. If an API requires authentication recency, it must rely on evidence such as `auth_time` under an assurance contract, not use the access token's `iat` as a substitute.

## 10. Token revocation and post-logout behavior

### 10.1. Self-verifying JWT

When a Resource Server only checks the signature and `exp`, an issued JWT can remain accepted until expiration even if the user just logged out, the account was locked, or roles were downgraded. To invalidate early, you can:

- Use short access token TTLs.
- Check session/grant/principal state, token version, or an appropriate `jti`/hash denylist.
- Use revocation/introspection or supplemental state mechanisms for sensitive resources.
- Revoke the refresh token to prevent issuing new access tokens; note that this **does not automatically revoke** all previously issued access JWTs.

### 10.2. Opaque reference token

The AS can set `revoked_at` or `status=revoked` in its store. If the API introspects online and the AS checks that state, the token will return `active=false`. However, **caching at the API/gateway can delay enforcement**; acceptable delay bounds must be defined.

### 10.3. Do not equate "logout" with "revocation everywhere"

Client logout, OP logout, refresh token revocation, and access token invalidation are actions with different mechanisms, scopes, and latencies. Design documentation should explicitly state which tokens are affected, where, when, and how it is tested.

## 11. Replay: which token is vulnerable to abuse?

If both JWT and opaque tokens are used as **bearer tokens**, any party holding a valid copy of the token can replay it to the API within its capabilities/permissions. Verifying a JWT signature or introspecting an opaque token **does not by itself prove the request sender is the original legitimate subject**.

Mitigations include:

1. Protect TLS, avoid leaking tokens into URLs, logs, analytics, crash reports, or error messages.
2. Short-lived access tokens; constrain audience/scope/tenant and limit permissions on resources.
3. Refresh token rotation and reuse detection; protect clients and secret storage.
4. Use **DPoP** or **mTLS sender-constrained tokens** when supported by the architecture. The API must verify binding between the token and key/certificate, proof of key possession, and protocol anti-replay conditions.
5. For sensitive transactions, use step-up authentication, transaction authorization, idempotency, and appropriate risk checks.

**`jti` is only an ID; it does not prevent replay on its own.** To handle replay via `jti`, the system must maintain state and specific acceptance rules. Similarly, a random token with 256 bits of entropy can still be replayed **once stolen**.

## 12. Format-specific security risks

### 12.1. JWT

| Mistake | Why is it dangerous? | Defense |
|---|---|---|
| Only Base64URL-decoding and trusting payload | Attacker sets `sub`/`scope`/`aud` arbitrarily | Verify signature/token type before using claims |
| Skipping `iss` or `aud` | Tokens from other issuers or for other APIs are wrongly accepted | Configure exact issuing source and audience |
| Letting header determine arbitrary keys | Attacker points `jku` to their own JWKS | Only accept keys from trusted issuer/config |
| Accepting arbitrary `alg` | Vulnerable to algorithm confusion/`none` attacks | Whitelist algorithms and key types |
| Confusing ID token and access token | Valid signature but wrong token purpose | Verify token profile/`typ`/audience/claims per contract |
| JWT contains secret information | JWS payload is readable | Do not include sensitive data unless appropriate encryption is used |
| Stale permission claims | Membership/role changes while token remains valid | Short TTL, state lookup, or revocation mechanism |

### 12.2. Opaque reference token

| Mistake | Why is it dangerous? | Defense |
|---|---|---|
| Generated from timestamp/sequential ID | Predictable tokens | Use CSPRNG and adequate entropy |
| Storing raw tokens in DB/logs | DB or log leak allows direct token reuse | Store hash/HMAC where appropriate, redact logs |
| Looking up hash without checking expiry/revocation | Expired tokens stay active | Check full lifecycle and status |
| Introspection returning excessive metadata | Underprivileged callers obtain subject details | Authenticate Resource Server, authorize response fields |
| Checking only `active=true` | Accepts tokens with wrong audience/scope | Check token purpose, audience, scope, resource policy |
| Caching `active` for too long | Revocation does not take effect as expected | TTL, cache invalidation, fail closed when uncertain |
| Network-dependent token store unavailable | API hangs/denies or fails open | Design high availability, timeouts, safe caching, fail closed |

### 12.3. Mistakes applicable to both

- Accepting a well-formed access token without checking object-level authorization (**BOLA/IDOR**) or tenant boundaries.
- Accepting a refresh token or ID token as an access token.
- Assuming "validly signed token" means "authorized for every operation".
- Failing to distinguish a client credentials principal from an end user.
- Placing an access token in a cookie or header while omitting CSRF/XSS protections suited to the actual model.
- Forwarding tokens across APIs without verifying each Resource Server's **audience**.
- Failing to distinguish a tampered token from a copied token: cryptography protects integrity, but a copied bearer token can still be used.

## 13. Choosing an architecture based on requirements

Suppose a system has 25 microservices requiring low latency, yet some financial APIs need rapid revocation.

| Requirement | Considerations | Risks to manage |
|---|---|---|
| Many APIs verifying independently, AS not needed online per request | Asymmetrically signed JWT access token, short TTL, JWKS rotation | Validators must be consistent; claims/permissions can be stale |
| Early revocation and centralized session management | Opaque reference + introspection or stateful validation | Latency, load, and AS availability; `active` caching |
| Permissions change frequently per tenant/resource | Can use **any format**, but API/PDP still checks current membership/resource | Do not embed stale roles in tokens and treat them as permanent truth |
| Avoid exposing claims to clients | Opaque random; or appropriate encryption if structured tokens are needed | Protect token store, encryption, and key management |
| Need to reduce replay if token is copied | Sender-constrained DPoP/mTLS on supported formats | Verify actual possession/binding, not just adding a claim |
| Small app, one API and AS in the same trust domain | Random reference + internal lookup can be simple | Secure store management, expiry, revocation, and lookup |
| Every request must verify account status | Lookup/introspection or JWT combined with state check | Do not treat self-contained JWTs as sufficient for all authorization facts |

A system can **combine approaches**: short-TTL JWT access tokens for moderate-risk APIs; opaque access tokens/online authorization for operations requiring rapid revocation; separately protected refresh tokens. An architecture does not have to choose a single format for every token type.

## 14. Retail API design example

Suppose:

- Authorization Server: `https://login.example.com`.
- Resource Server: `orders-api`.
- Client: `shop-web`.
- Endpoint `GET /orders/42` requires scope `orders:read` and permission on order 42.

### 14.1. When choosing JWT access tokens

~~~text
bearer = request.Authorization
claims = trustedJwtVerifier.verify(
    bearer,
    trustedIssuer = "https://login.example.com",
    audience = "orders-api",
    allowedAlgorithmsAndKeys = serverConfiguration,
    requiredTokenProfile = "access"
)
if claims.invalid:
    return 401
if "orders:read" not in claims.scopes:
    return 403
if not orderPolicy.canRead(claims.subject, orderId=42):
    return 403
return 200
~~~

### 14.2. When choosing opaque reference access tokens

~~~text
bearer = request.Authorization
metadata = trustedIntrospectionClient.introspect(bearer)
if metadata.active != true:
    return 401
if metadata.audience does not include "orders-api":
    return 401
if metadata.type is known and metadata.type != "access":
    return 401
if "orders:read" not in metadata.scopes:
    return 403
if not orderPolicy.canRead(metadata.subject, orderId=42):
    return 403
return 200
~~~

Pseudocode illustrates only **decision points**, not full cryptographic verification or framework integration. For both, the Resource Server must enforce policies against leaking out-of-bounds resource state and ensure consistent error handling.

### 14.3. With Spring Security

Spring Security OAuth2 Resource Server supports choosing either a **JWT decoder** or **opaque token introspection**. With JWT, configuring issuer/JWKS does not mean audience is always checked per application requirements: verify actual validator/configuration behavior. With opaque tokens, configure the introspection endpoint and Resource Server credentials, then reliably map metadata to principal/authorities.

Regardless of configuration, a scope annotation like `hasAuthority('SCOPE_orders:read')` is still **insufficient** to guarantee a user may view order 42. Check ownership and tenant at the service/repository layer.

## 15. Hands-on exercises

### Exercise 1 — Classify tokens

| Token description | Format/purpose | Appropriate verifier |
|---|---|---|
| `header.payload.signature`, `aud=orders-api`, used to call GET /orders | JWT access token *if* properly verified | Orders Resource Server |
| 256-bit random string, sent to GET /orders | Opaque reference access token *if* issued by AS for the API | Orders Resource Server via lookup/introspection |
| Random string, used to request a new access token | Opaque refresh token | Authorization Server / token endpoint |
| JWT with `aud=shop-web` and OIDC authentication claims | ID token | OIDC Client `shop-web` |
| Well-structured JWT from an unknown issuer | Untrusted | API rejects if issuer is not configured |

Note: do not determine token type **solely from string shape**. You must know the issuance purpose and trust contract.

### Exercise 2 — Choose verification approach

A project has two systems:

1. **API A** reads reports at thousands of requests per second, tolerating slight permission-change latency up to the access token TTL. Recommendation: short-lived JWT, asymmetric signature, explicit audience and scope, resource policy check; add state checks if special requirements arise.
2. **API B** modifies banking details, requiring near-immediate permission revocation. Recommendation: opaque + introspection/state lookup or JWT + online state check, risk-appropriate TTL/cache, plus step-up/transaction authorization when needed.

Never conclude "A must use JWT, B must use opaque". These are choices **driven by operational requirements**.

### Exercise 3 — Fix dangerous designs

One team proposes generating tokens as follows:

~~~text
token = base64(userId + ":" + timestamp)
database[token] = scope + expiry
~~~

**Issue:** token content is predictable; Base64 adds no entropy, and attackers can infer or brute-force it. Fix by using `base64url(CSPRNG(32 bytes))`, storing a hash/HMAC as the lookup key, binding metadata/expiry/client/audience, enforcing authorization, and adding rate limits.

Another team lets the API accept any JWT the library can decode and immediately uses `scope`. **Issue:** decode is not verify; must enforce issuer, algorithm/key, signature, audience, timestamps, token profile, and then check authorization.

### Exercise 4 — Negative test matrix

- JWT with bad signature, wrong issuer, wrong audience, expired, future `nbf`, disallowed `alg`, unknown `kid`, or fake key URL.
- JWT ID token sent to an access-token endpoint: reject.
- JWT with valid scope but lacking permission on an order belonging to another user/tenant: reject.
- Opaque token generated with weak RNG: test/audit generation quality; never use predictable generation.
- Revoked/expired opaque token: introspection returns inactive and API rejects.
- Active opaque token whose scope/audience does not match the API: reject.
- Slow/unreachable introspection: fail-closed behavior per policy.
- JWT access token after logout still within `exp`: verify revocation behavior **matches architectural commitments**, not assumptions.
- Token leaked via logs and replayed: verify TTL/scope limits, sender binding if implemented, and anomaly detection.
- JWT key rotation: API accepts the new key properly and stops accepting retired keys per policy.

## 16. Implementation checklist

- [ ] Separated **token format** from **purpose** (access, refresh, ID).
- [ ] If using JWT: verified signature, issuer, audience, exp/nbf, algorithm, key, token type, and policy.
- [ ] Did not trust JWT claims merely because they decoded; rejected arbitrary `alg=none` or token-specified key URLs.
- [ ] If using reference tokens: generated with CSPRNG of sufficient entropy; avoided predictable timestamps/IDs.
- [ ] Have protected token store/lookup hash, expiry, status, revocation, and introspection authorization.
- [ ] Did not place sensitive secrets inside readable JWT JWS payloads.
- [ ] Prevented ID tokens/refresh tokens from calling Resource Servers; blocked tokens with wrong audience.
- [ ] API checks scope and resource/tenant permissions separately, even when the token is valid.
- [ ] Defined TTL, logout, refresh rotation, revocation, and caching strategies matching enforcement requirements.
- [ ] Tokens stored and transmitted securely, never in URLs/logs; mitigations in place for theft/replay.
- [ ] Added negative tests for forged tokens, wrong type, wrong issuer/audience, expired, revoked, and insufficient permissions.
- [ ] Defined safe fail behavior when keys/JWKS or AS introspection are unavailable.

**Key takeaway:** JWT is a **structured format**, typically allowing APIs to verify signatures and claims themselves; a random reference token is an **unpredictable secret** that the server resolves to metadata. Opaque is a broader concept than random. Both can serve as access tokens; both must be properly issued, verified, and authorized, while protecting the lifecycle against leakage, delayed revocation, and replay.

### Standard references

- **RFC 7519** — JSON Web Token (JWT).
- **RFC 7515** — JSON Web Signature (JWS).
- **RFC 7516** — JSON Web Encryption (JWE).
- **RFC 7517** — JSON Web Key (JWK), used with JWKS key sets.
- **RFC 8725** — JSON Web Token Best Current Practices.
- **RFC 9068** — JWT Profile for OAuth 2.0 Access Tokens.
- **RFC 6749** — OAuth 2.0 Authorization Framework (access/refresh token).
- **RFC 6750** — OAuth 2.0 Bearer Token Usage.
- **RFC 7662** — OAuth 2.0 Token Introspection.
- **RFC 7009** — OAuth 2.0 Token Revocation.
- **RFC 9449** — OAuth 2.0 Demonstrating Proof of Possession (DPoP).
- **RFC 9700** — Best Current Practice for OAuth 2.0 Security.
- **OpenID Connect Core 1.0** — ID token and verification rules.
