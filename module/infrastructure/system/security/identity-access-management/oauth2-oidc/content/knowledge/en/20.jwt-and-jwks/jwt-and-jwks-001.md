# Header, Payload, Signature, and Base64url Representation

## Context and Objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **JWT and JWKS** chapter. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect for authentication, explore authorization code, PKCE, scope, access token and ID token, token verification, session management, consent, refresh, revocation, and defense against attacks across web, mobile, and service applications.

This is protocol-level security knowledge applicable across multiple platforms. The content does not depend on Java, Spring, or Spring Security.

JSON Web Token (JWT) is a compact format for representing a set of claims. In common OAuth/OIDC cases, a JWT is signed using JSON Web Signature (JWS) and uses a compact form consisting of three parts: **header**, **payload**, and **signature**. The three parts are encoded using Base64url and joined by two dots (`.`).

A JWS compact JWT has the general structure:

```text
BASE64URL(UTF8(header)) . BASE64URL(UTF8(payload)) . BASE64URL(signature)
```

The header describes the algorithm and signature processing metadata; the payload contains the claims; the signature is computed over the encoded header and payload. Base64url is merely a data encoding representation for safe transmission in URLs/headers, not secret encryption. A recipient can decode the header and payload without needing a key.

After this lesson, learners can:

- Identify the three parts of a JWS compact JWT and the role of each part.
- Explain how JSON is converted to UTF-8 and then Base64url.
- Distinguish Base64url from cryptographic encryption and digital signatures.
- Accurately describe the input data being signed (the signing input).
- Identify common fields in the JOSE header and JWT claims set.
- Understand how a signature verifies integrity and why decoding is not verification.
- Identify the necessary checks before using a JWT as an ID Token or access token.

## How Are JWT, JWS, and JWE Related?

JWT is a token format carrying claims. A JWT can be protected by JWS (signing) or JWE (encryption). In common flows, a three-part JWT is a compact JWS: its contents are readable but protected by a signature. A compact JWE typically has five parts, used to protect the confidentiality of the content.

| Concept | Role | Key Characteristics to Remember |
|---|---|---|
| JWT | Format for representing claims | Does not itself mandate that the content is always signed or encrypted. |
| JWS | Structure protecting integrity via signature/MAC | Compact JWS typically has three parts; the payload is not hidden. |
| JWE | Structure protecting confidentiality via encryption | Compact JWE typically has five parts. |
| Base64url | Encoding scheme representing binary data as a character string | Not cryptographic encryption; no key is needed to decode. |

In this lesson, when referring to a "three-part JWT", the focus is on a JWT represented in JWS compact serialization. One must not infer that every JWT always has exactly three parts.

## Three-Part Structure of Compact JWS

A compact JWS has the form:

```text
encoded-header.encoded-payload.encoded-signature
```

Illustrative example with shortened segments:

```text
eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9
.
eyJpc3MiOiJodHRwczovL2lkZW50aXR5LmV4YW1wbGUiLCJzdWIiOiJ1c2VyLTE4NDIiLCJhdWQiOiJhcGktY2xpZW50IiwiZXhwIjoxODkzNDU2MzAwfQ
.
<base64url-signature>
```

In an actual token, the three segments reside on the same line, without line breaks or whitespace in between. The separating dots are structural characters.

### 1. Header: Protected Metadata

The header is a JSON object UTF-8 encoded and then Base64url encoded. In JWS, this is the protected header: the header values participate in the signing input and are protected by the signature.

Example:

```json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "op-signing-key-2026-01"
}
```

Common fields:

| Field | Meaning | Safe Handling |
|---|---|---|
| `alg` | Signing/MAC algorithm declared for JWS | Only accept algorithms in a preconfigured allowlist for the issuer/token type; do not let the token arbitrarily choose an algorithm. |
| `typ` | Hint for content/token type | Used to distinguish token types when specified by a profile; does not replace signature and claim verification. |
| `kid` | Key ID helping select the corresponding verification key | Only used to look up in the trusted key set configured for the issuer; do not fetch keys from arbitrary sources specified by the token. |
| `cty` | Content type of nested inner content | May appear when using nested JWT; only process when supported by the profile. |
| `crit` | Lists extension headers that must be understood | If there is a critical extension that the library does not support, the token must be rejected. |

The header is decoded before signature verification to select the appropriate handling or key, but this content remains untrusted data. For example, `kid` is only a hint for finding a key; it does not prove the key belongs to the issuer. Do not use `jku`, `x5u`, or URLs in the header to automatically fetch keys if those URLs do not belong to a configured trust mechanism.

### 2. Payload: Claims Set

The payload is a JSON object containing claims about the issuer, subject, audience, validity period, permissions, or other data according to the token profile. The payload is UTF-8 encoded and then Base64url encoded.

Example:

```json
{
  "iss": "https://identity.example",
  "sub": "user-1842",
  "aud": "project-api",
  "iat": 1893452700,
  "exp": 1893456300,
  "scope": "invoice.read invoice.write",
  "jti": "token-7f91"
}
```

Common claims:

| Claim | General Meaning | Notes |
|---|---|---|
| `iss` | Issuer that issued the token | Must match the configured and trusted issuer. |
| `sub` | Subject that the token refers to | In OIDC, the subject is scoped within the issuer; it is not a global identifier on its own. |
| `aud` | Intended audience receiving the token | Resource server/RP must verify the token was issued for the right recipient. Can be a string or an array of strings. |
| `exp` | Expiration time of the token | After this point, the token is no longer valid according to the profile. |
| `nbf` | Time before which the token is not valid | Do not accept before this time, accounting for policy-allowed clock skew. |
| `iat` | Time at which the token was issued | Not synonymous with when the user just authenticated; OIDC uses `auth_time` for the authentication event. |
| `jti` | Unique identifier of the JWT | Can support auditing or replay detection if the system has a corresponding mechanism. |
| `nonce` | Value binding the ID Token to the authentication request | RP verifies it matches the nonce stored in the OIDC transaction. |
| `scope` | Permission scope in some access token profiles | Representation depends on the profile; the API must still enforce authorization policies. |

A JWT claims set may contain registered claims, public claims, or private claims. Registered claims are not necessarily required to appear in every JWT; a specific profile (such as the OIDC ID Token or JWT access token profile) specifies which claims must be present and how to check them.

Do not place passwords, client secrets, private keys, or unnecessary sensitive personal data into the payload. Because the JWS payload can be read by Base64url-decoding, signing does not make the content secret.

### 3. Signature: Integrity Verification

For compact JWS, the signing input is formed by concatenating the two encoded parts, separated by exactly one dot:

```text
ASCII(
  BASE64URL(UTF8(protected-header))
  + "."
  + BASE64URL(payload)
)
```

The algorithm in `alg` is applied to the signing input to produce the signature. The signature bytes are then Base64url encoded to form the third part of the token.

Conceptual example:

```text
header64  = BASE64URL(UTF8(headerJson))
payload64 = BASE64URL(UTF8(payloadJson))
signingInput = ASCII(header64 + "." + payload64)
signatureBytes = SIGN(privateKey, signingInput)
signature64 = BASE64URL(signatureBytes)

jws = header64 + "." + payload64 + "." + signature64
```

With MAC algorithms like HS256, the issuer and verifier share the same secret. With asymmetric signature algorithms like RS256 or ES256, the issuer signs with the private key and the recipient verifies with the corresponding public key.

A valid signature indicates that the signed data has not been modified since it was signed and that the check matches the key used. Attributing the token to a trusted issuer also depends on whether the RP/resource server obtained the right key from the configured issuer. If multiple parties hold an HMAC secret, each party can generate a valid signature; this is an important difference compared to public-key verification.

**Signing does not encrypt the payload.** Anyone holding the token can read the header and payload. If message-level confidentiality of claims is required, an encryption mechanism like JWE is needed according to the negotiated profile and keys. HTTPS remains necessary to protect data in transit.

## How Does Base64url Work?

Base64url is a Base64 variant suitable for URLs and filenames, defined in RFC 4648. It uses a different character table at two positions to avoid characters with special meaning in URLs:

| Standard Base64 | Base64url |
|---|---|
| `+` | `-` |
| `/` | `_` |
| May append `=` padding at the end | Compact JWT typically omits `=` padding |

Process to represent a JWT part:

1. Construct the JSON header or payload.
2. Convert the JSON to bytes using UTF-8.
3. Encode the bytes with Base64.
4. Replace `+` with `-`, and `/` with `_`.
5. Strip trailing `=` padding according to the unpadded Base64url rule commonly used in JOSE.
6. For compact JWS, join header64, payload64, and signature64 with dots.

Base64url is a reversible encoding, not encryption. No secret is needed to decode it. Converting a string from Base64url to JSON only makes the data readable; it does not verify the issuer, check the signature, or prove the token is still valid.

### Why Use Base64url?

JWTs frequently pass through HTTP headers, forms, URI components, or string-processing systems. Base64url avoids `+` and `/`, which might otherwise require escaping or be specially interpreted in certain contexts. Omitting padding makes the string more compact and aligns with JOSE conventions.

Do not arbitrarily alter a character, add whitespace, or re-encode a segment while keeping the original signature. The signature is bound to the exact signing input string; changing the representation will cause the signature to no longer match.

## Example of Reading a Three-Part JWT

Suppose the following token is received:

```text
eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJodHRwczovL2lkZW50aXR5LmV4YW1wbGUiLCJzdWIiOiJ1c2VyLTE4NDIiLCJhdWQiOiJwcm9qZWN0LWFwaSIsImV4cCI6MTg5MzQ1NjMwMH0.<signature>
```

The first two segments can be decoded to inspect the content:

**Decoded header:**

```json
{
  "alg": "RS256",
  "typ": "JWT"
}
```

**Decoded payload:**

```json
{
  "iss": "https://identity.example",
  "sub": "user-1842",
  "aud": "project-api",
  "exp": 1893456300
}
```

At this step, the reader only knows what the token claims about itself. One cannot yet conclude that the token was issued by a trusted issuer, has not expired, or has permission to call the API. It is necessary to verify the signature with a trusted key and check the claims according to the appropriate token profile.

## Decode vs. Verify vs. Validate

Three operations must be kept distinct:

| Operation | What Does It Do? | How Much Can the Result Be Trusted? |
|---|---|---|
| Decode | Converts Base64url into readable header/payload | Only data provided by the token; not yet verified. |
| Verify signature | Checks the signature over the exact signing input using an allowed key/algorithm | Confirms integrity and relationship with the selected key. |
| Validate token | Checks signature along with issuer, audience, expiration, token type, nonce/scope, and policy | Determines whether the token is suitable for use in a specific context. |

A token with a valid signature may still be rejected if:

- `iss` is not a trusted issuer.
- `aud` does not include the current API or client.
- The token is expired (`exp`) or not yet valid (`nbf`).
- The token is of a different type than what the endpoint expects.
- The ID Token has a wrong nonce or does not match the transaction.
- The access token lacks the required scope/permission or is revoked by policy.

A valid signature is a critical condition, not the sole condition.

## How Are JWTs Used in OAuth 2.0 and OIDC?

JWT is a format; the meaning of a token depends on its profile and recipient:

| Token | Consumer | Primary Checks |
|---|---|---|
| OIDC ID Token | RP/client receiving user authentication result | Signature, `iss`, `aud` as client ID, expiration, nonce, and other OIDC requirements. |
| JWT access token | Resource server receiving API access authorization | Signature/issuer, resource server's `aud`, expiration, scope/permission, and access token profile. |
| JWT client assertion | Authorization Server at the Token Endpoint | Signature per client registration, `iss`/`sub`, `aud`, `exp`, `jti`, and replay policy. |

Do not use an ID Token as an access token. Do not use a JWT client assertion to call a resource server. Do not assume every access token is a JWT; OAuth also has opaque access tokens that require verification via introspection or an agreed mechanism.

In OIDC, the `aud` of an ID Token identifies the RP/client authorized to receive the authentication result. For an access token, the audience must specify the target resource server. Audience validation helps prevent a token issued for one party from being misused at another.

## Common Security Mistakes

| Mistake | Why Is It Dangerous? | Defense |
|---|---|---|
| Only decoding payload and trusting claims | Attacker can forge or modify JSON at will | Verify signature and validate claims before use. |
| Thinking Base64url is encryption | Personal data in payload can be read | Do not put secrets in JWT; use JWE if confidentiality is needed and always use HTTPS. |
| Accepting `alg: none` or algorithms outside allowlist | Token can bypass or downgrade signature verification | Configure an allowlist per issuer/token type; reject disallowed algorithms. |
| Using wrong key type/algorithm | Can lead to algorithm/key confusion | Bind algorithms to key type and issuer; use a trusted JOSE library. |
| Trusting `kid` or key URL supplied by token | Can select untrusted key or trigger SSRF | Only look up `kid` in the configured issuer's JWKS; do not fetch arbitrary URLs from header. |
| Not checking `iss` and `aud` | Token valid in another system gets mistakenly accepted | Check exact issuer and audience per endpoint. |
| Not checking `exp`/`nbf` | Out-of-validity token gets accepted | Check NumericDate with bounded clock skew. |
| Logging JWT or placing it in URL | Token can leak via logs, history, proxies, or Referer | Transmit in Authorization header, redact logs, and protect storage. |
| Applying the same rule to all JWTs | ID Token, access token, and client assertion have different purposes | Apply separate validation profiles per token type and endpoint. |

## Example Verification Flow at an API

A resource server receives a request:

```http
GET /invoices/INV-1024 HTTP/1.1
Host: api.example
Authorization: Bearer <access-token>
```

The API does not merely decode the token to read `scope`. It needs to:

1. Determine the token type and profile accepted by the API.
2. Select a key from the configured issuer's JWKS, using `kid` as an untrusted key selector.
3. Verify the signature using an algorithm in the allowlist.
4. Check `iss`, `aud`, `exp`, `nbf`, and mandatory conditions.
5. Check the scope/permission required for `GET /invoices/{id}`.
6. Enforce business policies such as tenant, invoice ownership, and account status.
7. Only return data if all checks pass.

For instance, a token with a valid signature but `aud=reporting-api` must not be accepted at `invoice-api`. Similarly, `scope=invoice.read` does not automatically grant access to read every invoice; the API also needs to verify the invoice belongs to the appropriate tenant or principal.

## Key Principles to Remember

- A JWS compact JWT has three parts: header, payload, and signature; the parts are separated by dots.
- Header and payload are Base64url-encoded UTF-8 JSON; signature is Base64url-encoded signature/MAC bytes.
- The signing input is strictly `BASE64URL(header) + "." + BASE64URL(payload)`; do not reconstruct JSON and sign a different string.
- Base64url is encoding, not encryption. A JWS signature protects integrity but does not hide the payload.
- Header and payload can be decoded without a key; decoding is neither verifying nor validating.
- `alg` must be restricted by an allowlist; `kid` is only used to select a key from a configured trusted JWKS source.
- After verifying the signature, one must still validate issuer, audience, expiration, token type, nonce/scope, and applicable policies.
- ID Token, access token, and client assertion have different purposes and validation profiles; do not use them interchangeably.
