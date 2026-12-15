# Header, payload, and signature in structured tokens

## Learning objectives

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, understanding token formats helps you distinguish **tokens carrying structured data** from **opaque tokens**, verify the issuing source before trusting claims, and restrict API access under OAuth 2.0/OIDC.

After this lesson, you can:

- Identify the three parts **header.payload.signature** of a JWT represented in **JWS Compact Serialization**, and read each part's role accurately.
- Explain that **Base64url is a data encoding**, whereas **signature/MAC is a key-based integrity and origin-protection mechanism**; signing does not encrypt content.
- Distinguish JWT, JWS, JWE, and opaque tokens; recognize why JWE Compact typically has **five** parts.
- Conditionally read header fields `alg`, `typ`, `kid` and claims `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti`, `scope`.
- Describe how a Resource Server verifies signature, issuer, audience, expiration, token type, and permissions before granting access.
- Identify vulnerabilities from payload tampering, `alg=none`, algorithm confusion, untrusted JWKS, token leakage, and bearer token replay.

## 1. What is a structured token?

A token is a **credential or proof-carrying artifact** used by a system under a specific protocol and purpose. Not every token string directly contains information an application can read:

| Format | Can the recipient read claims directly from the token string? | Typical verification approach |
| --- | --- | --- |
| **JWT in JWS compact form** | Can Base64url-decode to *view* header/payload; that content is untrusted until verified. | Verify signature or MAC using a key bound to a trusted issuer, then check claims/policies. |
| **JWT in JWE compact form** | Cannot read the encrypted payload without the decryption key. | Decrypt and verify authentication tag per JWE algorithm; verify inner signature if nested JWS. |
| **Opaque token** | No contract to self-decode or interpret internal contents. | Resource Server uses introspection or state lookup at a trusted source per contract. |

**JWT** (JSON Web Token, RFC 7519) is a way of representing a set of **claims** as JSON under JOSE standards. In practice, JWT strings typically use **JWS** (JSON Web Signature, RFC 7515) or **JWE** (JSON Web Encryption, RFC 7516). The JWT most commonly seen in tutorials is a JWT *signed* with JWS Compact, having three dot-separated segments.

**Important:** a string that looks like a JWT, has three segments, and decodes to JSON **does not prove** it was issued by a legitimate Authorization Server. The token must pass an appropriate verification process before the application trusts its claims.

## 2. Anatomy of a signed JWT: `header.payload.signature`

A standard JWS Compact Serialization has the structure:

```text
BASE64URL(protected header) . BASE64URL(payload) . BASE64URL(signature)
       part 1                    part 2                 part 3
```

The three parts are joined by **two dots `.`**. Each segment is encoded using **unpadded** Base64url in standard JWS compact form. A token string transmitted via an HTTP header typically looks like:

```http
GET /api/orders HTTP/1.1
Host: orders.example.com
Authorization: Bearer <compact-jws-token>
```

Here `Bearer` is **how the access token is used over HTTP** (RFC 6750), not the JOSE header inside the JWT. Do not confuse HTTP's `Authorization: Bearer ...` with the **protected header** inside JWS.

```mermaid
flowchart LR
    T["JWS Compact<br/>three segments"] --> H["1. Header<br/>Algorithm/key info"]
    T --> P["2. Payload<br/>Token claims"]
    T --> S["3. Signature/MAC<br/>Protects signed data"]
    H --> V["Verify with key<br/>bound to trusted issuer"]
    P --> V
    S --> V
    V --> A["Check iss, aud, exp,<br/>token type, and permissions"]
```

### 2.1. Header: how the token is protected

The protected header is a **JSON object** describing how to process the JWS. Example of an asymmetrically signed JWT access token header:

```json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "orders-signing-key-2027-01"
}
```

| Header property | Meaning | Security rule |
| --- | --- | --- |
| `alg` | JWS integrity/signature algorithm, e.g., `RS256`, `ES256`, `EdDSA`, `HS256`. | Verifier must restrict via **system allowlist** and matching key type; never blindly trust the self-declared algorithm. |
| `typ` | Token type hint per contract, such as generic `JWT` or `at+jwt` for JWT access tokens per RFC 9068. | Validate exact type per profile; `typ` is only trusted **after** token verification and does not grant permissions by itself. |
| `kid` | Key ID to select a key within an **already trusted key set**. | Do not treat `kid` as a key, issuer, or URL; never fetch keys from attacker-controlled locations. |
| `cty` | Content type of inner payload, useful when a JWT is nested inside JWE/JWS; e.g., `JWT`. | Only interpret per supported profile; must verify corresponding layers. |
| `crit` | List of critical header extension parameters that the processor must understand. | If an unsupported critical parameter is present, reject rather than ignore. |

Some JOSE headers may mention `jku` (JWKS URL), `jwk` (JSON key), `x5u` (certificate URL), or `x5c` (certificate chain). **These are supplied by the token sender** and are untrusted. Never let an arbitrary header pick a network key source or inject a trust anchor into the system; follow the configured contract and issuer/key allowlist.

**`alg` is a declaration about how to verify**, not a command telling the verifier to turn security controls off or on. JWS allows representing an unsecured JWT with `alg = "none"` and an empty signature in certain standard contexts, but **a Resource Server requiring signed tokens must reject `none`**. Never equate "header decoded" with "header trusted".

### 2.2. Payload: claims content

The payload is typically JSON containing claims, for example a JWT access token:

```json
{
  "iss": "https://identity.example.com/realms/retail",
  "sub": "user-4821",
  "aud": "api://orders",
  "client_id": "sales-portal",
  "scope": "orders:read",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000900,
  "jti": "token-8e2d7a"
}
```

This payload is **illustrative, not a valid JWT ready to send**. Fields, naming, and requirement rules must follow the **token profile and Authorization Server contract**. Generic JWTs do not implicitly require all of the claims above; JWT access tokens under RFC 9068 have specific requirements.

| Claim | Interpretation | Verification at recipient |
| --- | --- | --- |
| `iss` — issuer | Who issued and vouches for the claims. | Must match the **exact** trusted configured issuer; bind to that issuer's key set/endpoints. |
| `sub` — subject | Who/what the token describes: can be a user or service principal depending on grant/profile. | Do not assume it is always a user ID; `(iss, sub)` pairs can safely identify principals across multiple issuers. |
| `aud` — audience | Which Resource Server or recipient the token is intended for. | API accepts only if audience contains this API's identifier per contract. |
| `client_id` | Client associated with token issuance, when the profile includes this claim. | Can support policy/audit; does not replace user/resource checks. |
| `scope` | Granted authorization scope; RFC 9068 defines its representation in the JWT access token profile. | Check endpoint scope and actual resource permissions. |
| `iat` — issued at | Issuance timestamp. | Aids auditing, token age calculation, or token age policies if applicable; does not replace `exp`. |
| `nbf` — not before | Earliest timestamp the token may be used. | Reject before this valid time, except for a small policy-defined clock leeway. |
| `exp` — expiration | Expiration deadline for using the token. | Reject expired tokens; do not treat "not expired" as "definitely not revoked". |
| `jti` — JWT ID | Unique identifier of the JWT within the issuing scope. | Can support auditing, replay detection/denylist **if stateful handling exists**. |

Per RFC 7519, time claims typically use **NumericDate**: seconds since the Unix UTC epoch (not milliseconds). For example, `1800000900` is a sample timestamp; knowing whether a token is still valid requires comparing against the **clock at verification time**, not guessing from seeing a large number.

`aud` can be a **string** or an **array of strings** in JWT. A token with multiple audiences is not inherently spec-invalid, though it widens usage scope; systems should constrain audience to the required resources and granted policy.

Claims such as `email`, `roles`, `tenant_id`, or `permissions` only carry meaning when defined by the issuer/Resource Server contract. Do not trust a self-declared `admin` role in an unverified payload, nor assume `orders:read` automatically grants access to all orders or tenants.

### 2.3. Signature: proof of integrity and signing origin

In **JWS Compact**, the data to verify is typically the first two segments **as their exact bytes**, joined by a dot:

```text
signingInput = ASCII(
    BASE64URL(UTF8(protectedHeaderJSON))
    + "."
    + BASE64URL(payloadBytes)
)

signatureBytes = SIGN_OR_MAC(signingInput, trustedKey, algorithm)
token = encodedHeader + "." + encodedPayload + "." + BASE64URL(signatureBytes)
```

This is an **illustrative model**, not a guide to implementing your own cryptography library. JWS has special representation options (such as `b64=false` in RFC 7797) and JSON Serialization; for standard JWT access tokens, use a vetted JOSE library and supported profile rather than writing custom parsers or signing logic.

Common algorithm choices:

| Category | Example `alg` | Who holds the key? | Meaning |
| --- | --- | --- | --- |
| Symmetric MAC | `HS256` | Both AS and verifier must share the **same secret key**. | Proves data was created by a party knowing the secret; the verifier can also generate MACs. |
| Asymmetric signature | `RS256` | AS holds the **private key**; Resource Server uses the **public key**. | Resource Server verifies signature without needing the AS's private key. |
| Asymmetric signature | `ES256`, `EdDSA` | AS holds the private key; recipient knows the right public key. | Same signing-origin principle, using different algorithms/key types. |

A valid signature proves the content was signed with the corresponding key and has not been altered since signing. **It only proves the token came from the expected issuer when the verifier has bound that key to the expected issuer.** A token self-signed by an attacker using their own key can pass signature verification **against the attacker's own key**, yet must never be accepted by the Orders API.

Crucially, **a signature does not encrypt the payload**. Anyone holding a JWS JWT can usually decode the header and claims without a key; therefore, never put passwords, refresh tokens, API keys, unnecessary sensitive data, or excessive personal data in the payload.

## 3. Base64url: readable does not mean validly modifiable

Base64url is a Base64 variant suited for URLs and headers: it uses `-` instead of `+`, `_` instead of `/`, and in JWS compact removes `=` padding. It is **not security encryption**.

Example header:

```json
{"alg":"HS256","typ":"JWT"}
```

When Base64url-encoded, this header typically becomes:

```text
eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9
```

You can decode that segment to read the JSON **without knowing the secret**. However, if you change `"alg"` or any claim in the payload, **the signing input changes**; the old signature will no longer match the new content. An attacker cannot modify a token and keep it valid unless they can produce a trusted signature/MAC or exploit a verification flaw.

| Operation | Requires secret/private key? | Is the data immediately trustworthy? |
| --- | --- | --- |
| Splitting string on `.` | No. | No. |
| Base64url-decoding header and payload of standard JWS | No. | No. |
| Reading `iss`, `scope`, `exp` before verification | No. | No. |
| Verifying asymmetric JWS signature | Needs **trusted public key**, not private key. | Only after binding key, algorithm, and checking claims/policy. |
| Creating a new asymmetric JWS signature | Yes, requires the signer's private key. | Still subject to policy checks. |
| Decrypting JWE content | Needs corresponding decryption key/capability. | Still requires authenticity, claims, and policy checks. |

**Two independent actions:** *decode* interprets bytes for display; *verify* checks cryptography and trust contracts. A webpage can display a JWT payload, yet is **not an appropriate place to paste production tokens**, because the token may still be a valid bearer credential.

## 4. Resource Server workflow to verify a JWT access token

Suppose Orders API is configured with:

```yaml
trustedIssuer: "https://identity.example.com/realms/retail"
expectedAudience: "api://orders"
acceptedAlgorithms: ["RS256"]
acceptedTokenType: "at+jwt"
requiredScopeForGet: "orders:read"
```

This is an **illustrative** configuration, not a specific framework schema. The AS provides appropriate metadata/JWKS; the Resource Server has a pre-established **trusted issuer configuration source**.

Proper verification flow:

1. **Receive token** from the allowed protocol location (typically `Authorization: Bearer` over HTTPS). Enforce length and format limits; reject malformed tokens or those exceeding processing resources.
2. **Temporarily inspect header/claims if needed for routing**. Only use unverified `iss` to look up **an issuer in the configured allowlist** when multi-issuer support is required. Never construct key-fetch URLs from token contents.
3. **Select verifier by trusted issuer**, issuer-bound keys/JWKS, and **algorithm allowlist**. `kid` only selects a key inside the allowed key set; reject unsupported algorithms, critical headers, or key types.
4. **Verify signature/MAC on the token's exact signing input**. Any signature, syntax, key, or algorithm failure leads to rejection.
5. **Validate verified claims**: exact `iss` match, `aud` contains Orders API's audience, valid `exp`/`nbf`, required profile claims, and `typ` confirming the right token kind.
6. **Check scope and business policies**: e.g., `orders:read` for a read endpoint; verify tenant, owner, ACL, and permissions on individual orders.
7. **Apply state/revocation checks if required**. A validly signed, unexpired JWT may still be invalid if the account, permissions, or token were revoked by system policy.

```mermaid
flowchart TD
    A["JWT received from request"] --> B["Check syntax and size limits"]
    B --> C["Select trusted issuer<br/>and corresponding key set"]
    C --> D{"Signature/MAC valid<br/>with allowed alg?"}
    D -- No --> X["Reject"]
    D -- Yes --> E{"iss, aud, exp, nbf,<br/>typ, and required claims valid?"}
    E -- No --> X
    E -- Yes --> F{"Scope, tenant, and object<br/>permissions satisfied?"}
    F -- No --> X
    F -- Yes --> G["Allow request per policy"]
```

### Java pseudocode example

```java
VerifiedAccessToken authenticateOrdersRequest(String rawToken) {
    // All token data is untrusted before verification.
    UntrustedHeader hint = joseParser.peekHeader(rawToken);

    TrustedIssuer issuer = configuration.ordersIssuer();
    if (!issuer.allowedAlgorithms().contains(hint.alg())) {
        throw new UnauthorizedException("Disallowed token algorithm");
    }

    // Verifier uses keys and policy from trusted issuer configuration.
    VerifiedJwt jwt = joseVerifier.verify(
        rawToken,
        issuer.trustedKeys(),
        issuer.allowedAlgorithms()
    );

    requireExactIssuer(jwt, issuer.id());
    requireAudience(jwt, "api://orders");
    requireValidTokenTimes(jwt, clock.now());
    requireAccessTokenType(jwt, "at+jwt");
    requireScope(jwt, "orders:read");

    return mapToAuthenticatedToken(jwt);
}
```

The functions in this example are **pseudocode**, not real APIs from a specific library. In production, use a vetted JOSE/JWT library or Resource Server authenticator supporting algorithm restriction, key validation, clock skew, issuer/audience, and token type. Never implement RSA/ECDSA/HMAC verification yourself or concatenate bytes and compare signatures insecurely.

After authentication, the API must still enforce object-level authorization:

```java
VerifiedAccessToken auth = authenticateOrdersRequest(rawBearerToken);
Order order = ordersRepository.findById(requestedOrderId);
authorization.requireCanReadOrder(auth.subject(), auth.clientId(), order);
return renderAllowedFields(order);
```

In OAuth 2.0, **scope describes granted authorization scope**, while access to a specific resource must be enforced by the Resource Server. `orders:read` does not implicitly grant read access across all tenants or all orders.

## 5. How is JWS different from JWE?

The three parts `header.payload.signature` describe **JWS Compact**. **JWE Compact** protects **confidentiality via authenticated encryption** and uses **five** parts:

```text
BASE64URL(protected header)
  . BASE64URL(encrypted key)
  . BASE64URL(initialization vector)
  . BASE64URL(ciphertext)
  . BASE64URL(authentication tag)
```

| Property | JWS compact | JWE compact |
| --- | --- | --- |
| Primary goal | Protect integrity and authenticate signing origin by key. | Keep payload confidential and protect integrity of encrypted content per algorithm. |
| Common segment count | 3. | 5. |
| Can payload be read via normal Base64url decoding? | Usually yes, because the payload is not encrypted. | No: the claims portion is ciphertext. |
| Common algorithm parameters | `alg` specifies signature/MAC, e.g., `RS256`. | `alg` specifies key management, `enc` specifies content encryption (e.g., a supported AEAD algorithm). |
| Required checks | Signature/MAC, issuer, audience, expiration, token type, policy. | Decrypt and verify authentication tag; if an inner signed token is present, verify the inner layer's signature; then check claims/policy. |

**Encryption does not automatically replace the issuer's signature** in every trust model. For instance, a **signed-then-encrypted** JWT (nested JWT) may require two-layer verification per profile: decrypt the outer JWE, verify the inner JWS, and only then consume claims. Do not assume a five-part JWE is always signed with the AS's key; origin authentication depends on the algorithm, key distribution, and contract between parties.

Likewise, do not conclude "a token with two dots is always a JWT" or "five segments is always a JWE" unless the application contract specifies so; tokens can have custom formats. **The format must be agreed upon by issuer and recipient**, and then strictly validated by the parser.

## 6. JWT, opaque, access, refresh, and ID Token: two different classification axes

A common mistake is using `JWT` as a synonym for `access token`. In reality:

- **JWT/opaque/JWS/JWE** describe **token representation and processing**.
- **Access token/refresh token/ID Token** describe **token purpose**.

| Type by purpose | Possible formats | Recipient and primary rules |
| --- | --- | --- |
| **OAuth access token** | JWT as JWS, possibly JWE, or opaque depending on AS. | Resource Server verifies token, `aud`, scope, and API/resource permissions. |
| **OAuth refresh token** | Typically an opaque string, sometimes internally structured. | Used at the AS token endpoint to obtain new access tokens; **never sent as a bearer token to APIs**. |
| **OIDC ID Token** | JWT per OIDC requirements, signed and/or encrypted per contract. | OIDC client/Relying Party verifies issuer, client audience, expiration, nonce/`azp` when applicable. |
| **Client assertion** | Typically a JWS JWT with claims per client authentication profile. | AS uses it to authenticate the client at the token endpoint; not a token granting Resource Server access. |

For example, an ID Token also has `iss` and `sub`, and even a valid signature from the same issuer, yet **must not be sent in place of an access token** to the Orders API. The ID Token's audience is normally the client, while an API access token requires an audience targeting the API. For RFC 9068 JWT access tokens, the `typ` header helps distinguish token kinds and reduce *token confusion*.

For an **opaque access token**, the API should not try splitting on dots to guess claims. Use the trusted configured AS introspection endpoint (RFC 7662), verify `active` status, and check audience/scope/permissions per contract. `active=true` alone does not mean the token is valid for every Resource Server.

## 7. Common security bugs across the three parts

| Pitfall | Scenario | Why is it dangerous? | Mitigation |
| --- | --- | --- | --- |
| **Only decoding payload** | API reads `sub` and `scope` and allows access. | Anyone can craft Base64url JSON claiming admin privileges. | Verify signature/MAC and all claims before authorizing. |
| **Unintentionally allowing `alg=none`** | API skips signature verification when encountering self-declared header. | Forged tokens can be accepted. | Allowlist algorithms, token types, and key policy; reject unsecured JWTs when signed tokens are required. |
| **Algorithm confusion** | Verifier is tricked into using a public key as an HMAC secret or switching from expected algorithm. | Forged signatures can be accepted. | Bind algorithm to key type/issuer and use securely configured libraries. |
| **Trusting `kid`, `jku`, `x5u` arbitrarily** | Header tells verifier to fetch keys from attacker URL. | Can accept forged keys, cause SSRF, or leak internal data. | Only use issuer-pinned key sources; bound network access and metadata sizes. |
| **Not checking `iss`** | Validly signed JWT belonging to another tenant or AS. | Trust boundary confusion. | Compare exact issuer and retrieve keys per trusted issuer. |
| **Not checking `aud`** | Token issued for Billing API accepted by Orders API. | Token used on the wrong resource. | Each Resource Server verifies its own audience. |
| **Confusing ID Token with access token** | API accepts ID Token because signature is valid. | Token has different purpose and audience. | Check token profile/`typ` when applicable and dedicated policies. |
| **Ignoring `exp`/`nbf`** | Expired or not-yet-valid JWT still accepted. | Extends abuse window. | Check NumericDate and bounded clock skew. |
| **Assuming `jti` prevents replay by itself** | API accepts the exact same bearer token repeatedly. | `jti` is just a claim, not replay-protection state. | Maintain state/denylist if needed; use sender-constrained tokens where appropriate. |
| **Stuffing sensitive data into payload** | JWT contains passwords, secrets, or excessive PII passing through clients/logs. | JWS payloads are usually easily readable. | Minimize claims; use non-disclosing tokens or JWE when genuinely required. |
| **Logging full bearer tokens** | Tokens copied from traces, proxies, dashboards. | Anyone reading logs can replay still-valid tokens. | Mask/redact credentials, limit transmission locations, store tokens securely. |

### Analyzing a payload tampering scenario

Suppose a caller holds a JWS with a verified payload:

```json
{"sub":"user-42","scope":"orders:read","aud":"api://orders"}
```

They Base64url-encode a new payload:

```json
{"sub":"user-42","scope":"orders:read orders:delete","aud":"api://orders"}
```

If they keep the old signature, **the signature no longer matches**. If the API only decodes the payload without verifying, it may mistake `orders:delete` for a real permission. The fix is to **require signature verification with a trusted key**, followed by **checking issuer, audience, expiration, scope, and per-resource permissions**.

If a JWT **has a valid signature** but the AS accidentally issued overly broad scopes, cryptography cannot fix **improper authorization at issuance**. Reduce granted scopes at the AS and enforce limits at the Resource Server. Cryptography protects claim integrity; policy governs whether claims should be created and honored.

## 8. Key rotation, token revocation, and replay protection

### 8.1. Rotating JWS signing keys

An issuer may publish a **JWKS** (JSON Web Key Set) via trusted metadata/endpoints. During a key transition period, multiple public keys may coexist. Example:

```text
Day 1: AS signs with key-A; JWKS contains key-A
Day 2: AS stages key-B; JWKS contains key-A and key-B
Day 3: AS signs with key-B; older tokens may still verify with key-A
After appropriate validity window: stop accepting key-A per policy
```

`kid` helps select the right key. **Changing a signing key does not necessarily require changing `iss`**, since the issuer identifies the issuing entity while keys belong to its security lifecycle. When a token arrives with an unknown `kid`, the verifier should only refresh JWKS from the pinned source with proper rate limits/caching; never fetch keys from arbitrary URLs.

### 8.2. A good signature does not mean the token is unrevoked

A self-contained JWT may verify locally even though permissions or sessions changed before expiration. Options to consider:

- Short access token TTL matched to risk.
- Checking session/permission state at the API for sensitive resources.
- Using opaque tokens and introspection for AS-provided state, accounting for cache latency.
- Maintaining a denylist or client/token invalidation mechanism when scenarios demand it.
- Rotating and revoking refresh tokens per policy; changing a client secret **does not automatically revoke all already-issued access tokens**.

### 8.3. Bearer tokens can be replayed

JWS JWTs protect claims from modification but **do not stop someone else from reusing the exact same token**. `jti` only helps detect replay if the recipient maintains matching tracking/state; for access tokens legitimately reused across many requests, you cannot simply reject every repeated `jti` after the first call.

When stolen-token misuse must be reduced, consider **mTLS certificate-bound access tokens** (RFC 8705) or **DPoP** (RFC 9449), provided all AS/Resource Server components support and properly verify key binding. Combine HTTPS, secure token storage, minimal audience/scope, and anomaly monitoring.

## 9. Hands-on exercise

Suppose Orders API accepts JWT access tokens **signed with RS256** from issuer `https://identity.example.com/realms/retail`, audience `api://orders`, and requires scope `orders:read`.

| Scenario | Accepted? | Explanation |
| --- | --- | --- |
| Three-part JWT with readable payload, but signature fails verification. | **No.** | Successful decoding is not identity/origin verification. |
| Valid signature, matching `iss` and `aud`, unexpired, right access token type, has `orders:read`; caller is permitted to view that specific order. | **Acceptable.** | Meets all stated conditions; still requires evaluating resource policy. |
| Header self-declares `alg=none` and empty signature. | **No.** | API requires RS256 signature; unsecured tokens violate contract. |
| Validly signed JWT from another issuer with identical `scope`. | **No.** | Key/issuer lies outside the trust boundary. |
| JWT from right issuer with `aud=api://billing`. | **No.** | Token is not intended for Orders API. |
| JWT from right issuer with `exp` in the past. | **No.** | Token is expired. |
| ID Token validly signed by OP but sent as an API access token. | **No.** | Wrong purpose and audience/token profile. |
| Validly signed token with `orders:read`, but the order belongs to another tenant. | **No.** | Scope does not replace object-level authorization checks. |
| Opaque token confirmed `active=true` by AS, with no proof it is meant for Orders API. | **No or insufficient evidence to allow.** | Must verify audience and API policy per introspection contract. |

**Self-check questions:**

1. Why can anyone read claims in a JWS Compact without a private key, yet cannot validly alter `scope`?
2. What does `kid` indicate? Why shouldn't a verifier fetch JWKS from a URL provided in the token's header?
3. How do JWT and JWS differ? Why does JWE Compact typically have five segments?
4. Why are signature and `exp` checks alone insufficient for Orders API?
5. If a validly signed token is stolen, can an attacker reuse the exact token? What reduces this risk?
6. Does a token with `jti` prevent replay automatically without stateful tracking?

**Answer hints:** (1) Base64url does not encrypt, while the signing input is bound to the signature; modifying the payload invalidates the signature. (2) `kid` is a selector within a trusted key set, not a source of key authority. (3) JWT is a token/claims format; JWS provides signature/MAC protection, while JWE encrypts the payload with key-management/IV/ciphertext/tag segments. (4) You also need issuer, audience, token type, scope, and per-order authorization. (5) Leaked bearer tokens can be replayed while valid; mitigate with short TTL, narrow audience/scope, token protection, revocation, and sender-constraining. (6) No; stateful mechanisms/policies are required.

## 10. Implementation checklist

- [ ] Define the token format per contract: JWT JWS, JWT JWE, opaque token; separate access tokens from ID/refresh tokens.
- [ ] For JWT JWS, parse safely and **verify before trusting** `iss`, `sub`, `aud`, scopes, or roles.
- [ ] Only accept algorithms/keys matching the issuer and token profile; reject `none` for signed tokens; handle `crit` properly.
- [ ] Fetch JWKS from trusted configured issuer/metadata; `kid` is only a key-selection hint, never permission to hit arbitrary URLs.
- [ ] Verify exact `iss`, API's `aud`, `exp`/`nbf`, token type, scope, and per-resource policies.
- [ ] For opaque tokens, use trusted introspection and verify status **along with** audience/scope/policy.
- [ ] Do not put secrets or excessive personal data into JWS payloads; never write bearer tokens to logs, query URLs, or telemetry.
- [ ] Establish JWKS rotation, caching, token lifetime, revocation, and credential-compromise response policies.
- [ ] Evaluate DPoP or mTLS token binding when stolen-token replay prevention is needed; understand `jti` limits.
- [ ] Test negative cases: bad signature, wrong algorithm, unknown issuer, wrong audience, expired token, wrong token type, missing scope, and cross-tenant access.

## Foundational documents

- **RFC 7515 — JSON Web Signature (JWS):** protected header, signing input, Compact Serialization, and signature verification.
- **RFC 7516 — JSON Web Encryption (JWE):** encryption, five parts in Compact Serialization, and authentication tag handling.
- **RFC 7518 — JSON Web Algorithms (JWA):** JOSE algorithms and key types.
- **RFC 7519 — JSON Web Token (JWT):** JWT structure, claims, and NumericDate.
- **RFC 7797 — JWS Unencoded Payload Option:** advanced exception regarding payload representation in JWS.
- **RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens:** claims and token-type requirements for JWT access tokens.
- **RFC 7662 — OAuth 2.0 Token Introspection:** verifying reference tokens and `active` status.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** using access tokens in HTTP headers.
- **RFC 8705 / RFC 9449:** mTLS certificate-bound tokens and DPoP to limit replay of copied tokens.

**Takeaway:** In a compact JWS JWT, **header states how to verify**, **payload holds claims**, and **signature/MAC protects the integrity** of those two parts under a trusted key. Base64url decoding only reveals data; **verifying signature, issuer, audience, expiration, token type, and permissions** determines whether an access token may be used at the Resource Server.
