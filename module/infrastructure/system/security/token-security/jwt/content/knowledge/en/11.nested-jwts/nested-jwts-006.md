# Distinguishing Signer, Encryptor, and Recipient

> **Chapter:** Nested JWTs  
> **Scope:** Security – JSON Web Token (JWT), belonging to module SECURITY_TOKEN_SECURITY_JWT. Applicable to systems using JWT/JOSE in general, independent of programming language and framework.

## 1. Why Must Roles Be Separated?

In a Nested JWT, multiple parties can participate in creating, protecting, forwarding, and processing a token. One party may hold several roles simultaneously, yet **each role answers a different security question**:

- **Issuer (claims issuer):** Who makes the assertions in the Claims Set, such as identity, audience, or permissions?
- **Signer:** Who created the signature or MAC protecting a specific JWS?
- **Encryptor:** Who performed the JWE creation operation and protected the content for the recipient?
- **Recipient (intended recipient):** Who is the content encrypted for?
- **Decryptor:** Who actually holds or is authorized to use the key to decrypt?
- **Validator:** Who checks the cryptographic layers, identities, and claims?
- **Forwarder:** Who transports the token between systems without necessarily being able to read the content?

Roles can overlap. For instance, an identity provider can be both issuer and signer; an API can be both recipient and validator. A gateway can be the outer-layer signer without being the claims issuer. An intermediary encryption service can create a JWE for an API without being the issuer of the claims.

If everything is lumped together into "sender" or "token creator," systems easily make flawed inferences—such as assuming successful decryption proves the sender's identity, or a gateway's signature proves the original issuer issued the claims.

**Principle:** Always identify roles per cryptographic operation and per JOSE layer first, and only then determine the trust relationships among those roles.

## 2. Definition and Responsibility of Each Role

### 2.1. Issuer — Claims Issuer

The issuer is the principal responsible for the meaning and accuracy of the claims it issues.

For example, issuer A creates a Claims Set:

```json
{
  "iss": "https://identity.example.test",
  "sub": "user-123",
  "aud": "billing-api",
  "iat": 1800000000,
  "exp": 1800000300,
  "scope": "invoice:read"
}
```

In this example:

- `iss` identifies the issuer per the agreed profile.
- `sub` identifies the subject the token refers to.
- `aud` indicates the intended recipient.
- `scope` describes the permissions requested for consideration.

The issuer is responsible for ensuring the claims accurately reflect decisions and contexts the issuer is authorized to assert. Having an `iss` string in the payload does not by itself prove who issued the token; the recipient must verify it via a signature or another trusted mechanism.

The issuer is not necessarily the party that directly encrypts the JWE or holds the decryption key. In multi-service architectures, the issuer may hand the token off to an encryption service or gateway for further processing.

### 2.2. Signer — JWS Signer

The signer is the principal performing the digital signature or MAC computation over the JWS Signing Input.

With asymmetric signatures:

- The signer uses the **signing private key**.
- The validator uses the corresponding **verification public key**.
- When the key is protected and properly bound to a trusted identity, a valid signature serves as evidence that the message was signed by the party holding the corresponding private key (or by a system authorized to use that key).

With MAC:

- The signer and validator share a secret.
- Any party possessing the secret can generate a valid MAC.
- A MAC authenticates data within the key-sharing group, yet does not uniquely identify which member created it.

The signer may be the issuer, a gateway, a broker, or another authorized service. Therefore, two separate questions must be answered:

1. Which signer's key does this signature belong to?
2. Is that signer authorized to issue claims or represent the issuer in this context?

A valid signature answers only the first question once the key–identity relationship is established. The second question requires a trust/delegation policy.

### 2.3. Encryptor — JWE Encryptor

The encryptor is the principal performing the JWE creation operation: choosing the key management method, establishing or generating the CEK, encrypting the plaintext, and assembling the JWE parts.

In an example using public-key encryption:

- The encryptor retrieves the **recipient's public key** from a trusted source.
- The encryptor generates or establishes a CEK per the JWE algorithm.
- The encryptor encrypts the plaintext using the `enc` algorithm.
- The encryptor constructs the encrypted key or data required by the `alg` algorithm.

The encryptor knows the plaintext before encryption, or is entrusted with the data to encrypt. After creating the JWE, the encryptor is not necessarily able to decrypt it later.

Crucial point: **the recipient's public key is usually not secret**. Anyone with that public key and knowledge of the right algorithm can construct a JWE addressed to the recipient. Therefore, the recipient being able to decrypt a JWE does not by itself prove the encryptor is a trusted issuer or signer.

### 2.4. Recipient — Intended Recipient

The recipient is the party for whom the JWE content is encrypted.

In a typical public-key encryption mechanism:

- The recipient holds the private key.
- The encryptor uses the corresponding public key.
- The recipient uses the private key to recover or establish the CEK and decrypt the content.

The recipient is defined by key configuration and the communication contract. An `aud` claim can bind the token to a service or receiving entity at the application-semantic level, yet `aud` itself is not an encryption mechanism.

The recipient does not have to be the signer or issuer. The recipient can decrypt a token created by another party and then verify the issuer's signature using a separately distributed public key.

### 2.5. Decryptor — Party Performing Decryption

The decryptor is the component that actually uses the decryption key or key service to recover plaintext.

In a simple model, the decryptor is the recipient itself. In larger systems, the recipient may delegate decryption to an HSM, KMS, or dedicated security service.

When decryption is delegated:

- It must be clearly defined which components are permitted to submit decryption requests.
- Key usage and access permissions must be restricted.
- It must be specified who receives the returned plaintext, where it resides, and how it is cleared/logged.
- The decryptor's ability to decrypt does not mean it is authorized to use the claims to make business decisions.

### 2.6. Validator — Token Verifier

The validator is the component checking the Nested JWT against the configured contract.

The validator may perform one or more operations:

- Verify the JWS signature using a trusted public key.
- Authenticate and decrypt the JWE using an allowed decryption key.
- Validate nesting structure, `cty`, `typ`, algorithms, and `kid`.
- Check the signer–issuer–recipient relationship.
- Validate `iss`, `aud`, expiration, scope, resource, and replay policy.

The validator may be the same as the recipient, or it may be a gateway checking the outer signature before forwarding the token. If the validator does not decrypt the JWE, it cannot inspect claims residing inside the ciphertext.

## 3. Mapping Roles to Their Corresponding Keys

| Role / Operation | Associated Key or Data | Meaning |
|---|---|---|
| Issuer | Claims Set and issuer identity; may have its own signing key | Responsible for claims content. If self-signing, the issuer is also the signer. |
| Asymmetric JWS Signer | Signing private key | Produces the signature over the JWS Signing Input. |
| JWS Validator | Verification public key | Checks the signature and binds the key to a trusted signer. |
| MAC Signer/Validator | Shared secret | Any member holding the secret can produce a valid MAC. |
| JWE Encryptor | Recipient's public key, CEK, or key/secret per `alg` mode | Produces ciphertext and JWE parts. |
| Recipient/Decryptor | Private key or secret matching the key management mode | Recovers CEK/plaintext and authenticates JWE content. |
| Forwarder | Token string; may hold a verification key if needed | Forwards or verifies the layer it is permitted to handle. |

### 3.1. Key Usage Direction in Public-Key Encryption

```mermaid
flowchart LR
    A["Recipient B generates/provisions key"] --> P["B's Public Key"]
    A --> S["B's Private Key"]
    P --> E["Encryptor E uses it to create JWE"]
    E --> T["JWE sent to B"]
    T --> D["B uses private key to decrypt"]
    S --> D
```

The public key can be distributed to many parties. Consequently, it allows many encryptors to build JWEs for B. The private key is held by B or an authorized decryption component.

### 3.2. Key Usage Direction in Asymmetric Signatures

```mermaid
flowchart LR
    S["Signer A holds private key"] --> J["Sign JWS"]
    J --> T["JWS sent to validator"]
    P["A's Trusted Public Key"] --> V["Validator verifies"]
    T --> V
```

Unlike public-key encryption, the signer must keep the private key secret. The validator can publish or share the verification key without enabling others to forge corresponding signatures.

### 3.3. The Two Key Directions Cannot Be Equated

| Question | JWS Signature | JWE Encryption |
|---|---|---|
| Who uses the private key in the asymmetric model? | Signer uses the private key to sign. | Recipient uses the private key to decrypt/establish the CEK. |
| Who can hold the public key? | Validator can hold the public key to verify. | Encryptor can hold the recipient's public key to encrypt. |
| Primary goal | Authenticate signing origin and message integrity per trusted key relationship. | Keep content confidential from parties without the decryption key. |
| Does it prove the encryptor's identity? | Not applicable. | No; JWE with public-key encryption alone does not authenticate sender identity. |
| Can it be checked without a secret key? | Asymmetric signatures can be verified using the public key. | Plaintext cannot be recovered without the appropriate decryption capability. |

## 4. How Do Roles Combine in a Nested JWT?

The two common structures change the positions of the signer and encryptor.

### 4.1. Sign-Then-Encrypt — JWE(JWS(claims))

Creation order:

1. Issuer A creates claims.
2. Signer S signs claims into a JWS.
3. Encryptor E encrypts the entire JWS into a JWE for recipient B.
4. B receives the JWE, decrypts it, then verifies the JWS.

```mermaid
sequenceDiagram
    participant A as Issuer A
    participant S as Signer S
    participant E as Encryptor E
    participant B as Recipient B
    A->>S: Claims Set
    S->>S: Sign claims with private key
    S->>E: Complete JWS
    E->>E: Encrypt JWS with B's public key
    E->>B: JWE containing JWS
    B->>B: Decrypt and authenticate JWE
    B->>B: Verify S's JWS signature
    B->>B: Validate claims and permissions
```

In this structure:

- **Signer S** signs the inner layer; S's signature protects the claims.
- **Encryptor E** builds the outer JWE layer; E protects the confidentiality of the JWS from parties lacking the decryption key.
- **Recipient B** decrypts the outer layer.
- **Validator** verifies the inner JWS signature and checks claims.

If S is issuer A, the signature can authenticate the claims' issuing origin per the key–issuer relationship. If S differs from A, a delegation mechanism or another origin signature is required per the contract.

E may be the same as S or A. If E is an intermediary service, E typically sees the plaintext JWS before encryption; the fact that E encrypts does not automatically make E the signer.

### 4.2. Encrypt-Then-Sign — JWS(JWE(claims))

Creation order:

1. Issuer A creates claims.
2. Encryptor E encrypts claims into a JWE for recipient B.
3. Signer S signs the entire JWE string into a JWS.
4. B or an intermediary verifies the outer JWS signature; B proceeds to decrypt the JWE.

```mermaid
sequenceDiagram
    participant A as Issuer A
    participant E as Encryptor E
    participant S as Signer S
    participant M as Mediator M
    participant B as Recipient B
    A->>E: Claims Set
    E->>E: Encrypt claims for B
    E->>S: Complete JWE
    S->>S: Sign entire JWE string
    S->>M: JWS containing JWE
    M->>M: Verify outer signature (no decryption)
    M->>B: Forward JWS
    B->>B: Verify signature per contract
    B->>B: Decrypt and authenticate JWE
    B->>B: Validate claims and permissions
```

In this structure:

- **Encryptor E** creates the JWE; E knows the plaintext claims during encryption.
- **Signer S** signs the JWE object; the outer signature authenticates the exact JWE string.
- **Mediator M** can verify the signature without needing the decryption key.
- **Recipient B** verifies the signature per the contract, decrypts the JWE, and validates the claims.

If S differs from A, S's signature does not by itself prove A issued the claims. It proves only that S signed that exact ciphertext, unless the contract designates S as authorized to endorse or represent A.

### 4.3. Role Comparison Table by Structure

| Role | JWE(JWS(claims)) | JWS(JWE(claims)) |
|---|---|---|
| Issuer | Creates Claims Set; may also be the signer. | Creates Claims Set; may also be the encryptor or signer. |
| Signer | Signs the inner JWS. | Signs the outer JWS, i.e., the entire JWE. |
| Encryptor | Encrypts the JWS into the outer JWE. | Encrypts the claims into the inner JWE. |
| Recipient | Decrypts the JWE, then verifies the JWS per contract. | Verifies the JWS, then decrypts the JWE. |
| Mediator | Cannot inspect the inner JWS without decrypting the JWE. | Can verify the outer JWS without decrypting the JWE. |

## 5. Who Can Read, Create, Verify, and Decrypt?

Capabilities depend on keys and layer position, not solely on role names.

| Action | Requirement | What Cannot Be Inferred |
|---|---|---|
| Read plaintext claims | Possess plaintext from issuer/encryptor or ability to decrypt the corresponding JWE. | Being able to read claims does not imply permission to use them. |
| Create asymmetric JWS | Possess a valid signing private key. | Holding a signing key does not grant authority to issue arbitrary claims. |
| Verify asymmetric JWS | Possess the corresponding public key and a trust relationship with the signer. | A valid signature does not prove the signer is the issuer if the two roles differ. |
| Create JWE for recipient using public key | Possess recipient's public key and support corresponding algorithms. | Creating a JWE does not prove sender identity. |
| Decrypt JWE | Possess private key or secret matching the key management algorithm. | Successful decryption does not authenticate the issuer. |
| Verify outer JWS of JWS(JWE) | Possess the outer signer's verification key. | Cannot read claims without decrypting the inner JWE. |
| Verify inner JWS of JWE(JWS) | Must obtain the JWS after decrypting the outer JWE and possess the signer's verification key. | Cannot verify the inner layer before recovering the JWS. |
| Make authorization decisions | Possess verified token and request context; apply permission policy. | Not every recipient or decryptor is authorized to grant business permissions. |

### 5.1. JWE Does Not Authenticate the Encryptor's Identity

This is a frequently misunderstood point.

Suppose B publishes its encryption key to partners. A can create a JWE for B, yet another party C can also create a JWE for B using the same public key.

When B decrypts successfully and the authentication tag is valid, B knows the ciphertext matches the CEK used during JWE creation. This **does not uniquely identify who created the JWE**. With public-key encryption modes, any sender can generate a fresh CEK and protect that CEK for B.

If sender authentication is required, a JWS signature or a separately specified origin-authentication mechanism is needed. Never infer the encryptor's identity from the JWE's `kid` or from a valid tag.

### 5.2. JWS with MAC Does Not Uniquely Identify the Signer

Similarly, if JWS uses a MAC with a shared secret, any party knowing the secret can produce a valid MAC.

If the system requires distinct evidence of the signing party, asymmetric signatures are usually more suitable: the signer holds the private key, and the validator uses the public key bound to the signer's identity.

## 6. Common Role Combinations

| Combination | Description | Considerations |
|---|---|---|
| Issuer = Signer = Encryptor | One organization issues claims, signs JWS, and encrypts into JWE. | Recipient must still verify signature, decrypt, and check audience/claims. |
| Issuer = Signer, different Encryptor | Issuer signs claims; an intermediary service encrypts the JWS for the recipient. | The encryption service does not automatically become the issuer or signer. |
| Issuer = Encryptor, different Signer | Issuer creates JWE; a gateway signs the ciphertext. | Gateway signature authenticates the gateway; delegation rights or issuer provenance must be specified. |
| Signer = Recipient | A receiving party simultaneously signs a response or confirmation layer. | Roles change per message; do not infer roles across different tokens. |
| Recipient = Validator = Decryptor | API receives, verifies, and decrypts the token. | Common model; separate privileges between key handling and authorization. |
| Recipient differs from Decryptor | Recipient delegates decryption to an HSM/KMS or security service. | Access control, plaintext boundaries, and key-usage permissions are required. |
| Forward-only Forwarder | Proxy forwards the intact token without verifying or decrypting. | Must not claim the proxy authenticated the content or issuer. |
| Mediator verifying outer signature | Gateway verifies JWS(JWE) then forwards the JWE. | Gateway knows the ciphertext signer, yet does not know plaintext claims without decrypting. |

These combinations are not mutually exclusive. A system may assign multiple roles within one organization or distribute them across multiple services. What matters is documenting **each principal's role for every token layer**.

## 7. Binding Roles via Contract and Key Policy

Before implementation, a clear role and key matrix must be defined.

| Policy Field | Example |
|---|---|
| Allowed Issuer | `https://identity.example.test` |
| Inner JWS Signer | Issuer A; key `issuer-a-sign-2026`; ES256 |
| Outer JWE Encryptor | Service E; uses B's public key; RSA-OAEP-256/A256GCM |
| Outer JWE Recipient | `billing-api`; decryption key `billing-api-enc-2026` |
| Validator | Billing API; verifies JWS after decrypting JWE |
| Accepted Audience | `billing-api` |
| Token Type | `billing-access+jwt` per profile |
| Maximum Lifetime | E.g., 5 minutes, per policy |
| Granted Permission | `invoice:read` on authorized resources |

This table must be configured out-of-band from the token or retrieved from a trusted configuration source. Do not let the token self-declare itself as an authorized issuer, signer, or recipient.

### 7.1. Key Distribution and Protection

- Distribute verification public keys via a trust store, JWKS endpoint, or authenticated mechanism.
- Distribute recipient encryption public keys through trusted channels with change control.
- Protect signing private keys and decryption private keys; restrict which people and services may access them.
- Associate `kid` with the issuer/recipient, algorithm, purpose, and key lifetime.
- Rotate and revoke keys according to clear procedures.
- Never log private keys, shared secrets, CEKs, or sensitive plaintext.

### 7.2. Separating Key Usage Rights from Data Usage Rights

A service may be permitted to ask an HSM to decrypt yet not be permitted to view or store the plaintext. An API may view claims yet be authorized to perform only operations permitted by scope.

Therefore, separate:

1. **Key usage rights:** who can sign, verify, encrypt, or decrypt?
2. **Data access rights:** who is permitted to read claims and plaintext?
3. **Business permissions:** is the subject in the claims allowed to perform the specific action?

Do not collapse these three permissions into a single "permitted to handle JWT" privilege.

## 8. Role-Based Verification Workflow

When a Nested JWT arrives at an endpoint, the validator should execute according to the defined structure.

### For JWE(JWS(claims))

1. Verify whether the endpoint requires an outer JWE.
2. Check `alg`, `enc`, `kid`, and `cty` against the JWE contract.
3. Select an allowed recipient decryption key.
4. Decrypt and fully authenticate the JWE.
5. Obtain the inner JWS; check format, `alg`, `kid`, and `typ`.
6. Select the verification key bound to the expected issuer/signer.
7. Verify the JWS signature.
8. Check the signer–issuer relationship, claims, audience, expiration, and permissions.

### For JWS(JWE(claims))

1. Verify whether the endpoint requires an outer JWS.
2. Check `alg`, `kid`, `cty`, and outer token type against the contract.
3. Select the verification key bound to the outer signer.
4. Verify the JWS signature before using the payload.
5. Obtain the inner JWE; check `alg`, `enc`, `kid`, and `typ`.
6. Select the decryption key belonging to the recipient.
7. Decrypt and fully authenticate the JWE.
8. Check the claims issuer, signer–issuer relationship, audience, expiration, and permissions.

If any operation fails, reject the entire token. Do not fall back to another structure, and do not accept one valid layer to skip the remaining layer. This is the principle of verifying all cryptographic operations in [RFC 8725 §3.3](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.3).

## 9. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating issuer, signer, and encryptor as the same entity. | Misattributes claims origin or issuance authority. | Describe each role per layer. |
| Assuming the encryptor is the claims issuer. | JWE does not prove sender identity. | Use JWS or a separate origin mechanism. |
| Assuming the decryptor is the sole recipient. | An authorized service/HSM may also perform decryption. | Explicitly define recipient, decryptor, and data boundaries. |
| Trusting `iss` before signature verification. | A token can self-declare a fake issuer. | Bind keys to trusted issuers, then check `iss`. |
| Using the recipient's key to verify the issuer's signature. | Confuses key purposes and identities. | Separate keys by role, algorithm, and principal. |
| Accepting a valid JWE tag as proof of sender. | Any party with the recipient's public key can build a JWE. | Verify a JWS or dedicated sender authentication mechanism. |
| Using MAC and claiming unique signer identification. | Every member with the shared secret can generate a MAC. | Use asymmetric signatures if distinct signer identification is needed. |
| Intermediary verifies outer signature and grants authorization based on encrypted claims. | The intermediary has neither read nor verified the claims. | Route only using permitted metadata; recipient decrypts and checks authorization. |
| Not restricting access to HSM/KMS. | Other services can abuse decryption/signing capabilities. | Enforce permissions by key usage, workload identity, and audit logging. |
| Allowing plaintext to exist across many components. | Expands the data exposure surface. | Restrict decryption points and plaintext lifetime. |

## 10. Role Testing Checklist

| Case | Expected Outcome |
|---|---|
| Signer equals issuer and key is properly bound to the issuer. | Claims can be authenticated after signature verification and claims validation. |
| Signer is a gateway different from the issuer without delegation authority. | Do not accept claims as issued by that issuer. |
| JWE is encrypted for recipient with a valid public key but has no trusted signature. | Do not treat sender origin as authenticated. |
| Recipient decrypts JWE successfully, but claims have an untrusted `iss`. | Reject. |
| Signer signs the outer JWS of a JWE, but the JWE payload is modified after signing. | JWS signature verification must fail. |
| Mediator only holds the outer JWS verification key of `JWS(JWE)`. | Can verify the signer; cannot read claims. |
| Mediator lacks the decryption key of `JWE(JWS)`. | Cannot view the inner JWS or verify the inner signer. |
| Shared secret MAC is held by multiple parties. | Do not claim unique identification of the MAC creator. |
| HSM/KMS is authorized to decrypt, but the caller workload lacks permission to read plaintext. | Refuse to return plaintext to that workload. |
| Signing or decryption key is revoked. | Reject per key lifecycle policy. |
| Cryptographically valid token with wrong audience, expiration, or scope. | Reject at claims/authorization checks. |

## 11. Self-Check Questions

1. How do issuer and signer differ?
2. Why might an encryptor not be the issuer or signer?
3. In a JWE using the recipient's public key, why does successful decryption not prove who created the JWE?
4. Who holds the private key in an asymmetric-signature JWS, and who holds the private key in a public-key-encrypted JWE?
5. With `JWE(JWS(claims))`, who signs and who encrypts? In what order does the recipient process the two layers?
6. With `JWS(JWE(claims))`, what can an intermediary verify without decrypting?
7. Why does a MAC not uniquely identify the signer when multiple parties share the secret?
8. If the recipient delegates decryption to an HSM/KMS, what permission boundaries must be defined?
9. Why must key usage rights, data access rights, and business permissions be separated?
10. If the signer is a gateway different from the issuer, what trust conditions must be established?

## 12. References

- [RFC 7515 – JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515.html): creating and verifying signatures, JWS Compact Serialization, and JOSE Header.
- [RFC 7516 – JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516.html): encryption, CEK management, recipients, and content authentication.
- [RFC 7517 – JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517.html): key representation and distribution, `kid`, `use`, `key_ops`.
- [RFC 7518 – JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518.html): JWS algorithms, JWE key management, and content encryption.
- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html): claims, issuer, audience, and Nested JWT.
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html): verifying all cryptographic operations (§3.3), issuer/audience checks, and separating rules for each JWT type.
