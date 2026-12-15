# Decoding to Inspect Data vs. Verifying to Establish Trust

## 1. Two Operations with Completely Different Purposes

When receiving a **JSON Web Token (JWT)**, a system typically needs to read the information inside and decide whether to trust that information. These are two distinct tasks:

- **Decode / parse:** convert Base64url segments into bytes and read the JSON or corresponding content to see what data the token carries.
- **Verify / validate:** check cryptographic proof, issuing source, target recipient, expiration, and protocol conditions to decide whether to accept the token.

A tool can display the header and payload very easily. That only proves the data can be decoded according to the format; it **does not prove the token was issued by a trusted party, has not been tampered with, or is still valid**.

For example, a recipient can decode the following payload without a key:

~~~json
{
  "sub": "customer-42",
  "role": "admin",
  "exp": 1893456300
}
~~~

However, an attacker can also craft a similar JSON, Base64url-encode it, and assemble a string that looks like a JWT. If the application merely reads the `role` field and grants privileges, the attacker can claim to be `admin`. Only after verifying the protection mechanism and checking claims against policy is the application allowed to use this data as a basis for decisions.

**Rule to remember:** decode helps *see the data*; verify helps *check cryptographic proof*; validate helps *evaluate whether the token is acceptable in the current context*.

## 2. What Does Decoding a JWT Do?

### With JWS Compact

JWS Compact has three segments:

~~~text
protectedHeader.payload.signature
~~~

The header and payload segments are Base64url-decoded to obtain bytes. For a typical JWT, those bytes are UTF-8 JSON:

~~~text
headerBytes  = BASE64URL_DECODE(headerPart)
payloadBytes = BASE64URL_DECODE(payloadPart)

headerJson  = UTF8_DECODE(headerBytes)
payloadJson = UTF8_DECODE(payloadBytes)
~~~

The output can reveal the declared algorithm, token type, subject, audience, expiration, and application claims. However, **the signature has not been checked**. Anyone holding the token can perform this decoding operation on the first two parts.

### With JWE Compact

JWE Compact has five segments:

~~~text
protectedHeader.encryptedKey.iv.ciphertext.authenticationTag
~~~

The Protected Header can still be Base64url-decoded to view metadata. However, the payload is ciphertext. Base64url-decoding the ciphertext segment only yields **encrypted bytes**, not recovered JSON claims.

To read JWE plaintext, you need to:

1. Select the appropriate recipient key from a trusted key source.
2. Recover or derive the CEK per the `alg` key management algorithm.
3. Perform authenticated decryption using `enc`, IV, ciphertext, authentication tag, and AAD.
4. Only when tag verification succeeds should the plaintext be used.
5. Decode the plaintext as UTF-8 and parse JSON if the content is a JWT Claims Set.

Therefore, the term "decode JWT" is sometimes used inaccurately to refer to the entire JWE decryption process. It must be stated clearly whether you are performing **Base64url decoding**, **cryptographic decryption**, or **signature/tag verification**.

## 3. Why Is Decoded Data Still Untrusted?

A JWT is data supplied by the sender. Before verification completes, any content extracted from the token can be forged or altered.

An attacker can:

- Change `sub` to impersonate another subject.
- Change `role` or `scope` to escalate privileges.
- Extend `exp` or alter `nbf` to manipulate validity windows.
- Change `iss` to spoof the issuer.
- Change `aud` to make the token appear issued for another service.
- Change `alg`, `kid`, or header metadata to try exploiting unsafe algorithm and key selection logic.
- Copy a valid stolen token and replay it before it expires.

With JWS, modifying the header or payload alters the signing input, so the old signature will no longer verify when using the proper algorithm and key. However, this only matters if the application **actually verifies the signature** and rejects when verification fails.

A string having all three segments, a header with `typ` set to `JWT`, or a payload containing the `iss` of a well-known provider is not evidence of trustworthiness. Those values are merely self-declared token contents.

## 4. Four Concepts to Distinguish

| Concept | Question answered | Example operation |
| --- | --- | --- |
| **Decode** | How is the data represented? | Base64url-decode segments and read JSON |
| **Verify** | Is the cryptographic proof valid with an accepted key and algorithm? | Verify JWS signature or JWE authentication tag |
| **Validate** | Does the token satisfy protocol conditions and the usage context? | Check issuer, audience, expiration, token type, and required claims |
| **Authorize** | Is the authenticated subject permitted to perform a specific action? | Check permission to read orders in access policy |

These steps are related but do not substitute for one another:

- Decoding does not verify the token.
- Successful verification does not automatically prove the token is suitable for the receiving service.
- Successful validation does not mean the subject is allowed to perform every action.
- Authorization must be based on identity and permissions established under a trusted policy.

In practice, libraries may combine verify and validate into a single general function call. Regardless of whether the API is named `verify`, `validate`, or `authenticate`, implementers must understand which conditions are genuinely checked and which conditions must be configured explicitly.

## 5. Safe JWS Verification Flow

For a JWS Compact JWT, the recipient must verify the signature over **the exact signing input**:

~~~text
signingInput = ASCII(
    receivedHeaderPart + "." + receivedPayloadPart
)

VERIFY(
    algorithmAllowedByPolicy,
    trustedVerificationKey,
    signingInput,
    receivedSignature
)
~~~

A general flow:

~~~mermaid
flowchart TD
    A["Receive Compact JWT"] --> B["Bound size and check 3 segments"]
    B --> C["Read header to extract metadata (untrusted)"]
    C --> D["Check algorithm and token type against policy"]
    D --> E["Select verification key from trusted source"]
    E --> F["Verify signature on original two segments"]
    F --> G{"Signature valid?"}
    G -- "No" --> X["Reject token"]
    G -- "Yes" --> H["Parse payload and check claims"]
    H --> I{"Issuer, audience, time, and claims valid?"}
    I -- "No" --> X
    I -- "Yes" --> J["Establish identity in context"]
    J --> K["Check permission for action"]
~~~

### Step 1 — Check Structure and Input Limits

- Ensure the token has exactly three segments per the accepted JWS Compact type.
- Check Base64url, token size, header size, and processing limits.
- Reject malformed segments, invalid JSON data, or cases disallowed by the protocol.

Do not parse unbounded data before checking size; oversized tokens or deeply nested JSON structures can exhaust memory and CPU.

### Step 2 — Read Header as Untrusted Data

The recipient can decode the protected header to read `alg`, `kid`, `typ`, and other parameters. However, these values are not yet verified.

The application must enforce a pre-configured algorithm policy. Do not let the token arbitrarily decide which algorithm is used. For instance, if an endpoint only accepts RS256, a token requesting HS256 must be rejected rather than automatically switching to HMAC.

### Step 3 — Select Key from a Trusted Source

The verification key must be tied to a configured issuer and usage purpose. `kid` is merely a hint to locate a key within a valid key set; it must not be treated as a key or key source.

If using JWKS, the JWKS retrieval endpoint must be configured as trusted by the issuer or application configuration. Do not fetch keys from an arbitrary URL taken directly from the token. Check key type, algorithm, `use`/`key_ops` if present, and key status.

### Step 4 — Verify Signature

Use the exact permitted algorithm, the exact key, and the verbatim `headerPart.payloadPart`. If the signature is invalid, the key is missing, the algorithm is unsupported, or the data is malformed, reject the token.

Do not parse JSON and re-serialize it to reconstruct the signing input. JWS verifies over the bytes of the two original Compact segments together with the separating dot.

### Step 5 — Check Claims and Policy

A valid signature only indicates that the data was protected by the corresponding key. The application must still check issuer, audience, expiration, token type, and mandatory claims. These steps are detailed in the next section.

## 6. Validating Important Claims

After JWS verification succeeds, the recipient can use the payload as data bound to the signing key. However, each claim still needs to be evaluated in context.

| Claim | What needs to be checked? | Example |
| --- | --- | --- |
| `iss` | Is the issuer in the trusted list? | Only accept `https://identity.example` |
| `aud` | Is the token intended for the receiving service? | The orders API must be present in audience |
| `exp` | Has the token expired? | Reject when current time has passed `exp` |
| `nbf` | Has the token reached its effective start time? | Reject if current time is still before `nbf` |
| `iat` | Is the issuance time reasonable per policy? | Reject tokens issued abnormally far in the future |
| `sub` | Is the subject valid and recognized per issuer convention? | Customer ID must exist or match expected format |
| `jti` | Is checking for duplicates, revocation, or replay needed? | Look up token state if the protocol provides that mechanism |
| `scope`, `role` | Are permissions valid and appropriate for the action? | `orders:read` only allows reading orders |

### Issuer and Key Must Be Bound Together

Do not merely compare the `iss` string. The system must ensure the key used for verification genuinely belongs to the trusted configured issuer. If a token states `iss` as one provider but is verified with another issuer's key, it must be rejected.

### Audience Must Be Checked Accurately

`aud` can be a string or an array of strings. The receiving service needs to verify that its own identifier appears in the audience per JWT rules. Never accept a token solely because the signature is valid if the token was issued for a different API.

### Time and Clock Skew

`exp`, `nbf`, and `iat` are NumericDate values measured in seconds since the Unix epoch. A small clock skew tolerance may be allowed if explicitly specified by policy, but do not excessively extend token lifetimes.

- `exp`: token must not be accepted after the expiration time.
- `nbf`: token must not be accepted before the effective start time.
- `iat`: helps check token age or unreasonable issuance time; this claim itself does not replace `exp`.

Not every JWT is required to contain all claims. The application must clearly define which claims are mandatory for the token type and protocol being processed.

## 7. How Does JWE Verification Differ from JWS Verification?

JWE Compact has five segments. The recipient needs authenticated decryption to obtain the plaintext:

1. Read the protected header as untrusted data.
2. Check whether the `alg` and `enc` pair is permitted.
3. Select the recipient key from a trusted source.
4. Recover or derive the CEK.
5. Perform authenticated decryption using IV, ciphertext, tag, and AAD.
6. Only when the tag is valid should the plaintext be processed.
7. Parse the JWT Claims Set and check claims against policy.

~~~mermaid
flowchart TD
    A["Receive JWE Compact"] --> B["Check 5 segments and limits"]
    B --> C["Read protected header (untrusted)"]
    C --> D["Check alg, enc, and key policy"]
    D --> E["Select trusted recipient key, recover CEK"]
    E --> F["Authenticated decryption with IV, ciphertext, tag, and AAD"]
    F --> G{"Authentication tag valid?"}
    G -- "No" --> X["Reject, do not use plaintext"]
    G -- "Yes" --> H["Parse plaintext per UTF-8/content format"]
    H --> I["Check claims and policy"]
~~~

### Does Successful JWE Decryption Authenticate the Issuer?

Not necessarily. With JWE using the recipient's public key, anyone possessing that public key can create a new JWE to send to the recipient. The authentication tag proves the content was not altered without the corresponding encryption key; it does not inherently prove who created the token.

If the application needs both **content confidentiality** and **issuer authentication**, a nested JWT can be used: sign the JWT with JWS, then encrypt the JWS into a JWE. The recipient decrypts the JWE first, then verifies the inner JWS signature and checks claims.

## 8. Common Security Mistakes

### Decoding Only and Trusting the Payload

This is the most direct mistake. An attacker can craft a payload with `role` set to `admin` or change `sub`. The application must verify the protection mechanism before using claims.

### Accepting Algorithms Dictated by the Token

The header is sender-controlled data prior to verification. Configure an allowlist of algorithms, key types, and key usages. Do not accept `alg` as `none` in normal bearer token authentication flows; only a specialized protocol with explicit rules and alternative safeguards may consider unsecured forms.

### Selecting Keys from Untrusted Sources

Do not take a URL or path from the header to arbitrarily download keys. `kid` may only be looked up in a key set already bound to the issuer and trusted configuration. Avoid JWKS caching flaws, unbounded lookups, or letting `kid` control dangerous queries.

### Verifying Only the Signature While Skipping Claims

A validly signed token can still be expired, have the wrong audience, wrong issuer, wrong token type, or insufficient permissions. Cryptographic verification is a necessary condition, not the sole condition for acceptance.

### Reusing One Token Type Across Multiple Contexts

A system may issue access tokens, ID tokens, password reset tokens, or email verification tokens. Accepting them interchangeably without distinguishing types can lead to *token substitution* or *cross-JWT confusion*. Check `typ`, issuer, audience, required claims, and rules specific to each token type; separate keys or audiences can be used when appropriate.

### Confusing Verification with Anti-Replay

A valid signature does not prevent someone from copying and replaying a bearer token. `jti` only provides anti-replay protection when backed by a corresponding state-tracking mechanism. Short lifetimes, revocation, holder-of-key token binding, or session mechanisms may be needed depending on requirements.

## 9. Example: A Forged Payload and How to Handle It Properly

Suppose the orders API receives a token with the payload:

~~~json
{
  "iss": "https://identity.example",
  "sub": "customer-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1893456300
}
~~~

Someone can decode the token and alter the payload to:

~~~json
{
  "iss": "https://identity.example",
  "sub": "customer-42",
  "aud": "orders-api",
  "scope": "orders:write",
  "exp": 1999999999
}
~~~

After modifying it, they Base64url-encode the payload and assemble the token. The new token may still appear properly formatted with three parts; both header and payload are readable. However, the original signature was created over the old signing input, so verification with the trusted key will fail.

If the API skips the verify step and only reads `scope`, the attacker could be granted write access to orders. If the API verifies the signature first, the forged token is rejected before permissions are evaluated.

A token with a valid signature must still be rejected if `aud` is not `orders-api`, `iss` is untrusted, or `exp` has passed. Only when all verification and context checks succeed does the API proceed to check the `orders:read` permission for the read operation.

## 10. Token Acceptance Decision Flow

The acceptance decision can be expressed as sequential conditions:

~~~text
ACCEPT_TOKEN =
    valid_compact_structure
    AND allowed_token_type
    AND allowed_algorithm
    AND trusted_key
    AND valid_cryptographic_protection
    AND trusted_issuer
    AND expected_audience
    AND valid_time_window
    AND required_claims_valid
    AND application_policy_satisfied
~~~

If any mandatory condition fails, the token must be rejected. After the token is accepted, the specific action still needs authorization checks:

~~~text
ALLOW_ACTION =
    ACCEPT_TOKEN
    AND subject_is_allowed
    AND required_permission_present
    AND resource_policy_satisfied
~~~

This is a conceptual model; each protocol and JWT type may specify additional conditions. Do not rely solely on a generic verification function if it does not enforce all the checks the application requires.

## 11. Checklist When Receiving JWTs

- Determine which token types the endpoint accepts: JWS, JWE, or nested JWT.
- Check size, segment count, and Compact format.
- Allow only configured algorithms and key types.
- Retrieve keys from a trusted source bound to the issuer; treat `kid` as a lookup hint.
- Verify the JWS signature on the exact signing input, or decrypt JWE with a valid tag.
- Do not use JWE plaintext before the authentication tag is verified.
- Validate `iss`, `aud`, `exp`, `nbf`, `iat`, and required claims per policy.
- Distinguish access tokens from ID tokens and tokens with other purposes.
- Only use `scope`/`role` after the token is verified and permissions are checked against policy.
- Have appropriate measures for revocation, anti-replay, storage, and bearer token transmission.
- Do not log raw tokens or key secrets.
- Reject tokens with invalid format, disallowed algorithms, wrong keys, invalid signature/tag, or failing claims.

**Key takeaway:** Decoding only reveals the data representation; it does not establish trust. For JWS, verify the signature on the exact original segment string. For JWE, perform authenticated decryption and only use plaintext after the tag is valid. Afterward, still validate issuer, audience, timestamps, token type, and contextual claims; finally, decide authorization for the specific action.

### Standard References for Further Reading

- **RFC 7515 — JSON Web Signature (JWS):** JWS structure, signing input, and signature verification.
- **RFC 7516 — JSON Web Encryption (JWE):** authenticated decryption, protected header, and AAD.
- **RFC 7519 — JSON Web Token (JWT):** claims, issuer, audience, and time claims.
- **RFC 8725 — JSON Web Token Best Current Practices:** algorithm checks, issuer/audience validation, token type checks, and implementation risks.
- **RFC 7517 — JSON Web Key (JWK):** key representation and JWKS used to distribute public keys.
