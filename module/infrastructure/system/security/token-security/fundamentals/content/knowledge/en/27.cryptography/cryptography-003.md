# Signing vs. encryption

In token-based security systems, the terms **signing** and **encryption** frequently appear side by side: JWTs have signatures, traffic over HTTPS is encrypted, refresh tokens must be stored securely, or an access token might be a **JWS** or a **JWE**. Yet these two operations answer **two different security questions**:

- **Signing:** *"Has the content been modified, and did this proof come from the party holding a valid signing key?"*
- **Encryption:** *"Who can read the content?"*

A **signed** JWT can be verified as issued by the Authorization Server (AS), yet its payload **is usually still readable** by anyone holding the token. An **encrypted** token hides its payload from anyone lacking the decryption key, yet **being able to decrypt it does not by itself prove the user is authorized to call an API**. In both cases, the Resource Server (RS) must still validate issuer, audience, expiration, scope, tenant, and per-resource permissions.

The lesson **"Signing vs. encryption"** belongs to the **Cryptography** chapter in the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The goal is to properly understand cryptographic properties, JWT/JWS/JWE structures, key management, implementation pitfalls, and their relationship to access/refresh tokens, OAuth 2.0/OIDC, storage, revocation, token theft, and replay.

> **Remember immediately:** **Signing does not hide content. Encryption does not implicitly establish authorization to use a token. Base64url is not cryptographic encryption.** Even a cryptographically verified JWT is not enough to permit API access.

## 1. Mental model: what are we protecting?

Suppose the AS issues a token containing:

~~~json
{
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1800000900
}
~~~

A user sends the token to the Orders API over HTTPS. There are at least **five distinct requirements**:

| Requirement | Question | Typical technique/control |
| --- | --- | --- |
| **Integrity** | Has the payload been altered since it was protected? | JWS signature, MAC, AEAD authentication tag |
| **Origin authentication** | Which party had the capability to produce valid proof? | Digital signature with issuer key, MAC with shared secret and trust policy |
| **Confidentiality** | Who can read the content? | JWE, TLS, AES-GCM, encryption at rest per threat model |
| **Freshness/replay defense** | Is this credential still permitted for use, or is it being replayed? | `exp`, `nbf`, revocation, DPoP/mTLS, one-time code/nonce per context |
| **Authorization** | Which operations may this principal perform on which records? | `aud`, `scope`, roles/tenant, ownership, business policy |

**Do not use one mechanism to infer all requirements.** A signature does not conceal `sub`/PII; encryption does not automatically bind permissions; expiration does not stop token theft before expiry.

### 1.1. Simple analogy: a signed document vs. a sealed document

- **Digitally signed document:** Recipients can read the content and verify the signature to detect tampering; it does not mean "only the recipient can read the content."
- **Document in an encrypted envelope:** Anyone without the key cannot read the content; if encrypted solely under the recipient's public key, the recipient does not necessarily know **who sent it**, since anyone might know that public key.
- **Both signed and encrypted:** Only the holder of the decryption key can read the content, and once decrypted, the issuer's signature can be verified against trust policy.

**Anonymity, non-repudiation, and legal authority** do not automatically follow just because an algorithm contains the word "signature"; they also depend on key ownership/protection, identity verification, auditing, and law.

## 2. Distinguishing encoding, hashing, MAC, signing, and encryption

The following concepts are often loosely lumped together as "encryption" (or encoding/cryptography), yet carry distinct guarantees:

| Operation | Input | Output | Keeps content confidential? | Primary purpose |
| --- | --- | --- | --- | --- |
| **Encoding** (Base64url, hex) | Bytes | Text representation | **No** | Convenient byte transport/storage using characters |
| **Hash** (SHA-256) | Data | Digest | **No** | Content fingerprint; does not authenticate origin |
| **MAC/HMAC** | Data + shared secret | Authentication tag | **No** | Integrity and authenticating a party knowing the secret |
| **Digital signature** | Data + private signing key | Signature | **No** | Integrity and proof from signing key; public verification |
| **Symmetric encryption** | Plaintext + secret encryption key | Ciphertext | **Yes**, per algorithm/mode | Confidentiality between parties holding the key |
| **Asymmetric encryption / KEM** | Data or session key + public encryption key | Ciphertext / encapsulation | **Yes**, when designed properly | Encrypt for a recipient holding the private key |
| **AEAD** (AES-GCM) | Plaintext, key, nonce, AAD | Ciphertext + tag | **Yes** | Confidentiality and detecting ciphertext/AAD tampering |

### 2.1. Base64url is merely a byte representation

A JWS Compact JWT string has the shape:

~~~text
base64url(header).base64url(payload).base64url(signature)
~~~

Anyone holding the JWT can **Base64url-decode the payload** to read the JSON **without needing the signing key**. Therefore **never store passwords, private keys, recovery codes, or business secrets in a JWS payload believing they are hidden**.

### 2.2. A hash is insufficient to authenticate the issuer

If a client receives JSON and a digest `SHA-256(JSON)`, an attacker can modify the JSON and compute a new digest. Hashing alone **does not prove the AS issued the data**. You need an HMAC with a shared secret or a digital signature with the issuer's private key and a trusted verification key.

### 2.3. HMAC is not the same as a public-key signature

With **HS256**, the MAC generator and verifier **both know the secret**. If an RS holds the HS256 secret, the RS can **create tokens with valid MACs** under that secret. With **RS256/PS256/ES256**, the AS holds the **private signing key**; the RS only needs the **public verification key** and cannot create new signatures without possessing the private key.

HMAC can still fit small/closed trust domains, yet distributing the secret to many RSs widens the blast radius and loses the ability to identify which party generated a MAC when the secret is shared.

## 3. Digital signing: which key signs, and which key verifies?

With asymmetric signatures:

~~~mermaid
flowchart LR
    AS["Authorization Server\nprivate signing key"] -->|"Sign header.payload"| SIG["JWS JWT + signature"]
    SIG --> RS["Resource Server\ntrusted public verification key"]
    RS --> V{"Verify signature,\nissuer, and claims?"}
    V -->|"Pass"| P["Continue checking audience,\ntime, scope, tenant"]
    V -->|"Fail"| X["Reject token"]
~~~

Two logical cryptographic operations:

~~~text
signature = Sign(private_signing_key, signed_bytes)

valid = Verify(public_verification_key, signed_bytes, signature)
~~~

For Compact JWS, the **signed bytes are typically**:

~~~text
BASE64URL(UTF8(protectedHeader))
  + "."
  + BASE64URL(payloadBytes)
~~~

You do not just sign bare JSON payload omitting the header: the protected header contains fields like `alg` that must be cryptographically bound. The JOSE library must handle canonical byte processing/serialization per the standard; **never assemble JSON strings with an ad hoc algorithm**.

### 3.1. What does a signature provide?

When an RS selects the **right trusted public key of the right issuer**, permits the right algorithm, and verifies successfully, it has evidence that the token was unaltered and created by a party able to use the corresponding private signing key. Yet this **does not prove**:

- The user is still logged in;
- The AS has not revoked the grant or token;
- This RS is listed in `aud`;
- The token has the appropriate `scope` for the endpoint;
- The requested data belongs to that tenant/owner;
- The client presenting the token is the party originally issued the token, if it is a Bearer token.

### 3.2. Signing is not "encrypting with the private key"

The phrase "RSA signing is encrypting with the private key, and verifying is decrypting with the public key" is a **false and dangerous metaphor** for modern implementations. RSA-PSS/PKCS#1 v1.5 signatures and RSA-OAEP encryption are **different schemes** with distinct padding, security definitions, and APIs. Never use a `Cipher` function to imitate a digital signature.

### 3.3. HTTPS is still needed when tokens are signed

A signed JWS JWT keeps its signature intact across the network, yet if an attacker steals the Bearer token, they can still **copy and reuse the token string** until it expires or the RS blocks it via revocation/replay defenses. TLS protects transport between hops; signatures do not keep tokens confidential in transit.

## 4. Encryption: which key encrypts, and which key decrypts?

With **symmetric encryption**, the encryptor and decryptor share the same **secret key**:

~~~text
ciphertext, authentication_tag =
    AEAD_Encrypt(secret_key, nonce, plaintext, associated_data)

plaintext =
    AEAD_Decrypt(secret_key, nonce, ciphertext, tag, associated_data)
~~~

With **asymmetric encryption**, the sender uses the **recipient's public encryption key**, while the recipient decrypts using the **private decryption key**. For large payloads, systems typically use **hybrid encryption / envelope encryption**:

~~~text
1. Generate a random content-encryption key (CEK).
2. Encrypt the plaintext with the CEK and AES-GCM.
3. Protect the CEK with RSA-OAEP, ECDH-ES, or an appropriate key-management mechanism.
4. Send ciphertext/tag/nonce and the protected CEK info.
5. Recipient recovers the CEK, verifies the tag, and obtains plaintext.
~~~

**Do not use RSA-OAEP directly to encrypt a long JWT or multi-KB JSON**: RSA plaintext size is bounded by the modulus and padding. Use hybrid encryption/JWE via a standard library.

### 4.1. Encryption does not automatically identify the issuer

If Alice knows **Bob's public encryption key**, Alice can encrypt data for Bob to read. Carol can also know that public key and do the same. Thus Bob **must not conclude "successfully decrypted means Alice sent it"** without additional origin evidence.

### 4.2. AES-GCM (AEAD) both encrypts and detects tampering

**AES-GCM** is AEAD (*Authenticated Encryption with Associated Data*), meaning beyond confidentiality, it produces an **authentication tag** to detect ciphertext or AAD modification when verified properly.

Key rules:

- **Nonce/IV must never be reused with the same AES-GCM key**; reuse can severely break confidentiality and integrity.
- **The tag must be verified before trusting the plaintext**; never ignore exceptions on tag mismatch.
- **AAD** is not encrypted but is integrity-authenticated, e.g., version/issuer info properly bound in a protocol.
- AEAD with a **shared key** does not by default prove a **single unique sender** within the group of all key holders.
- AES-GCM does not automatically check OAuth issuer, audience, scope, or user authorization.

### 4.3. Encryption can fail without integrity protection

Unauthenticated encryption modes/designs (for example, certain uses of AES-CBC without a MAC) can suffer from **tampering, padding-oracle, or malleability attacks**. In new protocols, prefer **standardized AEAD**; never combine encryption and checksums in an ad hoc design.

## 5. Signing keys and encryption keys are two separate roles

A token created by the AS for an RS may involve **two distinct key pairs**:

| Key | Who holds it? | Job | Who must absolutely not have it? |
| --- | --- | --- | --- |
| **Issuer private signing key** | AS/KMS/HSM | Create JWS signatures | Client/RS should never need it to verify |
| **Issuer public verification key** | RS/trusted JWKS | Verify JWS | May be public; must bind to right issuer |
| **Recipient public encryption key** | Used by AS to encrypt for RS | Protect CEK or derive shared secret | Public key itself is not secret |
| **Recipient private decryption key** | Designated RS | Decrypt JWE/session keys | AS/client must not need it to decrypt |
| **Symmetric CEK** | Encryptor and decryptor in JWE context | Encrypt payload under `enc` | Must not be logged/leaked to caller |

~~~mermaid
sequenceDiagram
    autonumber
    participant AS as Issuer / Authorization Server
    participant RS as Recipient / Resource Server
    Note over AS: AS private signing key
    Note over RS: RS private decryption key
    AS->>AS: Create signed JWT with issuer signing key
    AS->>AS: Encrypt signed JWT for RS public key
    AS-->>RS: Nested JWE
    RS->>RS: Decrypt JWE with recipient private key
    RS->>RS: Verify JWS with AS public signing key
    RS->>RS: Validate iss, aud, exp, scope, rights
~~~

**Never reuse the same RSA key pair by default for both signing and decryption.** Separating keys by purpose limits blast radius, supports KMS/HSM permissions, eases rotation, and avoids cross-protocol confusion. Legacy deployments that reuse keys require explicit security review and are not a recommended design.

## 6. JWS: JSON Web Signature

**JWS (RFC 7515)** describes how to protect content with a signature or MAC. In OAuth, signed JWT access tokens typically use **JWS Compact Serialization** with three parts:

~~~text
<protected-header>.<payload>.<signature>
~~~

Illustrative header:

~~~json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "issuer-signing-2026-11"
}
~~~

Illustrative payload:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "iat": 1800000000,
  "exp": 1800000900,
  "jti": "at-unique-id"
}
~~~

**Do not assume the example's `typ` applies to every JWT**: the RFC 9068 profile uses `at+jwt` to distinguish access tokens; ID tokens, client assertions, and DPoP proofs have different token types/claims. The RS must validate the proper token profile, not just look for three dot-separated segments.

### 6.1. `kid` and JWKS

An RS can fetch **public signing keys** from a JWKS published by the issuer at a trusted endpoint:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "issuer-signing-2026-11",
      "use": "sig",
      "alg": "RS256",
      "n": "<base64url-modulus>",
      "e": "AQAB"
    }
  ]
}
~~~

`kid` is solely a **hint to pick a key inside a JWKS already bound to a trusted issuer**, not permission for the RS to fetch keys from arbitrary URLs. Never trust `jku`, `x5u`, or embedded `jwk` specified by an unverified token while bypassing trust policy; doing so can lead to **key injection/SSRF**.

### 6.2. Common JWS algorithms

| `alg` | Mechanism | Who can verify? | Notes |
| --- | --- | --- | --- |
| **HS256** | HMAC-SHA-256 | Parties holding shared secret | Verifier can also generate MACs |
| **RS256** | RSA PKCS#1 v1.5 signature + SHA-256 | Anyone with issuer public key | Must enforce scheme and key size |
| **PS256** | RSA-PSS + SHA-256 | Anyone with issuer public key | Salt/padding per JOSE profile |
| **ES256** | ECDSA P-256 + SHA-256 | Anyone with issuer public key | JOSE signature format differs from default DER in many APIs |
| **EdDSA** | EdDSA signature per JOSE profile | Anyone with issuer public key | Confirm library/AS version support |
| **`none`** | Unsecured JWT | No signature protection | Must not be accepted as an access token requiring a signature |

No single algorithm is optimal for every AS. **An `alg` is only secure within the proper profile, key type, key size, trust registry, and policy.** In particular, never select an algorithm solely from an attacker-controlled header value.

### 6.3. Signing protects header and payload, not copied tokens

An attacker cannot change `scope=orders.read` to `scope=admin` and preserve a valid signature when the system verifies properly. Yet an attacker **needs to change nothing** after stealing an active Bearer token: they can resend that exact token to the RS unless sender constraints or revocation stop them.

### 6.4. Signing does not provide claim confidentiality

Claims such as `email`, `roles`, or `tenant_id` in a JWS can be read by browsers, proxy/log sinks, or anyone holding the token string. Minimizing PII, including only necessary claims, and bounding lifetimes remain essential even over TLS.

## 7. JWE: JSON Web Encryption

**JWE (RFC 7516)** provides JOSE content encryption, typically combining key management with content encryption. **JWE Compact Serialization** has five segments:

~~~text
<protected-header>.<encrypted-key>.<iv>.<ciphertext>.<tag>
~~~

Illustrative protected header:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "orders-rs-decrypt-2026-11",
  "cty": "JWT"
}
~~~

| Component | Meaning |
| --- | --- |
| **Protected header** | Metadata such as `alg`, `enc`, `kid`; **not encrypted**, yet integrity-protected per JWE |
| **Encrypted key** | CEK protected under `alg`; may be empty in certain key-management modes such as `dir` |
| **IV** | Nonce/IV for the content-encryption algorithm |
| **Ciphertext** | Encrypted content |
| **Tag** | Authentication tag for authenticated encryption |

**All five positions exist in Compact Serialization**, though one position may be an empty string depending on mode. Do not use "all five segments non-empty" as the sole test to identify a JWE.

### 7.1. JWE `alg` differs from `enc`

- **`alg`:** how the **content encryption key (CEK)** is managed/wrapped/agreed, e.g., `RSA-OAEP-256`, `ECDH-ES`, or `dir`.
- **`enc`:** the algorithm **encrypting the payload** with the CEK, e.g., `A256GCM`.

Do not confuse `alg=RS256` in JWS (RSA signing) with `alg=RSA-OAEP-256` in JWE (key management via RSA-OAEP). **RS256 is not a data encryption algorithm.**

### 7.2. JWE uses authenticated content encryption

Standard JWE encryption modes provide integrity protection over ciphertext/AAD, yet **successfully decrypting a JWE does not by itself authenticate the issuer of an inner JWT** when anyone can encrypt to the recipient's public key.

### 7.3. JWE does not hide claims from everyone

Ciphertext hides the payload from hops/parties lacking the decryption key. **A recipient holding the private decryption key can still read every claim**; if the RS or an app holding the decryption key is compromised, encryption does not protect the content from that party.

### 7.4. Avoid implementing JWE from primitives yourself

JWE has strict rules on protected header serialization, additional authenticated data, key management, ECDH parameter validation, ciphertext/tags, and nested content types. In production use a **vetted, maintained JOSE library**; do not stitch AES-GCM + RSA-OAEP into a custom token format and call it "JWE."

## 8. Nested JWT: both signing and encryption

When **both** issuer provenance and claim confidentiality are needed, a **Nested JWT** can be used:

~~~text
Inner JWS:
  issuer signs header.payload

Outer JWE:
  issuer encrypts the entire signed JWT for recipient

At recipient:
  decrypt outer JWE
  verify inner JWS signature/issuer/type/claims
  enforce OAuth authorization policy
~~~

~~~mermaid
flowchart TD
    A["Claims: iss, aud, exp, scope"] --> B["JWS signed with AS private key"]
    B --> C["JWE encrypts inner JWS for RS"]
    C --> D["RS decrypts with recipient private key"]
    D --> E["RS verifies JWS with AS public key"]
    E --> F{"Claims + rights valid?"}
    F -->|Yes| G["Process API"]
    F -->|No| H["Reject"]
~~~

### 8.1. Why usually sign then encrypt?

With a **signed-then-encrypted JWT**, the issuer's signature sits **inside the encryption layer**. Anyone lacking the private decryption key cannot see the inner JWS's claims or signature; after decrypting, the recipient can still verify the issuer. **RFC 7519** describes nested JWTs and specifies **sign then encrypt** when both are needed.

Profile selection, JWE header `cty=JWT`, token type, nesting depth, and allowed algorithms must follow the AS/RS contract. **Never skip verifying the inner signature simply because outer JWE decryption succeeded.**

### 8.2. Is "encrypt then sign" the same?

A system could sign ciphertext under a custom protocol, but metadata exposure, who can verify the signature, and security properties **are not the same by default** as sign-then-encrypt nested JWTs. Never swap the order arbitrarily: client and RS must follow a **standardized profile with explicit validation**.

### 8.3. An encrypted JWT may or may not contain a signature

A compact JWE containing only an **encrypted claims set** can satisfy confidentiality/integrity for an encryption context without an inner JWS. If the API requires proof that **the AS signed the claims**, use a **nested signed JWT** or an issuer-authentication mechanism explicitly defined by the profile.

## 9. Signing, encryption, and the token trust model in OAuth 2.0

| Exchange point | Signing/encryption that may appear | Separate checks required |
| --- | --- | --- |
| **AS → OAuth client** | Signed JWS ID token, optionally encrypted per OIDC contract | Client verifies issuer, client audience, nonce/`exp` as profile requires |
| **AS → RS via client** | Signed JWT AT or encrypted/JWE AT; opaque token | RS verifies JWT or introspects opaque token, `aud`/scope/type |
| **Client → AS token endpoint** | `private_key_jwt`/HMAC client assertion | AS authenticates client per registration, `aud`/`exp`/`jti` |
| **Client → RS** | Bearer token over TLS; DPoP proof signed by client key if applicable | RS validates token + sender binding + rights |
| **RS → AS introspection** | HTTPS/mTLS/Basic/JWT client auth | AS authenticates caller, authorizes disclosure, returns `active` |
| **Storage at client/RS** | Disk/DB encryption, KMS envelope encryption | ACLs, TTL, rotation, CSRF/XSS threats, revocation |

**A signed or encrypted token is just one link in the trust model.** For example, a JWT with a valid signature but `aud=payments-api` must be rejected by the Orders API. A successfully decrypted JWE is subject to the same validation.

### 9.1. A JWT is not required to be a signed access token

OAuth 2.0 permits access tokens to be opaque or issuer-specific formats. **Do not assume every three-part string is a valid JWT access token**, nor assume opaque tokens are weaker. Opaque tokens let the AS control state via introspection, yet bearer tokens must still be protected from copying.

### 9.2. A refresh token is not required to be a JWT

A refresh token is usually an opaque credential stored by the client to request new access tokens. It can take other formats depending on the AS, but **never send a refresh token to the Orders API** as an access token. Signing or encrypting a refresh token does not replace authorization, client binding, rotation/reuse detection, and revocation.

### 9.3. Signing does not make a token replay-resistant

A Bearer JWT can be validly sent across multiple requests. If stolen, an attacker can resend that exact token. Reducing replay risk requires secure transport/storage, TTL/revocation, or sender-constrained tokens (DPoP/mTLS) paired with risk assessment.

## 10. Relationship among TLS, JWS, JWE, and encryption at rest

**TLS**, **JWS**, and **JWE** are not three names for the same mechanism:

| Mechanism | Protection boundary | Protects a copied token? |
| --- | --- | --- |
| **HTTPS/TLS** | Data **on a single connection** between two TLS endpoints | Helps prevent eavesdropping on the wire; **does not block replay** if stolen at an endpoint/log |
| **JWS signature** | Signed header/payload, **regardless of how many hops it traverses** | Prevents content tampering, **does not block token copying** |
| **JWE encryption** | Payload confidentiality until the holder of the decryption key | Does not prevent someone holding a copy of the JWE from resending it if accepted by RS |
| **Encryption at rest** | Data on disk/DB/backups depending on key placement | Does not stop legitimate processes or attackers with decryption access from misusing it |
| **DPoP/mTLS-bound AT** | Token bound to sender key/certificate | Reduces token-only replay if RS validates the proof properly |

### 10.1. TLS is hop-by-hop at termination points

A request:

~~~text
Browser --HTTPS--> CDN/Gateway --mTLS--> BFF --TLS--> API
~~~

Each hop can be TLS-protected, yet **a CDN/Gateway/BFF at TLS termination can read the Bearer token**. JWS does not hide tokens from proxies; JWE can conceal payloads from intermediaries lacking the decryption key, yet **the JWE ciphertext string itself remains a credential** if the API accepts it.

### 10.2. When is JWE worthwhile?

JWE is useful when:

- The JWT payload contains information that must be **hidden from intermediaries** or from a client not authorized to read it;
- Tokens traverse multiple hops with differing trust levels;
- An OIDC/API profile requires encrypted tokens;
- **End-to-end claim confidentiality to the recipient** beyond hop-by-hop TLS is required.

However, evaluate:

- Who holds the private decryption key? If every RS must decrypt, how are keys managed and rotated?
- Do services/observability lose legitimate routing or debugging capabilities?
- Does it noticeably increase header/cookie size and latency?
- If only an opaque token containing a random ID is needed, would introspection be cleaner?
- Is sensitive data genuinely needed inside the token, or can you **omit it from the token altogether**?

**Do not over-encrypt to cover up a flawed authorization design.** Removing unnecessary PII from claims is usually better than encrypting everything and distributing decryption keys widely.

### 10.3. Encrypted storage differs from encrypted token format

A refresh token may be an **opaque string** stored by the application in a database using **AES-GCM encryption at rest**. When sent to the AS, it remains an opaque refresh token—it does not become a JWE. Conversely, a JWE can still be logged improperly and replayed if the API accepts it.

## 11. Signatures, MACs, and origin authentication: who is truly trusted?

A signature alone does not establish legal or system identity. A **trust chain** requires at minimum:

1. The RS has a configured trusted issuer, e.g., `https://auth.example.com`.
2. Public verification keys come from the **trusted issuer's JWKS**, never from arbitrary JWT headers.
3. `kid` and `alg` are validated against the **issuer's key set and algorithm policy**.
4. Signed bytes and signature are verified per JOSE.
5. Claims `iss`, `aud`, `exp`, token type, and policy are validated next.

### 11.1. Key substitution example

An attacker generates their own RSA key pair and signs a JWT containing:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "admin",
  "aud": "orders-api",
  "scope": "orders.delete"
}
~~~

If the RS **fetches the public key from a `jku` injected by the attacker's JWT**, verifies successfully, and then trusts `iss`, the attacker has swapped the **key source**. The signature is mathematically valid, yet **the key belongs to the attacker**, not the AS.

**Lesson:** Successful verification only has meaning when **the public key and issuer are bound by a trust policy independent of unverified input**.

### 11.2. HMAC HS256 and key-confusion attacks

A classic vulnerability occurs when a system expects RS256 (public-key verification) yet allows an attacker to flip the header to HS256 and **uses the RSA public key bytes as the HMAC secret**. Because the public key is non-secret, the attacker can compute the matching MAC. **Never allow algorithm selection from the header**, and never pass the wrong type of key material.

Modern JOSE libraries enforce key-type checks, yet **integration/configuration must still pin allowed algorithms per issuer and token profile**.

### 11.3. `alg=none` and unsecured JWTs

A JWT with `alg=none` provides no signature authentication. If an API requires signed JWT access tokens, it must **reject** unsecured tokens. Never "fall back" to accepting tokens when verification fails due to a JWKS outage or rotation.

### 11.4. A token signed by issuer A has no authority at issuer B

When an RS supports multiple issuers, a token from issuer A may be valid under A's key yet have no rights on resource B. **You must select the right trust domain before trusting claims and scopes.** Never share a single global `kid` map across issuers; `kid` is not guaranteed globally unique.

## 12. JWE trust: who can decrypt, and who can create a JWE?

Suppose an RS publishes its public encryption key. **Any party knowing that key can encrypt plaintext for the RS.** If the RS merely decrypts and grants access based on:

~~~json
{"sub":"admin","scope":"orders.write"}
~~~

then that design **lacks issuer origin authentication**. Encryption does not replace signing; the RS must have **issuer-authenticated claims**, such as an inner JWS signed by the AS or a profile-defined trusted issuance/authentication mechanism.

### 12.1. JWE with `alg=dir`

In `dir` mode, the **CEK is used directly as a symmetric key** shared between sender and recipient by contract. Compact JWE has an **empty encrypted-key segment**, yet content is still encrypted/authenticated via `enc`.

Because both AS and RS know the secret, the RS could also encrypt a message with that shared key; `dir` encryption must not be treated as a signature proving **only the AS** issued the token without another trust boundary.

### 12.2. The JWE protected header is not confidential

The JWE header is Base64url-encoded and readable before decryption; it contains fields like `alg`, `enc`, `kid`, or `cty`. **Never place passwords, bearer secrets, or sensitive PII in protected/unprotected headers** assuming JWE encryption conceals them.

### 12.3. An authentication tag does not prove the issuer

An AEAD tag authenticates that ciphertext/AAD was not altered **under the corresponding encryption key**. With asymmetric encryption to a recipient public key, another sender can still construct valid ciphertext/tags for a plaintext of their choosing. Thus an independent **issuer binding** is required when the plaintext represents access-token claims.

### 12.4. Avoid compression oracles and zip bombs

If a system permits JWE compression (`zip`), compressing sensitive data alongside attacker-controlled plaintext can create **length oracle** risks, and unbounded decompression can cause **resource exhaustion**. Allow compression only under an evaluated profile with strict post-decompression size/depth limits.

### 12.5. JWE algorithm/key confusion

A JWE `alg` specifies key management; `enc` specifies content encryption. The RS must **allowlist both**, enforce key type/strength, validate ECDH curves/parameters, and permit only the proper decryption key. Never blindly try every private key until one decrypts; that behavior can create oracles and key-separation failures.

## 13. Java 17: signing and verifying with RSA-PSS

Example using **Java 17 standard JCA** to illustrate signing/verification with **RSASSA-PSS with SHA-256**. This is **not** a JWS Compact Serializer: it signs raw bytes of an application-constructed message directly.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.MGF1ParameterSpec;
import java.security.spec.PSSParameterSpec;
import java.util.Base64;

public final class SigningVsEncryptionSignatureDemo {
    private static final PSSParameterSpec PSS_SHA256 =
        new PSSParameterSpec(
            "SHA-256", "MGF1", MGF1ParameterSpec.SHA256,
            32, 1
        );

    private SigningVsEncryptionSignatureDemo() {}

    static byte[] sign(byte[] message, PrivateKey issuerPrivate)
            throws Exception {
        Signature signer = Signature.getInstance("RSASSA-PSS");
        signer.setParameter(PSS_SHA256);
        signer.initSign(issuerPrivate);
        signer.update(message);
        return signer.sign();
    }

    static boolean verify(
            byte[] message,
            byte[] signature,
            PublicKey trustedIssuerPublic) throws Exception {
        Signature verifier = Signature.getInstance("RSASSA-PSS");
        verifier.setParameter(PSS_SHA256);
        verifier.initVerify(trustedIssuerPublic);
        verifier.update(message);
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws Exception {
        // Test/demo only: production keys live in KMS/HSM/keystore.
        KeyPairGenerator gen = KeyPairGenerator.getInstance("RSA");
        gen.initialize(3072);
        KeyPair issuerKey = gen.generateKeyPair();

        byte[] message = "scope=orders.read"
            .getBytes(StandardCharsets.UTF_8);
        byte[] signed = sign(message, issuerKey.getPrivate());

        System.out.println("Signature Base64url length: "
            + Base64.getUrlEncoder().withoutPadding()
                .encodeToString(signed).length());
        System.out.println("Correct message: "
            + verify(message, signed, issuerKey.getPublic()));

        byte[] tampered = "scope=orders.write"
            .getBytes(StandardCharsets.UTF_8);
        System.out.println("Modified message: "
            + verify(tampered, signed, issuerKey.getPublic()));
    }
}
~~~

Expected: the original message verifies **`true`**, while the tampered message verifies **`false`**. Both the original and tampered messages **are readable** because **no encryption step exists here**.

### 13.1. Understanding the relationship to `PS256`

JWS `PS256` uses RSA-PSS with SHA-256 and corresponding JOSE rules. The example configures SHA-256, MGF1 SHA-256, and a 32-byte salt to illustrate the scheme. However, **producing a real JWS** requires exact **JWS signing input**, header serialization/Base64url, key trust, `typ`, and JWT validation per RFCs. Use a **JOSE library** rather than assembling bytes manually in production.

### 13.2. Do not distribute the private signing key to RSs

In the snippet, both operations run in one process for learning. **Real architecture:** only the AS/KMS signer holds the private key; RSs verify using the **public key of a trusted issuer**. Never push `issuerKey.getPrivate()` into every microservice's config to "verify quickly."

### 13.3. Signature verification does not require encrypted content

Seeing `message` before verification poses no algorithmic problem; verification's goal is to confirm the message was unaltered and the signature belongs to a trusted key. If the message carries secrets, **apply a separate confidentiality layer**.

## 14. Java 17: encrypting/authenticating with AES-GCM

Example using **AES-256-GCM** to encrypt plaintext and authenticate associated data (AAD). The secret key comes from `KeyGenerator`, and the 12-byte IV comes from `SecureRandom`. This is an **AEAD principle pattern**, not a JWE serializer.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AesGcmExample {
    private static final int IV_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final SecureRandom RANDOM = new SecureRandom();

    public record Encrypted(
        byte[] iv,
        byte[] ciphertextAndTag
    ) {}

    private AesGcmExample() {}

    static Encrypted encrypt(
            SecretKey key,
            byte[] plaintext,
            byte[] aad) throws Exception {
        byte[] iv = new byte[IV_BYTES];
        RANDOM.nextBytes(iv); // Fresh IV for every encryption with the same key.

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.ENCRYPT_MODE,
            key,
            new GCMParameterSpec(TAG_BITS, iv)
        );
        cipher.updateAAD(aad);
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);
        return new Encrypted(iv, ciphertextAndTag);
    }

    static byte[] decrypt(
            SecretKey key,
            Encrypted encrypted,
            byte[] aad) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.DECRYPT_MODE,
            key,
            new GCMParameterSpec(TAG_BITS, encrypted.iv())
        );
        cipher.updateAAD(aad);
        // doFinal throws if tag/ciphertext/AAD is tampered with.
        return cipher.doFinal(encrypted.ciphertextAndTag());
    }

    public static void main(String[] args) throws Exception {
        // Test/demo only; use a key manager in production.
        KeyGenerator keyGen = KeyGenerator.getInstance("AES");
        keyGen.init(256);
        SecretKey key = keyGen.generateKey();

        byte[] plaintext = "User email: user@example.com"
            .getBytes(StandardCharsets.UTF_8);
        byte[] aad = "resource=orders;version=1"
            .getBytes(StandardCharsets.UTF_8);
        Encrypted encrypted = encrypt(key, plaintext, aad);

        byte[] restored = decrypt(key, encrypted, aad);
        System.out.println("Correct plaintext: "
            + Arrays.equals(plaintext, restored));

        byte[] tampered = encrypted.ciphertextAndTag().clone();
        tampered[0] ^= 1;
        try {
            decrypt(key, new Encrypted(encrypted.iv(), tampered), aad);
            throw new AssertionError("Tampering was accepted");
        } catch (AEADBadTagException expected) {
            System.out.println("Ciphertext tampering rejected");
        }
    }
}
~~~

**Expected:** Decrypting with the right key/IV/AAD yields the original plaintext; tampered ciphertext is rejected because **authentication tag verification** fails. Never print plaintext, ciphertext, or keys to logs outside illustrative tests.

### 14.1. IV reuse is a severe vulnerability

**Never reuse the same `(AES-GCM key, nonce/IV)` pair.** Using a randomly generated 96-bit IV fits many systems when **ciphertext volume per key** is tracked within safe bounds; for very high-volume or distributed systems, a security-reviewed nonce-uniqueness/key-rotation strategy is required. **Never use Unix timestamps alone as an IV.**

### 14.2. Why is AAD present without being encrypted?

AAD allows **binding integrity-protected metadata** to ciphertext without keeping that metadata secret. If the decryptor supplies different AAD, tag validation fails. In JWE, the protected header is authenticated as AAD; **that does not turn the protected header into ciphertext**.

### 14.3. AES-GCM is symmetric authenticated encryption, not a JWS issuer signature

Anyone holding the secret AES key can encrypt valid ciphertext/tags, which does not prove the AS alone issued the claims. If multiple services know the AES key, **a single issuer cannot be attributed** solely from the GCM tag. For OAuth access-token claims requiring issuer provenance, use JWS or a clearly defined issuer-authentication profile.

### 14.4. Production libraries/tokens must handle much more

The example above does not handle:

- Key wrapping/KMS/envelope encryption for multiple recipients;
- JWE compact serialization, `alg`/`enc` mapping, and JOSE headers;
- Key rotation/`kid`, key separation, and trust policies;
- System-wide nonce-state accounting;
- Replay protection, token expiry/revocation, or business authorization.

If the goal is **issuing JWTs/JWEs**, use an appropriate JOSE library rather than treating the `Encrypted` Java record as a standard token.

## 15. RSA-OAEP and encryption key wrapping

In **JWE hybrid encryption**, a scheme like `RSA-OAEP-256` can protect the CEK using the **RS's public encryption key**, while AES-GCM encrypts the payload. This is completely different from **RSA-PSS signing**.

A JCA illustration wrapping a **short CEK** with RSA-OAEP and SHA-256:

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.spec.MGF1ParameterSpec;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.OAEPParameterSpec;
import javax.crypto.spec.PSource;

public final class RsaOaepKeyWrapDemo {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator pairGen = KeyPairGenerator.getInstance("RSA");
        pairGen.initialize(3072);
        KeyPair recipient = pairGen.generateKeyPair();

        KeyGenerator aesGen = KeyGenerator.getInstance("AES");
        aesGen.init(256);
        SecretKey cek = aesGen.generateKey();

        OAEPParameterSpec spec = new OAEPParameterSpec(
            "SHA-256",
            "MGF1",
            MGF1ParameterSpec.SHA256,
            PSource.PSpecified.DEFAULT
        );

        Cipher wrapping = Cipher.getInstance("RSA/ECB/OAEPPadding");
        wrapping.init(Cipher.ENCRYPT_MODE, recipient.getPublic(), spec);
        byte[] encryptedCek = wrapping.doFinal(cek.getEncoded());

        Cipher unwrapping = Cipher.getInstance("RSA/ECB/OAEPPadding");
        unwrapping.init(
            Cipher.DECRYPT_MODE, recipient.getPrivate(), spec);
        byte[] restoredCek = unwrapping.doFinal(encryptedCek);

        System.out.println("CEK recovered: "
            + Arrays.equals(cek.getEncoded(), restoredCek));
    }
}
~~~

**Limitations:** This covers only the *key management* part of hybrid encryption; it does not produce AES-GCM ciphertext/tag, build JWE headers, or bind issuer/token context. In production, the private encryption key must be protected in an HSM/keystore, and a JOSE library handles `RSA-OAEP-256` per spec.

### 15.1. Do not treat RSA-OAEP as a digital signature

The bytes from `wrapping.doFinal()` are an **encrypted key**, not a signature. Anyone knowing `recipient.getPublic()` can produce a new encrypted CEK; only the holder of the private decryption key can recover the CEK.

### 15.2. Why not encrypt the entire payload with RSA?

RSA-OAEP restricts plaintext size and is far more expensive than symmetric encryption. Hybrid encryption uses RSA/ECDH to protect a **small session key**, and AES-GCM to protect **larger content**. That is the role of `alg` vs. `enc` in JWE.

## 16. `alg`, `enc`, `kid`, `typ`, `cty`: reading JOSE headers properly

| Header field | Context | Meaning | Pitfall |
| --- | --- | --- | --- |
| **`alg` in JWS** | Signed JWT | Signature/MAC algorithm | Never trust the header value to widen the allowlist |
| **`alg` in JWE** | Encrypted JWT | Key management/CEK agreement | Not a JWS signing `alg` |
| **`enc`** | JWE | Content encryption algorithm | Must be allowlisted alongside `alg` |
| **`kid`** | JWS/JWE | Key identifier to pick a trusted key | Not globally unique; creates no trust by itself |
| **`typ`** | JOSE object | Profile token type, e.g., `at+jwt` | Prevents cross-JWT/token substitution |
| **`cty`** | Nested content | Inner payload type, e.g., `JWT` | Does not replace verifying the inner JWS |
| **`crit`** | JOSE header | Critical extensions that must be understood/handled | Never ignore unknown extensions and proceed |
| **`jku`/`x5u`** | Header metadata | URLs pointing to key/certificate | Never fetch arbitrary URLs from an unverified token |
| **`zip`** | JWE | Compression option | Carries oracle/DoS risks if used unchecked |

**General prevention rule:** Each token profile has an independent **issuer, recipient/resource, allowed `alg`/`enc`, key set, token type, and claims policy**. Never use a "single generic JWT parser" that guesses token type from payload fields after already trusting permissions.

### 16.1. Cross-JWT confusion: valid signature, wrong purpose

A system has:

- **ID token**: `aud=oidc-client-id`, result of user authentication;
- **Access token**: `aud=orders-api`, `scope=orders.read`;
- **JWT client assertion**: `iss=sub=client_id`, `aud=token-endpoint`;
- **DPoP proof JWT**: `htm`, `htu`, `jti`, `ath`, and public key;
- **Refresh token**: never used at an RS as an access token.

If an API only verifies "signature belongs to AS" and grants access, it could mistakenly accept an **ID token as an access token** or a JWT assertion as a resource credential. Perform **explicit type checks** per profile (e.g., RFC 9068 and RFC 8725) and validate the exact audience.

### 16.2. Algorithm allowlist is a trust configuration

If issuer A uses `RS256` for access tokens, the RS must not automatically accept `HS256`, `ES256`, or `none` when a token arrives with another header. During RSA key rotation, swap **keys within the allowed algorithm set** rather than enabling every algorithm supported by the library.

### 16.3. Key use and key operations must match purpose

JWK metadata `use=sig` or `use=enc`, `key_ops`, and key type are policy signals; validate them against a trusted registry. A public encryption key registered for JWE **must not be selected to verify a JWS** merely because `kid` matches.

## 17. Choosing signing vs. encryption by data and threat model

| Need | Mechanism typically required | Why |
| --- | --- | --- |
| RS verifies JWT issued by AS, payload contains no secrets | JWS + TLS | Origin/integrity verification and secure transport |
| Hide claims from intermediaries while RS still needs issuer signature | Nested JWS inside JWE + TLS | End-to-end confidentiality to recipient plus inner signature verification |
| Store refresh tokens in database | Encryption at rest / secret management + TTL/revocation | Token is a sensitive credential; does not implicitly require JWE |
| Client sends access token over the network | HTTPS + token storage protection | Prevents wire eavesdropping; signing alone is insufficient |
| Token copied from logs | Redaction, revocation, TTL, sender constraint | Signing/encrypting payload does not stop replay |
| Protect PII not needed by client | Minimize claims or opaque AT + AS lookup | Data minimization beats "encrypt everything" |
| Non-repudiation/auditing on business records | Digital signature + PKI/identity/audit per requirements | Cannot be inferred from shared-key HMAC |
| Authenticate messages between two services sharing a secret | HMAC/AEAD per protocol | Meaningful only when secret/key domain is controlled |

### 17.1. Do not encrypt "to prevent scope escalation"

When a JWS token's signature and claims are verified properly, an attacker **cannot alter the scope while preserving a valid signature**. Adding encryption generally **does not add a new anti-tampering property against scope modification**, though it can hide scopes/claims from unauthorized readers. **Unauthorized scope escalation** typically stems from token-validation bugs, key confusion, or authorization flaws—not missing JWE.

### 17.2. Do not sign "to hide email"

Email in a JWS payload is readable; if it should not be exposed, **omit email from the token**, use an opaque token, or encrypt specifically for the intended recipient per policy. Keeping PII in long-lived JWTs also amplifies risk if tokens are copied or logged.

### 17.3. Evaluating performance and operations

Asymmetric signing/verification, RSA/ECDH decryption, and symmetric AES-GCM differ in cost. Yet **never pick HS256 solely because it is faster than RS256** if doing so forces distributing the signing secret to every microservice. Key distribution/trust, blast radius, and security requirements outweigh isolated micro-benchmarks.

## 18. Key management: where keys live matters more than algorithm names

A very strong signature becomes worthless if the private signing key is copied out of a container image or committed to a Git repository. Likewise, JWE cannot protect payloads if the private decryption key is scattered across every component.

| Key/credential | Appropriate storage | Permissions to restrict | Exposure risk |
| --- | --- | --- | --- |
| Issuer private JWS signing key | KMS/HSM/keystore with ACLs and audit | **Sign**, rotate, disable | Attacker can mint JWTs with valid signatures |
| Public JWS verification key | Trusted issuer JWKS | Only used to **verify** per issuer/`alg` | Public key is not secret; **key-trust injection** is the danger |
| RS private JWE decryption key | Protected KMS/HSM/keystore at recipient | **Decrypt/unwrap**, rotate | Past and future ciphertext claims can be decrypted |
| Recipient public JWE encryption key | Trusted registry/JWKS | Encrypt/wrap for the right recipient | Public is not secret; avoid key substitution |
| AES-GCM CEK | Session memory, wrapped/managed key material | Encrypt/decrypt associated content | Attacker can decrypt and forge ciphertext/tags |
| HS256/HMAC secret | Secret manager for narrow trust domain | Generate/verify MAC per policy | Any holder can forge MACs |
| DPoP client private key | Client-side secure keystore when available | Sign proofs matching request | Exposed token + key enables replay |
| mTLS private key | Certificate/PKI manager | TLS client authentication | Impersonates sender while cert remains trusted |

### 18.1. Never expose private signing keys via JWKS

A JWKS used by Resource Servers should contain only **public verification keys** and related metadata; never publish `d`, `p`, `q`, or private RSA/EC parameters to the Internet. Audit JWKS publishing pipelines to ensure private JWKs are never exposed on public endpoints.

### 18.2. Encryption keys are not signing keys

Even within the same tenant, separate key IDs and key purposes:

~~~text
issuer-2026-11-sign-rs256   -> private sign at AS, public verify at RS
orders-2026-11-enc-oaep   -> public encrypt at AS, private decrypt at RS
storage-2026-11-aes-gcm   -> key in KMS/storage envelope
~~~

Key names are illustrative. **Never take a public JWS verification key and reuse it as an encryption key merely because `kid` matches**, or let a private JWE key sign tokens. Every key operation must stay within its designed trust boundary.

### 18.3. What is the impact of signing-key rotation?

~~~text
Time T1: JWT A signed with kid=issuer-old
Time T2: AS begins signing JWT B with kid=issuer-new
Time T3: RS trusts both old/new during controlled overlap
Time T4: After expiry/token policy, RS stops trusting old
~~~

**Rotating a signing key does not invalidate old JWTs** while RSs still trust the old key. If the old private key is compromised, execute **emergency trust withdrawal/denylist/cutover** and monitor JWKS caching. Never assume deleting a key from JWKS immediately invalidates tokens across every RS.

### 18.4. What is the impact of encryption-key rotation?

If an RS rotates its private decryption key and deletes the old key **before previously issued JWEs expire**, it will fail to decrypt old JWEs unless re-encryption/versioning exists. Encryption-key rotation requires:

1. Registering the new public encryption key with the AS;
2. Encrypting new tokens with the new key once the recipient is ready;
3. Retaining the ability to decrypt old tokens during an overlap window per TTL/security policy;
4. Retiring the old key cleanly, especially on compromise;
5. Disallowing "fallback decryption with any private key found" bypassing recipient/key policies.

### 18.5. Key compromise does not mean the user revoked grants

If a **signing key leaks**, an attacker can forge tokens outside the AS. If a **decryption key leaks**, an attacker can read ciphertext though not necessarily forge an issuer signature. If an **HMAC secret leaks**, an attacker can forge token MACs within the trust domain. Responses differ: revoke signing trust/rotate, replace encryption keys/re-encrypt as needed, or replace the shared MAC secret and audit issued tokens.

## 19. Spring Security: verifying signed JWT access tokens

With **Spring Boot 3 / Spring Security 6**, a Resource Server can verify signed JWT access tokens against a trusted issuer/JWKS. Example config (exact values depend on the AS):

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.com
~~~

This declares the issuer source. **Not every business validation comes out of the box**: you must validate audience, token type/profile, scope/authority mapping, tenant, and object authorization per API policy.

### 19.1. Example JWT decoder configuration with audience validation

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

final class OrdersAudienceValidator
        implements OAuth2TokenValidator<Jwt> {
    private static final String ORDERS_AUDIENCE =
        "https://api.example.com/orders";

    @Override
    public OAuth2TokenValidatorResult validate(Jwt jwt) {
        List<String> audience = jwt.getAudience();
        if (audience != null && audience.contains(ORDERS_AUDIENCE)) {
            return OAuth2TokenValidatorResult.success();
        }
        return OAuth2TokenValidatorResult.failure(
            new OAuth2Error("invalid_token", "Wrong audience", null));
    }
}

@Configuration
public class OrdersJwtSecurityConfiguration {
    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri("https://auth.example.com/oauth2/jwks")
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(
                    "https://auth.example.com"),
                new OrdersAudienceValidator()
            )
        );
        return decoder;
    }
}
~~~

This code intentionally **restricts the allowed signing algorithm** and checks **issuer/audience**. If the AS uses PS256/ES256 instead of RS256, update the configuration strictly per **issuer policy**; do not accept all algorithms simply because the library supports them.

**Additions needed per profile:** `typ=at+jwt` header (RFC 9068), proper principal/grant type, `scope`, `exp`/`nbf`, tenant/ownership, and revocation. The JWKS URL must come from **trusted issuer configuration**, never from an unverified token header.

### 19.2. Route-level API authorization is still required

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersRoutesSecurity {
    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .build();
    }
}
~~~

**`SCOPE_orders.read`** is the default authority mapping used by Spring Security when token responses/claims conform, though mapping may require configuration per AS. Never use display text like "View orders" in place of technical authorities. Every endpoint must also verify permissions **on the exact target data object**.

### 19.3. Spring Resource Server does not automatically decrypt JWEs

A standard **JWT decoder** intended for signed JWS JWTs **must not be assumed to support Compact JWE**. If the issuer sends an **encrypted JWT**, you need a **trusted JOSE decryption** layer and **inner signature/type/claims verification** per profile, integrating a dedicated decoder/validator and testing library behavior. Never "Base64url-decode JWE" like a JWS or skip tag verification.

### 19.4. Offline signed JWTs and revocation

A Spring JWT decoder can verify signatures/issuer/expiry offline via JWKS; if an admin just revoked a user/session/grant, old JWTs can still pass unless the RS checks a **denylist, session/grant version, introspection, or online policy**. This is a statefulness issue, not a missing encryption algorithm.

## 20. Pitfalls where cryptography is misused

### 20.1. "A 3-part JWT looks unreadable, so it must be encrypted"

**False.** Compact JWS contains Base64url headers/payloads; they can be decoded without any key. Signatures may be valid while the payload is completely unencrypted.

### 20.2. "Adding a signature hides email/password inside the token"

**False.** Signatures protect integrity and origin authentication, not confidentiality. Never put passwords/secrets in claims; minimize PII or use JWE/opaque tokens when truly necessary.

### 20.3. "JWE decrypted, so the AS definitely issued it"

**False when using recipient public-key encryption alone.** Anyone with the public key can craft encrypted content. You must check issuer-authenticated proof, such as an inner JWS signature under the issuer's key.

### 20.4. "After AES-GCM encryption, checking the tag is optional"

**False.** Without verifying the authentication tag, plaintext cannot be trusted. Modified ciphertext/AAD must cause decryption to fail.

### 20.5. "Same AES key and nonce is fine because payloads differ"

**Critically false.** AES-GCM key/nonce reuse can destroy security; a nonce uniqueness strategy is mandatory.

### 20.6. "An HMAC secret can be public like an RSA verification key"

**False.** If an HS256 secret leaks to an attacker, they can forge MACs/tokens. A public JWS verification key does not grant signing capability under the issuer's private key.

### 20.7. "RSA signing is private-key encryption"

**False.** Digital signature schemes (RSASSA-PSS/RS256) and encryption schemes (RSA-OAEP) have distinct goals, APIs, padding, and security properties.

### 20.8. "`kid` in the JWT determines which public key is trusted"

**False.** The key must belong to the **verified issuer's trust registry** with an allowed algorithm/profile; a header cannot grant access to an attacker's JWKS.

### 20.9. "Whatever `alg` appears, the library should support it"

**False.** Algorithms are governed by policy per issuer/token type, never by an attacker-controlled header. Reject `none` and cross-algorithm confusion.

### 20.10. "A valid JWT signature grants access to Orders API"

**False.** The token could target Payments API, lack `scope`, belong to a revoked session, or fail tenant/object authorization.

### 20.11. "Encrypting tokens via JWE stops attackers from reusing stolen tokens"

**False.** If a JWE is still accepted as a Bearer credential, anyone holding the ciphertext can replay the token string. Use TLS/redaction, TTL/revocation, and sender constraints when risk demands.

### 20.12. "We have TLS, so JWS/JWE are redundant"

**Not always true.** TLS protects point-to-point connections; JWS protects token integrity across multiple hops and proves issuer origin. JWE can hide claims from intermediaries. Combining them depends on trust boundaries.

### 20.13. "`alg=dir` means no encryption"

**False.** In JWE, `dir` means the CEK is a directly used symmetric key; the payload is still encrypted under `enc`, and the encrypted-key segment is empty.

### 20.14. "Just encrypt with AES-CBC; hashing ciphertext prevents tampering"

**False** when using an unkeyed hash and unauthenticated mode. Prefer AEAD or evaluated constructions rather than inventing encrypt-then-checksum.

### 20.15. "Rotating the signing key revokes all old tokens immediately"

**False.** RSs may still cache the old public key. Signing-key rotation, revocation, and JWKS trust updates require separate runbooks.

### 20.16. "Because JWE payload is hidden, we can skip JWT type checks"

**False.** A JWE can contain an ID token, access token, assertion, or arbitrary data. After decrypting, still validate token type, issuer, audience/expiry/scope.

### 20.17. "If the DPoP proof signature is valid, we can skip verifying the access token"

**False.** A DPoP proof checks sender/HTTP request binding, not access token validation, grant, scope/tenant, or revocation.

## 21. Token substitution example between OAuth 2.0 and OIDC

Suppose an OP issues a **JWS ID token**:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "reports-web",
  "exp": 1800000900
}
~~~

If the Orders API only runs:

~~~text
verifySignature(token, issuerPublicKey) == true
~~~

then the ID token passes signature verification. Yet **an ID token is not an access token for Orders API**, and `aud=reports-web` does not match `aud=orders-api`.

**Proper checks required:**

~~~text
1. Valid JWT signature and algorithm policy.
2. Exact issuer.
3. Token type/profile allowed for the API.
4. Audience is Orders API.
5. exp/nbf/clock policy.
6. Access token carries required scope.
7. User/service principal has tenant/object permissions.
8. Revocation/sender binding per policy.
~~~

**No "token decryption" step fixes this type-confusion bug.** The issue is token validation and authorization, not confidentiality.

## 22. Anti-replay: signing and encryption are not enough

A signed Bearer token:

~~~http
GET /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <valid-signed-jwt>
~~~

can be sent **validly** multiple times. If an attacker grabs the token string from logs or device memory, they can resend **those exact bytes** until expiry or revocation. If the token is a JWE, the attacker can likewise send the **exact JWE compact ciphertext string** without knowing the payload.

### 22.1. Multi-layered defenses

- **HTTPS/TLS:** prevent wire capture across hops.
- **Storage protection:** avoid XSS, log leakage, inappropriate local storage, and secrets in URLs.
- **Short-lived access tokens:** shrink the theft window.
- **Refresh token rotation/sender constraint:** detect reuse of rotated refresh tokens or constrain the caller.
- **DPoP/mTLS-bound access tokens:** require matching sender proof/certificate at the RS.
- **Revocation/denylist/introspection:** block tokens after compromise within SLA.
- **Authorization checks:** scope, audience, tenant, and owner on every request.
- **Telemetry:** detect anomalous patterns without logging plaintext tokens.

### 22.2. Distinguish access token `jti` from DPoP proof `jti`

`jti` in a JWT access token typically aids token identification/denylisting; **it does not make an access token a one-time credential**. `jti` in a DPoP proof must be checked against replay within a window per RFC 9449. **Two different semantics**, despite sharing the claim name.

### 22.3. Refresh token reuse cannot be solved by "signing the refresh token"

When an old rotated refresh token is replayed, the AS must detect **reuse** and enforce family/revocation policy. Whether a refresh token is signed or encrypted, the AS still needs **rotation/consumption state** to decide which token remains eligible to exchange for new tokens.

## 23. Practical scenarios: sign, encrypt, or both?

**Scenario A — Orders API receives a signed JWT with `scope=orders.read`.**

The Resource Server verifies the RS256 signature with the issuer's public key; claims contain no sensitive PII, and tokens travel only over HTTPS.

**Assessment:** JWS + TLS can fit if it meets the threat model. The RS still validates issuer/audience/expiry/scope/tenant; JWE is not mandatory for token validity.

**Scenario B — A JWT embeds email, shipping address, and purchase history.**

The application passes the token through multiple monitoring tools or stores it in easily extractable locations.

**Assessment:** JWS **does not hide claims**. Prefer **minimizing claims** or an opaque token; consider JWE only when end-to-end confidentiality to the exact recipient is needed. Avoid putting unnecessary data into tokens in the first place.

**Scenario C — API Base64url-decodes and trusts `role=admin`.**

An attacker crafts `header.payload.signature` with `role=admin` without a valid issuer signature.

**Assessment:** Decoding is not verification. The RS must verify signature/key/issuer and exact token profile before reading claims as authority.

**Scenario D — API verifies valid JWS yet skips audience check.**

A token issued by the AS for Payments API is also accepted by Orders API because `iss` and signature match.

**Assessment:** **Token substitution / cross-resource** vulnerability. Signing does not replace `aud` validation.

**Scenario E — RS decrypts an attacker-crafted JWE.**

An attacker uses the RS's public encryption key to craft a JWE containing `sub=admin`, `scope=orders.delete`. The RS decrypts successfully and trusts the plaintext.

**Assessment:** JWE confidentiality/integrity does not authenticate the issuer. You need an inner signed JWT / issuer authentication per profile plus authorization.

**Scenario F — Two services share an HS256 secret.**

Service A only needs to verify, yet holds the shared MAC secret and can mint JWTs impersonating issuer B.

**Assessment:** Over-expanded trust boundary. Consider asymmetric signing so RSs hold only public verification keys; if HS256 is used, restrict the secret domain and privileges.

**Scenario G — An attacker flips one byte in JWE ciphertext.**

The RS runs AES-GCM decryption, catches `AEADBadTagException`, and still processes partial plaintext.

**Assessment:** Ignoring the tag is a severe flaw. Decryption failure must reject the entire message with zero processing of partial plaintext.

**Scenario H — AES-GCM nonce reused after restart.**

A service uses a counter IV that resets to 0 on restart with a long-lived key.

**Assessment:** Nonce reuse under the same key can destroy confidentiality/integrity. Design nonce uniqueness across restarts and multi-instance deployments, or manage key lifecycles appropriately; never use an unpersisted volatile counter.

**Scenario I — A signing key leaks in a container image.**

An attacker extracts the private key and issues JWTs with valid signatures until RSs stop trusting the key.

**Assessment:** This is an **issuer signing-key compromise**, far worse than a single leaked access token. Distrust/rotate the key, audit tokens, and manage propagation; do not just tweak JWT claims.

**Scenario J — A JWE decryption key leaks.**

An attacker holds copies of previously saved encrypted tokens.

**Assessment:** Payloads encrypted under the leaked key may lose confidentiality. Rotate/revoke the decryption key and assess **backward exposure**; rotating keys does not erase ciphertext copies the attacker already holds.

**Scenario K — Browser sends an ID token to an API.**

The ID token has a valid OP signature, yet `aud=browser-client`.

**Assessment:** The RS must reject due to **wrong token purpose and audience**; neither signing nor encryption overrides OAuth requirements.

**Scenario L — JWE access token copied from logs.**

An attacker cannot read the claims yet can replay the raw JWE string as a Bearer token.

**Assessment:** Claim confidentiality does not prevent replay. Redact logs, shorten token TTLs, revoke, and add sender constraints where appropriate.

**Scenario M — JWKS endpoint fetched from `jku` in an unverified JWT.**

An attacker signs a JWT with their own key and points `jku` to the attacker's JWKS.

**Assessment:** Key-trust injection/SSRF; the RS must accept public keys only from a **preconfigured trusted** issuer registry/JWKS.

**Scenario N — JWE and JWS reuse the same RSA key pair.**

AS and RS share access to a private key to both sign and decrypt.

**Assessment:** Key separation is violated by design, widening blast radius. Separate issuer signing keys from recipient decryption keys; never give an RS a private signing key.

**Scenario O — Treating `alg` and `kid` alone as sufficient admission.**

A token lacking valid `aud`, `exp`, or scope is granted access because the library reported a valid signature.

**Assessment:** JOSE verification and OAuth resource authorization are **two independent layers**; validate claims/profile and resource permissions.

**Scenario P — AS rotates signing key while RS caches JWKS too long.**

The RS continues trusting an old key already revoked due to compromise.

**Assessment:** Rotation does not automatically invalidate tokens; implement JWKS cache policies, emergency trust withdrawal, revocation, and stale-RS isolation.

## 24. A decision workflow before choosing JWS or JWE

When designing a new token, ask these questions in sequence:

~~~mermaid
flowchart TD
    A["Who is the token for? Identify issuer, client, RS"] --> B{"Does RS need issuer authentication?\nNeed claim integrity?"}
    B -->|Yes| C["JWS/issuer authentication per profile"]
    B -->|No| D["Revisit trust model and use case"]
    C --> E{"Are there claims that must stay\nconfidential beyond TLS hops?"}
    E -->|No| F["Signed JWT + TLS or opaque token"]
    E -->|Yes| G["Minimize claims first;\nif needed, nested JWS → JWE"]
    F --> H["Validate type, iss, aud,\ntime, scope, and resource rights"]
    G --> H
    H --> I{"Concerned about theft/replay/revocation?"}
    I -->|Yes| J["Storage, TTL, DPoP/mTLS,\nrefresh rotation, revoke/introspect"]
    I -->|No| K["Monitoring and risk review"]
~~~

**Note:** The "No issuer signature needed" branch does not mean "encryption alone suffices" for every token type. An opaque access token introspected by an RS relies on **AS state lookup** rather than a public-key signature; that is a different trust model and must be defined explicitly.

### 24.1. Specific questions for multi-recipient systems

- Can the client read the token, or is it solely for the RS?
- If only one RS may read it, where is that RS's **public encryption key** registered?
- If there are two distinct RSs, does the profile favor single-recipient compact JWEs or multi-recipient JWE JSON Serialization?
- How does the AS enforce resource/audience authorization when tokens are encrypted?
- Must recipient keys be rotated and tokens reissued if one RS is compromised?
- Who is permitted to read JWT contents during troubleshooting? Are support workflows free of secret leakage?

### 24.2. Specific questions for high-risk APIs

A refund transaction may require a **signed access token, encrypted storage, step-up authentication, and online authorization**. JWE does not address a user losing a role, and JWS does not track revocation. **Assess layered defenses rather than escalating cryptographic algorithms to substitute for authorization.**

## 25. Multi-layered testing for signing and encryption

| Test case | Expected |
| --- | --- |
| JWS JWT signed by right issuer, unaltered payload | Signature verifies successfully |
| Change only `scope=orders.read` to `orders.write` | Signature verification fails |
| Change only `alg` from RS256 to HS256 | Rejected on algorithm/key mismatch |
| JWS `alg=none` | Reject unsigned AT |
| JWS signed with attacker private key | Rejected because public key is not from trusted issuer |
| JWT `jku` pointing to attacker URL | Never fetch arbitrary JWKS or trust key |
| Token claims issuer A, key/claims from issuer B | Rejected cross-issuer |
| Duplicate `kid` across two issuers | Does not pick key from wrong trust domain |
| JWS missing `exp` when profile requires it | Rejected |
| JWS valid signature but wrong `aud` | RS rejects |
| ID token JWS calling Orders API | RS rejects wrong purpose/audience |
| DPoP proof JWS sent as access token | RS rejects cross-token type |
| JWS payload contains sensitive PII | Security review requires claim minimization/proper JWE |
| Compact JWT is Base64url-decodable | Never treat decoding as verification/confidentiality |
| HS256 secret exposed to untrusted RS | Threat model flags token forgery risk |
| RSA-PSS signature on matching message | JCA verifies `true` |
| RSA-PSS signature on modified message | JCA verifies `false` |
| RSA private key passed to `Cipher` instead of `Signature` | API usage test fails |
| AES-GCM encrypt/decrypt with right key/IV/AAD | Returns original plaintext |
| AES-GCM ciphertext flipped by one bit | Tag verification rejects |
| AES-GCM tag altered | Tag verification rejects |
| AES-GCM different AAD | Tag verification rejects |
| AES-GCM wrong key | Tag verification rejects |
| AES-GCM IV reused under same key | Crypto/security test fails per nonce policy |
| Valid JWE `alg=RSA-OAEP-256`, `enc=A256GCM` | Recipient decrypts per trusted profile |
| JWE wrong `enc` or algorithm outside allowlist | Rejected |
| JWE encrypted by attacker to RS public key | Not treated as an issuer-authenticated token |
| JWE protected header holds sensitive data | Privacy/security review fails |
| JWE `alg=dir` with empty encrypted-key segment | Parser handles per profile without falsely assuming malformed |
| JWE tampered ciphertext/tag/IV/AAD | Decryption/verification fails |
| JWE `zip` payload expands excessively on decompression | Size limit enforced; rejected |
| Nested JWT sign then encrypt | RS decrypts **and** verifies inner JWS |
| Nested JWT decrypts cleanly, invalid inner signature | RS rejects |
| Nested JWT wrong inner `aud` | RS rejects |
| Nested JWT wrong `cty`/token profile | Rejected per allowed nesting policy |
| RS private encryption key leaked | Incident key rotation/exposure handling tested |
| AS signing key leaked | Key distrust + JWKS cache invalidation tested |
| Token sent over plaintext HTTP without TLS | Security test fails |
| JWE token copied and replayed as Bearer | Test shows encryption does not prevent replay |
| DPoP-bound token missing valid proof | RS rejects |
| Old refresh token replayed after rotation | AS enforces reuse/token-family policy |
| Revoked token while signed JWT still unexpired | RS enforces within real revocation SLA |
| Spring decoder checks signature only, skips audience | Integration test fails |
| Valid scope, wrong tenant/owner | API denies object-level authorization |
| Raw token/private key appears in logs | Security review fails |

### 25.1. Unit tests for JCA snippets

**Signature unit tests:**

1. Sign a message with the issuer's private signing key.
2. Verify with the matching public key → `true`.
3. Verify with an unrelated public key → `false`.
4. Flip one byte in message or signature → `false`.
5. Assert the signature **does not conceal the plaintext**.

**AES-GCM unit tests:**

1. Generate a CEK and random IV per policy.
2. Encrypt then decrypt with matching key/IV/AAD → plaintext equals original.
3. Alter AAD/ciphertext/tag → plaintext is never returned.
4. Simulate IV collision/restart to confirm the nonce allocator enforces no-reuse policy.
5. Verify ciphertext/CEK are never written to logs.

### 25.2. Integration tests with AS and RS

1. AS issues a signed JWS access token with a registered private key.
2. RS selects the public key from **trusted issuer JWKS** and verifies the exact `alg`.
3. Call API with matching/mismatched audience, token type, scope, and tenant.
4. Rotate signing keys; test cache and overlap.
5. If AS issues JWEs, RS decrypts with the proper decryption key and verifies inner signature/claims.
6. Test self-signed attacker JWTs, fake `jku`, HS/RS confusion, and `alg=none`.
7. Test token theft/replay and revocation via TTL/denylists/introspection.

**Never use production private keys or tokens in test fixtures.** Isolate test key material; never print private JWKs or encrypted private-key passphrases to CI logs.

## 26. Production checklist: Signing vs. encryption

1. **Identify the security property:** integrity/origin vs. confidentiality vs. freshness/authorization; never say "encrypted" to mean Base64url.
2. **Know the token format:** 3-part JWS, 5-part compact JWE; understand valid empty encrypted-key segments in certain modes.
3. **Establish a trusted issuer:** public verification keys from trusted JWKS/registry, never accepting arbitrary token `jku`/`jwk`.
4. **Pin algorithms per profile:** JWS `alg`, JWE `alg`+`enc`, matching key type/size, and token purpose.
5. **Reject unsecured JWTs:** `alg=none` is invalid under signed access-token policy.
6. **Prevent HS/RS confusion:** never pass RSA public key bytes as an HMAC secret; separate public verification from signing authority.
7. **Never share private signing keys with RSs:** only the issuer/KMS signer signs; RSs verify with public keys.
8. **Separate signing and encryption keys:** independent `key_ops`, `use`, IDs, registries, and rotations.
9. **JWE uses authenticated encryption:** validate GCM tags, bind AAD, enforce nonce uniqueness, limits, and secure key management.
10. **Nested JWTs when both are needed:** sign then encrypt per profile; decrypt then verify inner signature and claims.
11. **Do not roll your own JOSE:** use a maintained library; review serialization, algorithms, `crit`, `zip`, and size limits.
12. **No secrets in JWT claims:** minimize PII; never embed passwords, private keys, recovery tokens, or unneeded data.
13. **TLS on every hop:** certificate/hostname verification, verify proxy termination, never treat TLS as replacing all token protections.
14. **Protect storage:** secret manager/KMS/HSM/OS keystore, access control, TTL, backups, rotation, log redaction.
15. **Have key-rotation runbooks:** signing-key trust/JWKS caching differs from JWE decryption-key overlap.
16. **Separate access/ID/refresh/proof:** enforce token type/profile, issuer, audience, expiry, `scope`, and principal type.
17. **RS enforces authorization:** tenant, ownership, entitlements, and business rules; signature/decryption success is not admission.
18. **Have a revocation policy:** JWT signing does not reflect revocation automatically; pick short TTLs, denylists/introspection/session versions per SLA.
19. **Anti-replay:** DPoP/mTLS binding where appropriate, refresh token rotation, telemetry; do not treat access-token `jti` as one-time by default.
20. **Test real failures:** tampering, key substitution, tag failure, invalid audience/type, missing claims, key compromise, and outages.
21. **Never fail open:** decrypt/verify/signature/JWKS/introspection errors must reject per contract, never degrade to anonymous success.
22. **Accurate developer terminology:** "signed" ≠ "encrypted" ≠ "authorized"; protect secrets even when tokens are encrypted.

## 27. Self-check questions and analysis exercises

**Q1.** A `RS256` JWS JWT has an email in its payload. Can a recipient lacking the private signing key read the email?

**Answer:** Yes, if they hold the token: the Base64url payload can be decoded. They cannot **forge the issuer's signature** without the private key (assuming sound crypto/trust), yet signing does not hide the email.

**Q2.** If an attacker builds a JWE using the Orders API's public encryption key, does the Orders API know the token came from the AS?

**Answer:** Not from decryption alone. Issuer-authenticated claims (e.g., inner JWS signature) and proper OAuth token validation per profile are required.

**Q3.** A properly issued signed JWT expires in 30 minutes, and the user revokes it at minute 5. Does an offline RS checking only signature/`exp` learn of the revocation immediately?

**Answer:** No. You need a denylist, session/grant state, introspection/events, or waiting until `exp`, per SLA.

**Q4.** In JWE `alg=RSA-OAEP-256`, `enc=A256GCM`, which algorithm protects the CEK and which encrypts the payload?

**Answer:** `RSA-OAEP-256` protects the CEK under the key-management scheme; `A256GCM` encrypts and authenticates the payload.

**Q5.** A server uses the same AES-GCM key and IV for two messages. If tags are still produced, is this safe?

**Answer:** No. Reusing a `(key, nonce)` pair in GCM is a critical flaw that can break confidentiality/integrity; the tag cannot rescue broken nonce handling.

**Q6.** An RS verifies a validly signed ID token from the OP. May it accept it as an access token?

**Answer:** No. An ID token is for the OIDC client; profiles/types/audiences must be separated, and the RS accepts only access tokens matching the resource and permissions.

**Q7.** Does a DPoP-bound JWT still need issuer signature verification?

**Answer:** Yes. Sender proof does not replace signature/issuer/audience/expiry/scope validation of the access token; you must verify both the access token and the DPoP proof, key binding, and HTTP request binding.

**Q8.** Can replay of a Bearer JWE be stopped simply by encrypting the payload more strongly?

**Answer:** No. An attacker does not need to decrypt to replay the exact credential string. Protect the token, bound lifetimes, revoke, or sender-constrain per the threat model.

## 28. References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims, signed/encrypted JWTs, and nested JWTs.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signing/MAC, protected header, signature verification, compact serialization.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): key management, content encryption, IV/tag, protected header, and nested payloads.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS and key metadata.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JWS/JWE algorithms, `alg`, `enc`, RSA-OAEP, and AES-GCM.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm allowlisting, cryptographic validation, and cross-JWT confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token type/issuer/audience/claims validation.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): client/AS/RS roles, access and refresh token lifecycles.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): sender-constrained tokens, token theft/replay, and OAuth hardening.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credentials and transport security.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque/reference token status and caller authentication.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint and limiting access token validity.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof JWT and sender binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication and certificate-bound access tokens.
- [RFC 8037 — CFRG Elliptic Curve Algorithms for JOSE](https://www.rfc-editor.org/rfc/rfc8037): EdDSA in JOSE per corresponding profile.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): signed/encrypted ID tokens, issuer/audience/nonce, and OIDC authentication.
- [NIST SP 800-38D — GCM and GMAC](https://csrc.nist.gov/pubs/sp/800/38/d/final): authenticated encryption GCM and nonce requirements.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT decoder, JWK retrieval, and validators.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): token validity differs from object permissions.

**Remember:** **Signing and encryption cannot substitute for each other.** **JWS** signs/MACs to verify **integrity and proof from a trusted key**, yet claims are normally **readable**. **JWE** encrypts to keep the **payload confidential** to a recipient holding the decryption key, along with AEAD integrity protection, yet **successful decryption does not implicitly prove the issuer or OAuth permissions**. When both are required, use a **signed JWT inside an encrypted JWE** profile; always separate signing/decryption keys, validate `alg`/`enc`/`kid` per trust policy, and protect keys and tokens. Finally, the Resource Server must still verify **issuer, audience, token type, expiration, scope, tenant, resource permissions**, as well as revocation and anti-replay per system requirements.
