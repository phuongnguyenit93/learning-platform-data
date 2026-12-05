# Private Key JWT

**Chapter:** Client authentication  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

In OAuth 2.0, the **Authorization Server (AS)** needs to identify which application is calling the token endpoint and whether that application is permitted to use the requested grant. For a **confidential Client** capable of protecting a private key, one authentication method is **`private_key_jwt`**: the Client creates a **JWT assertion signed with a private key** and sends it to the AS; the AS verifies the signature using the public key registered for the Client.

The easiest thing to confuse is that there are **two completely different types of tokens/values** in the same transaction:

- **Client assertion JWT:** proof of **Client authentication at the AS**, very short-lived, with an audience targeting the **AS**. The Client creates and signs this assertion itself.
- **OAuth access token:** a credential **issued by the AS** after verifying the Client and grant. The access token may be an **opaque token** carrying no readable claims; it has an audience targeting the **Resource Server (RS)** and is verified by the RS, typically via **introspection (RFC 7662)**.

**Using `private_key_jwt` does not mean the access token must be a JWT.** An AS can authenticate a Client with a digitally signed JWT yet issue an opaque access token, maintaining scope, audience, expiration, and revocation state on the AS side.

This lesson covers the nature of `private_key_jwt`, public key registration, creating and verifying JWT assertions, anti-replay requirements, key lifecycle management, error handling, and the relationship with opaque access tokens in a secure OAuth 2.0 system.

## 1. Why is OAuth Client authentication needed?

`client_id` is a **public identifier**, not a password. If the token endpoint only checked the `client_id=orders-bff` parameter without verifying corresponding proof, another party could claim to be the `orders-bff` application.

For a confidential Client, the AS uses a **registered Client authentication method** to confirm that the party requesting a token controls the Client's credentials. In `private_key_jwt`, the underlying credential is the **private key**, while the JWT assertion is **proof generated specifically for one request within a short time window**.

| Component | Role in the example |
|---|---|
| **Confidential OAuth Client** | `orders-bff`, a backend with a private keystore or signing access via KMS/HSM. |
| **Authorization Server** | `https://auth.example.test`, manages Client registration and the token endpoint. |
| **Public key/JWKS** | Signature verification material trusted by the AS and bound to `orders-bff`. |
| **Private key** | Only the Client or a trusted signing service is allowed to use it; never sent to the AS. |
| **Resource Server** | `orders-api`, receives access tokens issued by the AS. |

### Client authentication differs from user authentication

`private_key_jwt` proves that the **OAuth Client** is presenting valid signed proof. It **does not authenticate the end user** and does not grant access on the user's behalf if the grant conditions are not met.

In the Authorization Code flow, the AS must also authenticate/evaluate user permissions and check the authorization code and PKCE. In Client Credentials, the AS checks the service permissions of the Client itself. Successful Client authentication **does not automatically grant every scope/audience**.

## 2. How does Private Key JWT differ from other mechanisms?

| Mechanism | Credential/proof at AS | Typical suitable scenario | Main limitations |
|---|---|---|---|
| **`client_secret_basic`** | Client secret sent via HTTP Basic over TLS. | Confidential Client with a secure secret store. | Symmetric secret must be protected on both Client and AS sides. |
| **`client_secret_post`** | Client secret in the token request body. | When allowed by AS, though usually less preferred. | Secret can easily leak into logs/body captures; needs tight protection. |
| **`private_key_jwt`** | JWT assertion signed by a private key; AS verifies via registered public key. | Backend/daemon capable of protecting keys and asymmetric signing. | Requires key management, clocks, anti-replay, and key rotation. |
| **`client_secret_jwt`** | JWT assertion signed with a shared secret. | Environments supporting this symmetric JWT method. | Still requires sharing and protecting the secret on both sides. |
| **mTLS client authentication** | Client proves possession of private key via TLS handshake and certificate. | Systems with suitable PKI/mTLS. | Certificate/TLS operations and proxy boundaries are more complex. |
| **Public Client + PKCE** | No client secret/private key that can be kept confidential like a confidential Client. | SPA or native app. | PKCE protects the authorization code, **not confidential Client authentication**. |

**Do not place the private key of `private_key_jwt` in browser-run JavaScript or hardcode it in mobile apps.** Those environments cannot keep a static credential confidential from users or anyone inspecting the app. To use `private_key_jwt`, place the signing component in a backend capable of protecting keys, such as a Backend for Frontend (BFF) model.

### Nor is it the JWT Bearer Authorization Grant

RFC 7523 allows JWT assertions to be used for **two different purposes**:

1. **Client authentication:** uses `client_assertion_type` and `client_assertion` parameters to authenticate the Client, while `grant_type` can still be `authorization_code`, `client_credentials`, or `refresh_token`.
2. **JWT Bearer Authorization Grant:** uses `grant_type=urn:ietf:params:oauth:grant-type:jwt-bearer` and the `assertion` parameter as a *grant* per AS policy.

The two mechanisms can both use JWTs, but **must not be conflated**. `private_key_jwt` in this lesson is a **Client authentication method**, not a requirement that all Clients switch to the JWT Bearer Grant.

## 3. Registering the Client and public key with the Authorization Server

Before using `private_key_jwt`, the Client needs to be registered with the AS. A conceptual configuration record:

```json
{
  "client_id": "orders-bff",
  "token_endpoint_auth_method": "private_key_jwt",
  "token_endpoint_auth_signing_alg": "PS256",
  "jwks_uri": "https://keys.example.test/orders-bff/jwks.json",
  "grant_types": ["authorization_code", "refresh_token"]
}
```

The example above is illustrative; the AS may use **static registration** instead of Dynamic Client Registration. Metadata names `token_endpoint_auth_method`, `token_endpoint_auth_signing_alg`, and `jwks_uri` relate to corresponding registration/discovery specifications; not every product supports all fields or the same algorithms.

Specifically:

- **`client_id`** identifies the Client within the AS scope, **not a secret**.
- **`token_endpoint_auth_method=private_key_jwt`** indicates the authentication method required by the AS.
- **`token_endpoint_auth_signing_alg`** is the agreed signing algorithm. Some ASs use a system-level allowlist of algorithms or a separate policy.
- **`jwks_uri`** is the address from which the AS fetches **public keys** from a trusted registered source. Another implementation might register the `jwks` document directly.
- **`grant_types`** limits the grants the Client is allowed to use. Authenticating with a private key does not bypass this restriction.

### Public JWKS example

The AS can obtain the Client's verification keys via a **JSON Web Key Set (JWKS)**:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "orders-bff-key-2026-12",
      "use": "sig",
      "alg": "PS256",
      "n": "BASE64URL_PUBLIC_MODULUS_EXAMPLE",
      "e": "AQAB"
    }
  ]
}
```

**The key values here are placeholders, not a valid RSA key.** The JWK/JWKS specification is described in RFC 7517. The `kid` field helps identify which key is used when multiple public keys exist; it **is not standalone proof that a key is trusted**. The AS must still bind the selected key to **the exact Client's registration**.

**Never publish private JWK components** such as `d`, `p`, `q`, or a PEM private key. The Client publishes only the **public** portion; the private key must reside where signing permissions can be protected, such as an appropriate secret manager, KMS, or HSM.

### May the AS fetch keys from any URL in the JWT header?

No. A JWT can contain key-related headers such as `kid`, `jku`, or `x5u`. The AS **must not treat a URL self-specified by the assertion as a trusted key source**, otherwise an attacker can direct the AS to load their key or cause SSRF.

Use only **registered and authorized public key sources** for the Client. If using a JWKS URI, enforce TLS protection, host/address restrictions, redirect limits, load timeouts, size limits, caching, and rotation management to avoid SSRF/supply-chain flaws.

## 4. What does a JWT assertion contain?

A JWT assertion is a **JWS (digitally signed JWT)** per RFC 7515/7519, typically with three Base64URL segments:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

Unlike an opaque access token, a JWT assertion has a **header and payload readable after Base64URL decoding**. Readable does not mean trustworthy: **the AS may only trust claims after verifying the signature and all relevant conditions**.

### Protected header example

```json
{
  "alg": "PS256",
  "typ": "JWT",
  "kid": "orders-bff-key-2026-12"
}
```

`alg` indicates the signing algorithm; it must match the **allowlist configured by the AS for the Client**. `kid` helps select the right **registered** public key. `typ` here is illustrative metadata and does not replace identifying **that this is a client assertion** in the token endpoint context.

Do not let the Client choose an arbitrary algorithm or use `alg=none`. `private_key_jwt` requires an **asymmetric signature** supported by the AS, never switching to `HS256` based on data received from the JWT.

### Payload example

```json
{
  "iss": "orders-bff",
  "sub": "orders-bff",
  "aud": "https://auth.example.test/oauth2/token",
  "iat": 1893455400,
  "exp": 1893455460,
  "jti": "assertion-7f8e2c19-unique"
}
```

The epoch values and identifiers above are illustrative only; `exp - iat = 60` seconds. A real client assertion must be freshly generated at the current time and signed with a protected private key.

| Claim | Meaning and verification |
|---|---|
| **`iss` (issuer)** | In JWT client authentication per RFC 7523, the **identifier of the Client** issuing the assertion; must match the authenticated Client. |
| **`sub` (subject)** | In Client authentication, also the **`client_id`**, not the end user's ID. |
| **`aud` (audience)** | Identifier of the **Authorization Server** receiving the assertion; typically the **token endpoint** URL per the AS contract. |
| **`exp` (expiration time)** | Absolute expiration timestamp in epoch seconds; mandatory for JWT assertions. The AS must reject when expired and may limit validity duration. |
| **`iat` (issued at)** | Time the assertion was created; aids in checking “too old” assertions and clock skew per policy. |
| **`nbf` (not before)** | Optional; reject assertion before this timestamp when used. |
| **`jti` (JWT ID)** | Unique value of the assertion for **anti-replay**; should be mandatory in security policy with single-use checking. |

RFC 7523 requires the core claims `iss`, `sub`, `aud`, and `exp` in a JWT client assertion. `jti` is an optional claim in the foundational RFC 7523 description; `private_key_jwt` profiles/implementations may impose stricter anti-reuse requirements. In production designs, **require unique, single-use `jti`** unless a security-analyzed contract specifies otherwise.

### Assertion audience is not the access token audience

| Value | Who is the recipient? | Example |
|---|---|---|
| **JWT client assertion `aud`** | **Authorization Server** needing to authenticate the Client. | `https://auth.example.test/oauth2/token`. |
| **Opaque access token `aud`** | **Resource Server** receiving the token to serve APIs. | `api://orders`. |

A critical mistake is setting `aud=api://orders` for a client assertion and expecting the token endpoint to accept it. Conversely, an RS must not accept a client assertion because its audience is solely for the AS.

Regarding syntax and accepted audience values, standards/profiles allow the AS to define valid audience identifiers; **follow the AS's contract**. Do not treat the token endpoint URL and issuer URL as equivalent for string matching unless the AS specifies so.

## 5. Client-side workflow to create a private key JWT

A backend Client can follow this workflow:

1. Read the trusted **AS/token endpoint** configuration and the Client's own `client_id`.
2. Obtain signing access via KMS/HSM or a securely managed private key.
3. Build a **protected header** with the registered signing algorithm and `kid` identifying the right key.
4. Build a fresh payload containing `iss=client_id`, `sub=client_id`, `aud` matching the AS, `exp` very close to now, `iat`, and a new `jti`.
5. Sign the exact **JWS signing input** using the registered asymmetric algorithm.
6. Send the JWT assertion in the **token request body over HTTPS**. Do not put the JWT in URLs, analytics, or logs.
7. Handle token responses and any errors without reusing an expired/consumed assertion.

### Pseudocode for creating an assertion

```text
function create_client_assertion(client_config, signing_service):
    now = trusted_utc_epoch_seconds()

    header = {
      "alg": client_config.allowed_signing_alg,
      "kid": client_config.active_public_key_id,
      "typ": "JWT"
    }

    payload = {
      "iss": client_config.client_id,
      "sub": client_config.client_id,
      "aud": client_config.AS_expected_audience,
      "iat": now,
      "exp": now + 60,
      "jti": secure_unique_id()
    }

    return sign_JWS_with_protected_header(
      header, payload, signing_service
    )
```

A **60-second** lifetime is only an illustrative operational choice, **not a mandatory TTL from RFC 7523**. The AS needs to enforce maximum lifetime limits, clock skew tolerance, and anti-replay policies appropriately. If the Client and AS clocks drift, synchronize clocks rather than inflating `exp` to multiple hours.

### TypeScript example using a JOSE library

This code snippet **illustrates application-level API usage**, assuming `privateKey` has been securely loaded as supported by the library provider:

```typescript
import { SignJWT } from "jose";

async function makePrivateKeyJwt(
  clientId: string,
  tokenEndpoint: string,
  keyId: string,
  privateKey: CryptoKey
): Promise<string> {
  const now = Math.floor(Date.now() / 1000);
  const jti = crypto.randomUUID();

  return new SignJWT({})
    .setProtectedHeader({
      alg: "PS256",
      typ: "JWT",
      kid: keyId
    })
    .setIssuer(clientId)
    .setSubject(clientId)
    .setAudience(tokenEndpoint)
    .setIssuedAt(now)
    .setExpirationTime(now + 60)
    .setJti(jti)
    .sign(privateKey);
}
```

**Limitations:** this snippet only constructs the JWT; **it does not implement a keystore, OAuth response validation, PKCE, AS-side anti-replay, or error handling**. Actual key types and algorithms must match the library/AS environment. Do not hardcode private keys in source, frontend files, debug-exposed environment variables, container images, or CI output.

With KMS/HSM holding non-exportable keys, JWS signing needs to integrate the signing API or a compatible adapter library; **exporting the private key into application memory is not required** just to use `private_key_jwt`.

## 6. Sending a private key JWT to the token endpoint

**`private_key_jwt` is sent via two form parameters**:

- `client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer`.
- `client_assertion=<signed JWT>`.

### Example with Client Credentials

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&client_id=orders-bff&scope=orders%3Aread&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&client_assertion=BASE64URL_HEADER.BASE64URL_PAYLOAD.BASE64URL_SIGNATURE
```

`BASE64URL_HEADER.BASE64URL_PAYLOAD.BASE64URL_SIGNATURE` is a **structure-illustrating placeholder**, not a validly signed JWT. The token request must use **proper form encoding** to avoid corrupting parameter characters. Do not also send `Authorization: Basic` or another `client_secret` if the AS requires exactly one Client authentication method.

`grant_type=client_credentials` does not change simply because the Client authenticates via `private_key_jwt`. That is the **grant**, whereas `private_key_jwt` is the **Client authentication mechanism**.

After the AS verifies the assertion **and** the grant's permissions, it can return an **opaque access token**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opa_DEMO_CSPRNG_RANDOM_SECRET",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

The token response above is **not** a JWT assertion. `expires_in=600` indicates the lifetime of the **access token** in seconds; it is not used to validate the JWT assertion's lifetime, which has its own `exp`.

### Example with Authorization Code + PKCE

A confidential web Client with a user can send:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE_EXAMPLE&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=VERIFIER_EXAMPLE&client_id=orders-bff&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&client_assertion=BASE64URL_HEADER.BASE64URL_PAYLOAD.BASE64URL_SIGNATURE
```

Here, the AS needs to check **both sets of conditions**:

1. **Client authentication:** private key JWT signature, claims, expiration, AS audience, and anti-replay.
2. **Authorization Code grant:** code belongs to the right Client, unused/unexpired, matching `redirect_uri`, and `code_verifier` matches the PKCE challenge.

Private key JWT **does not replace PKCE** and does not prove the user granted sufficient scopes. With the refresh token grant, the Client can also use private key JWT to authenticate at the token endpoint per contract, yet the AS must still check the refresh token, Client binding, rotation, and new token issuance policies.

## 7. How does the Authorization Server verify a JWT assertion?

The AS must treat the JWT assertion as **untrusted input** until all checks complete. A safe algorithm should follow this order:

1. **Check request and Client registration:** token endpoint over HTTPS; valid `client_assertion_type`; identify Client and confirm `private_key_jwt` method is allowed; do not accept multiple ambiguous auth methods simultaneously.
2. **Resource limits:** request/JWT size, number of claims/headers, JSON depth, signature verification time and cost.
3. **Read protected header to locate candidate key:** only accept algorithms **configured for the Client**, do not trust self-declared `alg` to override policy; `kid` only selects from keys bound to the Client.
4. **Verify JWS signature** using the exact Client's public key; reject `alg=none`, disallowed symmetric algorithms, and mismatched keys.
5. **Check claims:** `iss`/`sub` match `client_id`, `aud` targets the AS accurately, `exp` is unexpired and TTL within limits; `iat`/`nbf` per policy and bounded clock skew.
6. **Anti-replay:** if `jti` is required, verify uniqueness per Client/issuer within the validity window and mark as used with an atomic operation.
7. **Only then evaluate the grant:** check authorization code/PKCE or client credentials/refresh token, scope, resource/audience, expiration, and permissions.
8. **Commit token/grant state** before returning the opaque access token to the Client; verification or storage failures must never be bypassed to issue a token.

### Pseudocode at the Authorization Server

```text
function authenticate_private_key_jwt(token_request):
    client = lookup_registered_client(token_request.client_id)
    if client is absent or client.auth_method != "private_key_jwt":
        return invalid_client

    if token_request.has_multiple_client_auth_methods:
        return invalid_request
    if token_request.client_assertion_type != EXPECTED_ASSERTION_TYPE:
        return invalid_request

    jwt = parse_JWS_strictly(token_request.client_assertion)
    if jwt malformed or oversized:
        return invalid_client

    if jwt.header.alg not in client.registered_allowed_asymmetric_algs:
        return invalid_client
    key = select_key_from_registered_client_JWKS(client, jwt.header.kid)
    if key absent or key.alg_incompatible:
        return invalid_client
    if not verify_JWS_signature(jwt, key):
        return invalid_client

    now = trusted_AS_epoch_seconds()
    if jwt.iss != client.client_id or jwt.sub != client.client_id:
        return invalid_client
    if not exactly_allowed_AS_audience(jwt.aud, client):
        return invalid_client
    if jwt.exp is missing_or_invalid or now >= jwt.exp:
        return invalid_client
    if jwt.exp - now > client.max_assertion_lifetime:
        return invalid_client
    if jwt.nbf_is_future_beyond_allowed_skew:
        return invalid_client
    if jwt.iat_is_unacceptable:
        return invalid_client

    if client.policy_requires_jti:
        if jwt.jti is missing_or_invalid:
            return invalid_client
        if not atomic_mark_jti_as_unused_then_consume(
            trusted_issuer, client.client_id, jwt.jti, jwt.exp
        ):
            return invalid_client

    return AUTHENTICATED_CLIENT(client)
```

This is **pseudocode, not complete JWT verification code**. An actual implementation requires a trusted JOSE library, claim data-type validation policies, handling of `aud` formats accepted by the AS, clock synchronization, algorithm restrictions, and multi-key management. Marking `jti` must ensure atomicity when the token endpoint runs across multiple nodes.

### Why is signature verification alone insufficient?

An assertion with a valid signature can still be:

- **Expired**, created many days earlier.
- **Intended for another AS**, leading to cross-endpoint assertion abuse.
- **Replayed** while still within its expiration window.
- **Tied to a different Client** if the AS selects the wrong public key or fails to verify `iss`/`sub`.
- **Requesting a disallowed grant**, even though Client authentication succeeded.

Therefore, the AS must verify **signature + claims + audience + replay + Client registration + grant policy** before issuing a token.

## 8. Anti-replay: short-lived JWTs are not enough

An attacker who obtains a validly signed JWT assertion can attempt to resend it before `exp` is reached. Unlike a private key, a JWT assertion is **signed proof that can be copied**. TLS and keeping requests confidential are necessary, but a secure design also needs replay protection.

### Unique `jti` and single-use verification

For example, the Client generates a fresh `jti` for every assertion:

```json
{
  "iss": "orders-bff",
  "sub": "orders-bff",
  "aud": "https://auth.example.test/oauth2/token",
  "iat": 1893455400,
  "exp": 1893455460,
  "jti": "f1907e3f-1cb7-45f4-b95b-8d22db8e5720"
}
```

The AS can store the logical key `(issuer, client_id, jti)` with a TTL covering the window in which the assertion may be accepted, including policy-defined clock skew leeway. Requests attempting to reuse the same `jti` must be rejected by the replay protection mechanism.

**Atomicity is required:** if two concurrent requests with the same `jti` reach two AS nodes, separate “check `jti` not present → insert” operations could allow both to succeed. Use **insert-if-absent/unique constraints or an equivalent atomic operation** on a consistent store.

### Retrying after a timeout

If the Client sends an assertion and the token endpoint times out, the AS may have:

- **not received** the request;
- **authenticated the assertion but not issued a token**;
- **issued a token/consumed the grant**, while the response was lost.

Reusing **the same JWT assertion** simply because `exp` has not passed is not recommended: the replay protection system may reject it. The Client can create a **fresh assertion** for an appropriate retry, though doing so **does not make a one-time grant idempotent**. With Authorization Code or refresh token rotation, account for the possibility that the transaction was already consumed and use recovery mechanisms per the AS contract instead of blind retries.

### Clocks and leeway

`exp`, `iat`, and `nbf` are Unix epochs **in seconds**. Do not compare millisecond `Date.now()` directly against `exp`. Client and AS clocks must be synchronized; any clock skew leeway must be bounded and consistently applied, never turning a 60-second assertion into proof usable for hours.

## 9. Private key management and key rotation

A digital-signature authentication method is insecure if the private key leaks or the system lacks a rotation procedure.

### Key management principles

| Topic | Design requirement |
|---|---|
| **Key generation** | Use trusted cryptographic libraries and algorithms/key lengths compliant with AS policy. |
| **Private key storage** | Prefer KMS/HSM or a secret store with least-privilege access; keys need not be exported if a signing service is available. |
| **Authorization** | Only authorized service identities may sign client assertions for the corresponding `client_id`. |
| **Public key registration** | AS stores `jwks` or a verified `jwks_uri` belonging to the Client; verify proper owner/tenant. |
| **Algorithms** | Explicitly allow `PS256`, `RS256`, `ES256`, or another algorithm supported by **both AS and Client**; never fall back to weak algorithms/`none`. |
| **`kid`** | Used to select a key from the registered set; do not treat `kid` itself as authentication proof. |
| **Audit/logs** | Log signing/verification events, key IDs, and non-sensitive error codes; never log private keys or raw client assertions. |
| **Key exposure response** | Revoke affected public keys from registration, inspect issued tokens/grants, rotate keys, and monitor for signs of abuse. |

### Rotation procedure with an overlap window

1. **Generate new key pair** `key-B`, protecting the corresponding private key.
2. **Publish/register public key B** before the Client uses it; keep public key A during a controlled overlap period.
3. **Wait for the AS to receive/refresh JWKS** per its caching mechanism, then switch the Client to sign new assertions with `kid=B`.
4. **Monitor the `invalid_client` rate** and confirm the AS accepts B's signatures.
5. **Only remove public key A** after all valid assertions signed with A can no longer be accepted and the rollout is complete.
6. **Revoke usage permissions for private key A**, audit, and securely delete/lock it per organizational policy.

This is the **normal rotation** flow. If **private key A is suspected of compromise**, immediately disable authentication with A and accept that some Clients still using A may fail; do not keep a suspected compromised key active just to avoid disruption.

### When the AS cannot fetch JWKS

This is a **dependency/key configuration error**, not a reason to skip signature verification. The AS may use a **still-valid cached public key per policy**, or reject authentication. Never load keys from a URL supplied by the JWT header and never accept an assertion without a trusted key.

In multi-tenant systems, bind every key set to a **specific issuer and Client registration**. The same `kid` can appear across different Clients; `kid` is not a global lookup key independent of `client_id`.

## 10. How does Private Key JWT relate to opaque tokens and introspection?

After the AS authenticates the Client using `private_key_jwt` and verifies the grant, the AS issues an access token per policy. For instance, the access token is an opaque string and the AS stores internal metadata:

```json
{
  "token_lookup_digest": "HASH_OR_HMAC_DEMO",
  "client_id": "orders-bff",
  "subject_id": "employee-123",
  "scopes": ["orders:read"],
  "audiences": ["api://orders"],
  "issued_at": "2030-01-01T00:00:00Z",
  "expires_at": "2030-01-01T00:10:00Z",
  "revoked": false
}
```

This is **AS-side metadata**, not content inside the opaque token and not a schema mandated by RFC 7662.

### End-to-end flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Confidential Client (orders-bff)
    participant K as KMS/HSM hoặc signer
    participant AS as Authorization Server
    participant S as Token Store
    participant RS as Resource Server (orders-api)
    C->>K: Yêu cầu ký JWT assertion ngắn hạn
    K-->>C: JWS đã ký bằng private key
    C->>AS: POST /token + client_assertion + grant
    AS->>AS: Xác minh khóa public, claims, aud AS, jti
    AS->>AS: Kiểm grant, scope, resource/audience
    AS->>S: Commit opaque access token + metadata
    AS-->>C: access_token=opa_..., expires_in=600
    C->>RS: GET /orders, Authorization: Bearer opa_...
    RS->>AS: POST /introspect + xác thực RS
    AS->>S: Tra cứu token và trạng thái hiện tại
    AS-->>RS: active, client_id, aud, scope, exp...
    RS->>RS: Kiểm active, audience, scope, quyền nghiệp vụ
    RS-->>C: Trả dữ liệu nếu được phép
```

The RS introspects using the RS/gateway's own credentials per the AS contract; that is **different** from the private key JWT that `orders-bff` used when requesting the token. An AS can allow JWT client authentication at the introspection endpoint per configuration, but there is no requirement that the two parties use the same key or the same Client ID.

### Distinguishing `private_key_jwt` from sender-constrained tokens

**The assertion signature only proves the Client when calling the token endpoint.** A subsequently issued bearer access token **is not automatically bound to the Client's private key**. If the token is copied, another party can still attempt to use it within its issued lifetime and scope/audience.

To reduce replay risk of access tokens, the AS/RS need a **dedicated sender-constraining mechanism**, such as mTLS-bound access tokens (RFC 8705) or DPoP (RFC 9449), and the RS must verify sender proof. Do not infer that `private_key_jwt` inherently provides sender-constrained access tokens.

### Two audiences must be verified independently

- **`aud` in the private key JWT assertion**: intended for the AS/token endpoint, protecting Client authentication.
- **`aud` of the opaque access token**: intended for the RS/`orders-api`, protecting token usage at the API.

A valid JWT assertion intended for the AS **is not an access token** that the Client can send to the RS. Conversely, the RS must not treat an opaque access token as Client authentication proof at the token endpoint.

## 11. Common errors and handling

| Error/scenario | Where detected | How to handle |
|---|---|---|
| Client has not registered `private_key_jwt` yet sends an assertion. | AS token endpoint. | Reject Client authentication; check registration and grant. |
| JWT missing `client_assertion_type` or wrong value. | AS token endpoint. | Reject request per contract; do not guess assertion type. |
| `iss`/`sub` do not match `client_id`. | AS token endpoint. | `invalid_client`; do not use arbitrary claims to switch Clients. |
| Assertion `aud` targets another AS/wrong address. | AS token endpoint. | `invalid_client`; align audience with the real AS. |
| `exp` past or too far in the future per policy. | AS token endpoint. | `invalid_client`; generate a new assertion with valid timestamps. |
| `jti` already used if policy requires single-use. | AS token endpoint. | `invalid_client`; do not replay assertions. |
| Invalid signature, `kid` does not match registered key. | AS token endpoint. | `invalid_client`; fix registration/rotation, do not disable signature checks. |
| Client uses `HS256`/`none` when only `PS256` is allowed. | AS token endpoint. | `invalid_client`; disallow algorithm upgrade/downgrade. |
| Client authenticated properly but code already used/wrong PKCE. | AS token endpoint. | `invalid_grant`; this is a **grant error**, not a JWT signature error. |
| Client authenticated properly but disallowed grant type. | AS token endpoint. | `unauthorized_client`. |
| Requested scope invalid/not granted. | AS token endpoint or authorization endpoint. | Appropriate error such as `invalid_scope` or downscope per policy. |
| Keystore/KMS/AS timeout or JWKS unavailable. | Client/AS depending on failure point. | Do not issue tokens when proof is missing; handle dependency with bounded controls, monitor. |
| Opaque access token issued yet RS sees `active: false`. | RS via introspection. | Check token status, commit, revocation, expiry; **do not blame client assertion by default**. |

### Client authentication error example

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_client"
}
```

According to RFC 6749, `invalid_client` at the token endpoint can use HTTP 400 or **401** depending on how the Client authenticates and policy. When a Client authenticates with the `Authorization` header and fails, there are specific requirements regarding HTTP 401 and the corresponding `WWW-Authenticate` header. With `private_key_jwt` sent in the body, do not assume a 401 from the AS means the **opaque access token at the RS** is invalid.

**Do not return private key contents, raw JWT assertions, internal signature verification hashes, or details allowing Client registration enumeration** in `error_description`. The AS needs structured logs for diagnostics, but must filter out credentials.

## 12. Security operations and fault tolerance

A Client authentication system is only secure when it preserves boundaries under failure conditions:

### Protecting the signing process

- Separate permission to **read Client configuration** from permission to **sign with the private key**; only processes that truly need it should have signing access.
- Monitor signing counts, failure rates, active `kid` values, and anomalies by workload/source address.
- Do not let CI, crash dumps, debug endpoints, or application logs expose private keys or still-valid assertions.
- With KMS/HSM, configure timeouts, quotas, and policy-based key rotation; avoid infinite retries when the signer is slow.

### Protecting the token endpoint

- TLS, rate limiting, request size/signature verification cost limits, and anti-abuse controls.
- Do not accept Client authentication when trusted keys or the required replay store cannot be accessed.
- Define the **verification order** so `invalid_grant` errors cannot be used as a Client enumeration oracle if the Client is not yet authenticated per policy.
- Log error codes/correlation IDs, safe Client references, and latency; do not log raw tokens/assertions/secrets.

### In multi-node systems

If the AS runs on multiple nodes, a **shared anti-replay state** or equivalent consistent mechanism is required. If each node only stores `jti` in local RAM, the same assertion could be accepted on two different nodes.

When JWKS is cached across multiple nodes, a consistent key update/rotation plan and propagation delay strategy are needed. Do not disable signature checks on a node simply because that node has not yet seen the new public key.

### Alerts and metrics

| Metric/event | Purpose |
|---|---|
| `invalid_client` rate by Client/`kid` (sensitive info redacted) | Detect misconfigurations, failed key rotations, or abuse. |
| Duplicate `jti` detection count | Detect replay or improper retries. |
| `iat`/`exp` delta compared to AS clock | Detect clock drift and abnormal assertion TTLs. |
| JWKS fetch errors, cache miss rate, and refresh latency | Observe public key discovery incidents. |
| KMS/HSM signer failures, latency, and rate limits | Detect dependencies preventing Clients from obtaining tokens. |
| Count of opaque tokens issued and related introspection errors | Verify consistency across Client auth, token issuance, and RS. |

Do not put raw `client_assertion` values, bearer tokens, or private keys into metrics/traces just for incident correlation. Use correlation IDs and non-secret tracking keys.

## 13. Testing a private key JWT implementation

Suppose Client `orders-bff` registers `private_key_jwt`, algorithm `PS256`, public key `kid=orders-bff-key-2026-12`, and token endpoint `https://auth.example.test/oauth2/token`.

| Scenario | Correct outcome |
|---|---|
| Assertion signed with valid private key, `iss=sub=orders-bff`, right AS audience, unexpired `exp`, fresh `jti`. | Client authentication succeeds; proceed to grant checks. |
| Same assertion sent twice, AS requires single-use `jti`. | Second attempt is rejected even though signature remains valid. |
| Assertion missing `exp` or `exp <= now`. | Fails Client authentication. |
| `iat` far in the future, exceeding policy/skew. | Reject. |
| JWT has `iss=other-client` but signed with `orders-bff`'s key. | Reject due to Client binding mismatch. |
| JWT has `aud=https://auth.other.test/oauth2/token`. | Reject as not intended for this AS. |
| JWT uses `alg=none` or algorithm outside allowlist. | Reject, no fallback. |
| `kid` points to a key belonging to another Client. | Reject, do not look up keys globally by `kid`. |
| JWT header has `jku` pointing to a caller-controlled domain. | Do not use as a trusted public key source. |
| AS registered new public key but cache has not refreshed yet. | Handle rotation per policy, never skip signature check. |
| Two parallel requests with the same `jti` hit two nodes. | Only one request is accepted per single-use policy. |
| Valid JWT but `grant_type=authorization_code` with already-used code. | Client auth succeeds; grant rejected with `invalid_grant`. |
| Valid JWT but Client requests disallowed scope. | Do not grant out-of-policy scope; reject or apply downscoping policy. |
| Valid JWT, AS issues opaque access token for `api://orders`. | RS introspects and checks `active`, `aud`, `scope`, and business permissions. |
| Client sends JWT assertion directly to `orders-api` as a bearer access token. | RS rejects due to wrong token type/audience. |
| Private key suspected compromised. | Disable corresponding key and handle related tokens/grants per incident policy. |

### Practice scenario A — Client auth succeeds yet token is rejected

The Client generates a JWT assertion signed with the right key, and the AS issues an opaque access token with `scope=orders:read`, `aud=api://orders`. The Client sends the token to `payments-api`; the RS sees `active: true` but wrong audience.

**Conclusion:** Client authentication was correct; the error is **a token intended for the wrong Resource Server**. Do not fix this by skipping audience checks or embedding extra claims in the opaque token; request a token for the right resource via the grant/AS contract.

### Practice scenario B — JWT assertion replay

A JWT assertion has `exp` 45 seconds away. An attacker steals the assertion from logs and resends it to another AS node. If the AS lacks a synchronized replay store, both requests may be treated as valid.

**Fix:** do not log assertions, enforce `jti`, and use **atomic consume-once operations on a shared store**, with controlled TTL and clock skew.

### Practice scenario C — Desynchronized key rotation

The Client starts signing with `kid=key-B` while the AS still caches only public key A. The token endpoint returns `invalid_client`.

**Fix:** publish public key B first, ensure the AS receives the JWKS before switching the signer; monitor during the overlap window. If B is exposed, run emergency revocation instead of extending the overlap cycle.

## 14. Implementation checklist and key takeaways

Before taking `private_key_jwt` to production:

1. **Right Client type:** private keys are protected in backend/KMS/HSM, never embedded in SPAs/native apps.
2. **Clear registration:** `client_id`, `private_key_jwt` method, signing algorithm, and trusted public key/JWKS bound to the exact Client.
3. **Purpose-built assertion:** `iss=sub=client_id`, `aud` targeting the **AS**, short `exp`, valid `iat`, and fresh `jti` per policy.
4. **Strict verification:** JWS signature, key ownership, algorithm allowlist, claims/types, clock skew, and distributed anti-replay.
5. **Do not mix grants and authentication:** Client Credentials, Authorization Code + PKCE, and Refresh Token have separate conditions even when sharing `private_key_jwt`.
6. **Do not let Client identity replace authorization:** the AS still verifies grant, scope, audience, and permissions; the RS still verifies the issued token.
7. **Plan key rotation and revocation**, protect private keys, and never trust `jku`/`kid` supplied by a JWT outside registration.
8. **Distinguish two tokens:** the Client's JWT assertion targets the AS; the opaque access token targets the RS and is verified via introspection.
9. **Protect against exposure/replay:** do not log assertions, use TLS, `jti`, and rate limits; remember bearer access tokens **are not inherently sender-constrained**.
10. **Fail closed on errors:** do not issue tokens when signature, key, replay store, or grant is unverified; maintain monitoring and safe recovery mechanisms.

**Core takeaway:** `private_key_jwt` is an **asymmetric JWT-signed OAuth Client authentication method**. It solves how the AS verifies that a Client possesses a registered private key; **it does not turn access tokens into JWTs, does not guarantee user permissions were granted, and does not inherently prevent replay of stolen bearer access tokens**. With opaque tokens, the security journey continues at the AS and RS through verifying `active`, scope, audience, expiration, revocation, and introspection.

### Standards references

- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523)
- [RFC 7521 — Assertion Framework for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7521)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7591 — OAuth 2.0 Dynamic Client Registration Protocol](https://www.rfc-editor.org/rfc/rfc7591)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0 — Client Authentication](https://openid.net/specs/openid-connect-core-1_0.html#ClientAuthentication)
