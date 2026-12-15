# Compressing Data Before Encryption and Length-Leakage Risks

## 1. How Does Pre-Encryption Compression Work in JWE?

**JSON Web Encryption (JWE)** can compress plaintext prior to encryption. The JOSE Header parameter `zip` specifies the compression algorithm applied to the plaintext before the content encryption step.

General processing flow:

```mermaid
flowchart LR
    A[JWT Plaintext] --> B[Compression per zip]
    B --> C[Compressed plaintext]
    C --> D[Encrypt using CEK and enc]
    D --> E[Ciphertext + authentication tag]
    E --> F[JWE]
```

In JWE, RFC 7518 defines the value `DEF` for DEFLATE. Example protected header:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "zip": "DEF",
  "kid": "recipient-key-01"
}
```

Meaning:

- `alg` manages the CEK.
- `enc` encrypts the content.
- `zip` requests compressing the plaintext before encryption.
- `kid` suggests a key identifier from the trusted key store.

The `zip` parameter must reside in the protected header to be integrity-protected. The header remains readable; Base64url does not hide the compression algorithm name. If policy disallows compression, the recipient must reject a JWE containing `zip` rather than silently ignoring the parameter.

**Key point:** encryption hides content but does not inherently hide ciphertext length. If the compressed plaintext length varies with secret data, the JWE size can reveal partial information.

This lesson belongs to the **JWE Encryption** section of the **Security - JSON Web Token (JWT)** (`SECURITY_TOKEN_SECURITY_JWT`) module. The content focuses on pre-encryption compression, length-based information leakage, and secure design per JOSE standards, independent of Java or Spring Security.

## 2. Why Can Ciphertext Length Still Reveal Information?

Encryption protects content, yet the output typically retains a relationship to the input size:

- With AES-GCM, the ciphertext has the same length as the plaintext fed into GCM; the authentication tag is transmitted separately.
- With AES-CBC-HMAC, the ciphertext is padded to AES blocks, so its length approximately reflects the compressed plaintext size and padding rules.
- JWE also includes header, encrypted key, IV, tag, and Base64url overhead. When these portions are fixed or nearly fixed, changes in ciphertext length cause the total token length to vary accordingly.

When compression is enabled, the compressed size depends on repetition and structure within the data. Two plaintexts of identical initial length can still yield different compressed sizes.

For example:

| Pre-Compression Content | Characteristics | Possible Compression Result |
| --- | --- | --- |
| Highly repetitive string | Contains many repeated patterns | Compresses well, short output |
| Random or already-encrypted data | Few repeated patterns | Compresses poorly, output close to original size or larger |
| Text containing a substring matching a secret | Compression ratio varies with match | Length may reveal information about the degree of match |

An observer does not necessarily need to decrypt the ciphertext. Merely measuring token or response size across repeated attempts can collect signals about the compressed data.

## 3. Compression Side-Channel: When Secrets and Attacker-Controlled Input Are Compressed Together

A notable risk arises when **a secret and attacker-controlled or attacker-chosen data are placed into the same compression context**.

For example, a system issues a JWE containing:

- A secret claim such as a verification code, API credential, or private identifier.
- A field reflecting user-submitted values, such as a search query or query parameter.
- Both fields are compressed together before encryption.

An attacker can submit many different trial values and observe the resulting JWE length. If a trial value matches part of the secret, the compressor may produce a shorter output. By varying characters one by one and comparing sizes across attempts, the attacker can gradually infer the secret content.

This belongs to the same class of risk as compression side-channels like CRIME and BREACH: **correlation between secret data and attacker-chosen data alters the compression ratio, leaking signals through output size**.

### 3.1. Conditions for the risk to be meaningful

Typically several conditions must coincide:

1. The plaintext contains a secret unknown to the attacker.
2. The attacker can influence part of the data compressed alongside the secret.
3. The compressor can exploit repeated patterns or overlaps between the two data regions.
4. The attacker can generate many trials with varying inputs.
5. The attacker can observe the size of the JWE, ciphertext, or responses carrying the JWE with sufficient precision.
6. Trials can be compared under relatively stable conditions, such as the same header structure, key management, and other fixed content.

Not every compressed JWE automatically leaks secrets. Risk depends on how data is constructed, input controllability, length observability, and attempt count. However, when these conditions hold, encryption does not eliminate the side-channel.

### 3.2. Scenario example

A service issues tokens with the payload:

```json
{
  "sub": "user-42",
  "verification_code": "Q7M4K9",
  "display_message": "Your verification code is Q7M4K9",
  "user_supplied_text": "<user-entered content>"
}
```

Suppose the entire payload is compressed with DEFLATE before JWE encryption. The user can vary `user_supplied_text` and obtain a new JWE. If the response or token length is observable, they can test different strings to see which one shrinks the compressed size.

When a trial string overlaps with the secret or with text reflecting the secret, the compressor can encode a back-reference to the earlier pattern instead of repeating the full string. The reduced output length can become a signal about the guessed character or secret segment.

```mermaid
flowchart TD
    S[Secret in payload] --> C[Shared compression context]
    U[Attacker-controlled input] --> C
    C --> Z[Compressed plaintext]
    Z --> E[JWE encryption]
    E --> L[Token / response length]
    L --> O[Attacker observes]
    O --> Q[Try next input]
    Q --> U
```

This example illustrates the mechanism, not an exploit universally applicable to every compressor or every JWT structure. Leakage severity depends on the compression algorithm, plaintext format, field ordering, how data is reflected, and measurement precision.

## 4. Why Doesn't Encryption Solve a Compression Side-Channel?

Encryption transforms compressed plaintext into ciphertext, yet input size still influences output size.

```text
Plaintext containing secret + attacker-controlled input
                     |
                     v
                Compression
                     |
                     v
            Compressed length
                     |
                     v
                 Encryption
                     |
                     v
              Ciphertext length
                     |
                     v
           Observable externally
```

The attacker does not need to decrypt the JWE. They simply compare the lengths of multiple tokens or responses.

With AES-GCM, changing the compressed plaintext by one byte normally changes the ciphertext by one byte, while the tag remains fixed-length. With AES-CBC-HMAC, block padding shifts length in block increments, yet can still yield signals given enough trials or when data crosses block boundaries.

Other factors can also add measurement noise:

- Headers varying by key version or recipient.
- Encrypted keys of differing lengths.
- Tokens wrapped or transmitted over protocol layers adding framing.
- Application-layer or transport-layer padding.
- Noise from HTTP compression at another layer.

Do not treat such noise factors as security controls. If the design still places secrets and attacker input in the same compression context, the side-channel may still exist.

## 5. Recommendation: Avoid Compressing Input Before Encrypting a JWT

RFC 8725 (JSON Web Token Best Current Practices), Section 3.6, recommends **avoiding compressing input before encrypting a JWT** because doing so can create an information-leaking side-channel.

For JWEs carrying sensitive data, the safe default is:

- Do not include the `zip` parameter.
- Do not compress the payload before passing it to the JWE library.
- Recipients reject JWEs containing `zip` if the profile specifies no compression support.
- Do not rely on a token being encrypted to conclude its length reveals no information.
- Minimize sensitive claims in the token; consider reference tokens if data is large or requires high confidentiality.

Example protected header without compression:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "recipient-key-01",
  "cty": "JWT"
}
```

Absence of `zip` means the plaintext goes directly into content encryption with no JWE compression step requested.

### 5.1. When might compression be considered?

Consider it only when there is a genuine need and a risk analysis has been done. For example, a large payload containing non-sensitive data, with no attacker-controlled input compressed alongside secrets, where length disclosure does not impact security.

Even then, you must:

1. Identify exactly which data is compressed.
2. Prove secrets do not share a compression context with attacker-controlled input.
3. Evaluate length observability and attempt limits.
4. Bound pre-/post-decompression sizes and decompression resources.
5. Agree on `zip` in the interoperability profile.
6. Test for side-channels and rejection cases.

If these conditions cannot be proven, disable compression.

## 6. Mitigations If Compression Cannot Be Removed

Disabling compression is the simplest and strongest measure. If a legacy system must retain compression, layer multiple mitigations; no single trick guarantees eliminating every side-channel.

### 6.1. Never place secrets and attacker-controlled input in the same compression context

This is the most important measure if compression is kept:

- Do not reflect user-submitted input into the same payload as secrets.
- Do not place CSRF tokens, verification codes, credentials, or session secrets next to attacker-selectable data.
- Move sensitive data into a separate message or channel that does not share a compression context.
- If user data must enter the payload, do so only after evaluating whether it can correlate with secrets.

Separating JSON fields while compressing the entire JSON at once **does not create a compression boundary**. The compressor can still find repeated patterns across fields.

### 6.2. Reduce attacker control and observability

Trial count and signal quality can be reduced by:

- Rate-limiting token issuance and retry attempts.
- Not returning token length if the protocol does not require exposing it.
- Avoiding endpoints that allow repeating the same secret alongside arbitrarily varied user input.
- Not exposing ciphertexts or token lengths to analytics channels accessible to an attacker.

Rate limiting and hiding length can raise attack difficulty, yet do not eliminate the root cause if the compression context still mixes secrets and controllable input.

### 6.3. Padding to reduce length leakage

A system can add application-layer padding after compression and before encryption so the plaintext fed into JWE is padded to fixed-size buckets. This can reduce the precision of length signals.

However:

- JWE does not define a universal padding parameter for arbitrary payloads; both sides must agree on application-layer framing.
- Padding must be authenticated along with the ciphertext and stripped after JWE decryption succeeds.
- Bucketed padding can still leak size ranges.
- Padding does not prevent every compression oracle if an attacker has enough attempts or can force changes large enough to cross bucket boundaries.
- Never use padding as an excuse to enable compression when compression can simply be turned off.

### 6.4. Do not swap compression for another compression step without evaluation

Switching DEFLATE to another algorithm does not automatically solve side-channels. If the new compressor still exploits repeated patterns and output length remains observable, the leakage principle persists.

Also avoid compressing ciphertext: encrypted data is near-random, generally incompressible, and may increase size.

## 7. Resource Risks: Decompression Bombs and Oversized Payloads

Compression does not only create side-channels. The recipient must also decompress data and can encounter compressed payloads with extreme expansion ratios.

A **decompression bomb** is small compressed data that expands into massive data upon decompression, exhausting memory, CPU, or processing time. If a system decompresses without bounds, a single token can exhaust resources.

In JWE, the recipient must authenticate and decrypt before decompressing plaintext. However, that does not eliminate DoS risk: a valid JWE containing compressed data that expands massively can still exhaust resources. With public-key encryption to the recipient, anyone with the public key can create a JWE aimed at the recipient; therefore, a valid tag alone cannot be trusted for resource safety.

### 7.1. Required limits

If a profile permits compression, the recipient must enforce at least:

- **Input token size limit:** reject oversized tokens before deep parsing.
- **Ciphertext and compressed plaintext limits:** avoid unbounded memory allocation.
- **Post-decompression size limit:** abort when exceeding a configured threshold.
- **Expansion ratio limit:** reject payloads with abnormal compression ratios per policy.
- **CPU and time limits:** apply timeouts or quotas to decompression.
- **Controlled streaming decompression:** never write unauthenticated data to external systems; decompress only after JWE authentication succeeds.
- **Content depth and structural limits:** validate JSON or nested JWT after decompression to prevent parser resource exhaustion.

Limits must be enforced on the receiving side. Never trust declared sizes or metadata sent in the token without verifying them in practice.

### 7.2. Safe processing order

```mermaid
flowchart TD
    A[Receive JWE] --> B[Bound token size]
    B --> C[Parse and check profile]
    C --> D[Recover CEK]
    D --> E[Authenticated decryption]
    E -->|Invalid tag| X[Reject]
    E -->|Valid tag| F{Is zip allowed by policy?}
    F -->|No| X
    F -->|Yes| G[Decompress with resource limits]
    G -->|Exceeds limits| X
    G -->|Valid| H[Parse plaintext and validate claims]
```

Never decompress data before verifying the tag. If the tag is invalid, reject the JWE without passing compressed plaintext to the decompressor.

## 8. Profile Configuration for JWE Without Compression

A profile can explicitly forbid `zip`:

```yaml
profile: jwt-jwe-no-compression-v1
serialization:
  accepted:
    - compact
key_management:
  allowed_algorithms:
    - RSA-OAEP-256
content_encryption:
  allowed_algorithms:
    - A256GCM
compression:
  allowed: false
  reject_zip_header: true
validation:
  verify_authentication_tag_before_plaintext_use: true
  check_issuer_audience_expiry: true
limits:
  max_token_bytes: 16384
  max_plaintext_bytes: 12288
failure:
  reject_unknown_critical_parameter: true
  no_algorithm_fallback: true
```

This is an illustrative internal profile example, not a standard RFC schema. Size limits must be tuned to actual payloads, protocols, and infrastructure.

The recipient should check `zip` right in the policy step:

- If `zip` is absent: continue under the no-compression profile.
- If `zip` is present: reject per policy.
- Never ignore `zip` and treat compressed bytes as normal JSON/JWT.
- Never automatically decompress using an algorithm declared by the token if that algorithm is not on the approved list.

## 9. Testing Compression Side-Channels and Decompression Limits

Testing must verify both valid behavior and proper rejection.

### 9.1. Side-channel testing

- Compare JWE sizes for payloads with and without compression.
- Check whether endpoints let an attacker vary input in the same payload as a secret.
- Use synthetic test data, never production credentials or secrets.
- Vary parts of the input and measure output lengths across trials to detect correlation signals.
- Check whether proxies, HTTP compression, logging, or telemetry expose additional length signals.

You do not need to attempt exploiting a real secret to assess risk. A synthetic canary string and tester-controlled input can be used.

### 9.2. Decompression testing

| Test Case | Expected Result |
| --- | --- |
| JWE without `zip` in a no-compression profile | Processed normally |
| JWE with `zip` in a compression-disallowed profile | Rejected |
| `zip` declares an unsupported algorithm | Rejected |
| Invalid JWE tag | Rejected before decompression |
| Compressed plaintext exceeds maximum decompressed size | Aborted and rejected |
| Expansion ratio exceeds policy threshold | Rejected |
| Decompression exceeds time/CPU quota | Aborted and rejected |
| Decompressed plaintext is not in a profile-permitted format | Rejected |
| Attacker-controlled input compressed together with a secret | Design must remove or prove absence of side-channel |
| Tokens repeatedly issued with varied trial inputs | Does not expose exploitable length signals |

### 9.3. Interoperability testing

If a partner still requires `zip`, both sides must agree on:

- Exact compression algorithm, such as `DEF`.
- Protected header placement and `zip` handling.
- Order of compression, encryption, decryption, and decompression.
- Pre-/post-decompression size limits.
- Behavior when compression is unsupported or payloads are oversized.

Never enable compression automatically merely because a JOSE library supports it.

## 10. Pseudocode Example of Safe JWE Handling

The code below illustrates a profile that **disallows compression**. Function names are conceptual and not the API of a specific language.

```text
// RECIPIENT
if byteLength(receivedToken) > MAX_TOKEN_BYTES:
    reject()

jwe = JOSE.parse(receivedToken)

if jwe.protectedHeader contains "zip":
    reject()  // This profile does not accept compression.

if not allowedPair(
    jwe.protectedHeader.alg,
    jwe.protectedHeader.enc
):
    reject()

// Library obtains CEK, verifies tag, and decrypts.
plaintext = JOSE.decryptAndAuthenticate(
    jwe,
    trustedRecipientKey,
    allowedAlgs = ["RSA-OAEP-256"],
    allowedEncs = ["A256GCM"]
)

// Parse plaintext only after authenticated decryption succeeds.
if byteLength(plaintext) > MAX_PLAINTEXT_BYTES:
    reject()

claims = parseJWTOrJSON(plaintext)
validateIssuerAudienceExpiryAndAuthorization(claims)
```

If a legacy profile mandates `zip`, you must successfully authenticate and decrypt the JWE first, then decompress inside an environment enforcing size, expansion-ratio, and time limits. Do not reuse this no-compression snippet for a compression-enabled profile without adding controlled decompression.

## 11. Checklist for Deciding Whether to Compress JWE

- [ ] Determined whether the payload contains secrets, tokens, credentials, or sensitive data.
- [ ] Determined whether an attacker can control any input compressed alongside secrets.
- [ ] Determined whether an attacker can observe token or response sizes and repeat requests.
- [ ] Disabled `zip` by default for JWTs/JWEs containing sensitive data.
- [ ] If policy bans compression, recipient rejects JWEs with `zip`.
- [ ] If an exception permits compression, proved secrets do not share a compression context with attacker-controlled input.
- [ ] Evaluated leakage via ciphertext length and transport/logging layers.
- [ ] Considered padding if length signal reduction is needed, without treating padding as a substitute for disabling compression.
- [ ] Decompress only after the JWE authentication tag validates.
- [ ] Enforced input token size, post-decompression size, expansion ratio, CPU, and time limits.
- [ ] Tested for compression side-channels using synthetic canary data.
- [ ] Agreed on `zip` algorithm and resource limits across parties if compression is permitted.

**Conclusion:** Pre-encryption compression can shrink JWE size, yet can also create length side-channels when secrets and attacker-controlled inputs share a compression context. Encryption does not conceal post-compression size variations. RFC 8725 recommends avoiding compressing input before encrypting a JWT. For JWEs containing sensitive data, disable `zip`; if a legacy system requires compression, isolate compression contexts, reduce observability, bound decompression, and test for side-channels. Recipients must decompress only after JWE authentication succeeds and enforce resource limits against decompression bombs.

### Standard References

- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 8725 — JSON Web Token Best Current Practices, Section 3.6](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 1951 — DEFLATE Compressed Data Format Specification](https://www.rfc-editor.org/rfc/rfc1951)
