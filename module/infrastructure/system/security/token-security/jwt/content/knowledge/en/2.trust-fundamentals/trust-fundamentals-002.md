# What Do Digital Signatures, Message Authentication Codes, and Encryption Protect?

In **Security – JSON Web Token (JWT)**, whether a token is **signed**, **MAC-verified**, or **encrypted** determines which types of risks the token can defend against. These three mechanisms are frequently mentioned together, yet they cannot replace one another: digital signatures and message authentication codes primarily prove **integrity and origin under a trust relationship**, whereas encryption primarily protects **confidentiality**. Some modern encryption schemes simultaneously protect integrity, but successful decryption alone does not always prove who the sender is.

This lesson belongs to the **Trust Fundamentals** chapter, presenting security concepts applicable to JWT, APIs, and distributed systems in general, independent of programming language or framework.

## 1. First, Identify the Property That Needs Protection

| Property | Question Raised | Typical Risk |
| --- | --- | --- |
| **Data integrity** | Has the data been modified without authorization relative to the protected content? | An attacker changes a permission claim from read to write |
| **Origin authentication** | Was the data created/issued by a party holding a trusted key? | An outsider crafts a token and claims to be the identity system |
| **Confidentiality** | Can an unauthorized party read the content? | Anyone holding the token sees email, personal info, or business data in the payload |
| **Replay resistance** | Can a previously valid message be reused without authorization? | A thief reuses an unexpired bearer token |
| **Authorization** | What is the principal permitted to do on a specific resource? | Alice's valid token is used to view Bob's invoice |

Signatures, MACs, and encryption address only specific properties in the table. They do **not automatically** determine access permissions, validity periods, token recipients, or whether the current sender is truly the subject named in the token.

### Quick Comparison Table

| Mechanism | Integrity | Origin Authentication | Confidentiality | Who Can Verify or Read? |
| --- | --- | --- | --- | --- |
| **Digital signature** | Yes, if verification succeeds | Yes, provided the public key is properly bound to a trusted signer | **No** | Anyone with the appropriate public key can verify |
| **MAC**, e.g. HMAC | Yes, if MAC comparison succeeds | Yes, within the **group holding the same secret key**; cannot distinguish which member created the MAC | **No** | Only parties knowing the shared secret key can verify |
| **Unauthenticated encryption** | Not guaranteed | Not guaranteed | Yes, if algorithm, key, and usage are secure | Parties holding the appropriate decryption key can read |
| **Authenticated encryption (AEAD)** | Yes, for ciphertext and authenticated associated data | Proves the creator of a valid message knows/controls the appropriate key; **does not always identify the sender** | Yes | Parties with the valid decryption key can read and verify |

Note: "Yes" in the table assumes a secure algorithm, uncompromised keys, and proper verification. Not every transformation named "encryption" provides equivalent protection.

## 2. Digital Signatures: Protecting Integrity and Verifiable Issuing Origin

### 2.1. How They Work

Digital signatures are typically based on **asymmetric cryptography**:

1. The issuer holds a **private key** and creates a signature over the message using the selected algorithm.
2. The recipient uses the corresponding **public key** to verify the signature.
3. If verification succeeds, the recipient has grounds to believe the message was not modified after being signed by the holder of the matching private key.
4. To conclude that the message came from **issuer A**, the recipient must also determine that the public key genuinely belongs to A or is authorized by A.

~~~mermaid
flowchart LR
    A["Issuer"] --> B["Message + private key"]
    B --> C["Create signature"]
    C --> D["Message + signature"]
    D --> E["Recipient: trusted public key"]
    E --> F{"Verify signature"}
    F -- "Valid" --> G["Continue checking context and policy"]
    F -- "Invalid" --> H["Reject"]
~~~

If an attacker modifies part of the message within the signed scope without the ability to generate a new valid signature, verification must fail. Merely decoding or reading the message is not signature verification.

**Digital signatures protect:**

- The integrity of the bytes/components within the signed scope.
- Signer authenticity **when** the verification key is bound to a trusted issuer and the private key is protected.
- Third-party verification **without needing to hold the private key**; useful when multiple APIs need to verify tokens from a single issuer.

**Digital signatures do not by themselves protect:**

- Confidentiality: signed content remains readable.
- Resistance against reuse of a signed message: a valid signature remains valid when replayed.
- Business correctness: a validly signed token can still contain stale data, the wrong purpose, or revoked permissions.
- That the presenter of the token is the subject stated in the token: a stolen bearer token still carries a valid signature.

Signatures can contribute to **accountability / non-repudiation** in a system with proper identity, key, evidence, and process management. **A valid signature must not be treated as absolute legal proof** of an individual's action: a private key may be leaked, used without authorization, or not strongly bound to the expected identity.

### 2.2. Example of an Asymmetrically Signed Token

An issuer uses **RS256** to sign JWTs. APIs know the issuer's trusted public key and use it to verify. An API can verify tokens without having the ability to mint new tokens with the issuer's signature. This supports separation of privilege between the **issuer** and **verification-only parties**.

However, if the API fetches the public key from an arbitrary URL suggested by an untrusted token, an attacker can point the API to their own public key. A sound signature algorithm still cannot save a **broken key trust chain**.

## 3. MAC: Integrity and Authentication Among Holders of a Shared Secret Key

A **Message Authentication Code (MAC)** is an authentication value computed from a message and a **secret key**. A common example is **HMAC**, which uses a hash function combined with a key in a well-defined construction.

**HMAC differs from a plain hash function.** When sending data with an ordinary hash value, an attacker can alter the data and recompute the hash. Without an independent trusted hash source, the recipient cannot tell the data was forged. HMAC introduces a **secret key** into the authentication process; someone who does not know the key cannot generate a valid MAC on modified content, assuming a secure algorithm.

~~~text
tag = MAC(secret_key, message)
verify = compare(received_tag, MAC(secret_key, received_message))
~~~

In practice, use a trusted cryptographic library with constant-time comparison rather than concatenating strings manually or inventing a custom MAC algorithm.

### 3.1. What Does MAC Solve?

If only Alice and service X know the MAC key K, and K is kept secret, a successful MAC check lets service X trust that the message was not altered outside the group granted K. However, **service X also has K**, so service X itself can generate a MAC on any message. Therefore, MAC generally **does not provide proof to a third party** that Alice specifically created the message.

| Criterion | Digital Signature | MAC |
| --- | --- | --- |
| Generating the protection value | Private key | Shared secret key |
| Verification | Public key | Same shared secret key |
| Can a verifier-only party create new valid values? | No, without the private key | **Yes**, because the verifier also knows the MAC key |
| Multiple verifiers | Public key can be distributed | Secret must be shared among verifying parties |
| Proving origin to an independent third party | Can be supported with proper trust infrastructure | Cannot distinguish who in the shared-secret group created the MAC |
| Conceals content? | No | No |

### 3.2. HMAC in JWT

A JWT in JWS form can use the **HS256** algorithm to create and verify a MAC. In that case, both the token issuer and the token verifier must possess the **corresponding secret key**.

For example, if three APIs share the HS256 key to verify access tokens, cryptographically **all three APIs can create tokens with a valid MAC** using that key. This may be inappropriate if the design requires APIs only to verify and strictly forbids them from issuing tokens.

MAC fits when parties share a mutual trust relationship, where key-sharing scope and the risk of one party's compromise are manageable. HMAC keys must be sufficiently random and strong for the algorithm; do not use guessable passwords directly as keys.

## 4. Encryption: Protecting Content From Being Read by Keyless Parties

**Encryption** transforms *plaintext* into *ciphertext* so that parties without the appropriate decryption key cannot easily recover the content. The core goal is **confidentiality**.

### 4.1. Symmetric and Asymmetric Encryption

| Type | Conceptual Operation | Typical Application |
| --- | --- | --- |
| **Symmetric encryption** | Encrypting and decrypting parties use the same secret key or protocol-related keys | Protecting large volumes of data; the content inside JWE |
| **Public-key encryption** | Can encrypt for the party holding the private key matching the recipient's public key | Key exchange/wrapping or transmitting messages to a specific recipient |
| **Hybrid encryption** | Uses public-key/key-agreement mechanisms to establish a content key, then uses symmetric crypto to protect the payload | Common organization of many JWE configurations |

The fact that content is encrypted is **not sufficient** to assert it cannot be modified. Some unauthenticated encryption modes allow manipulation of ciphertext, causing decrypted plaintext to change or triggering exploitable errors.

### 4.2. Authenticated Encryption (AEAD)

**Authenticated Encryption with Associated Data (AEAD)**, such as **AES-GCM** or **ChaCha20-Poly1305** when deployed per an appropriate protocol, simultaneously provides:

- **Confidentiality** of the encrypted plaintext.
- **Cryptographic integrity/authenticity** for the ciphertext and the protected *associated data* (AAD).
- A verification failure signal if the ciphertext, tag, or protected AAD does not match.

AAD is typically **authenticated but not encrypted**. That means observers can still read the AAD, yet cannot arbitrarily alter it and produce a valid tag without the required cryptographic capability.

AEAD **does not by itself tell which individual or organization is the sender**. For example, if anyone can create a message encrypted to a recipient using the recipient's public key, successful decryption by the recipient does not confirm the message originated from a specific issuer. Key management must be considered, and a signature may be needed.

When using AEAD, algorithm requirements regarding **nonce/IV**, keys, and tags must be respected. For instance, reusing a nonce with the same key in AES-GCM can severely break security guarantees. Never design custom encryption-plus-MAC compositions or custom cryptographic formats.

### 4.3. Content Encryption Is Not the Same as Transport Protection

TLS protects data **within each connection** with the endpoints of that connection. When a message passes through a gateway, proxy, queue, or is stored for later processing, its content may already have been decrypted at a trusted intermediary. Encrypting the payload/token directly for the intended recipient scope can help maintain confidentiality across intermediate hops, depending on the design.

Conversely, content encryption does not replace TLS: connection metadata, endpoint authentication, and protection against in-transit attacks still need separate handling.

## 5. In JWT, Which Mechanisms Correspond to JWS and JWE?

JWT is a **format for carrying claims**. How the claims are protected depends on whether the JWT is represented as **JWS** (signature or MAC) or **JWE** (encryption). Both belong to the JOSE family of standards, yet solve different goals.

### 5.1. JWS: Signature or MAC, Does Not Keep Payload Confidential

JWS Compact Serialization typically has **three parts**, separated by dots:

~~~text
BASE64URL(protected_header).BASE64URL(payload).BASE64URL(signature_or_mac)
~~~

Example of header and claims **in decoded form for illustration**, not a real valid signed JWT:

~~~json
{
  "alg": "RS256",
  "typ": "JWT"
}
~~~

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user-42",
  "aud": "https://payments-api.example.org",
  "exp": 2000000000,
  "scope": "payment:read"
}
~~~

In JWS Compact, the protected header and payload are included in the signed/MACed input per JWS rules. An attacker changing `scope` to `payment:write` without generating a valid signature/MAC will cause verification to fail.

**What must not be misunderstood:** Base64url is a way of encoding binary data into a character string. Anyone with an ordinary JWS can Base64url-decode it to **read the payload**, even if they cannot forge the signature. Signing does not mean encrypting.

- **RS256**, **ES256**, or suitable signature algorithms are examples of JWS using a private signing key and public verification key.
- **HS256** is an example of JWS using HMAC with a shared secret key.
- The `alg` header describes the algorithm used with JWS, yet is **untrusted input** before verification policy and key source are checked.

JWS Compact for JWT is often referred to as a "signed JWT", yet JOSE standards also include **unsecured JWT**. A system requiring cryptographic authentication must actively reject unprotected tokens rather than assuming all JWTs are signed.

### 5.2. JWE: Encrypting Content While Using Appropriate Integrity Checks

JWE Compact Serialization has **five parts**:

~~~text
BASE64URL(protected_header).BASE64URL(encrypted_key).BASE64URL(iv).BASE64URL(ciphertext).BASE64URL(authentication_tag)
~~~

In certain key management modes, the `encrypted_key` part may be empty, though its position among the five parts remains.

Example protected header of a JWE configuration:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "typ": "JWT"
}
~~~

This is an example of syntax and algorithm names, **not a mandatory configuration** for every system. JWE's `alg` field describes how the key is managed/agreed, while `enc` specifies the content encryption algorithm. Allowed algorithms and key sources must be determined by recipient policy.

For JWE with an appropriate AEAD:

- Claims in the **ciphertext** are not visible in plaintext without the decryption key.
- The ciphertext, tag, and protected header/AAD are authenticated according to the JWE structure.
- **The protected header remains readable**, even though its integrity is checked; do not place secrets in the header.
- **Successful decryption alone is not enough to authenticate the identity of the issuer** if anyone can construct a valid JWE for the recipient. The recipient must validate claims, context, and trust relationships after decryption, and use a signature if issuer authentication is needed.

### 5.3. Need Both Issuer Authentication and Content Confidentiality?

One approach is **sign first, encrypt second**: create a JWS containing the claims, then encrypt that JWS into a JWE. The recipient decrypts the JWE, verifies the inner JWS, and only then processes the claims according to policy.

~~~mermaid
flowchart TD
    A["Original claims"] --> B["Issue JWS: sign/MAC"]
    B --> C["Encrypt JWS into JWE"]
    C --> D["Transmit or store JWE"]
    D --> E["Recipient decrypts and authenticates JWE"]
    E --> F["Verify inner JWS"]
    F --> G{"Issuer, audience, expiration, permissions, and context valid?"}
    G -- "Yes" --> H["Continue processing request"]
    G -- "No" --> I["Reject"]
~~~

In systems using *nested JWTs*, token types and verification order must be clearly specified; for sign-then-encrypt, the outer header may use `cty: "JWT"` per the standard to indicate the content is a nested JWT. Do not automatically treat the outer JWE as proof of the inner JWS's issuer.

Encryption adds key management, verification, and operational complexity. If the payload contains no secret information that must be hidden from the token holder, JWS combined with TLS and minimal claims may already be appropriate. The final decision must be based on the threat model and data protection requirements.

## 6. Same Scenario, Different Protection Mechanisms Yield Different Outcomes

Consider a token containing these claims:

~~~json
{
  "sub": "alice",
  "scope": "invoice:read",
  "tenant_id": "company-A"
}
~~~

| Scenario | Digital Signature on JWT | MAC on JWT | JWE with AEAD |
| --- | --- | --- | --- |
| Attacker reads token on client device | Payload **remains readable** | Payload **remains readable** | Payload is concealed without the decryption key |
| Attacker changes `scope` to `invoice:write` | Signature verification must fail | MAC check must fail | Tag check / authenticated decryption must fail |
| API only wants to **verify**, not issue | Can hold only the public key | API has the MAC key so technically it can create MACs | Decryption capability alone does not authenticate the issuer |
| Token is stolen before expiration | Can still be replayed | Can still be replayed | Can still be replayed if the system accepts that bearer token |
| `alice` tries to access Bob's invoice | Invoice authorization is still required | Invoice authorization is still required | Invoice authorization is still required |

### Example 1 — Fallacy: "A Signed JWT Means the Payload Is Safe"

An issuer puts personal identification numbers or health data into a JWS because they think the three token parts are "Base64-encrypted". Anyone holding the token simply Base64url-decodes it to see the content. The solution is to **minimize sensitive claims** and, when there is an explicit requirement to hide content, apply encryption tailored to parties permitted to decrypt.

### Example 2 — Fallacy: "Having the Public Key Grants Token-Issuance Authority"

An API receives the public key of an RS256 issuer to verify JWTs. The public key does not allow the API to create verifiable signatures like the issuer. If the system hands out the private key to an API that only needs to verify, the key-management privilege boundary has been unnecessarily expanded.

### Example 3 — Fallacy: "If All Systems Share HMAC, the Issuer Is Isolated"

In HS256, every party holding the same HMAC key can create valid MACs. When one verifying service is compromised and leaks the key, an attacker can mint tokens with valid MACs within the scope of that leaked key. If multiple parties need to verify independently, asymmetric signatures generally establish a clearer trust boundary.

### Example 4 — Fallacy: "Decrypting a JWE Proves It Came From a Partner"

A recipient publishes a public key so a partner can encrypt data sent to them. Someone else who also knows the public key can create a JWE encrypted to the recipient. If proving that content was **issued by a specific partner** is required, separate origin authentication is needed, such as verifying an inner JWS or channel/partner authentication with appropriate trust properties.

### Example 5 — Fallacy: "A Valid Signature Is Enough to Accept"

A token is properly signed, yet has an `aud` intended for another API, an expired `exp`, or a user not currently permitted to read the resource. Cryptography still did its part; **claims validation and authorization policy** must decide to reject it.

### Example 6 — Fallacy: "Encryption Prevents a Token From Being Reused"

An unexpired JWE is copied from a device and replayed. The recipient can decrypt it, verify the tag, and see valid claims. Preventing replay requires designing usage lifetimes, sender binding, single-use identifiers, or revocation state depending on protocol characteristics; encryption cannot be relied upon for this.

## 7. Which Part of the Token and Which Part of the System Are Protected?

The question "what is protected?" must always be paired with **"which byte scope, channel, and trust relationship are protected?"**.

| Target | Appropriate Mechanism | Limits to Recognize |
| --- | --- | --- |
| JWS header and claims | JWS signature/MAC and verification with a trusted key | Does not hide claims; token can be replayed |
| Claims that must remain secret from keyless parties | JWE / appropriate content encryption | Security depends on key management, algorithm, and decrypting parties |
| HTTP requests over the network | TLS, endpoint authentication, and appropriate checks | TLS does not automatically check resource permissions or correctness of the application payload |
| HTTP body needing origin guarantees across intermediaries | Appropriate application-layer message signing/authentication | A signature on a **JWT** does not implicitly cover the HTTP body |
| Data at rest in storage | Access control and encryption at rest where appropriate | Encrypting a token does not mean database records are protected |
| Access grant decisions | Policy, scope, role, ownership, and context checks | Permissions cannot be inferred merely from a valid signature or successful decryption |

In particular, an access token's signature does not sign the URL path, HTTP method, request body, returned response, or data stored in another system. If a token needs to be bound to a specific message, protection for that message must be designed at the appropriate scope.

## 8. Key Management and Verification Rules Are Part of the Security Guarantee

Cryptographic mechanisms are meaningful only when the recipient knows **which key, belonging to whom, for what purpose** it is trusting.

1. **Establish trusted key sources:** public keys verifying JWS must be bound to an authorized issuer; JWE decryption keys must belong to the proper recipient; HMAC keys must be distributed only to parties authorized to share the secret.
2. **Bind algorithms to configuration:** accept only an allowlisted set of algorithms for the corresponding token type and key. Do not trust an algorithm simply because the token header declares it; avoid confusing asymmetric and HMAC algorithms.
3. **Treat key metadata as untrusted data:** `kid` can help select a key from a trusted key set, **not authorize** loading or trusting arbitrary keys. Do not automatically follow key reference URLs from unverified headers without strict policy.
4. **Separate issuance and verification responsibilities:** with asymmetric signatures, only authorized issuers hold the private key; recipients only need the public key. With MAC, deliberately accept that verifiers also possess the ability to create MACs.
5. **Protect the key lifecycle:** generate sufficiently strong keys, store them securely, restrict access, rotate periodically or on incident, and maintain a strategy for handling tokens signed with old keys during transition.
6. **Respect nonce/IV and tag conditions:** with authenticated encryption, never reuse nonces improperly, never ignore tag verification failures, and never decrypt and use content before authentication completes.
7. **Validate claims after cryptography succeeds:** issuer, audience, expiration, token type, permissions, and target resource must satisfy the contract; do not treat signed data as perpetually valid.
8. **Do not design custom cryptography:** use maintained libraries, standard algorithms, and compatible profiles; avoid obsolete algorithms and unauthenticated encryption modes when security requirements include integrity.

### Evaluation Flow at the Recipient

~~~mermaid
flowchart TD
    A["Receive token"] --> B{"Allowed token type/profile?"}
    B -- "No" --> X["Reject"]
    B -- "Yes" --> C{"JWS or JWE, nested?"}
    C --> D["Apply configured verification/decryption mechanism"]
    D --> E{"Cryptography and key source valid?"}
    E -- "No" --> X
    E -- "Yes" --> F["Validate issuer, audience, expiration, and purpose"]
    F --> G{"Claims valid per contract?"}
    G -- "No" --> X
    G -- "Yes" --> H["Evaluate authorization on action/resource"]
    H --> I{"Allowed?"}
    I -- "No" --> X
    I -- "Yes" --> J["Execute"]
~~~

This flow illustrates principles, not a verification API applicable to every JWT. For instance, a JWT as a JWE containing a JWS must **verify the JWS after decrypting the JWE**; multi-layered tokens require fully validating every layer per contract.

## 9. Choosing Mechanisms Based on Practical Requirements

| Requirement | Commonly Considered Option | Why |
| --- | --- | --- |
| API needs to verify access tokens issued by a single issuer; payload holds no secrets | JWS using asymmetric signatures, combined with TLS and claims validation | API can verify using the public key without possessing the issuing key |
| Two components in the same trust domain want to authenticate messages using a shared secret | Standardized MAC/HMAC | Protects integrity and authenticity within the secret-sharing group, assuming key sharing is acceptable |
| Token must hide claims from non-recipients | JWE with authenticated content encryption | Provides confidentiality along with ciphertext integrity verification |
| Must both hide claims and independently verify the issuer | Signed JWS wrapped inside JWE, with per-layer verification policy | Separates trusting the issuer from restricting who can read |
| Only need to protect tokens in transit between client and API | TLS, secure token storage, and tokens with minimal claims | Protects the connection; JWE is only needed when confidentiality is required beyond the transport |
| Need to decide whether access to a specific customer's data is permitted | Authorization at the API/resource | Signatures, MACs, and encryption do not replace access policies |

There is no single "best" algorithm for every scenario. Selection criteria must stem from **who may issue**, **who may verify**, **who may read**, **who can hold secret keys**, and **what evidence must be preserved across system boundaries**.

## 10. Comprehension Self-Check

Determine which mechanism solves the problem and which is missing:

| Question | Conclusion |
| --- | --- |
| A JWS signed with RS256 is properly verified; can someone holding the token read the payload? | **Yes.** A signature does not conceal the payload. |
| Can an API verifying an HS256 JWS create a valid token itself if it holds the same key? | **Yes.** MAC is a shared-secret mechanism. |
| A JWE using AES-GCM has its ciphertext modified; should the recipient return the plaintext to the application? | **No.** The tag must verify successfully; on tag mismatch, reject. |
| Does receiving a JWE encrypted to the API's public key prove partner X was the sender? | **Not automatically.** A signature or separate origin-authentication mechanism may be required. |
| Does a JWT signature prove that the bearer token presenter is the subject recorded in the token? | **No.** A token can be stolen and reused. |
| A JWT has a valid MAC, yet permissions on the resource were revoked; should it be accepted? | **No**, if current policy requires rejection. A MAC does not equal authorization. |
| Does a public key used to verify JWS need to be protected from being read like a private key? | **It does not need secrecy**, yet its correctness and binding to the issuer must be protected. |

## 11. Key Takeaways

- **Digital signature**: protects integrity and can authenticate signing origin via a private/public key pair and trust chain; **does not conceal** data.
- **MAC/HMAC**: protects integrity and authenticity within **the group sharing the secret key**; verifiers also have the capability to create MACs; **does not conceal** data.
- **Encryption**: protects **content confidentiality**; resisting tampering requires an authenticated mechanism such as AEAD; successful decryption **does not by itself prove issuer identity**.
- **JWS** applies signatures/MACs to tokens; **JWE** applies encryption and appropriate integrity checks; when both confidentiality and issuer authentication are needed, nested JWTs can be used with full per-layer verification.
- **None of the three mechanisms by themselves replaces** proper key management, claims validation, theft/replay defenses, or resource-level authorization decisions.

### Standards and References

- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7515 – JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7516 – JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7518 – JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 5116 – An Interface and Algorithms for Authenticated Encryption](https://www.rfc-editor.org/rfc/rfc5116)
- [NIST SP 800-38D – Galois/Counter Mode (GCM) and GMAC](https://csrc.nist.gov/pubs/sp/800/38/d/final)
