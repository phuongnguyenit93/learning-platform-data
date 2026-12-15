# Comparing Signed JWTs, Encrypted JWTs, and Nested JWTs

## Exercise Objectives

After completing this lesson, you will be able to:

- Distinguish JWTs represented using JSON Web Signature (JWS) from JWTs protected using JSON Web Encryption (JWE).
- Identify the three-part compact serialization structure of JWS and the five-part structure of JWE.
- Explain accurately what signatures, encryption, key management algorithms, and content encryption algorithms protect.
- Analyze the two JOSE nesting orders: sign-then-encrypt and encrypt-then-sign.
- Select the proper processing order, keys, and validation steps for each token form.
- Detect implementation mistakes such as reading claims before verification, confusing `alg` with `enc`, trusting `kid` unconditionally, or assuming JWE automatically proves sender identity.

This exercise belongs to the **Security - JSON Web Token (JWT)** module, **Comprehensive Hands-on Exercises** chapter. The concepts and procedures below apply at the JOSE protocol level, independent of Java, Spring, or any specific framework.

## 1. Distinguishing JWT, JWS, and JWE

JWT (JSON Web Token) is a format for representing a set of claims. A JWT can be protected in different ways. Two common methods are:

- **JWS:** protects integrity and, depending on algorithm/key type, provides proof of the token creator via digital signature or MAC.
- **JWE:** encrypts content so that only parties with appropriate decryption capability can read the plaintext; it also authenticates the integrity of the encrypted data via JWE's authentication mechanism.

JWS and JWE belong to the JOSE (JSON Object Signing and Encryption) standards suite. They are mechanisms for representing and protecting data. A compact string with a JOSE structure is not necessarily a JWT; it is a JWT when its content carries a claims set following JWT rules.

### Visual Model

JWS compact:

```text
┌──────────────────┬───────────────┬─────────────────┐
│ Protected header │    Payload    │    Signature    │
└──────────────────┴───────────────┴─────────────────┘
       Part 1             Part 2          Part 3
```

Header and payload contents remain readable; modifying the data causes signature/MAC verification to fail.

JWE compact:

```text
┌────────┬───────────────┬────┬────────────┬─────────┐
│ Header │ Encrypted key │ IV │ Ciphertext │   Tag   │
└────────┴───────────────┴────┴────────────┴─────────┘
  Part 1      Part 2     Part 3   Part 4      Part 5
```

Plaintext is encrypted; the protected header and certain metadata remain visible. Compact parts are Base64URL-encoded and separated by periods.

| Question | JWS | JWE |
|---|---|---|
| Can the payload be read directly? | Yes, a JWS compact payload is only Base64URL-encoded | No, the payload is encrypted; successful decryption is required to read it |
| Protects integrity? | Yes, via signature or MAC | Yes, via JWE cryptographic authentication |
| Provides payload confidentiality? | No | Yes, against parties lacking decryption capability |
| Which keys are used? | Signing/MAC key and corresponding verification key | Key management/CEK-wrapping key, plus CEK for content encryption |
| Common compact format | 3 parts | 5 parts |

Core point: **signing is not encryption**. JWS detects tampering and verifies data against a key. JWE keeps content confidential and detects ciphertext tampering. When a system requires both properties, JWS and JWE can be nested into a Nested JWT.

## 2. Exercise: Identifying a JWS-Signed JWT

### 2.1. Compact Structure

A JWS compact token has the form:

```text
BASE64URL(protected-header).
BASE64URL(payload).
BASE64URL(signature)
```

For example, the header might contain:

```json
{
  "typ": "JWT",
  "alg": "RS256",
  "kid": "issuer-signing-key-2026-01"
}
```

Illustrative payload:

```json
{
  "iss": "https://issuer.example",
  "sub": "user-482",
  "aud": "https://api.example/orders",
  "exp": 1900000000,
  "scope": "orders:read"
}
```

The JSON strings above illustrate the decoded contents only. In actual tokens, the header and payload are Base64URL-encoded. They are not kept confidential by Base64URL alone.

JWS signs over the signing input:

```text
ASCII(encoded_protected_header + "." + encoded_payload)
```

The signature segment is not part of the signing input; it is the value checked by the verifier. Never decode JSON and re-serialize it to reconstruct the signing input, because whitespace, property ordering, escaping, and individual bytes can differ from the original.

### 2.2. Meaning of `alg` and `kid`

- `alg` specifies the JWS signature/MAC algorithm, such as `RS256`, `ES256`, `EdDSA`, or `HS256` if allowed by profile.
- `kid` is a key identifier hint used to locate the matching key within a trusted configured key set. It does not itself prove that the key is trustworthy.
- `typ` can describe the object type, often set to `JWT` in some profiles. Do not rely on `typ` alone as proof of authentication.

The verifier must enforce an algorithm allowlist configured by the application. Do not let the token choose the algorithm or allow the same key to be interpreted arbitrarily across multiple algorithm types. The verification key must be bound to the configured issuer or trust domain. With HMAC, a verifier holding the secret key can also create MACs; with asymmetric signatures, the public verification key cannot create signatures.

### 2.3. JWS Verification Flow

1. Enforce token size limits and check that the compact serialization has exactly three parts.
2. Parse the protected header with a safe parser; treat all values as untrusted data.
3. Check that `alg` is in the allowlist for the expected token type and issuer.
4. Select the key from the trusted key store bound to the endpoint's expected issuer or configured context; use `kid` as a selector within that key set. Do not use an unverified `iss` claim to dynamically establish trust relationships and never fetch keys from arbitrary token-supplied URLs.
5. Verify the signature/MAC over the exact signing input.
6. Only after cryptographic verification succeeds, evaluate claims: `iss`, `aud`, `exp`, `nbf`, `iat`, `sub`, token type, and application conditions.
7. Apply separate authorization for the requested operation.

A valid signature does not mean the token is unexpired, has the right audience, or is allowed for every API. Nor does JWS hide content: anyone holding the token can read the claims and header.

## 3. Exercise: Identifying a JWE-Encrypted JWT

### 3.1. Compact Structure

A JWE compact token has exactly five parts:

```text
BASE64URL(protected-header).
BASE64URL(encrypted-key).
BASE64URL(iv).
BASE64URL(ciphertext).
BASE64URL(authentication-tag)
```

Illustrative protected header:

```json
{
  "typ": "JWT",
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "recipient-encryption-key-2026-01"
}
```

The meanings of the two algorithm fields differ:

| Header | Role | Examples |
|---|---|---|
| `alg` | Key management algorithm: generates, shares, encrypts, or protects the Content Encryption Key (CEK) under the chosen mechanism | `RSA-OAEP-256`, `ECDH-ES`, `A128KW`, `dir` |
| `enc` | Content encryption algorithm, using the CEK to encrypt plaintext and provide authentication | `A256GCM`, `A128CBC-HS256` |

Never confuse JWE's `alg` with JWS's `alg`. In JWE, `alg` is not the payload signing algorithm. `enc` describes the content encryption algorithm.

### 3.2. CEK, Encrypted Key, IV, Ciphertext, and Authentication Tag

JWE typically uses a Content Encryption Key (CEK) to encrypt the plaintext. How the sender and recipient obtain the CEK is determined by `alg`:

- With key encryption, the CEK is encrypted with the recipient's public key or appropriate key; the result is placed in the encrypted key part.
- With key wrapping, the CEK is wrapped using an agreed key.
- With direct encryption (`alg: "dir"`), the shared secret key itself serves as the CEK; the encrypted key segment in compact serialization is empty, though the five-part structure remains intact.
- With key agreement such as ECDH-ES, the CEK is generated or derived via key agreement; necessary parameters may reside in the protected header.

The IV/nonce is an input parameter to content encryption. Ciphertext is the encrypted data. The authentication tag detects modification of protected data. The protected header is included as Additional Authenticated Data (AAD), so modifying the header also causes authentication to fail. With authenticated encryption, if the tag is invalid, decryption must fail and the plaintext must never be used.

The protected header and metadata of a compact JWE remain visible. Therefore, do not place secrets, personal data, or sensitive information inside `kid`, `alg`, `enc`, `typ`, `cty`, or other header parameters.

### 3.3. What JWE Protects and What It Does Not Protect

JWE provides plaintext confidentiality and integrity/authentication of encrypted data under the chosen JOSE mechanism. However, **JWE does not automatically prove sender identity**.

For example, if a sender encrypts using the receiving API's public key, anyone possessing that public key can construct a JWE that the API can decrypt. Successful decryption does not prove the token was issued by a specific issuer. The system still needs a mechanism to authenticate the issuing source, such as an inner JWS signature or another protocol trust binding.

Nor does JWE automatically prevent replay. If a token is stolen, someone else can replay it within its validity window unless the application implements appropriate replay defenses. Short lifetimes, `jti`, nonces, one-time consumption state, or session-binding mechanisms must be designed according to system requirements.

### 3.4. JWE Decryption Flow

1. Enforce size limits and check that the compact serialization has exactly five parts.
2. Parse the protected header and check that `alg` and `enc` are on the receiving configuration's allowlist.
3. Select the decryption key from a trusted key store; `kid` is used only to select within a controlled key set.
4. Perform key management to retrieve or derive the CEK.
5. Authenticate and decrypt the ciphertext using `enc`, the IV, and the authentication tag.
6. If tag authentication fails, reject the entire token; never return partial plaintext and never continue processing claims.
7. Determine whether the plaintext is a Claims Set or a nested JWT per profile and `cty`.
8. Check any inner signature, then validate claims and context before accepting.

Decryption or authentication tag failures must not become responses leaking details about keys, tags, or plaintext. External responses should be uniform, and internal logs should avoid recording tokens or secrets.

## 4. Nested JWT: Combining JWS and JWE

A Nested JWT is a JWT placed inside another JWT to apply multiple layers of protection. When nesting, the outer JOSE header uses `cty` with the value `"JWT"` to indicate that the protected content inside is a JWT. `cty` describes the content type; `typ` describes the outer JOSE/JWT object type per profile. These two fields do not replace each other.

There are two primary combination orders. The order dictates the sequence in which the recipient must verify and decrypt, as well as which metadata is exposed externally.

### 4.1. Sign First, Then Encrypt (JWS Inside JWE)

Processing flow:

```mermaid
flowchart TD
    A[Claims Set] --> B[Sign with issuer key]
    B --> C[Inner JWS]
    C --> D[Encrypt entire JWS string for recipient]
    D --> E[Outer JWE with cty JWT]
    E --> F[Recipient decrypts JWE]
    F --> G[Obtain inner JWS]
    G --> H[Verify signature and claims]
```

The outer JWE might have a protected header like this:

```json
{
  "cty": "JWT",
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "recipient-encryption-key-2026-01"
}
```

The plaintext encrypted inside the JWE is the entire compact string of the inner JWS, not just the JSON payload. The recipient decrypts the outer JWE to obtain the inner JWS, then verifies the inner signature using the issuer's verification key and validates claims.

Achieved properties:

- Claim contents remain confidential against anyone unable to decrypt the outer JWE.
- The inner JWS signature provides proof of integrity and issuer origin under a trusted key.
- Both the inner signature and payload are hidden inside the outer JWE when traversing non-recipient intermediaries.

This is usually the preferred option when both issuer authentication and recipient-only confidentiality are required. Note that the recipient must decrypt before inspecting the inner signature. The system must handle decryption errors safely without creating an information-leaking oracle.

### 4.2. Encrypt First, Then Sign (JWE Inside JWS)

Processing flow:

```mermaid
flowchart TD
    A[Claims Set] --> B[Encrypt for recipient]
    B --> C[Inner JWE]
    C --> D[Sign entire JWE string]
    D --> E[Outer JWS with cty JWT]
    E --> F[Recipient verifies outer signature]
    F --> G[Obtain authenticated inner JWE]
    G --> H[Decrypt JWE]
    H --> I[Validate claims]
```

In this approach, the outer JWS payload is the entire compact string of the inner JWE. The recipient verifies the outer JWS first; only when the signature is valid does it proceed to decrypt the inner JWE.

Properties and trade-offs:

- The inner JWE keeps content confidential from parties without the decryption key.
- The outer JWS authenticates the signed JWE string under the signer's key.
- The recipient can verify the outer signature prior to performing decryption.
- The protected header, metadata, and length of the outer JWS/JWE remain observable; the inner claims remain encrypted.

This order can be useful when authenticating the packaging party before performing decryption operations. However, the outer signature authenticates the signed JWE representation; the application must still verify that the signer is authorized to send that token type and that the inner JWE was encrypted for the right recipient.

### 4.3. Comparing the Two Nesting Orders

| Criterion | JWS Inside JWE (Sign-Then-Encrypt) | JWE Inside JWS (Encrypt-Then-Sign) |
|---|---|---|
| Sender order | Create JWS, then encrypt JWS string into JWE | Create JWE, then sign JWE string into JWS |
| Recipient first step | Decrypt JWE | Verify JWS |
| Recipient next step | Verify inner JWS | Decrypt inner JWE |
| Are claims kept confidential? | Yes, via outer JWE | Yes, via inner JWE |
| Is the signature hidden externally? | Yes, inner signature is inside JWE ciphertext | No, outer signature is visible as part of JWS |
| What metadata is exposed? | Outer JWE header and token size | Outer JWS header, entire JWE string, and token size |
| What must be verified? | JWS issuer after decryption and JWE recipient/key | Outer JWS signer first, then JWE recipient/key and content |

No single order fits every protocol. Choose the order based on sender identity requirements, metadata confidentiality, pre-decryption verification needs, and trust model. When both an issuer signature and content confidentiality are required, JWS inside JWE is the standard pattern. Deployment profiles must explicitly specify the nesting order; never guess the order from segment counts or incidental token content.

## 5. Exercise: Classifying Three Tokens

In this section, the strings below are **structural templates**, not cryptographically verifiable tokens. Labels like `HEADER`, `PAYLOAD`, or `TAG` merely identify positions; they do not substitute for real Base64URL segments.

### Case A — Signed JWT

```text
encoded-header.encoded-payload.encoded-signature
```

Decoded header:

```json
{
  "typ": "JWT",
  "alg": "ES256",
  "kid": "issuer-key-a"
}
```

**Tasks:**

1. Count the segments and identify the JOSE type.
2. State which parts can be read with only the token.
3. Identify the algorithm and key needed for verification.
4. List the claims that must be validated after verification.

**Expected result:** This is a three-part JWS compact token. Header and payload can be Base64URL-decoded. The verifier enforces an allowlist permitting `ES256`, selects a trusted public key by issuer/`kid`, verifies the signature, and then validates issuer, audience, expiration, and token policy.

### Case B — Encrypted JWT

```text
encoded-header.encrypted-key.iv.ciphertext.authentication-tag
```

Decoded header:

```json
{
  "typ": "JWT",
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "recipient-key-b"
}
```

**Tasks:**

1. Count the segments and identify the JOSE type.
2. Explain the two distinct roles performed by `alg` and `enc`.
3. State why claims cannot be read prior to decryption.
4. State the conditions to accept plaintext after decryption.

**Expected result:** This is a five-part JWE compact token. `RSA-OAEP-256` manages/protects the CEK; `A256GCM` encrypts and authenticates the content. The recipient selects a trusted decryption key, performs key management and authenticated decryption. Plaintext may be used only if the tag is valid. Afterward, claims and issuing origin must still be validated per profile; successful decryption does not prove the issuer.

### Case C — Sign-Then-Encrypt JWT

Outer header:

```json
{
  "cty": "JWT",
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "recipient-key-c"
}
```

Plaintext after decrypting the outer JWE is a JWS compact string:

```text
encoded-inner-header.encoded-inner-payload.encoded-inner-signature
```

**Tasks:**

1. Identify why this is a Nested JWT.
2. Explain the role of `cty: "JWT"`.
3. Write the exact processing order for the recipient.
4. State the security property provided by each layer.

**Expected result:** This is a JWS inside a JWE. `cty` indicates the outer object's plaintext is a JWT. The recipient decrypts and authenticates the outer JWE, obtains the inner JWS, verifies the inner signature, and then validates claims. The outer JWE protects confidentiality; the inner JWS authenticates integrity and issuing origin under a trusted key.

## 6. Processing-Order Selection Exercise

For each scenario, choose JWS, JWE, or Nested JWT and explain why.

| Scenario | Primary Need | Typically Suitable Design |
|---|---|---|
| API needs client-readable claims but must detect tampering | Integrity and issuer authenticity; confidentiality not required | JWS |
| Service sends sensitive data to a specific recipient; needs content confidentiality | Content confidentiality and ciphertext authentication | JWE, paired with issuer authentication if required |
| Issuer must prove origin and allow only the recipient to read claims | Issuer signature plus content confidentiality | JWS inside JWE |
| Recipient wants to verify the signer of an encrypted package before decrypting | Authenticate outer object prior to decryption | JWE inside JWS |
| Token contains `role: admin` claim with no signature or issuer authentication | No basis to trust claims | Reject; encryption alone does not replace issuer verification |

Do not choose JWE simply because a payload "looks sensitive" without defining recipients, key lifecycles, and sender authentication. Conversely, never choose JWS and assume claims are kept secret. Security requirements must be clearly specified before selecting the format.

## 7. Common Security Checks Across All Three Forms

### 7.1. Algorithm Policy

- Use separate allowlists for JWS algorithms and JWE `alg`/`enc` pairs.
- Reject unsupported algorithms, deprecated algorithms, or algorithms incompatible with the key type.
- Never allow token-supplied headers to expand the algorithm policy.
- With JWE, do not reuse keys or key-management flows arbitrarily across purposes; adhere to key length, nonce/IV, and usage requirements of each algorithm.
- Reject unprotected JWS (`alg: "none"`) in profiles requiring signatures.

### 7.2. Key Management and Selection

- Separate signing keys, verification keys, encryption keys, and decryption keys by purpose.
- `kid` is only a selector within a trusted key set; it is not proof of identity.
- Do not dynamically fetch `jku`, `x5u`, or other URLs specified by an untrusted token. If a profile allows remote JWKS retrieval, the URL must come from trusted configuration and be protected against SSRF, unsafe redirects, and unexpected source changes.
- Plan for key rotation, key overlap windows, and handling tokens signed/encrypted with previous keys.
- Never log secret keys, CEKs, or sensitive plaintext.

### 7.3. Claim and Context Validation

After completing all verification/decryption layers in the right order, still check:

| Claim/Attribute | What to Confirm |
|---|---|
| `iss` | Issuer is on the trusted list and matches policy exactly |
| `aud` | Token was issued for the current resource |
| `exp` | Token is unexpired; clock skew if any is small and defined |
| `nbf` | Token has reached its effective time |
| `iat` | Issuance time is reasonable per policy |
| `sub` | Subject is interpreted in the appropriate issuer namespace |
| `typ` / `cty` | Token type and nested content match the defined profile |
| `jti` | Used per replay-prevention or tracing policy if required by the system |

The presence of a claim does not mean the application checked it. Define which claims are mandatory, which values are acceptable, and which failures lead to rejection.

### 7.4. Parser and Nesting Limits

- Limit token size, decoded header/payload size, and claim count.
- Reject compact structures with the wrong segment count, empty segments outside standard-permitted cases, or invalid encodings.
- Accept nesting only when permitted by profile and with a pre-defined JWS/JWE order.
- Bound nesting depth; never perform unbounded recursive decoding driven by input data.
- Never brute-force multiple algorithms or keys when verification fails.
- Return consistent external errors to avoid creating tag, padding, key, or plaintext oracles.

## 8. Common Misconceptions

1. **"Signed JWTs keep payloads secret."** False. A JWS compact payload is only Base64URL-encoded; anyone holding the token can decode it.
2. **"Encrypted JWTs prove who sent them."** False. Anyone with the recipient's public key can encrypt data for the recipient; JWE does not authenticate the issuer by itself.
3. **"`alg` and `enc` are both signing algorithms."** False. JWE's `alg` manages the key; `enc` encrypts the content.
4. **"Successfully decrypting a JWE is enough to grant access."** False. Issuing origin, claims, audience, expiration, and application policy must still be validated.
5. **"Nested JWTs must always be decrypted first, then verified."** False. The order depends on which layer is outermost: JWS inside JWE decrypts first, whereas JWE inside JWS verifies signature first.
6. **"`kid` is the key's identity."** False. `kid` is merely a lookup hint; trust comes from distribution sources and configuration.
7. **"With JWE, replay protection isn't needed."** False. Encryption does not make a token single-use.
8. **"Headers are encrypted along with payloads."** False. Compact JWS/JWE protected headers remain visible; in JWE, ciphertext is the part containing encrypted plaintext.
9. **"You can guess nesting order by trying decryption/verification."** Bad practice. Profiles must explicitly specify token types, outer layers, and processing sequences.

## 9. Self-Assessment Questions

1. Why is a three-part JWS compact payload still readable?
2. What are the five parts of a JWE compact token? Which part contains the encrypted content?
3. In JWE, how does `alg` differ from `enc`?
4. Why does successfully decrypting a JWE not prove the token was issued by a specific issuer?
5. With a JWS inside a JWE, which operation must the recipient perform first?
6. With a JWE inside a JWS, which operation must the recipient perform first?
7. What does `cty: "JWT"` express in a Nested JWT?
8. Why must `kid` never be used as an independent trust anchor?
9. Why do both valid JWSs and successfully decrypted JWEs still need `iss`, `aud`, `exp`, and application policy checks?
10. Does a Nested JWT automatically prevent replay? What controls are needed if a token must be single-use?

### Suggested Answers

1. Because the header and payload are only Base64URL-encoded. Signatures protect integrity but do not encrypt content.
2. Protected header, encrypted key, IV, ciphertext, and authentication tag. Ciphertext contains the encrypted plaintext.
3. `alg` specifies how the CEK is managed/protected; `enc` specifies how the content is encrypted using the CEK.
4. Because multiple parties can encrypt using the recipient's public key. Decryption capability proves only that data was encrypted under the corresponding key and algorithm, not who created it.
5. Decrypt the outer JWE first, then verify the inner JWS.
6. Verify the outer JWS first, then decrypt the inner JWE.
7. It indicates the protected inner content is a nested JWT; the application must still check structure and order per profile.
8. Because a token can set an arbitrary `kid`. Only select keys from a configured trusted store or distribution source.
9. Signing/encryption does not replace checking whether the token has the right issuer, right resource, is unexpired, and fits its intended purpose.
10. No. Nonces, `jti` with a consumed-state store, short lifetimes, or protocol-appropriate anti-replay mechanisms are needed.

## 10. Completion Checklist

- [ ] Can identify three-part JWS and five-part JWE tokens.
- [ ] Can explain why JWS does not provide payload confidentiality.
- [ ] Can explain the separate roles of `alg` and `enc` in JWE.
- [ ] Can describe CEK, encrypted key, IV, ciphertext, and authentication tag.
- [ ] Can state why JWE does not automatically authenticate issuer identity.
- [ ] Can distinguish JWS inside JWE from JWE inside JWS.
- [ ] Can determine the right recipient processing order for each nesting type.
- [ ] Can explain `cty: "JWT"` in Nested JWTs.
- [ ] Can specify algorithm allowlists, trusted key sources, and required claim checks.
- [ ] Recognizes the limits of signatures/encryption regarding replay and authorization.

## Conclusion

JWS and JWE solve two different protection needs. JWS provides integrity and key-based proof of authenticity while leaving the payload readable; JWE keeps plaintext confidential and authenticates ciphertext without automatically proving issuer identity. Nested JWTs combine both layers by placing JWS inside JWE or JWE inside JWS. The nesting order determines the recipient's first step, observable metadata, and how sender origin is verified. Regardless of the form used, systems still need clear algorithm policies, trusted key management, claim validation, and context-aware replay/authorization controls.
