# `alg=none` and the Policy to Reject Unprotected Tokens in Authentication Flows

## 1. What Is `alg=none`?

In JSON Web Signature (JWS), the JOSE Header Parameter `alg` identifies the algorithm used to create and verify a signature. The value **`none`** is a standard-defined JWS algorithm indicating **no digital signature or MAC is present**. A JWS using `alg: "none"` is called an *Unsecured JWS*.

Example header:

~~~json
{
  "alg": "none",
  "typ": "JWT"
}
~~~

The payload is still Base64URL-encoded in standard JWS Compact format, while the signature segment is an empty string:

~~~text
BASE64URL(protected-header).BASE64URL(payload).
~~~

For example, an unprotected JWT may look like:

~~~text
eyJhbGciOiJub25lIiwidHlwIjoiSldUIn0.eyJzdWIiOiJhbGljZSIsImFkbWluIjp0cnVlfQ.
~~~

Base64URL encoding the header and payload **creates no signature, does not encrypt contents, and does not prevent anyone from modifying the token**. Anyone capable of sending requests can construct a header, payload, and empty signature segment matching this structure.

RFC 7519 permits representing an Unsecured JWT in scenarios where the JWT is protected by an alternative mechanism. However, when a JWT acts as a credential authenticating identity or granting authorization across an untrusted boundary, the application requires proper cryptographic protection and must reject `alg=none` tokens.

## 2. Why Is `alg=none` Dangerous in Authentication Flows?

JWTs commonly carry claims that directly impact identity and authorization:

- `sub`: the subject represented by the token.
- `iss`: the declared issuer.
- `aud`: the intended audience.
- `exp`, `nbf`, `iat`: timestamp bounds.
- `scope`, `roles`, `groups`, or application-specific claims: permissions and access context.

If an application accepts an unsigned JWT, the sender can fabricate or alter these claims. For example, an attacker can craft a payload:

~~~json
{
  "iss": "https://identity.example",
  "sub": "admin-user",
  "aud": "payments-api",
  "iat": 1893450000,
  "exp": 1893453600,
  "roles": ["administrator"]
}
~~~

Without a verified signature, these values are merely assertions from the sender. An attacker can swap `sub`, add administrative roles, extend `exp`, or set `iss` and `aud` arbitrarily. Checking JSON syntax or decoding the payload proves none of the claims are authentic.

### Lost Security Properties

| Property | When JWS Uses a Valid Signature | When JWS Uses `alg=none` |
| --- | --- | --- |
| Integrity | Post-signing modifications can be detected | No signature/MAC protection; contents can be altered |
| Source authenticity | Signature can be tied to a trusted key/issuer | No proof of who created the token |
| Claim anti-forgery | Relies on signature and key/issuer policy | Sender can self-assert claims |
| Confidentiality | JWS provides no encryption; separate mechanism required if needed | Also no encryption; payload is readable |

Even if the application checks `iss`, `aud`, `exp`, or `roles`, those checks cannot restore missing integrity. An attacker can simply craft claims matching all validation conditions.

## 3. Attack Example Using an Unsecured JWT

Suppose an API accepts access tokens with the following logic:

1. Parse the JWT.
2. Read `alg` from the header.
3. If `alg=none`, skip signature verification.
4. Read `sub` and `roles` claims to build identity and permissions.

An attacker needs neither a secret key nor the issuer's private key. They can construct:

~~~json
{
  "alg": "none",
  "typ": "JWT"
}
~~~

~~~json
{
  "sub": "victim",
  "aud": "admin-api",
  "roles": ["admin"],
  "exp": 1999999999
}
~~~

They then join the three Compact segments with an empty trailing segment. If the API accepts the token, it establishes an authenticated context for the subject and roles self-declared by the attacker.

### Attack Flow

~~~mermaid
flowchart TD
    A["Attacker crafts alg=none header"] --> B["Crafts payload with sub/roles/aud/exp"]
    B --> C["Creates JWS with empty signature"]
    C --> D["Sends token to API"]
    D --> E["API skips signature verification"]
    E --> F["API trusts sender-declared claims"]
    F --> G["Unauthorized access"]
~~~

The flaw lies in token acceptance policy: an authentication flow relied on unverified data to establish identity and permissions.

## 4. `none` Is a Standard-Defined Option, Not a Weak Signature

`none` must not be viewed as a low-strength signature algorithm. It denotes that the JWS **has no signature and no MAC**. Consequently, there is no cryptographic operation to verify the token's signature.

Key distinctions to maintain:

- `alg: "none"`: Unsecured JWS, empty signature.
- Missing `alg`: header fails JWS requirements; never implicitly infer `none`.
- `alg: ""`, `alg: null`, or wrong type for `alg`: invalid header.
- `alg` containing a value outside the allowlist: unsupported/disallowed algorithm that must be rejected.
- Empty signature when policy requires a signed JWS: token violates policy even if the header declares another algorithm.

Algorithm names are case-sensitive. Never normalize `None`, `NONE`, or variants into `none`; undefined/unpermitted values must be rejected as unsupported algorithms.

### `none` Applies Only to JWS

`none` is an algorithm identifier in JWS. Never treat it as a valid JWE `alg` value. JWE has two distinct choices:

- `alg`: key management or key agreement algorithm.
- `enc`: content encryption algorithm.

If an endpoint expects JWE and receives a JWS with `alg=none`, reject it for wrong format/profile. Never attempt to re-interpret a token as another JOSE type just to accept it.

## 5. Mandatory Policy: Independent Algorithm Allowlist

The verifier must predefine which algorithms an endpoint accepts. Never let the token's header dictate permitted algorithms.

Example access token profile:

~~~yaml
accessTokenVerification:
  format: JWS
  allowedAlgorithms:
    - PS256
  rejectUnsecuredJws: true
  expectedIssuer: "https://identity.example"
  expectedAudience: "payments-api"
~~~

This is a conceptual configuration, not a mandated schema of a specific library. In this example:

- Only `PS256` is permitted.
- `none` is outside the allowlist and rejected.
- The algorithm is configured on the verifier side, independent of the token.
- Verification keys must come from a trusted source and be bound to the issuer.

A system may permit multiple vetted algorithms, yet each key must remain bound to its exact algorithm and intended use. Never use one key across multiple algorithms in ways that invite algorithm confusion.

### No Fallback to `none`

Never:

- Try verifying with the configured algorithm, fail, and fall back to `none`.
- Skip signature verification when `kid` is not found or JWKS cannot be fetched.
- Accept an empty signature to avoid compatibility errors.
- Select an algorithm from the header without checking an allowlist.
- Use a library's decode-only mode as if it were token verification.

If a token cannot be verified with a configured algorithm and key, it must be rejected.

## 6. Workflow for Rejecting Unsecured JWTs in Authentication Flows

An endpoint authenticating access tokens should follow this pipeline:

1. Select profile and issuer from trusted endpoint configuration.
2. Enforce token size limits and parse the exact serialization type.
3. Strictly parse the protected header; reject malformed JSON or duplicate parameters.
4. Require `alg` to be a string and belong to the allowlist.
5. Explicitly reject `alg=none` and all empty-signature cases when the profile requires a signature.
6. Select the verification key from the configured JWKS/trust store; verify `kid`, key type, algorithm, and purpose.
7. Verify the JWS signature using the exact permitted algorithm.
8. Only after signature verification succeeds should claims be trusted and `iss`, `aud`, `exp`, `nbf`, `typ`, and authorization rules checked.
9. Establish an authenticated context or grant permissions only if all conditions pass.

~~~mermaid
flowchart TD
    A["Receive JWT from request"] --> B["Select trusted profile"]
    B --> C["Strictly parse JWS header"]
    C --> D{"Is alg a valid string?"}
    D -- No --> X["Reject"]
    D -- Yes --> E{"alg=none?"}
    E -- Yes --> X
    E -- No --> F{"alg in allowlist?"}
    F -- No --> X
    F -- Yes --> G{"Signature present and well-formed?"}
    G -- No --> X
    G -- Yes --> H["Select trusted key per policy"]
    H --> I["Verify signature"]
    I --> J{"Signature valid?"}
    J -- No --> X
    J -- Yes --> K["Validate issuer, audience, time, and claims"]
    K --> L{"Claims valid?"}
    L -- No --> X
    L -- Yes --> M["Create authenticated context"]
~~~

### Platform-Independent Pseudocode

~~~text
function authenticateAccessToken(token, endpoint):
    policy = trustedPolicyFor(endpoint)
    require policy.expectedFormat == "JWS"
    require byteLength(token) <= policy.maxTokenBytes

    jws = parseJwsCompactStrictly(token)
    header = jws.protectedHeader

    require header.alg is a string
    require header.alg != "none"
    require header.alg in policy.allowedAlgorithms
    require jws.signatureSegment is not empty

    key = selectTrustedKey(
        policy.trustedIssuerKeys,
        kid = header.kid,
        algorithm = header.alg,
        purpose = "verify"
    )
    require key exists and uniquely matches policy

    claims = verifyJwsSignature(jws, key, [header.alg])
    require signatureVerificationSucceeded

    require claims.iss == policy.expectedIssuer
    require policy.expectedAudience in claims.aud
    require timeClaimsAreValid(claims)
    require tokenTypeAndAuthorizationRulesAreSatisfied(claims)

    return authenticatedContext(claims)
~~~

This pseudocode illustrates policy. Function names and error structures vary by library; the core requirement is never granting identity or permissions until signature and claims verification both succeed.

## 7. Validating Empty Signatures and Parsing Compact Serialization

JWS Compact always has three segments separated by two dots. With Unsecured JWS, the signature segment is empty, so the token ends with a trailing dot:

~~~text
protected.payload.
~~~

The parser must distinguish:

- A token with exactly three segments, yet an empty signature.
- A token with only two segments due to truncation or a parser dropping the final segment.
- A token with extra dots or malformed segments.
- A token with a non-empty signature that is invalid for the algorithm.

For profiles requiring signed JWS, all of the above are unacceptable when a valid signature cannot be verified. Never silently ignore an empty trailing segment or coerce a two-segment token into a valid JWS.

In JWS JSON Serialization, an Unsecured JWS is represented with an empty string in the `signature` field. Standard authentication profiles must reject that case as well.

## 8. When Can an Unsecured JWT Be Used?

RFC 7519 defines Unsecured JWTs, yet existing in the specification does not mean every application should accept them. Consider them only when:

- The protocol specifies an independent, clearly defined protection mechanism.
- The external mechanism provides full integrity and source authenticity commensurate with the risk.
- The token is never accepted as a standalone bearer credential across an untrusted boundary.
- The recipient verifies the external protection mechanism before trusting the payload.
- Profile, endpoint, token type, and target audience are cleanly isolated from signed JWT flows.

An example might be JWT data encapsulated inside a channel or container cryptographically authenticated and bound by another protocol. In that case, the outer container/protocol must deliver the required security properties; never assume `alg=none` supplies them itself.

### Insufficient Reasons to Accept `none`

- The token is sent over HTTPS: TLS protects one transport hop, not the token itself when stored, forwarded, or consumed across multiple services.
- The token was created by a trusted frontend: client-side code can be controlled by users or their environment.
- The token has a matching `iss`: issuer is merely an unverified payload claim.
- The token has an unexpired `exp`: senders can set `exp` themselves.
- The token has `typ` set to access token: `typ` is also a sender-supplied header.
- The token is Base64URL-encoded: encoding is neither encryption nor authentication.

If a system needs a token carrying only non-sensitive metadata, do not use it for authentication or authorization. If security-significant claims must be conveyed, use a protection mechanism defined by the profile.

## 9. Separating Profiles to Prevent Token Confusion

If a system genuinely needs to process Unsecured JWTs for a specialized purpose, isolate its profile and processing path from regular authentication endpoints.

Recommended constraints:

1. Dedicated endpoint, sharing neither parser nor acceptance policy with signed access tokens.
2. Separate token type and audience; never allow unsigned tokens at endpoints requiring authentication.
3. Verify the external protection mechanism before interpreting the payload.
4. Never construct an authenticated principal solely from claims in an Unsecured JWT.
5. Never allow unsigned tokens into refresh, session, delegation, or authorization flows.
6. Never allow unsigned tokens to substitute for signed tokens during fallback.
7. Maintain tests proving tokens from the special profile are rejected by regular authentication endpoints.

Any system without an explicit requirement and specification for this case should ban `none` across all JWT flows used for authentication or authorization.

## 10. Common Implementation Mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Permitting `alg=none` in access tokens | Senders fabricate claims and permissions | Reject Unsecured JWS in authentication flows |
| Trusting claims after merely decoding the JWT | Forged payloads become identity | Read claims as trusted data only after signature verification |
| Letting a library pick algorithms from headers | Tokens control verification algorithm | Configure a verifier-side allowlist |
| Falling back to `none` on signature error | Attackers can bypass signature checks | Fail closed; verification errors always reject |
| Ignoring empty signatures or trailing segments | Unsecured JWS treated as valid | Validate structure and require non-empty signatures |
| Checking only `iss`, `aud`, `exp` on unsigned tokens | Attackers self-assert every claim | Verify signature first, then validate claims |
| Assuming HTTPS replaces token signatures | Tokens can be altered in storage/forwarding or outside TLS | Use signatures or a specified external protection mechanism |
| Sharing one endpoint for signed and unsigned tokens | Confusion across profiles and privileges | Segregate endpoints/profiles, audiences, and token types |
| Treating `none` as a JWE algorithm | Confusing JWS and JWE semantics | Apply `none` only to Unsecured JWS; JWE has its own alg/enc |

## 11. Test Suite for the `alg=none` Rejection Policy

Suppose an API accepts only JWS Compact access tokens, permitting only PS256 with keys belonging to the configured issuer.

| Test Case | Expected Result |
| --- | --- |
| PS256 JWS with valid signature, matching issuer/audience/timestamps | **Accept** |
| JWS with `alg: "none"` and empty signature | **Reject** |
| JWS with `alg: "none"` yet non-empty signature | **Reject** due to out-of-allowlist algorithm / malformed structure |
| Header missing `alg` | **Reject** |
| `alg` is null, number, object, or empty string | **Reject** |
| `alg` is `NONE` or `None` | **Reject** as not a permitted algorithm value |
| `alg` is HS256 or RS256 when profile allows only PS256 | **Reject** |
| `alg` is PS256 yet signature is empty | **Reject** |
| Token has only two segments | **Reject** for invalid JWS Compact structure |
| Token has extra segments or malformed delimiters | **Reject** |
| Invalid PS256 signature or verified with untrusted key | **Reject** |
| Valid signature yet wrong issuer/audience or expired | **Reject** |
| Unsigned token sent to a regular endpoint from a special profile | **Reject** at regular authentication endpoint |
| Unsecured JWT protected externally per a dedicated profile | Process only at dedicated endpoint after verifying external protection; never grant access by claim alone |

Include regression tests ensuring library config changes or version upgrades never accidentally re-enable accepting `none`.

## 12. Key Takeaways

- `alg=none` denotes Unsecured JWS: no signature or MAC; empty signature segment.
- Base64URL is purely an encoding and provides no integrity, source authenticity, or confidentiality.
- Never accept Unsecured JWTs as bearer credentials in standard authentication or authorization flows.
- Verifiers must configure an independent algorithm allowlist; never let tokens pick the algorithm.
- Never fall back to `none` on signature failure, missing keys, or JWKS fetch errors.
- Trust claims only after verifying the signature with a key from a trusted source and validating issuer, audience, timestamps, and token type.
- Using Unsecured JWTs may be considered only when a dedicated protocol supplies external protection and endpoints are strictly isolated.

### Reference Standards

- [RFC 7515 — JSON Web Signature (JWS), Section 3.6 and Appendix A.5](https://www.rfc-editor.org/rfc/rfc7515): Unsecured JWS and `none` algorithm example.
- [RFC 7519 — JSON Web Token (JWT), Section 6](https://www.rfc-editor.org/rfc/rfc7519): Unsecured JWTs and usage conditions.
- [RFC 8725 — JSON Web Token Best Current Practices, Section 3.2](https://www.rfc-editor.org/rfc/rfc8725): requiring applications to specify permitted algorithms and avoid trusting token-supplied choices.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JOSE algorithm registry and identifiers.
