# `typ` in the JOSE Header and Distinguishing JWTs by Intended Use

## 1. The Problem: A Valid JWT Is Not Necessarily the Right JWT

A JSON Web Token (JWT) is a format for representing claims that can be protected with a signature/MAC (JWS) or encryption (JWE). It does not inherently dictate whether the token is meant for logging in, calling an API, refreshing a session, or delivering an event notification. Within a single system, multiple types of JWTs may be issued by the same issuer, using the same algorithm or even the same key.

For example, a system might issue:

- An **ID token** for a client application to receive information about a user authentication event.
- An **access token** for an API to decide whether to permit a resource access request.
- A **refresh token** for a client to request new tokens at the authorization server, if the system chooses to represent refresh tokens as JWTs.
- A **security event token** to transmit security event notifications to a receiver.
- A **DPoP proof JWT** to prove that the sender possesses a private key bound to an HTTP request.

A JWT with a valid signature can still be the **wrong token type** for the receiving API. This is the risk of *cross-JWT confusion*: an attacker uses a token legitimately issued for context A to attempt access in context B.

The JOSE Header parameter **`typ`** helps declare the object/token type to separate usage contexts. However, `typ` is **not a self-sufficient authentication or authorization mechanism**. The recipient needs a distinct verification policy for each JWT type.

> Principle: Accept a token only when it has the **right protection format, right type, right issuer, right audience, right claims, and right business purpose**. A valid signature is necessary but not sufficient.

## 2. What Is `typ`?

`typ` (*type*) is a JOSE Header Parameter used to declare the **media type of the complete JOSE object**. For JWTs, it is commonly used to indicate the JWT type or profile that the application needs to process.

Example of a JWS Compact JWT:

```text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
```

The protected header might be:

```json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "issuer-key-01"
}
```

Field meanings:

| Parameter | Purpose | What to Remember |
| --- | --- | --- |
| `alg` | Algorithm used for signature/MAC in JWS; key management in JWE | Must match the verifier's configured allowlist and trusted key |
| `typ` | JOSE/JWT object type per convention or profile | Helps separate contexts, but must be validated by the application |
| `kid` | Key identifier hint | Look up only in a trusted key set; does not define token purpose |
| `cty` | *Content type*: type of content **inside** the JOSE object | Distinct from `typ`; especially important for nested JWTs |

In JOSE, `typ` is an **application-level hint**: a generic JOSE processor might not validate or interpret it automatically. Therefore, you cannot assume that a library reporting "verification succeeded" implies `typ` is appropriate.

Values for `typ` use media type syntax; where appropriate, the `application/` prefix may be omitted. For example, the OAuth 2.0 JWT access token profile in RFC 9068 uses `at+jwt` (or the full form `application/at+jwt`). The recipient must normalize and match according to the **rules of the profile** it actually supports, rather than guessing token types from similar-looking strings.

### Is `typ` Mandatory?

There is no universal requirement that **every JWT must carry `typ`**. RFC 7519 treats `typ` as optional for general JWTs, though specific profiles or protocols require specific values.

Two consequences:

1. For a **profile that specifies `typ`**, the recipient must check the exact defined value. For example, JWT access tokens under RFC 9068 have explicit requirements for `typ`.
2. For **legacy tokens without `typ`** permitted by a protocol, the recipient must still have independent rules to distinguish them; an endpoint must not be widened to "accept any JWT" simply because `typ` is absent.

To prevent confusion across new JWT types, a good practice is **explicit typing**: use explicit `typ` values and design separate, ideally **mutually exclusive**, acceptance rule sets.

## 3. Distinguishing Common JWT Types

| Token Type | Who Uses It and Why? | Example `typ` | Key Distinguishing Conditions |
| --- | --- | --- | --- |
| **JWT Access Token** | Resource server/API checking resource access permissions | `at+jwt` per RFC 9068 | Valid issuer, API-targeted `aud`, lifetime, scopes/permissions, and profile |
| **ID Token** | Client in OpenID Connect receiving info about an authentication session | May be `JWT` or omitted depending on protocol/profile requirements | `aud` is the intended client, nonce, and applicable OIDC checks; never use as an access token |
| **Refresh Token** | Client sending to the token endpoint to obtain new tokens | No universal standard `typ` across all refresh tokens | Valid token endpoint, client, revocation/rotation state, and session binding |
| **Security Event Token (SET)** | Event receiver processing security notifications | `secevent+jwt` per RFC 8417 | Valid sender, receiver, allowed `events` set, and replay protection |
| **DPoP Proof JWT** | Recipient verifying proof of key possession bound to an HTTP request | `dpop+jwt` per RFC 9449 | Public key in proof, `htm`, `htu`, `iat`, `jti`, nonce if required; bound to access token when applicable |
| **Internal-Profile JWT** | Serving a specific business workflow | Custom governed value | Explicit policy for purpose, issuer, audience, claims, and keys |

**Scope note:** Access tokens and refresh tokens do not have to be JWTs. OAuth allows other representations, commonly opaque strings. ID tokens are JWTs in OpenID Connect, whereas `at+jwt` applies to access tokens under the **RFC 9068 profile** and should not be treated as a mandatory requirement for all systems issuing JWT access tokens.

### 3.1. Access Tokens for APIs

The resource API is where access tokens are verified. If the protocol adopts RFC 9068, an example protected header is:

```json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "issuer-signing-key"
}
```

Illustrative payload:

```json
{
  "iss": "https://identity.example",
  "sub": "user-42",
  "aud": "orders-api",
  "exp": 1893456000,
  "iat": 1893452400,
  "client_id": "web-client",
  "scope": "orders:read"
}
```

`orders-api` must check `aud`, issuer, signature, expiration, token type, and the required permissions to read orders. The `scope` value is only policy input data; the mere presence of `orders:read` does not make the token trustworthy if the signature or usage context is wrong.

### 3.2. ID Tokens for Clients

In OpenID Connect, an ID token proves to a **designated client** details about an authentication event at the OpenID Provider. Example:

```json
{
  "iss": "https://identity.example",
  "sub": "user-42",
  "aud": "web-client",
  "exp": 1893456000,
  "iat": 1893452400,
  "nonce": "random-client-nonce"
}
```

An ID token may be issued by the same issuer and signed with the same key as an access token. Even if the signature is valid, `orders-api` **must reject** a token with `aud: "web-client"` because it is not intended for the API. When validating an ID token, the client must enforce the corresponding OpenID Connect rules, including `aud`, `azp` when applicable, timestamps, `nonce` in flows that require it, and other profile conditions.

Never turn an ID token into an "API call ticket" just because its payload contains `sub` or user attributes.

### 3.3. Refresh Tokens for the Token Endpoint

A refresh token allows a client to request new tokens per the authorization server's policy. It may be an opaque string or represented as a JWT, but **there is no single universal `typ` value that guarantees every refresh token is recognized correctly**.

If an organization uses JWTs as refresh tokens, the token endpoint must enforce dedicated rules for token type, client identity, session, lifetime, revocation status, and rotation where applicable. Regular resource servers/APIs **must not accept refresh tokens** as access tokens. Checking the signature alone is not enough to detect whether a token has been revoked or already consumed during rotation.

### 3.4. JWTs for Events or Proof of Possession

A **Security Event Token** carries profile-defined events; it does not represent user authorization to call APIs. The receiver must verify the event issuer, receiver, valid event types, and replay controls.

A **DPoP proof JWT** proves the requester holds a private key. Unlike an access token, the proof must be checked against the **HTTP method** (`htm`), **target URI** (`htu`), timestamp (`iat`), replay-prevention identifier (`jti`), required nonce, and binding to the access token when present. `typ: "dpop+jwt"` does not turn a DPoP proof into an access token or replace those verification checks.

## 4. Cross-JWT Confusion Attacks

Suppose a system has two token consumers:

```text
OpenID Connect Client
  - Receives ID token
  - Expects: aud = web-client

Orders Resource Server
  - Receives access token
  - Expects: typ = at+jwt, aud = orders-api
```

An attacker holds a valid ID token intended for `web-client` and sends that ID token to the orders API. If the API only checks "valid signature + not expired," the token can be misused. This is a **token purpose confusion** vulnerability; it persists even when the signature algorithm and keys are completely secure.

Proper handling:

1. The API selects an **access token policy** based on the endpoint and trust configuration before deciding to accept a token.
2. The API verifies the signature against an allowed issuer and key.
3. The API checks `typ` per the active profile (e.g., `at+jwt`), `aud = orders-api`, issuer, expiration, and required authorization claims/rules.
4. Tokens carrying an invalid `typ`, a client-targeted `aud`, or failing profile requirements are rejected.

**Changing `typ` alone does not enable or prevent every attack.** Because a JWS header is protected by the signature, a party without the signing key generally cannot alter `typ` on an existing token while keeping the signature valid. However, if an issuer signs multiple token types with overlapping structures, or if the verifier fails to check `typ` and `aud`, context-confusion flaws still occur.

## 5. Designing Separate Policies per JWT Type

A secure verifier must know **in advance** which token type it expects to receive. Example:

```yaml
# Conceptual example; not a standard configuration format
verificationProfiles:
  ordersApiAccessToken:
    expectedSerialization: JWS-Compact
    acceptedTypes: ["at+jwt"]
    trustedIssuer: https://identity.example
    expectedAudience: orders-api
    allowedAlgorithms: ["RS256"]
    trustedKeySource: configured-issuer-jwks
    requireExpiration: true
    requiredPermission: orders:read

  signInIdToken:
    expectedSerialization: JWS-Compact
    typePolicy: oidc-client-profile
    trustedIssuer: https://identity.example
    expectedAudience: web-client
    allowedAlgorithms: ["RS256"]
    trustedKeySource: configured-issuer-jwks
    requireOidcValidation: true

  securityEvent:
    expectedSerialization: JWS-Compact
    acceptedTypes: ["secevent+jwt"]
    trustedIssuer: https://events.example
    expectedAudience: event-receiver
    allowedAlgorithms: ["ES256"]
    trustedKeySource: configured-event-issuer-keys
    requireAllowedEventType: true
```

In this illustrative configuration:

- Each group has its own **purpose** and acceptance rules. `typePolicy: oidc-client-profile` represents a policy following the OIDC profile, as ID tokens do not mandate a single `typ` across all implementations.
- Algorithms, keys, and issuers are configured on the recipient side. Self-declared `typ`, `kid`, or `iss` values inside a token cannot introduce new trusted issuers or keys.
- `aud` distinguishes the intended recipient. When a claim like `aud` can be either a string or an array per the standard, the verifier must handle all valid forms allowed by the profile.
- Claims must also carry **distinct semantics** by token type. For instance, `scope` in an access token must not be inferred as API permissions from an ID token.

To mitigate cross-JWT confusion, multiple boundaries can be combined:

| Control | What Risk Does It Reduce? |
| --- | --- |
| Explicit `typ` per profile | Enables early rejection of tokens belonging to other types |
| Distinct `aud` between clients and APIs | Prevents tokens issued for recipient A from being accepted at recipient B |
| Required claims and separate validation rules | Prevents the same payload from being valid across multiple flows |
| Separate issuers or signing keys when appropriate | Limits blast radius across token types |
| Dedicated endpoints and handlers | Reduces confusion among access/refresh/event/proof tokens |
| Lifetime, revocation status, and replay protection | Enforces usage controls tailored to each token type |

Separate issuers or keys are not always required, but **token acceptance rules must exclude unauthorized types**. Profiles may share JWT technology, yet they should never share a single "verify any JWT and trust its payload" function.

## 6. Purpose-Aware JWT Verification Flow

```mermaid
flowchart TD
    A["Receive token at endpoint"] --> B["Select verification profile from trusted context"]
    B --> C["Check structure, size limits, parse JOSE Header"]
    C --> D{"typ/cty matches profile?"}
    D -- No --> X["Reject"]
    D -- Yes --> E{"alg and key within policy?"}
    E -- No --> X
    E -- Yes --> F["Verify JWS or process JWE per profile"]
    F --> G{"Cryptographic protection valid?"}
    G -- No --> X
    G -- Yes --> H["Check iss, aud, exp, nbf, and required claims"]
    H --> I{"Right type and business purpose?"}
    I -- No --> X
    I -- Yes --> J["Accept for the intended endpoint and permissions"]
```

Pseudocode illustrating access token verification for an API:

```text
function verifyOrdersRequest(request):
    profile = trustedConfiguration("ordersApiAccessToken")
    token = extractBearerToken(request)
    require token has allowed size and serialization

    header = parseProtectedHeaderWithStrictJson(token)
    require header.typ matches profile.acceptedTypes
    require header.alg in profile.allowedAlgorithms
    require supportedCriticalHeadersOnly(header)

    key = selectKeyFromTrustedSource(profile.trustedKeySource, header.kid)
    require key matches header.alg and issuer policy
    claims = verifyJwsSignature(token, key, profile.allowedAlgorithms)
    require signature verification succeeded

    require claims.iss == profile.trustedIssuer
    require claims.aud contains profile.expectedAudience
    require timeClaimsAreValid(claims, profile)
    require accessTokenProfileRulesAreSatisfied(claims, header)
    require permissionsAllowRequest(claims, request)
    return authenticatedRequestContext(claims)
```

This pseudocode expresses **security conditions**, not a specific library API. If multiple issuers are allowed, a token may supply an unverified `iss` as a *routing hint* to the **configured trusted issuer set**, but the verifier must still check the issuer again after cryptographic verification. Never fetch keys from an arbitrary URL self-declared by the token.

## 7. How Does `typ` Differ from `cty`?

These two fields are easily confused because both relate to "type":

| Parameter | Description | Examples |
| --- | --- | --- |
| `typ` | Type of the **complete JOSE object** | `JWT`, `at+jwt`, `dpop+jwt` |
| `cty` | Type of the **payload content inside the JOSE object** | `JWT` when the payload is a nested JWT |

In a standard single-layer JWS JWT, **`cty` is normally unnecessary**. When a JWT is signed and then encrypted, you get a nested structure:

```text
JWE (outer)
    decrypted payload = JWS Compact (inner)
                            payload = JSON claims
```

Example outer JWE protected header:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "cty": "JWT"
}
```

The inner JWS protected header might be:

```json
{
  "alg": "PS256",
  "typ": "at+jwt",
  "kid": "access-signing-key"
}
```

Per RFC 7519, when using a **nested JWT**, `cty` of the outer wrapper must indicate `JWT`. However, `cty: "JWT"` only states that the payload is another JWT; it **does not specify** whether the inner JWT is an access token or an ID token. The recipient must verify encryption rules and key sources for the JWE, then inspect the inner JWS, `typ`, and claims according to the profile.

For JWE, `alg` is the key management/agreement algorithm and `enc` is the content encryption algorithm. Successful decryption does not automatically prove the issuer's identity; issuer authentication requirements must be satisfied through the proper structure and policy (such as the inner JWS signature).

## 8. What `typ` Cannot Guarantee

### 8.1. `typ` Can Be Set by the Sender

The JOSE Header is untrusted input until cryptographic protection is verified. With JWS Compact, the entire protected header is part of the signed input; with JWE, protected header integrity is ensured by authenticated decryption. **Never grant access based solely on `typ` before these steps.**

When using JWS JSON Serialization with protected and unprotected headers, an application with security requirements on `typ` must place and verify it in the **protected header**; avoid scenarios where conflicting values or unprotected header contents are mistakenly trusted. Reject duplicate/conflicting JSON properties and serialization formats unsupported by the profile.

### 8.2. `typ: "JWT"` Is Too Generic

`JWT` only describes the format family. Both ID tokens and access tokens can appear with `typ: "JWT"` across different systems. Hence, if an application needs to distinguish token types, `typ: "JWT"` is **insufficient**; it must also rely on profile, issuer, audience, required claims, and usage boundaries.

### 8.3. `typ` Does Not Replace `aud`, Signatures, or Permissions

A token declaring `typ: "at+jwt"` must still have a valid signature, trusted issuer, matching API audience, and appropriate permissions. Conversely, a validly signed token declaring `typ: "dpop+jwt"` still cannot become an access token simply by placing it in HTTP `Authorization: Bearer`.

### 8.4. Do Not Invent `typ` Values and Treat Them as Universal Standards

Values like `my-refresh+jwt` or `internal-session+jwt` can be used in internal protocols if clearly specified and kept free of conflicts with other types. They do **not** become universal standards merely by having a `+jwt` suffix. When integrating across parties, use the exact media type names and token acceptance rules agreed upon in the profile.

## 9. Designing and Migrating to Explicit Typing

For an existing system with multiple JWT types, you can proceed in order:

1. **Inventory token types:** what tokens are issued, who receives them, which endpoints accept them, JWS/JWE format, issuer, audience, keys, and relevant claims.
2. **Define separate profiles:** which JWT types require `typ`, valid values, required claims, algorithms, keys, and authorization purposes.
3. **Update the issuer:** emit explicit `typ` per the appropriate standard; keep `aud`, claims, and token type consistent.
4. **Update the verifier:** select profiles from trusted context and reject other JWT types; validate `typ` in the protected part alongside all other verification conditions.
5. **Compatibility testing:** clearly identify legacy tokens that may lack `typ`; permit a transition window only on governed endpoints with explicit boundaries and deadlines.
6. **Monitor rejections:** record reason codes such as wrong `typ`, wrong `aud`, wrong issuer, invalid signature, or insufficient permissions. Avoid logging full tokens or sensitive data.

At any point, a token should be accepted only in **contexts explicitly permitted by policy**. Do not add `typ` to headers in a way that breaks existing protocol compatibility; in particular, ID tokens must follow OpenID Connect and the system's bound profiles.

## 10. Test Suite Against Token Type Confusion

Suppose `orders-api` only accepts RFC 9068 JWT access tokens with `typ: "at+jwt"`, issuer `https://identity.example`, and audience `orders-api`.

| Input | Expected Result and Reason |
| --- | --- |
| Access token with valid `typ`, signature, issuer, audience, lifetime, and permissions | **Accept** |
| Token with `typ: "JWT"`, valid signature, `aud: "orders-api"` | **Reject** if the endpoint requires the `at+jwt` profile |
| Valid ID token, `aud: "web-client"` | **Reject** (wrong audience and purpose) |
| DPoP proof with `typ: "dpop+jwt"` | **Reject** (wrong type; a proof is not an access token) |
| SET with `typ: "secevent+jwt"` | **Reject** (event tokens do not grant API access) |
| Token with `typ: "at+jwt"` but invalid signature | **Reject** (`typ` does not prove authenticity) |
| Token with `typ: "at+jwt"`, valid signature, but different `aud` | **Reject** (not intended for this API) |
| Token missing `typ` | **Reject** under a profile policy requiring `typ` |
| Token with two conflicting `typ` fields or an unprotected header | **Reject** for violating protected-header/strict-parsing rules |
| Token with valid `typ` but missing required profile claims | **Reject** |
| JWE wrapping JWS that violates `cty`, `typ`, or protection ordering rules | **Reject** |
| JWT refresh token sent to the API | **Reject** (wrong endpoint and token type) |

Add "cross-type" test cases: take **each valid JWT type** issued by the system, send it to **every other JWT-accepting endpoint**, and verify that all unintended combinations are rejected.

## 11. Summary of Key Takeaways

- `typ` is a JOSE Header parameter declaring the **object/token type**; it helps distinguish access tokens, DPoP proofs, security event tokens, and other profiles.
- `typ` is **not mandatory for all JWTs**, though it can be required within a profile—such as `at+jwt` for the OAuth 2.0 JWT Access Token Profile.
- `typ: "JWT"` is insufficient to distinguish all purposes. Combine **profile, issuer, audience, algorithm/key, claims, and business context**.
- `cty` describes the **inner payload**, notably `cty: "JWT"` for nested JWTs; it does not replace `typ`.
- Never accept an ID token as an access token, a refresh token as an access token, or a DPoP proof as a bearer token just because all are JWTs.
- A JWT processor must verify cryptography and enforce **separate, mutually exclusive** policies for each intended use.

### Standards References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JOSE Header and protected header integrity.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JOSE Header in JWE, `alg`, and `enc`.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `typ`, `cty`, nested JWTs, and claims.
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): explicit typing, preventing cross-JWT confusion, and verification context binding.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access token profile and `at+jwt` value.
- [RFC 8417 — Security Event Token (SET)](https://www.rfc-editor.org/rfc/rfc8417): security event notification tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): `dpop+jwt` and proof verification conditions.
