# Layer-by-Layer Verification Using the Corresponding Contract and Keys

> **Chapter:** Nested JWTs  
> **Scope:** Security – JSON Web Token (JWT), belonging to module SECURITY_TOKEN_SECURITY_JWT. Applicable to systems using JWT/JOSE in general, independent of programming language and framework.

## 1. Why Must Each Layer Be Verified Separately?

A Nested JWT combines multiple JOSE structures, such as a JWS nested inside a JWE or a JWE nested inside a JWS. Each layer performs a distinct cryptographic task and has its own header, algorithms, keys, and verification conditions.

**Successfully verifying one layer does not mean the entire Nested JWT is valid.** The recipient must validate every layer according to the agreed structure, using the right key type and policy corresponding to each layer.

For example:

- With `JWE(JWS(claims))`, the recipient must decrypt and authenticate the outer JWE, then verify the inner JWS signature.
- With `JWS(JWE(claims))`, the recipient must verify the outer JWS signature first, then decrypt and authenticate the inner JWE.
- With multi-layer structures, continue from outside to inside, matching the endpoint's contract.

[RFC 8725 §3.3](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.3) requires verifying all cryptographic operations performed on a JWT. If any operation fails, the entire JWT must be rejected.

## 2. What Is a Validation Contract?

A **validation contract** is a set of rules agreed upon and pre-configured by the participating parties to define the structure, algorithms, keys, and conditions under which a token is accepted.

At a minimum, the contract must specify:

| Component | Question to Answer |
|---|---|
| **Nesting structure** | Does the endpoint accept a single JWS, a single JWE, `JWE(JWS(...))`, `JWS(JWE(...))`, or a specific multi-layer structure? |
| **Serialization** | Must the JWT use JWS Compact Serialization or JWE Compact Serialization per the JWT format; must each layer match the format published by the endpoint? If another JOSE protocol uses JSON Serialization, it must not automatically be treated as JWT Compact. |
| **Content type** | Which layers must carry `cty: "JWT"` because their payload/plaintext is another JWT? |
| **Token type** | What `typ` does the innermost JWT carry? Are there separate profiles per token type? |
| **Algorithms** | Which signing/MAC algorithms does JWS allow? Which key management (`alg`) and content encryption (`enc`) algorithms does JWE allow? |
| **Keys** | Who owns the signing, verification, encryption, and decryption keys? What purpose is each key used for? |
| **Identity** | Which issuer or signer does the signing key correspond to? Is the signer authorized to represent the issuer? |
| **Recipient** | Which recipient is the token encrypted for? Does `aud` match the processing service? |
| **Claims** | Which claims are required? How are `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, permissions, and replay validated? |
| **Limits** | What are the maximum size, nesting depth, timeout, and error-handling rules? |

The contract is a **recipient-side policy**, not something dictated by the token itself. The token may declare `alg`, `enc`, `kid`, `cty`, or `typ`, but those values are accepted only when they match the configured policy.

### 2.1. Example Contract for an API

Suppose an invoice API accepts only Nested JWTs structured as:

`JWE(JWS(claims))`

The contract may specify:

- The outer layer must be JWE Compact, using `alg = RSA-OAEP-256`, `enc = A256GCM`, and `cty = JWT`.
- `kid` on the outer JWE may select only a decryption key belonging to the API recipient.
- The inner layer must be JWS Compact, using `alg = ES256`.
- `kid` on the inner JWS may select only an issuer signing key present in the trust store.
- Claims must contain an issuer and audience accepted by the API, the token must not be expired, and `scope` must authorize reading the exact invoice.
- Reject standalone JWS, standalone JWE, other nesting structures, or algorithms outside the allowlist.

This is an illustrative example. Real systems must choose algorithms according to their capabilities, cryptographic policy, and key lifecycle.

## 3. Distinguishing Key Types by Operation

No single key represents every operation in a Nested JWT. Keys must be distinguished by **role and intended use**.

| Operation | Creator Key | Recipient Key | What Must Be Verified |
|---|---|---|---|
| JWS with asymmetric signature | Issuer/signer signing private key | Corresponding verification public key | The public key must be bound to a trusted signer and an allowed signing algorithm. |
| JWS with MAC | Shared secret between parties | Same shared secret | Authenticates a holder of the shared secret within the group; does not uniquely identify a single token creator. |
| JWE with public-key encryption | Recipient's public key to encrypt/protect CEK | Recipient's corresponding private key | The key must belong to the right recipient; successful decryption does not prove sender identity. |
| JWE with symmetric key | Secret key per key management mechanism | Corresponding secret key | The key and its usage rights must be restricted to the right party/purpose. |

Several key points:

- **Signing keys and decryption keys serve different purposes.** Do not arbitrarily reuse one key for both roles.
- **A signature verification public key is not a JWE decryption key.** The two keys may belong to two different principals.
- **A signing private key** proves authority to produce a signature under the identity bound to that key; **a decryption private key** only enables the recipient to read content encrypted for it.
- With MAC, multiple parties knowing the secret can produce a valid MAC. A MAC cannot be claimed to uniquely prove which party in the group issued the token.
- Each key should be bound to specific algorithms, operation types, owner principal, and validity period.

## 4. Binding Keys to Signer, Issuer, and Recipient

### 4.1. JWS Verification Keys Must Be Bound to a Trusted Signer

When verifying a JWS, mathematical success only shows that the signature matches the key used. To conclude that the token came from the expected issuer or signer, the recipient needs a pre-established **key–identity trust relationship**.

For example:

| Key in Trust Store | Bound Identity | Purpose |
|---|---|---|
| `issuer-a-sign-2026` | `https://issuer-a.example.test` | Verify ES256 signatures from issuer A. |
| `issuer-b-sign-2026` | `https://issuer-b.example.test` | Verify PS256 signatures from issuer B. |
| `gateway-g-sign-2026` | `gateway-g` | Verify signatures from gateway G per granted authority. |

The recipient must know in advance which issuers or signers are allowed for the endpoint. `kid` is only a **key lookup hint**, not proof of identity. Never fetch an arbitrary key merely because the incoming token presents a matching `kid`.

If the `iss` claim has not yet been verified, do not use it as the final basis for trusting a key. The unverified value may be used to look up candidates within the allowed issuer list, but after signature verification the `iss` in the claims must be verified to match the identity bound to the key.

### 4.2. JWE Keys Must Be Bound to the Recipient

A JWE using public-key encryption is typically created with the recipient's public key and decrypted with the corresponding private key.

For example:

- A wants to send private content to B.
- A obtains B's encryption public key from a trusted source.
- A creates a JWE for B.
- B uses the corresponding private key to decrypt and authenticate the content.

If B decrypts successfully, that indicates B holds the matching key and the data passed the JWE authentication check. It **does not prove A created the JWE**. Anyone possessing B's public key can construct a new JWE addressed to B.

Therefore, if the protocol requires issuer authentication, a JWS or another origin-authentication mechanism per the contract is required.

### 4.3. An Intermediary Signer Is Not Automatically the Issuer

Suppose A issues claims, E encrypts them for B, and G signs the JWE string before forwarding.

G's signature authenticates that **G signed that exact JWE string**. If G merely forwards or signs data without verifying its origin, G's signature does not by itself prove the inner claims were issued by A.

The contract must specify:

- Is G authorized to sign on its own behalf or delegated to represent A?
- Does G verify the origin of the claims before signing?
- Does B trust G as the token issuer or only as a gateway endorsing the data package?
- If B needs to verify A's original signature, in which layer is that signature preserved or by what mechanism is it verified?

Do not conflate the identities of signer, issuer, and recipient. These are roles that can belong to different organizations.

## 5. Verifying Algorithms at Each Layer

The JOSE Header contains algorithm information, yet **the token must not dictate the recipient's algorithm policy**.

### 5.1. JWS: Checking Signing/MAC Algorithms

For each JWS layer:

1. Read `alg` and `kid` as unauthenticated input data.
2. Check that `alg` is in the allowlist for the exact profile.
3. Select the key from the trust store based on the expected signer/issuer, `kid`, algorithm, and purpose.
4. Check that the key type and algorithm are compatible.
5. Verify the signature/MAC over the exact JWS Signing Input.
6. Only after verification succeeds, use the payload as authenticated data for that layer.

If the header contains the `crit` parameter, accept only when every listed parameter is implemented and processed properly per the profile; reject unsupported critical parameters.

Never accept `alg = none` for profiles requiring a signature. Never automatically switch from asymmetric signatures to MAC or vice versa. Never allow weak algorithms simply because the token declares them.

### 5.2. JWE: Checking Key Management and Content Encryption

Each JWE layer has two critical algorithm choices:

- **`alg`:** the key management or key exchange algorithm used to establish/protect the Content Encryption Key (CEK).
- **`enc`:** the content encryption algorithm using the CEK to encrypt plaintext.

The recipient must check both against JWE-specific allowlists. Then select the key appropriate for the recipient, verify key–algorithm compatibility, perform decryption, and verify integrity (such as the authentication tag for AEAD modes).

**Failed decryption or tag verification must fail the entire JWE layer.** Never use unauthenticated plaintext.

### 5.3. Do Not Share a Single Allowlist Across All Layers

A Nested JWT can contain both JWS and JWE, with each layer using different algorithms and keys. There should not be a blanket configuration like "every supported algorithm is allowed everywhere."

Example contract:

| Layer | Allowed Algorithms | Valid Key |
|---|---|---|
| Outer JWE | `alg = RSA-OAEP-256`, `enc = A256GCM` | Decryption key belonging to the API recipient. |
| Inner JWS | `alg = ES256` | Verification public key belonging to issuer A. |
| Outer JWS | `alg = PS256` | Verification public key belonging to gateway G. |
| Inner JWE | `alg = RSA-OAEP-256`, `enc = A256GCM` | Decryption key belonging to the final recipient. |

The table above is only an example. Each endpoint must have allowlists and key bindings configured per the exact protocol.

## 6. Verification Order According to the Nesting Contract

Processing order is determined by the nesting structure. The contract must specify accepted structures upfront; do not try multiple interpretations until one works.

### 6.1. JWE(JWS(claims)): Decrypt Outer Layer First

```mermaid
flowchart TD
    A["Receive outer JWE"] --> B["Check JWE profile, alg, enc, kid, cty"]
    B --> C["Select recipient decryption key"]
    C --> D["Decrypt and authenticate JWE"]
    D -->|Fail| X["Reject"]
    D -->|Success| E["Obtain inner JWS"]
    E --> F["Check JWS profile, alg, kid, typ"]
    F --> G["Select issuer verification key"]
    G --> H["Verify JWS signature"]
    H -->|Fail| X
    H -->|Success| I["Validate claims and permissions"]
    I -->|Fail| X
    I -->|Pass| K["Accept"]
```

Keys needed:

1. **Outer JWE:** recipient's decryption private key.
2. **Inner JWS:** trusted issuer/signer's verification public key.

The `kid` strings of the two layers may collide in value, but that does not mean they are the same key or serve the same role. The contract must distinguish layer context, operation type, and owner principal.

### 6.2. JWS(JWE(claims)): Verify Outer Layer First

```mermaid
flowchart TD
    A["Receive outer JWS"] --> B["Check JWS profile, alg, kid, cty"]
    B --> C["Select signer verification key"]
    C --> D["Verify JWS signature"]
    D -->|Fail| X["Reject"]
    D -->|Success| E["Obtain inner JWE"]
    E --> F["Check JWE profile, alg, enc, kid"]
    F --> G["Select recipient decryption key"]
    G --> H["Decrypt and authenticate JWE"]
    H -->|Fail| X
    H -->|Success| I["Validate claims and permissions"]
    I -->|Fail| X
    I -->|Pass| K["Accept"]
```

Keys needed:

1. **Outer JWS:** signer's verification public key.
2. **Inner JWE:** recipient's decryption private key.

In this structure, an intermediary holding the verification key can verify the outer JWS without decrypting the JWE. However, if the signer is a gateway different from the issuer, the recipient must still verify the delegation relationship or claims provenance per the contract.

### 6.3. Nested JWTs with More Than Two Layers

For an example structure:

`JWE(JWS(JWE(claims)))`

the recipient processes:

1. Authenticate and decrypt the outer JWE.
2. Verify the middle JWS.
3. Authenticate and decrypt the inner JWE.
4. Validate the final Claims Set.

Each layer has its own contract: JOSE type, algorithms, keys, trusted principals, and acceptance conditions. Do not reuse keys merely because the layers reside in the same token.

## 7. Key Separation and Lifecycle Management

### 7.1. Key Purpose Separation

Keys should be separated by:

- **Purpose:** signing, verification, JWE key management, JWE decryption.
- **Principal:** issuer, intermediary signer, recipient.
- **Environment:** production, staging, test.
- **Scope:** tenant, organization, or service when required by the trust model.

Do not reuse the same key pair for signing and decryption simply to reduce key count. Separating purposes limits blast radius upon key compromise and reduces cross-protocol confusion.

### 7.2. Key Rotation

An operational contract must define:

1. Who is authorized to issue new keys and distribute public keys.
2. When signing with a new key begins.
3. The overlap window during which the recipient accepts both old and new keys.
4. The cutoff when old keys stop being accepted.
5. How to handle still-valid tokens when a key is revoked or compromised.
6. How unique `kid` values are managed within each respective key store.

During rotation:

- The issuer can sign new tokens with the new key while retaining the old public key while older tokens remain valid.
- The recipient may need to keep the old decryption key to process previously issued JWEs within their allowed lifetime.
- When a key is compromised, revoke it per policy and assess tokens signed/encrypted during the affected window.
- Do not retain old keys indefinitely merely so historical tokens can always be decrypted.

### 7.3. kid Is Only a Lookup Identifier

`kid` helps select a key within an already trusted key store. It is not proof of key origin.

Safety rules:

- Resolve `kid` within the key store or trusted configuration of the right issuer/recipient.
- Bind the key to its declared algorithm and purpose.
- Do not dynamically fetch JWKs from a token-supplied URL without a trusted key-source policy.
- Do not accept keys with unknown owners, unknown algorithms, or expired lifetimes.
- If multiple keys share the same `kid` within a scope, reject or handle via an explicitly defined deterministic rule; never pick arbitrarily.

## 8. Validating Claims After Cryptographic Verification

Only after all cryptographic layers pass does the recipient validate the final Claims Set.

| Claim/Condition | Check |
|---|---|
| `iss` | Is the issuer trusted and matching the identity bound to the signing key or configured delegation relationship? |
| `sub` | Is the subject valid and within the issuer's domain? |
| `aud` | Is the token intended for the current API/recipient? |
| `exp` | Has the token not expired? |
| `nbf` | Has the token reached its valid start time? |
| `iat` | Is the issued-at timestamp valid and within token age limits? |
| `jti` | If replay protection is required, check the identifier and used state. |
| `scope` or custom permissions | Is the subject authorized to perform the action on the requested resource? |
| `typ` | Verify the value in the JOSE Header of the innermost JWT after that layer has been authenticated; `typ` is a header parameter, not a claim. |

A token with a valid signature yet wrong audience, expired time, or insufficient permissions must still be rejected. **Cryptographic authentication and authorization are two separate steps.**

## 9. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Verifying only the outer layer and skipping the inner layer. | A required cryptographic operation remains unverified. | Verify all layers per the contract structure. |
| Using the same key for signing and decryption. | Confuses purposes and expands compromise blast radius. | Separate keys by role and algorithm. |
| Trusting `kid` as proof of identity. | May pick the wrong key or an attacker-controlled key. | Look up `kid` in the context-appropriate trust store. |
| Using unverified `iss` to trust a key. | A sender can self-declare a fake issuer and steer the recipient to the wrong key. | Look up only within allowed issuers, verify the signature, then re-bind `iss`. |
| Accepting header algorithms without an allowlist. | Algorithm confusion or downgrade. | Configure independent allowlists per layer. |
| Confusing the recipient's encryption key with the issuer's signing key. | Authenticates the wrong identity or fails decryption. | Distinguish issuer/signer/recipient roles. |
| Treating successful JWE decryption as proof of the issuer. | Anyone with the recipient's public key can craft their own JWE. | Require a JWS or origin-authentication mechanism per contract. |
| Ignoring the JWE authentication tag. | May consume unauthenticated plaintext. | Use plaintext only after JWE authentication completes. |
| Allowing fallback to another JWT structure when a layer fails. | Attackers can exploit downgrades. | Reject immediately when the contract structure does not match. |
| Accepting old keys indefinitely. | Forged tokens may remain verifiable long after an old key leaked. | Maintain rotation schedules, revocation, and acceptance deadlines. |
| Failing to limit layer count or token size. | Prone to CPU/memory exhaustion. | Limit nesting, size, timeouts, and key-lookup count. |
| Treating a MAC as unique signer identity. | Any party holding the shared secret can generate a MAC. | Use asymmetric signatures when distinct signer identification is needed. |

## 10. Layer-by-Layer Testing Checklist

| Test Case | Expected Result |
|---|---|
| All layers match structure, algorithms, keys, and claims. | Accept per granted permissions. |
| Outer JWE is valid, but inner JWS has an invalid signature. | Reject at the inner JWS layer. |
| Outer JWS is valid, but inner JWE has an invalid authentication tag. | Reject at the inner JWE layer. |
| A layer uses an algorithm outside the allowlist. | Reject at that layer. |
| `kid` does not exist in the trust store for the right role. | Reject; do not fetch arbitrary keys. |
| Verification key is valid, yet belongs to an issuer other than the expected one. | Reject. |
| Key is valid, yet configured for a different purpose (e.g., decryption key used for signature verification). | Reject. |
| Intermediary signer is valid, yet not authorized to represent the issuer. | Do not accept claims under that issuer's identity. |
| Key is expired or revoked. | Reject per key lifecycle policy. |
| Token is cryptographically valid, yet has wrong audience or is expired. | Reject at claims step. |
| A nested layer is missing `cty: JWT` per contract. | Reject due to invalid structure. |
| Token nests beyond allowed depth. | Reject before consuming further resources. |
| Standalone JWS/JWE sent to an endpoint requiring a specific nested structure. | Reject; no fallback. |

## 11. General Pseudocode: Contract-Based Verification

The following pseudocode illustrates traversing a configured structure. It does not auto-detect arbitrary structures and try every path.

```text
function validate_nested_token(token, contract):
    require(token.size <= contract.max_token_size)

    current = token

    innermost_authenticated_header = null

    for layer in contract.layers_from_outer_to_inner:
        require(layer.depth <= contract.max_nesting_depth)

        header = parse_header_for_expected_serialization(current, layer.serialization)
        require_header_matches_layer_contract(header, layer)

        if layer.kind == "JWS":
            key = resolve_trusted_signing_key(
                expected_signer = layer.expected_signer,
                kid = header.kid,
                algorithm = layer.allowed_alg
            )
            current = verify_jws_and_get_payload(current, key)

        else if layer.kind == "JWE":
            key = resolve_recipient_decryption_key(
                expected_recipient = layer.expected_recipient,
                kid = header.kid,
                key_management_alg = layer.allowed_alg,
                content_encryption_alg = layer.allowed_enc
            )
            current = decrypt_and_authenticate_jwe(current, key)

        else:
            reject("Unsupported layer in contract")

        innermost_authenticated_header = header
        if layer.next_layer exists:
            require_equal(header.cty, "JWT")
        else:
            require_no_unexpected_nested_content_type(header.cty, layer)

    claims = parse_final_claims_set(current)
    require_trusted_issuer_and_signer_relationship(claims, contract)
    require_expected_audience(claims.aud, contract.expected_audience)
    require_valid_time_window(claims, contract.clock_skew)
    require_expected_token_type(innermost_authenticated_header.typ, contract.expected_typ)
    require_authorized_operation(claims, contract.request)

    return claims
```

In a real implementation, `contract.layers_from_outer_to_inner` is the endpoint's trusted configuration. For the final layer containing the JSON Claims Set, no additional inner JWT is expected; the `cty` rule must accurately reflect whether a next layer exists. The functions in the pseudocode represent required operations, not a specific library API.

## 12. Self-Check Questions

1. Why is successfully verifying one layer insufficient to accept a Nested JWT?
2. What components must a validation contract specify?
3. Does `kid` prove that a key belongs to the issuer declared in `iss`?
4. Why must signing keys and decryption keys be separated by purpose?
5. In `JWE(JWS(claims))`, which layer uses the recipient's private key and which layer uses the issuer's public key?
6. In `JWS(JWE(claims))`, why does the outer signature not replace JWE decryption and authentication?
7. If the signer is a gateway different from the issuer, what additional trust conditions are needed?
8. Why should keys not be dynamically fetched from an arbitrary URL specified by the JOSE Header?
9. During key rotation, how must the recipient handle old tokens and revoked keys?
10. Why must audience, expiration, and permissions be validated after the cryptographic layers pass?

## 13. References

- [RFC 7515 – JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515.html): JWS structure, JOSE Header, signature verification, and `kid` parameter.
- [RFC 7516 – JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516.html): JWE structure, key management algorithms, content encryption, and message authentication.
- [RFC 7517 – JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517.html): key representation, `kid`, `use`, `key_ops`, and JWK Sets.
- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html): Nested JWT, `cty`, creation and verification workflows for nested layers.
- [RFC 7518 – JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518.html): signing, key management, and content encryption algorithms.
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html): verifying all cryptographic operations (§3.3), issuer/audience checks, algorithms, token types, and avoiding JWT confusion.
