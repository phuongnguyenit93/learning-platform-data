# Sign-Then-Encrypt and the Corresponding Verification Order

> **Chapter:** Nested JWTs  
> **Scope:** Security – JSON Web Token (JWT), belonging to module SECURITY_TOKEN_SECURITY_JWT. Applicable to systems using JWT/JOSE in general, independent of programming language or framework.

## 1. Why Does the Order of Signing and Encryption Matter?

When a JWT must simultaneously **prove its issuing source** and **keep claims confidential**, a common design pattern is:

**Sign the JWT into a JWS first, then encrypt the entire JWS into a JWE** (*sign-then-encrypt*).

This ordering produces a **Nested JWT** with two layers:

- **Inner layer — JWS:** holds the claims content and the digital signature/MAC so the recipient can verify the issuer and data integrity.
- **Outer layer — JWE:** encrypts the entire JWS representation, preventing unauthorized parties without decryption rights from reading the inner claims, header, or JWS signature.

[RFC 7519, Section 11.2](https://www.rfc-editor.org/rfc/rfc7519.html#section-11.2) recommends **normally signing first and encrypting second** when both mechanisms are needed.

The creation order determines the **processing order at the recipient**: to verify the signature of the JWS residing inside the ciphertext, the recipient must decrypt and authenticate the outer JWE first. Only then is the complete JWS available for signature verification; the final step is validating the claims against application policy.

> **Core principle:** With the **`JWE(JWS(claims))`** structure, the creation path is **claims → sign → encrypt**, while the verification path is **inspect and decrypt JWE → verify JWS → validate claims → make decision**.

## 2. Three Forms to Distinguish Before Designing

| Protection Method | Conceptual Form | Can a Token Holder Read Claims? | Can the Recipient Verify the Issuer via Signature? |
|---|---|---|---|
| **Plain JWS** | `JWS(claims)` | **Yes** if the payload is plain base64url-encoded JSON; JWS does not provide content confidentiality. | Yes, provided the verification key is properly bound to a trusted issuer. |
| **Plain JWE** | `JWE(claims)` | No, unless possessing the appropriate decryption key. | Not automatically; successful JWE decryption is insufficient to confirm the issuer. |
| **Sign-then-encrypt** | `JWE(JWS(claims))` | No, unless able to decrypt the JWE. | Yes, after decrypting the JWE and verifying the JWS with a trusted issuer key. |

Note that JWE provides **authenticated encryption** and a ciphertext integrity check. However, when encrypting with the **recipient's public key**, anyone possessing that public key can theoretically construct a JWE for that recipient. Therefore, **a standalone JWE does not prove that the message was issued by a specific issuer**. The inner JWS signature handles issuer authentication, assuming trustworthy key management.

## 3. Complete Illustration of the Sign-Then-Encrypt Flow

Suppose:

- **Issuer A** issues a token for a partner.
- **Recipient B** is an invoice-processing API.
- **Forwarder C** only forwards the token and does not need to inspect claims.
- A possesses a **signing private key**; B already has **A's signature verification public key** via trusted configuration.
- B possesses a **JWE decryption private key**; A has **B's encryption public key** via a trusted channel.

~~~mermaid
sequenceDiagram
    participant A as Issuer A
    participant C as Intermediary C
    participant B as API B

    Note over A: Create claims matching audience B
    A->>A: Sign claims with A's private key → JWS
    A->>A: Encrypt entire JWS with B's public key → JWE
    A->>C: Send Nested JWT as JWE
    C->>B: Forward JWE
    Note over C: Does not need to see claims or JWS signature
    B->>B: Check JWE policy and authenticate tag
    B->>B: Decrypt JWE with B's private key → JWS
    B->>B: Verify JWS signature with A's trusted public key
    B->>B: Validate iss, aud, exp, nbf, and permissions
    B-->>C: Result per API policy
~~~

### 3.1. Step 1 — Creating Claims

Example JSON used as the payload of the innermost JWT:

~~~json
{
  "iss": "https://issuer.example.test",
  "sub": "customer-123",
  "aud": "invoice-api",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000300,
  "scope": "invoice:read",
  "invoice_id": "INV-456"
}
~~~

This is **illustrative data**. Time values are NumericDate (seconds since the Unix epoch); the interval between `iat` and `exp` is 300 seconds. In a real system, generate timestamps from a trusted clock and check expiration upon receipt.

Key claims:

- **iss:** identifier of the issuing party that must be trusted.
- **sub:** the subject the token represents.
- **aud:** the intended recipient of the token; here it is `invoice-api`.
- **iat/nbf/exp:** issued-at time, not-before time, and expiration time.
- **scope/invoice_id:** specific permissions and resource that the API must still authorize.

Include only truly necessary data in claims; encryption is not a reason to put redundant information or long-lived secrets into a token.

### 3.2. Step 2 — Signing Claims into the Inner JWS

Example JWS protected header:

~~~json
{
  "alg": "ES256",
  "typ": "invoice-access+jwt",
  "kid": "issuer-sign-2027-01"
}
~~~

Where:

| Field | Meaning |
|---|---|
| `alg: ES256` | ECDSA signing algorithm using P-256 and SHA-256, shown here as **pre-configured and allowed** by the application. |
| `typ: invoice-access+jwt` | Application-specific JWT type, helping separate invoice access tokens from other tokens. This is an example value, not a pre-standardized type. |
| `kid: issuer-sign-2027-01` | Hint for selecting a verification key belonging to issuer A's trusted key set; does not itself prove origin. |

Issuer A signs with its **signing private key**. In JWS Compact Serialization, the result has three parts:

~~~text
BASE64URL(protected_header).BASE64URL(claims_payload).BASE64URL(signature)
~~~

All three parts together form the **complete JWS string**. The JWS signature protects the signed bytes according to JWS rules; the recipient must not alter or re-canonicalize the payload and treat the old signature as valid.

### 3.3. Step 3 — Encrypting the Entire JWS into the Outer JWE

Issuer A encrypts the **entire JWS string**, not just the claims part. Example JWE protected header:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "cty": "JWT",
  "kid": "recipient-enc-2027-01"
}
~~~

| Field | Meaning |
|---|---|
| `alg: RSA-OAEP-256` | JWE key management algorithm; in this example, uses B's encryption public key to protect the content encryption key. |
| `enc: A256GCM` | Authenticated content encryption algorithm. |
| `cty: JWT` | Indicates that the plaintext is a nested JWT inside. [RFC 7519 §5.2](https://www.rfc-editor.org/rfc/rfc7519.html#section-5.2) requires `cty` with value `JWT` when using a Nested JWT. |
| `kid: recipient-enc-2027-01` | Hint for selecting **B's decryption key**; distinct from the `kid` belonging to A's signing key in the inner layer. |

In JWE Compact Serialization, the token sent over the network has **five parts**:

~~~text
BASE64URL(jwe_protected_header).BASE64URL(encrypted_key).BASE64URL(iv).BASE64URL(ciphertext).BASE64URL(authentication_tag)
~~~

The ciphertext contains the complete JWS. In JWE Compact, the outer layer's protected header is **not hidden**, but it is included in the data authenticated by the JWE mechanism. Headers such as `alg`, `enc`, and `kid` must still be treated as sender-supplied data until authentication succeeds.

### 3.4. Token Issuance Pseudocode

~~~text
function issue_nested_jwt(context):
    claims = {
        iss: trusted_issuer_id,
        sub: context.subject,
        aud: "invoice-api",
        iat: now_in_unix_seconds(),
        nbf: now_in_unix_seconds(),
        exp: now_in_unix_seconds() + 300,
        scope: "invoice:read",
        invoice_id: context.invoice_id
    }

    inner_jws = JWS.sign(
        payload = claims,
        private_key = issuer_A_signing_private_key,
        protected_header = {
            alg: "ES256",
            typ: "invoice-access+jwt",
            kid: "issuer-sign-2027-01"
        }
    )

    outer_jwe = JWE.encrypt(
        plaintext = UTF8(inner_jws),
        recipient_public_key = recipient_B_encryption_public_key,
        protected_header = {
            alg: "RSA-OAEP-256",
            enc: "A256GCM",
            cty: "JWT",
            kid: "recipient-enc-2027-01"
        }
    )

    return outer_jwe
~~~

The pseudocode illustrates the concept and is not tied to any library. In an actual implementation, sample the current time **once** to compute `iat`, `nbf`, and `exp` consistently; explicitly configure the JWT type, algorithms, and key sources on the system side.

## 4. Verification Order at the Recipient: Outside-In

With **sign-then-encrypt**, the recipient does not have a JWS available for signature verification at the start. The token B sees is a JWE. Therefore, the standard workflow is:

~~~mermaid
flowchart TD
    A["Receive Nested JWT string"] --> B["Check format, size limit, and JWE policy"]
    B --> C["Select recipient key from trusted key set; check alg/enc/cty"]
    C --> D["Decrypt and authenticate JWE via tag check"]
    D -->|Fail| R["Reject token"]
    D -->|Success| E["Extract complete JWS from plaintext"]
    E --> F["Check JWS format and policy; verify signature"]
    F -->|Fail| R
    F -->|Success| G["Check iss, aud, expiration, token type, permissions"]
    G -->|Fail| R
    G -->|Pass| H["Authorize operation per granted scope"]
~~~

### 4.1. Before Decryption: Structural Checks and Configuration Selection Only

Checks that can be performed before decryption:

1. Does the token match the JWE Compact format accepted by the endpoint (five parts, valid encoding, and within size limits)?
2. Does the protected header use **`alg` and `enc` from the allowlist**?
3. If policy requires a Nested JWT, does the protected header have `cty: JWT`?
4. Does `kid` map to a decryption key in the **pre-managed recipient key set**?

A subtle point: before JWE tag authentication, the header decoded from the token string is **untrusted input**. It may assist in selecting an algorithm/key from a *pre-fixed set*, but must never be allowed to:

- Enable unconfigured algorithms.
- Downgrade to a weaker verification method.
- Fetch keys from an arbitrary URL specified by the token.
- Alter the expected issuer or audience merely because the token asks for it.

In Compact format, the protected header is integrity-protected by JWE once authentication finishes; reading the header beforehand to pick a key is **not equivalent** to trusting the header prior to authentication.

### 4.2. Mandatory First Step: Authenticate and Decrypt the JWE

The recipient uses **B's decryption private key** and an allowed algorithm to recover the content encryption key, verify the authentication tag, and only then accept the plaintext.

For the **A256GCM** example, the authentication tag binds the ciphertext to the JWE authenticated data, which includes the protected header per JWE Compact rules. If the ciphertext, protected header, or tag has been tampered with, authentication must fail.

Some APIs may stream or expose plaintext bytes during decryption before tag verification completes. The application **must not use, log, or forward plaintext as trusted data** until authentication fully succeeds.

If the JWE fails, stop processing. Do not attempt to interpret the token as a standalone JWS to "salvage" a request that requires encryption.

### 4.3. Mandatory Second Step: Verify the Inner JWS

After JWE decryption succeeds, the plaintext must be **a well-formed JWS/JWT matching the contract**. In this example, JWS Compact with three parts is required.

Verify:

1. Accept only configured signing algorithms, such as **ES256**; do not rely blindly on the `alg` declared by the token.
2. Select a trusted signature verification key for **issuer A**; `kid` is only a hint within that key set.
3. Verify the signature over the **exact signed message**.
4. Ensure the token type matches the context, such as `typ: invoice-access+jwt` specified in the innermost JWS.
5. Only once the signature is valid should the claims be accepted as trusted candidate data for subsequent policy checks.

**All cryptographic operations** in a Nested JWT must be verified; one layer must never be skipped because another succeeded—this is the principle in [RFC 8725 §3.3](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.3).

Systems may need to inspect headers or portions of unverified claims to *route* to a trusted key set, but must never use those values to grant permissions or accept out-of-policy keys. Signature validity is meaningful only when **the verification key is bound to the expected issuer**.

### 4.4. Mandatory Third Step: Validate Claims and Permissions

**A valid signature does not mean the request is authorized.** After both cryptographic layers pass, the recipient continues:

| Condition | How to Check | If Invalid |
|---|---|---|
| **Issuer (`iss`)** | Matches an accepted issuer, and the verification key belongs to that issuer. | Reject. |
| **Audience (`aud`)** | Contains `invoice-api` or the current API's policy audience. | Reject, even if the signature is valid. |
| **Expiration (`exp`)** | Token is not expired; allow only small clock skew if policy specifies. | Reject expired token. |
| **Not Before (`nbf`)** | Current time is not before `nbf` (accounting for leeway if configured). | Reject. |
| **Issued At (`iat`)** | Validate format and age or issuance time limits per application policy. | Reject if invalid per policy. |
| **Subject (`sub`)** | Has a valid identifier within the expected system or principal domain. | Reject or deny access. |
| **Scope and resource** | Does `invoice:read` grant access to this specific `invoice_id`? | Reject unauthorized operation. |
| **Token type** | Matches the endpoint-specific profile/token type. | Reject token misused across contexts. |

Systems requiring **replay protection** can add `jti`, nonces, reuse detection, or sender-constrained tokens. **Signing and encryption do not inherently make a bearer token replay-resistant.**

### 4.5. Complete Verification Pseudocode

~~~text
function validate_nested_jwt(token, request):
    # (0) This policy is pre-configured by the API, not taken from the token
    expected_issuer = "https://issuer.example.test"
    expected_audience = "invoice-api"
    expected_type = "invoice-access+jwt"
    expected_outer_alg = "RSA-OAEP-256"
    expected_outer_enc = "A256GCM"
    allowed_inner_alg = ["ES256"]

    # (1) Accept only JWE with the contracted nesting
    require_jwe_compact_format_and_size_limit(token)
    outer_header = read_untrusted_protected_header(token)
    require_equal(outer_header.alg, expected_outer_alg)
    require_equal(outer_header.enc, expected_outer_enc)
    require_equal(outer_header.cty, "JWT")

    decryption_key = find_configured_recipient_key(outer_header.kid)

    # (2) This operation must authenticate the JWE tag; stop immediately on error
    inner_jws_bytes = decrypt_and_authenticate_jwe(token, decryption_key)
    inner_jws = decode_utf8_as_expected_jws(inner_jws_bytes)

    # (3) Verify signature using the allowed issuer key set
    require_jws_compact_format(inner_jws)
    inner_header = read_untrusted_jws_header(inner_jws)
    require_member(inner_header.alg, allowed_inner_alg)
    require_equal(inner_header.typ, expected_type)

    signing_key = find_configured_issuer_key(
        issuer = expected_issuer,
        key_id = inner_header.kid,
        allowed_algorithms = allowed_inner_alg
    )
    claims = verify_jws_signature_and_parse_claims(inner_jws, signing_key)

    # (4) Validate token usage conditions
    require_equal(claims.iss, expected_issuer)
    require_expected_audience(claims.aud, expected_audience)
    require_valid_time_window(claims.iat, claims.nbf, claims.exp)
    require_valid_subject(claims.sub)
    require_authorized_resource(
        subject = claims.sub,
        permissions = claims.scope,
        resource = request.invoice_id,
        action = "invoice:read"
    )

    return claims
~~~

The pseudocode clarifies the **security contract and failure stop points**; real libraries may combine or internally reorder operations. Most importantly, **never use claims to make decisions before all required verification steps complete**.

## 5. Processing Order When Nesting Direction Is Reversed

Not every Nested JWT is a JWE containing a JWS. Nesting can occur in the opposite order:

| Creation Method | Outer Layer | Processing Order at Recipient | Notable Characteristics |
|---|---|---|---|
| **Sign → encrypt**: `JWE(JWS(claims))` | JWE | **Decrypt/authenticate JWE → verify JWS → validate claims.** | JWS header, signature, and claims are concealed by the encryption layer. |
| **Encrypt → sign**: `JWS(JWE(claims))` | JWS | **Verify JWS → decrypt/authenticate JWE → validate claims.** | The outer JWS signature and header are observable; the signature wraps the *ciphertext*, requiring a clear policy on authentication semantics and the issuer–recipient relationship. |

**Do not arbitrarily change the processing order** to "try until a token works." An endpoint should define the accepted JWT structure in advance and validate the exact layers according to that structure.

With sign-then-encrypt, there is no complete JWS to verify before decryption. With encrypt-then-sign, the JWS is on the outside, so signature verification must occur before trusting its payload. Every nested structure must be verified **completely layer by layer**, even if a library supports automatic token-type detection.

## 6. Two Scenarios to Understand Trust Boundaries Correctly

### Scenario A — An Intermediary Observes the Token

A sends a JWE containing a JWS through C to B. C can see the JWE protected header—such as `alg`, `enc`, `cty`, `kid`—and the token length, but **cannot read the inner claims** without the decryption key.

When B receives the token, B must not trust `cty` or `kid` merely because it read them. B checks those values against policy and then successfully decrypts and authenticates the JWE. Only afterward does B have the JWS to verify issuer A.

This ordering protects confidentiality against intermediaries but **does not eliminate the need for TLS** to protect transport against tampering or metadata exposure during communication.

### Scenario B — A Third Party Crafts Its Own JWE for B

Suppose an attacker knows B's encryption public key. They can construct a JWE carrying arbitrary payload with `alg = RSA-OAEP-256` and `enc = A256GCM`, such that B successfully decrypts it and passes the JWE tag check.

If B **stops at decryption** and trusts the claims, it may accept content not issued by A. If B requires a **valid JWS from A inside**, this attempt fails because the attacker cannot forge A's signature without the signing key.

This scenario demonstrates that **JWE ciphertext authentication** and **issuer authentication via JWS** are two separate checks.

## 7. Dangerous Implementation Mistakes

| Implementation Mistake | Why It Is Dangerous | Prevention |
|---|---|---|
| Trusting claims as soon as JWE decryption succeeds. | Encryption with the recipient's public key does not prove the issuer. | Enforce inner JWS signature verification and issuer–key mapping. |
| Verifying the JWS signature while ignoring JWE tag checks or errors. | May consume incompletely authenticated data, including streaming plaintext returned by a library. | Accept plaintext only after JWE decryption **and** authentication succeed. |
| Relying on arbitrary `alg`, `kid`, `jku`, or `x5u` in the token to select algorithms or load keys. | Prone to algorithm confusion, key confusion, or unwanted network requests. | Pin algorithm allowlists and trusted key sources on the recipient/issuer side. |
| Missing or ignoring `cty: JWT` on the outer layer. | Can misprocess nested content types and break profile enforcement. | Require `cty: JWT` as specified for Nested JWTs. |
| Allowing a plain JWS as a fallback when JWE fails. | Can downgrade an encrypted flow to an unencrypted one. | Endpoints requiring Nested JWT must reject other structures. |
| Accepting any valid JWS regardless of issuer, audience, or token type. | Tokens intended for other APIs can be misused across contexts. | Bind `iss`, `aud`, `typ`, scope, and subject to each context. |
| Sharing or mismanaging signing and decryption keys. | Increases risk of key exposure and key-purpose confusion. | Separate roles, key stores, rotation, and access controls. |
| Allowing unbounded nesting or oversized tokens. | Can be abused for resource exhaustion during decryption, verification, or parsing. | Enforce limits on size, nesting depth, and resources. |
| Logging full tokens or decrypted plaintext. | Exposes content, bearer tokens, or sensitive data. | Minimize logging, mask sensitive values, and restrict viewing permissions. |
| Assuming a signed/encrypted token cannot be replayed. | A stolen bearer token can still be replayed while valid. | Short lifetimes, `jti`/nonce, or token binding when the threat model requires it. |

According to [RFC 8725 – JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html), particular attention must be paid to validating all cryptographic operations, maintaining algorithm allowlists, checking issuer/audience, and preventing confusion between JWT types.

## 8. Testing Checklist for JWE Containing JWS

The table below is for **testing accept/reject behavior** when designing or auditing an endpoint that receives Nested JWTs:

| Test Case | Expected Result |
|---|---|
| Valid JWE, inner JWS signed by issuer A, claims match audience/expiration/permissions. | **Accept** per granted permissions. |
| JWE ciphertext or authentication tag modified. | **Reject at the JWE layer**. |
| JWE decrypts, but plaintext is not a well-formed JWS. | **Reject**. |
| JWE decrypts, but inner JWS signature is invalid. | **Reject at the JWS layer**. |
| JWS has a valid signature from a key belonging to another issuer outside the trusted list. | **Reject**. |
| JWS is valid, but `aud` is wrong or the token has expired. | **Reject at claims validation**. |
| Unencrypted JWS sent directly to an endpoint requiring a Nested JWT. | **Reject on format**, no fallback. |
| JWE has an `alg`/`enc` outside policy or lacks `cty: JWT`. | **Reject at input policy**. |
| Inner JWS uses `alg: none` or a disallowed algorithm. | **Reject at signature policy**. |
| `kid` references a key outside the configured set or an external URL. | **Reject**; do not fetch keys from untrusted sources. |
| Cryptographically valid token, but `scope` does not permit the current action. | **Reject on authorization**. |

Error responses returned to clients should avoid leaking sensitive data. Internal validation details may be recorded in a protected monitoring system with restricted log levels.

## 9. Design Decisions to Align Before Implementation

A protocol using Nested JWTs should explicitly specify the following:

1. **Nesting form:** Is `JWE(JWS(claims))` or another structure required? Is only Compact Serialization accepted?
2. **Algorithm list:** What is the allowed set of `alg`/`enc` for JWE and `alg` for JWS? Which keys are permitted with which algorithms?
3. **Trust boundaries:** Who is allowed to sign as an issuer, who holds decryption keys, who receives the token, and do any intermediaries need to inspect content?
4. **JWT profile:** Required `cty` value on the outer layer, specific `typ` on the innermost JWT, and required claims set.
5. **Acceptance policy:** Issuer, audience, lifetime, clock skew, scope, target resource, and replay protection mechanism.
6. **Key lifecycle:** Distribution of trusted public keys, protection of private keys, `kid`, rotation, and handling key compromise.
7. **Limits and errors:** Size limits, nesting depth, timeouts/resources, rejection behavior, and safe logging practices.

If a system does not need to conceal claims from parties that can observe the token, **JWS with a solid verification policy** may suffice. If both confidentiality and issuer proof are required, **sign-then-encrypt** is usually the right choice. Multiple cryptographic layers should never be used as a substitute for data minimization or access control.

## 10. Self-Review Questions

1. Why must the recipient of a `JWE(JWS(claims))` structure decrypt the JWE before verifying the JWS signature?
2. What different things do the JWE authentication tag and the JWS signature prove?
3. Why can a JWE created with B's public key still contain claims crafted by an untrusted party?
4. Why should `kid` and `alg` read from the header only be used within the scope of pre-configured policy?
5. A Nested JWT is decrypted and its signature is verified successfully, yet `aud` is wrong. How must the endpoint handle it?
6. If switching to `JWS(JWE(claims))`, how does the verification order change and what trust boundaries must be considered?

## 11. References

- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html): Nested JWTs, handling `cty` (§5.2), verification workflow (§7.2), and signing/encryption ordering recommendation (§11.2).
- [RFC 7515 – JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515.html): JWS format and signature/MAC verification.
- [RFC 7516 – JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516.html): JWE format, key management, authenticated decryption, and authentication tags.
- [RFC 7518 – JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518.html): JWS/JWE algorithms such as ES256, RSA-OAEP-256, and A256GCM.
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html): validating all cryptographic operations (§3.3), algorithm controls (§3.1), issuer/audience checks (§3.8–3.9), explicit typing with Nested JWTs (§3.11), and separating validation rules per JWT type (§3.12).
