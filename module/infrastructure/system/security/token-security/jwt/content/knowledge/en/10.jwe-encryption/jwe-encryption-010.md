# Security Limitations of JWE Regarding Metadata and Recipients

## 1. What Does JWE Protect and What Does It Not Protect?

JSON Web Encryption (JWE) provides content encryption and integrity checking according to the chosen JOSE algorithms. Anyone without the appropriate decryption key cannot read the plaintext; the recipient can detect tampering with the encrypted content or authenticated data.

However, JWE should not be viewed as comprehensive protection for every part of a token. JWE has important limitations:

- **Headers and metadata usually remain visible.** The protected header is authenticated but not encrypted.
- **Does not by itself authenticate issuer identity.** An authentication tag is not equivalent to the issuer's digital signature.
- **Does not by itself prove who the intended recipients are.** Decryption capability proves the recipient holds a matching key, not that the recipient list was approved by the issuer.
- **Does not prevent replay.** A valid JWE can be copied and resent.
- **Cannot revoke already-decrypted plaintext.** A valid recipient can save or share the content.
- **Does not inherently provide forward secrecy.** Exposure of a long-term key can expose previously stored JWEs.
- **Does not protect the endpoint after decryption.** Plaintext, CEK, and private keys still require protection in memory, logs, and storage systems.

This lesson belongs to the **JWE Encryption** section of the **Security - JSON Web Token (JWT)** (`SECURITY_TOKEN_SECURITY_JWT`) module. The content focuses on JWE protection boundaries, metadata, and recipient trust models per JWT/JOSE standards generally, independent of Java or Spring Security.

## 2. Protected Header Is Authenticated Yet Not Encrypted

### 2.1. The JWE header remains readable

In JWE Compact Serialization, a token has five parts:

```text
BASE64URL(protected-header)
.BASE64URL(encrypted-key)
.BASE64URL(iv)
.BASE64URL(ciphertext)
.BASE64URL(authentication-tag)
```

The first part is the Base64url-encoded protected header. Base64url is not secret encryption; anyone holding the token can decode this part to view header parameters.

Example:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "billing-recipient-key-v4",
  "cty": "JWT"
}
```

An observer can learn:

- Which key management algorithm the token uses (`alg`).
- Which content encryption algorithm is used (`enc`).
- Which key identifier is hinted (`kid`).
- That the inner content may be a JWT (`cty`).

The payload may be encrypted, yet metadata describing how to process the token remains exposed. Therefore, never place sensitive information such as usernames, emails, customer IDs, internal names, or secrets into the header.

### 2.2. Protected header has integrity, not confidentiality

In Compact JWE, the protected header is included in the Additional Authenticated Data (AAD) of content encryption. If someone alters the header, the AAD changes and authentication tag verification fails.

Distinguish:

| Property | Protected Header |
| --- | --- |
| Readable from the token? | Yes |
| Encrypted to hide? | No |
| Integrity-authenticated by content encryption? | Yes |
| Proves the issuer signed the header? | No |
| May contain secret data? | Should not |

**Integrity does not equal confidentiality.** A header can be protected from tampering while remaining visible to anyone holding the token.

### 2.3. Unprotected headers in JSON Serialization

JWE JSON Serialization can have multiple header regions:

- `protected`: Base64url-encoded header included in AAD.
- `unprotected`: shared header not included in AAD.
- `header` inside each recipient: per-recipient header information, not protected by the content authentication tag.

Abbreviated structural example:

```json
{
  "protected": "eyJlbmMiOiJBMjU2R0NNIn0",
  "unprotected": {
    "comment": "routing metadata"
  },
  "recipients": [
    {
      "header": {
        "alg": "RSA-OAEP-256",
        "kid": "recipient-A-key-v2"
      },
      "encrypted_key": "<encrypted-cek-A>"
    }
  ],
  "iv": "<iv>",
  "ciphertext": "<ciphertext>",
  "tag": "<tag>"
}
```

Unprotected headers can be modified without causing the content authentication tag to fail. Therefore, never use unprotected headers as evidence of issuer, recipient identity, access permissions, or security policy.

Certain parameters have specific protection rules: `zip` MUST be integrity-protected and therefore may only appear in the protected header. In JWE General JSON Serialization, `alg` may reside in a recipient unprotected header; in that case, the content authentication tag does not protect that `alg` value. `enc` and parameters governing plaintext handling must be consistent across recipients. The recipient must enforce local allowlists and profiles rather than treating unprotected metadata as authenticated data.

## 3. What Metadata Can Be Exposed?

Even when the payload is encrypted, certain metadata can still reveal architecture, technology, or relationships between systems.

| Metadata | What Can It Reveal? | How to Reduce Risk |
| --- | --- | --- |
| `alg` | Key management mechanism, e.g. RSA, ECDH, or key wrapping | Allow only necessary profiles; do not treat algorithm names as secrets |
| `enc` | Content encryption algorithm and configuration level | Use an allowlist; avoid putting internal data into extension values |
| `kid` | Key system, environment, or key version | Use opaque IDs; avoid usernames, emails, or business codes |
| `epk` | Ephemeral public key and curve info for ECDH | Accept that this public key must be public; protect the matching private key |
| `apu`, `apv` | PartyU/PartyV info in key agreement | Do not place sensitive identifying data into these fields |
| `zip` | Whether the token uses pre-encryption compression | Enable only when allowed by profile and evaluated for side-channels |
| `typ`, `cty` | Token type or inner content type | Use generic values; do not encode business secrets in metadata |
| `iv`, `tag` | Cryptographic parameters and tag size | These values do not require secrecy; must be verified per standard |
| Ciphertext size | Approximate length of processed content | Minimize sensitive data, avoid compressing secrets with attacker input |
| Recipient count and encrypted keys | Number or group of recipients, key types, and encrypted key lengths | Use appropriate serialization; limit recipients and avoid sensitive IDs in `kid` |

Not all metadata is a vulnerability. Fields such as `alg`, `enc`, `iv`, and `epk` are required for the recipient to process the JWE. The goal is **not to treat them as secrets**, and not to let them carry business information beyond what is strictly necessary.

### 3.1. Token length and traffic analysis

Token size can reveal information about:

- Whether the payload is short or long.
- Whether the token contains many claims or embedded data.
- Whether there are multiple recipients.
- Whether the key management algorithm produces a long or short encrypted key.
- Whether the token was compressed before encryption.

If an observer sees token sizes vary by transaction type, they may infer characteristics of system activity without decrypting the content.

JWE does not inherently hide ciphertext size. If length is sensitive under the threat model, evaluate application-layer padding, claim minimization, or alternative data exchange patterns. Padding can reduce signals yet does not guarantee hiding all metadata.

## 4. JWE Does Not by Itself Authenticate Issuer Identity

### 4.1. The authentication tag authenticates data using a key

JWE uses authenticated encryption to protect ciphertext and AAD. A valid tag indicates the data matches the key and parameters used to produce that tag.

However, that does not by itself prove **who created the JWE**:

- With `dir` or a symmetric KEK, any party holding the key can create a JWE with a valid tag.
- With RSA-OAEP or encryption using the recipient's public key, anyone possessing the recipient's public key can create a JWE addressed to that recipient.
- An observer can verify the content has not changed since creation with that key, yet holds no signature proof tied to a specific issuer.

JWE provides confidentiality and integrity/authentication at the content encryption level; it does not inherently provide issuer origin authentication in the sense of a digital signature.

### 4.2. When issuer authentication is needed, use an appropriate signature

A common pattern is a **nested JWT: sign a JWS first, then encrypt the JWS with JWE**:

```mermaid
flowchart TD
    A[JWT Claims] --> B[Issuer signs JWS]
    B --> C[Signed JWS]
    C --> D[Encrypt JWS with JWE]
    D --> E[Recipient receives JWE]
    E --> F[Decrypt and verify tag]
    F --> G[Extract inner JWS]
    G --> H[Verify signature with trusted issuer key]
    H --> I[Check issuer, audience, expiration, and permissions]
```

The recipient needs to:

1. Successfully decrypt and authenticate the JWE.
2. Verify the inner JWS signature using an issuer key obtained from a trusted source.
3. Check `iss`, `aud`, `exp`, `nbf`, token type, and contextual claims.
4. Grant access only after all required conditions pass.

Never skip JWS signature verification merely because the JWE authentication tag is valid. If nested JWS is not used, another origin authentication mechanism suitable for the protocol and trust model is required.

## 5. JWE Does Not by Itself Prove Recipient Identity or Permissions

### 5.1. Encrypting to a public key does not prove the recipient was verified

The issuer can encrypt the CEK for the recipient's public key. However, this is meaningful only when the public key has been authenticated and bound to the right recipient identity.

If an attacker substitutes the public key during discovery or key exchange, the issuer may encrypt the JWE for the attacker's key. The JWE can remain cryptographically valid, yet only the holder of the matching private key can decrypt it.

Therefore, before using a public key, verify:

- The key belongs to the intended recipient or organization.
- The key comes from a trusted, configured JWKS endpoint, certificate, trust store, or KMS.
- The key is active, unrevoked, and has the right intended usage.
- `kid` maps to the right key version in the trusted store.
- Algorithm, key type, key size, and key usage match the profile.

Never automatically fetch keys from `jku` or `x5u` URLs specified by an untrusted token. Never trust a JWK or certificate embedded in a header without verifying it against a trust anchor and policy.

### 5.2. Ability to decrypt does not equal business authorization

A recipient with the matching private key can decrypt the JWE, yet that does not mean that user or service is authorized to perform every business action described in the payload.

After decryption, the application must still check:

- Subject identity (`sub`) and issuer (`iss`).
- Intended audience (`aud`).
- Validity window (`exp`, `nbf`).
- Scope, role, or policy permissions.
- Tenant, transaction, resource, and invocation context.
- Session or token status if the system supports revocation.

Encryption protects content from parties lacking the key; **authorization** decides what the principal is permitted to do.

## 6. Limitations of Multi-Recipient JWE

### 6.1. Recipient entries are not a signature authenticating the recipient list

In JWE General JSON Serialization, one CEK can be protected separately for multiple recipients while ciphertext, IV, and tag are shared.

The recipient headers and `recipients` list do not automatically form an issuer-signed list. The content authentication tag is not a digital signature proving the issuer approved every recipient entry.

An intermediary could tamper with unprotected metadata—such as deleting or altering a recipient entry—causing denial of service or misrouting. Adding a recipient capable of decrypting still requires a valid way to obtain the CEK; nevertheless, recipients must not rely on an unauthenticated recipient list to conclude who the sender is or who the issuer authorized.

If the recipient list is part of business policy, place intended recipient information inside content signed by the issuer or protect it with a separate envelope authentication mechanism. Each recipient must check its own identity against the authenticated information.

### 6.2. All valid recipients read the same plaintext

In a General JWE sharing one ciphertext, every recipient that recovers the CEK can decrypt the exact same content.

Therefore:

- Do not use a multi-recipient JWE to distribute claim sets with different permission levels.
- Do not add a service to the list merely because it happens to be capable of decrypting.
- Do not assume a recipient will keep plaintext confined to its own system boundary.
- Do not place secrets in the payload if one of the recipients does not need to know them.

If Billing only needs payment data, Audit only needs audit metadata, and Archive only needs an anonymized version, create separate payloads/JWEs per permission group or use an access-controlled API.

### 6.3. Already-received data cannot be revoked

Removing a recipient entry from a new JWE does not revoke tokens the recipient already received earlier. A legitimate recipient can:

- Store the ciphertext and encrypted key.
- Store the CEK after decryption.
- Store the plaintext.
- Forward the token or content to another party.

Rotating keys or revoking a key version can prevent decryption of undecrypted JWEs if the old key becomes unavailable, yet cannot delete plaintext that was already copied. This is a fundamental limitation of sharing data with an authorized recipient.

## 7. JWE Does Not Prevent Replay or Provide Forward Secrecy by Itself

### 7.1. Replay

A valid JWE can be copied verbatim and resent. The authentication tag remains valid because the token was not altered.

Application- or protocol-layer mechanisms are needed:

- Bound token lifetime via `exp` and validate `nbf`.
- Use `jti` with a stateful store when detecting used or revoked tokens is needed.
- Bind nonces/challenges to transactions and enforce uniqueness.
- Sender-constrain tokens where supported by the protocol.
- Maintain session/token revocation and compromised-token handling procedures.

The AES-GCM IV is a cryptographic nonce; it is not an application anti-replay nonce.

### 7.2. Forward secrecy

JWE does not inherently guarantee forward secrecy. In many common models, the recipient uses a long-term key to recover the CEK:

- With RSA-OAEP, an attacker who stores JWEs and later obtains the recipient's RSA private key can decrypt the encrypted key and recover the CEK.
- With ECDH-ES using the recipient's long-term key and the ephemeral public key `epk` in the token, later compromise of the long-term private key can allow an attacker to recompute session keys from stored tokens.
- With a long-term symmetric KEK, compromise of the KEK can expose CEKs wrapped with that key.

Therefore, limit key lifetimes and scopes, protect private keys/KEKs inside KMS or HSM, rotate keys per policy, and evaluate risks of long-term ciphertext retention. Never market ECDH-ES in JWE as providing forward secrecy if the key model does not actually deliver that property.

## 8. JWE Does Not Replace TLS and Endpoint Protection

JWE and TLS address different protection boundaries:

| Mechanism | Protects | Limitation |
| --- | --- | --- |
| TLS/HTTPS | Data in transit between two TLS termination points | Does not protect data after TLS terminates or when tokens are stored in readable form |
| JWE | Token content as an object, preserving confidentiality across intermediaries without keys | Does not protect plaintext at a valid recipient or compromised endpoint |
| JWS | Integrity and signing source authentication when verification key is trusted | Does not hide payload |
| Access control | Decides which principal may read or perform actions | Does not replace encryption and key management |

For example, if TLS terminates at an API gateway and the gateway forwards an intact JWE to the backend service, the gateway cannot read the payload if it does not hold the decryption key. However, if the gateway decrypts the JWE, the plaintext is now present at the gateway and must be protected there.

After decryption, protect:

- Process memory and plaintext copies.
- Logs, tracing, error reports, and telemetry.
- Core dumps, crash dumps, and backups.
- Caches, queues, and storage systems.
- Private keys, KEKs, and CEKs in memory or key stores.
- Operator permissions and workloads authorized to invoke decryption operations.

Never log full tokens, plaintext, or keys for debugging convenience. Log only sanitized minimal metadata.

## 9. Practical Scenarios and Handling

| Scenario | JWE Limitation | Additional Controls Needed |
| --- | --- | --- |
| Observer sees `kid`, `alg`, `enc` | Headers are not encrypted | Use generic metadata, opaque `kid`, and keep personal data out of headers |
| Attacker replaces recipient public key during discovery | JWE may be encrypted for the attacker's key | Authenticate key source, certificates/JWKS, and recipient binding |
| JWE has a valid tag yet issuer is unknown | Tag does not authenticate issuer identity | Nested JWS or appropriate origin authentication mechanism |
| A recipient is removed from a new list | Old tokens and saved plaintext still exist | New CEK for new content, application-layer token revocation, and controls on shared data |
| JWE is copied and replayed | Tag remains valid | `exp`, `jti`, transaction challenge/nonce, and sender constraints |
| Recipient private key is compromised | Stored tokens can be decrypted | Revoke/rotate keys, assess historical data, and minimize ciphertext retention |
| Gateway decrypts JWE | Gateway sees plaintext | Restrict decryption permissions, protect logs and memory at gateway |
| Token lengths vary | Can reveal size or transaction type | Minimize claims, evaluate padding, and avoid compression side-channels |
| Recipient intentionally shares content | JWE cannot control post-decryption behavior | Limit shared data, contracts, and source-side access controls |

## 10. Example Design of an Envelope with Origin and Recipient Authentication

If the system needs payload confidentiality, issuer authentication, and intended-recipient checks, it can be designed as follows:

1. The issuer creates claims and includes intended audience or recipient group info per contract.
2. The issuer signs the content with JWS.
3. The issuer encrypts the JWS with JWE for an authenticated recipient.
4. The recipient decrypts the JWE and verifies the JWS signature using a trusted issuer key.
5. The recipient validates the recipient/audience claims, expiration, and its own permissions.

```text
// ISSUER
signedJwt = JWS.sign(
    claims = {
        iss: "https://issuer.example",
        sub: "service-user-42",
        aud: "billing-api",
        exp: unixNow() + 300,
        recipient_group: "billing-processing"
    },
    issuerSigningKey = trustedIssuerSigningKey
)

jwe = JWE.encrypt(
    plaintext = signedJwt,
    recipientPublicKey = authenticatedBillingPublicKey,
    alg = "RSA-OAEP-256",
    enc = "A256GCM"
)

// RECIPIENT
innerJws = JWE.decryptAndAuthenticate(
    jwe,
    recipientPrivateKey,
    allowedAlgs = ["RSA-OAEP-256"],
    allowedEncs = ["A256GCM"]
)

claims = JWS.verify(
    innerJws,
    trustedIssuerVerificationKey,
    allowedAlgorithms = ["ES256"]
)

validateIssuerAudienceExpiryAndRecipientPolicy(claims)
```

This is illustrative pseudocode, not a specific library API. In the case of a multi-recipient General JWE, the signed claims must accurately describe the recipient group or sharing purpose; do not claim a recipient list is authenticated if that list is not inside the signed data.

Even with this design, an authorized recipient can still copy the plaintext after decryption. Signatures protect content origin and integrity, not against an authorized recipient leaking data.

## 11. Checklist for Evaluating JWE Security Limitations

- [ ] Identified what metadata is exposed from protected headers, unprotected headers, recipient entries, and token sizes.
- [ ] Kept secrets and sensitive identifiers out of headers, `kid`, `apu`, `apv`, and extension metadata.
- [ ] Trusted only integrity-protected header parameters; never used unprotected headers as security evidence.
- [ ] Configured `alg`, `enc`, and profile allowlists independently of the token.
- [ ] Authenticated recipient public keys and bound them to the right recipient identity.
- [ ] Distinguished JWE tag authentication from issuer signature authentication.
- [ ] If issuer authentication is required, verified JWS or equivalent origin mechanism.
- [ ] If recipient list authentication is required, placed recipient metadata inside signed content or a separately authenticated envelope.
- [ ] Understood that every successful recipient in a multi-party JWE can read the same plaintext.
- [ ] Implemented replay detection, token revocation, and expiration checks as needed.
- [ ] Assessed impact of long-term private key or KEK exposure; never assumed JWE provides forward secrecy.
- [ ] Protected plaintext and keys at the endpoint after decryption.
- [ ] Kept TLS/HTTPS in place for connections as required by the system.
- [ ] Controlled logs, tracing, caches, crash dumps, and backups to prevent token or plaintext leakage.

**Conclusion:** JWE protects token content with authenticated encryption, yet headers and substantial metadata remain observable; unprotected headers cannot serve as trust evidence. JWE does not by itself authenticate the issuer, prove an approved recipient list, prevent replay, revoke shared plaintext, or inherently provide forward secrecy. A secure design must authenticate recipient keys, sign content when origin authentication is needed, validate claims and permissions, manage key lifecycles, and protect endpoints after decryption.

### Standard References

- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
