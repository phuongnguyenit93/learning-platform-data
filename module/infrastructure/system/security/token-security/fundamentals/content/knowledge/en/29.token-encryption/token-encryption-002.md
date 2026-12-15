# JWS and JWE Conceptually

## 1. Opening Scenario: Does a "Signed" Token Keep Data Secret?

An engineering team is building authentication for an order management application. The OpenID Provider (OP) issues a JWT access token in the form of a long string:

```text
eyJhbGciOiJSUzI1NiIsImtpZCI6ImtleS0xIn0
.
eyJpc3MiOiJodHRwczovL2F1dGguZXhhbXBsZS5jb20iLCJzdWIiOiJ1c2VyLTEyMyJ9
.
<signature>
```

These three segments illustrate the structure only, **not a valid JWT token to use**.

One engineer says: "We signed the JWT with RSA, so the email, user groups, and customer info inside the token are encrypted; users cannot read them." This statement is **false**.

In the **JWS (JSON Web Signature)** structure, the payload is typically **Base64url-encoded, not encrypted**. Anyone holding the token can decode and read the payload, though they cannot modify it and still pass signature verification if the algorithm/key are implemented properly.

Another engineer suggests: "Switch to JWE for encryption so we don't have to worry about verifying who issued the token." This statement is also **insufficient**. **JWE (JSON Web Encryption)** protects the confidentiality and integrity of encrypted data, but depending on key management, it **does not inherently prove who authored the content**. For instance, under encryption using the **recipient's public key**, anyone who knows that public key can construct a JWE addressed to the recipient. Therefore, JWE suffices as a trusted assertion only if **the issuing source is already bound by cryptographic/protocol design**, or the inner content carries a verified signature.

> **Core point:** **JWS answers "was the content modified and is the signature valid under a trusted key?"**, whereas **JWE answers "is the content kept confidential from parties without the key and protected against modification in transit?"**. In a security token, you also need **issuer, audience, expiry, scope, token type, grant/session state**, and protocol context; JWS/JWE do not replace those checks.

The lesson **"JWS and JWE Conceptually"** belongs to the **Token encryption** chapter of module `SECURITY_TOKEN_SECURITY_FUNDAMENTALS`. The module focuses on security token trust models/lifecycles, distinguishing JWT from opaque tokens, access tokens from refresh tokens, issuance, claims, scope, audience, OAuth 2.0/OpenID Connect, and preventing token theft/replay.

## 2. Learning Objectives

After this lesson, you will be able to:

1. Explain **JOSE, JWT, JWS, JWE, JWK, and JWKS**; recognize they are not synonyms.
2. Distinguish **encoding**, **signing**, **encryption**, and **hashing** by security objective.
3. Recognize that JWS Compact Serialization typically has **3 parts**, JWE Compact Serialization has **5 parts**, along with appropriate exceptions/profiles.
4. Interpret protected header, payload, signature, encrypted key, IV/nonce, ciphertext, and authentication tag.
5. Understand the roles of **issuer/signer, recipient, verifier, key owner** and trust boundaries.
6. Distinguish `alg` and `enc` in JWE, and `alg` in JWS.
7. Know when to choose **JWS**, **JWE**, **signed-then-encrypted nested JWT**, or **opaque tokens**.
8. Understand the safe token reception workflow: **select trust config, verify JWS or decrypt JWE per profile, then validate claims and token purpose**.
9. Identify pitfalls involving algorithms, keys, headers, `kid`, `jku`, `crit`, compression, cross-JWT confusion, and oracle attacks.
10. Design test matrices and appropriate strategies for key rotation, logging/privacy, and token revocation/expiration.

## 3. Map of JOSE Terminology

**JOSE — JSON Object Signing and Encryption** is a family of standards for digital signing, signature verification, encryption, and describing keys and algorithms.

| Acronym | Full Name | Role |
| --- | --- | --- |
| **JWS** | JSON Web Signature | Represents a **digital signature or MAC** protecting a payload |
| **JWE** | JSON Web Encryption | Represents **encrypted content with integrity protection** |
| **JWK** | JSON Web Key | Represents a cryptographic key in JSON |
| **JWKS** | JSON Web Key Set | A set of JWKs used per trust configuration |
| **JWA** | JSON Web Algorithms | Names and rules for JOSE algorithms |
| **JWT** | JSON Web Token | Token format carrying a JSON claims set; represented using JWS or JWE per profile |

A JWT is commonly signed as a **JWS**, yet can also be a **JWE**. Not every JWS/JWE is a JWT: they can protect **arbitrary payloads**, not necessarily a JSON claims set.

### 3.1. Crucial Relationships

```text
JOSE family
    |
    +-- JWS: integrity/authentication of protected content
    |
    +-- JWE: encrypted content + integrity protection
    |
    +-- JWK/JWKS: cryptographic key representations
    |
    +-- JWA: algorithms and parameters

JWT:
    a claims JSON object
    carried using a JOSE representation/profile
    (commonly JWS; optionally JWE, sometimes nested)
```

**Do not infer that a signed JWT is a JWE, or that a JWE always contains a JWT.** Token identification relies on the **protocol/application profile**, not dot count alone.

### 3.2. JWT, Opaque Tokens, and Access Tokens

Distinguish three independent axes:

- **Credential kind:** access token, refresh token, ID token, logout token...
- **Representation:** JWT or opaque string.
- **Protection mechanism:** JWS, JWE, TLS, sender-constraining, server-side storage...

Examples:

| Credential | Common Representations | Who Validates/Uses It? |
| --- | --- | --- |
| OAuth access token | JWS JWT, JWE if profile supports, or opaque | Resource server with matching audience |
| OAuth refresh token | Typically opaque; may be signed/encrypted per AS | Authorization server token endpoint |
| OIDC ID token | JWT usually using JWS, optionally JWE/nested per registration | Relying Party/OIDC client |
| OIDC Logout Token | JWT with back-channel logout profile and required signature | RP back-channel logout handler |

**There is no rule that "anything with three segments is an API token."** An API must know the exact token type it is permitted to accept.

## 4. Before JWS/JWE: Distinguishing Four Operations

| Operation | Goal | Hides Data from Readers? | Prevents Tampering? |
| --- | --- | --- | --- |
| **Encoding (Base64url)** | Turn bytes into a transport-friendly string | **No** | **No** |
| **Hashing** | Produce a digest for checks/identification by design | Not encryption | A plain hash does not prove origin |
| **Signing/MAC (JWS)** | Verify payload was not modified and created by signing/MAC key holder | **No** | **Yes**, when verified properly |
| **Authenticated encryption (JWE)** | Protect content from parties without the key and detect tampering | **Yes** | **Yes**, within AEAD/JOSE bounds |

### 4.1. Base64url Is Not Encryption

Consider a JSON payload:

```json
{"sub":"user-123","email":"employee@example.com"}
```

When Base64url-encoded, the string looks "unreadable" yet can be publicly decoded **without any key**. Anyone holding the token can read `sub`/`email` or sensitive claims.

- `base64url(plaintext)` is not `encrypt(plaintext, key)`.
- "Using HTTPS" does not turn a JWS payload into ciphertext either: TLS protects **in transit**, whereas tokens may be copied into logs, browser storage, and crash dumps after TLS termination.
- A JWS signature does not hide metadata. If token-level confidentiality is needed, consider JWE or **claim minimization/opaque tokens**.

### 4.2. A Signature Is Not Authorization

A JWS validly signed by an issuer is not necessarily accepted:

```json
{
  "iss": "https://auth.example.com",
  "aud": "https://payments-api.example.com",
  "sub": "user-123",
  "scope": "payments:read",
  "exp": 1900000600
}
```

Orders API **must reject** this token because `aud` targets Payments API, even if the signature is valid. Checking cryptographic integrity is **one step**, not an authorization decision.

### 4.3. Encryption Does Not Prove the Issuer by Itself

When Alice encrypts data using **Bob's public encryption key**, Bob can decrypt it with his private key. However, **Carol can also use Bob's public key to encrypt different content**.

Therefore:

```text
Bob can decrypt JWE addressed to Bob.
    ≠
Bob knows Alice authored the plaintext.
```

To authenticate origin, Bob needs an **inner JWS signed by Alice**, or a key/protocol model **designed to bind the sender**, such as a symmetric key known only to the two parties, though attribution/non-repudiation properties differ significantly there.

## 5. JWS: Signing Content Without Hiding the Payload

A **JWS** represents:

1. **Protected header** describing algorithm, key, and required parameters.
2. **Payload** to be protected.
3. **Digital signature or MAC** over the JWS signing input.

JWS Compact Serialization typically has **three segments** joined by dots:

```text
BASE64URL(UTF8(protected_header))
.
BASE64URL(payload)
.
BASE64URL(signature_or_mac)
```

**Structural illustration only**, not a verifiable signature:

```text
eyJhbGciOiJSUzI1NiIsImtpZCI6Im9wLTIwMjYtMDEifQ
.
eyJpc3MiOiJodHRwczovL2F1dGguZXhhbXBsZS5jb20iLCJzdWIiOiJ1c2VyLTEyMyJ9
.
<signature-bytes-base64url>
```

A secure validator must never "split into three parts and trust the payload"; it must **verify** using the right issuer's algorithm/key before using any claims.

### 5.1. JWS Protected Header

Example:

```json
{
  "alg": "RS256",
  "kid": "op-signing-2026-01",
  "typ": "JWT"
}
```

Meaning:

- `alg`: **signing/MAC** algorithm, such as RS256, PS256, ES256, EdDSA, or HS256 depending on profile.
- `kid`: **key identifier** assisting selection from a trusted key set.
- `typ`: media/object type by convention or profile; does not eliminate type confusion merely by putting an arbitrary string.

The protected header is part of the signing input; after verification succeeds, header tampering is detected. Yet **before verification**, header fields remain data carried by the token, **not policy**.

### 5.2. The JWT Payload Is Claims

Example:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "https://orders-api.example.com",
  "scope": "orders:read",
  "iat": 1900000000,
  "exp": 1900000600
}
```

The payload is readable in a **normal compact JWS**. Therefore never embed:

- Passwords, OTPs, PINs, or private keys.
- Refresh tokens inside claims.
- Unnecessary customer data or user profiles.
- Lists of thousands of permissions/ACLs just so the API can "look them up conveniently."
- Secrets used to call databases/external APIs.
- Sensitive data expected to be hidden from the token holder.

**Minimizing claims** can be safer and simpler than deploying JWE for an bloated payload.

### 5.3. JWS Compact Signing Input

In the standard form (without special JOSE extensions enabled), the input to sign is:

```text
signing_input =
    ASCII(BASE64URL(protected_header)
          + "."
          + BASE64URL(payload))

signature = SIGN(signing_key, signing_input)
```

The verifier performs the corresponding step:

```text
verify(signature, signing_input, trusted_verification_key)
  -> true / false

If false:
    do not trust payload or header.
```

**JWS JSON Serialization** variants may contain multiple signatures; JWS also defines `b64` unencoded payloads under RFC 7797, yet **that extension must not be arbitrarily applied to JWTs**. This lesson focuses on **standard JWS Compact** in security tokens.

### 5.4. Signer and Verifier

With an **asymmetric** algorithm like RS256:

```mermaid
sequenceDiagram
    participant AS as Authorization Server
    participant C as Client
    participant RS as Resource Server

    AS->>AS: Sign JWT with PRIVATE signing key
    AS-->>C: JWS access token
    C->>RS: Authorization: Bearer JWS
    RS->>RS: Retrieve public key from TRUSTED issuer JWKS
    RS->>RS: Verify signature + iss/aud/exp/token type
    RS-->>C: API response per scope and resource policy
```

- AS must keep the **private key** secret.
- RS can use the **public key** to verify.
- Having the public verification key does not grant the RS ability to **sign** new tokens.
- Issuer/JWKS must be bound by preconfigured trust, never fetched from a self-declared `jku` in an unverified token.

With **HS256**, both signer and verifier share the **same shared secret**; any verifier holding the secret can produce a valid MAC. Blast radius and key ownership must be weighed, avoiding one shared HMAC secret across multiple resource servers lacking isolation boundaries.

## 6. What Does JWS Protect, and What Does It Not Protect?

| Property | Provided by Properly Configured JWS? | Conditions / Notes |
| --- | --- | --- |
| Payload integrity | **Yes** | Signature/MAC verified with the right key |
| Protected header integrity | **Yes** | Signing input includes the protected header |
| Authentication of key holder | **Yes**, per signature/key type | Must map key to trusted issuer/signer |
| Non-repudiation | Cannot be claimed generally | HMAC lacks distinct attribution; PKI/evidence policy must be explicit |
| Payload confidentiality | **No** | Base64url can be decoded |
| Token expiry enforcement | **Not automatic** | Verifier checks `exp` |
| Audience restriction | **Not automatic** | Verifier checks `aud` |
| Token active/not revoked | **Not automatic** | Revocation/introspection/state checks when needed |
| Sender possession | **Not automatic** | Bearer vs DPoP/mTLS |
| Business authorization | **No** | Scope/tenant/resource-level policy |

### 6.1. A Valid Signature Proves Only the Key Boundary

When an RS returns "JWS verified," the accurate statement is:

> The data was signed/MACed with a key trusted by the system under the profile, and was not altered relative to the signed data.

The statement that is **not yet true** without further checks is:

> Therefore, the user is authorized to edit any order and the token has never been revoked.

One issuer may sign tokens for many clients, audiences, and purposes. The RS must prevent **cross-JWT confusion** (accepting an ID token as an access token, using a password-reset token as a bearer access token, etc.).

### 6.2. A Logged JWS Still Causes Leaks

If a JWS access token leaks into logs:

- Payloads containing PII can be read.
- If the token is **bearer**, an attacker can present the **exact token** at the RS before expiration.
- The signature remains valid because the attacker does not modify the token.

**JWS does not prevent bearer token theft.** You need TLS, storage security, token minimization, audience restriction, short TTL, DPoP/mTLS when appropriate, revocation, and redaction.

## 7. JWE: Encrypting Content with Tamper Detection

**JWE** represents encrypted data so only parties possessing the matching decryption key can read the plaintext. JOSE JWE uses **content encryption** (typically authenticated encryption like AES-GCM) and **key management** to establish/wrap the content encryption key.

JWE Compact Serialization has **five segments**:

```text
BASE64URL(protected_header)
.
BASE64URL(encrypted_key)
.
BASE64URL(initialization_vector)
.
BASE64URL(ciphertext)
.
BASE64URL(authentication_tag)
```

In shorthand:

```text
protected_header.encrypted_key.iv.ciphertext.tag
```

One segment can be **empty depending on the key management algorithm**, such as `alg=dir` using a direct symmetric key where `encrypted_key` is empty. Therefore, **never enforce "all five segments must be non-empty" as a universal JWE rule**.

### 7.1. The Five Components Explained

| Component | Role | Encrypted in Plaintext-Confidential Sense? |
| --- | --- | --- |
| **Protected header** | Algorithm, key ID, JOSE options; integrity-protected | **No**, typically readable |
| **Encrypted key** | Wrapped/transported CEK per `alg`, or empty when direct | Not plaintext claims |
| **IV/nonce** | Value needed for content-encryption mode | **Not secret**, yet must obey uniqueness/mode rules |
| **Ciphertext** | Encrypted payload | **Yes**, holds hidden content |
| **Authentication tag** | Detects changes to ciphertext/AAD under AEAD | Not an independent issuer signature |

Do not equate the JWE `authentication_tag` with a **JWS signature**. The tag verifies integrity under the content encryption key; it **does not by default identify the signer**.

### 7.2. JWE Protected Header

Example:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "orders-rp-encryption-2026-01",
  "typ": "JWT"
}
```

- `alg`: **key management algorithm** — how the content-encryption key (CEK) is established/transported/wrapped.
- `enc`: **content encryption algorithm** — uses the CEK to encrypt content and generate the authentication tag.
- `kid`: helps the recipient select **its own decryption key** from configured keys.
- `typ`: token type hint per profile; does not replace validation.

The example uses **RSA-OAEP-256** to transport/wrap the CEK and **A256GCM** to protect the plaintext. It **does not mean RSA directly encrypts the entire JSON payload**.

### 7.3. Content Encryption Key (CEK)

A common JWE flow:

```text
Sender:
  plaintext JSON
  CEK = random symmetric key
  ciphertext, tag = AEAD_Encrypt(CEK, IV, plaintext, protected_header_as_AAD)
  encrypted_key = WrapForRecipient(CEK, recipient_public_key)
  -> serialize JWE

Recipient:
  CEK = UnwrapWithPrivateKey(encrypted_key)
  plaintext = AEAD_DecryptAndVerify(CEK, IV, ciphertext, tag, AAD)
  -> parse payload only if authentication tag valid
```

There are multiple key management modes: key wrapping, key agreement, direct encryption... **Not every JWE generates/wraps a CEK in that exact sequence**, so treat it as a **common pattern**, not the sole mechanism.

### 7.4. JWE Integrity and AAD

In JWE authenticated encryption, **Additional Authenticated Data (AAD)** typically includes the Base64url-encoded protected header; JSON serializations also have separate AAD handling.

If the header/ciphertext/tag is modified invalidly, the recipient must **not output plaintext** and must not treat decryption as successful.

Example:

```text
Attacker changes aud inside ciphertext
  -> tag verification fails
  -> recipient rejects JWE

Attacker changes enc header without matching AEAD structure
  -> authentication/algorithm checks fail
  -> recipient rejects JWE
```

However, if an attacker can construct a **new JWE for the recipient's public key**, the new JWE's tag will still pass. Therefore **AEAD integrity does not prove the token was issued by a trusted OP**.

## 8. Comparing JWS and JWE on the Same Payload

Consider the payload:

```json
{
  "sub": "user-123",
  "aud": "orders-web",
  "email": "employee@example.com"
}
```

### 8.1. Using JWS

```text
Issuer:
  payload JSON
      |
      v
  Sign using trusted signing key
      |
      v
  JWS compact (3 parts)
      |
      v
  RP:
    decode payload (readable)
    verify issuer signature
    validate claims
```

**Effect:** RP can verify origin via the signing key. **Email remains readable** by anyone holding the token.

### 8.2. Using JWE

```text
Sender:
  payload JSON
      |
      v
  Encrypt for recipient
      |
      v
  JWE compact (5 parts)
      |
      v
  Recipient:
    decrypt and validate tag
    parse claims
    establish issuer authenticity separately
```

**Effect:** Only the recipient/key holder can read the payload. **If the encryption key is a public key, others can construct new ciphertexts**; the payload lacks issuer authentication unless bound separately.

### 8.3. Using Nested: Sign First, Encrypt Second

```text
Trusted OP signs ID-token JWT -> inner JWS
                         |
                         v
RP's encryption public key encrypts inner JWS -> outer JWE
                         |
                         v
RP decrypts JWE with private key
                         |
                         v
RP verifies inner JWS with trusted OP signing key
                         |
                         v
RP validates iss/sub/aud/exp/nonce/auth_time...
```

**Effect:** With proper configuration/profile, **keeps contents confidential from parties outside the RP** and **proves origin via the OP's signature**.

### 8.4. Quick Decision Table

| Primary Requirement | JWS | JWE | JWS then JWE |
| --- | --- | --- | --- |
| Prove issuer signed payload | **Yes**, if key trusted | **Not by default** | **Yes**, via inner JWS |
| Keep payload confidential from token holder without private key | **No** | **Yes** | **Yes** |
| Protect integrity in transit | **Yes** | **Yes** via AEAD tag | **Yes** at both layers |
| Receiver must hold decryption key | No | Yes | Yes |
| Easy to share verification across many RSs via public signing keys | Often suitable | More complex | More complex |
| Token replayable if stolen | **Yes** if bearer | **Yes** if bearer/JWE reused | **Yes** if bearer |
| Needs `iss/aud/exp/scope` checks | **Yes** | **Yes** | **Yes** |
| Small/compact token size | Usually better | Larger | Usually largest |

No row means "JWE is always more secure than JWS." **They solve different requirements.**

## 9. What Is a "Nested JWT"?

A **Nested JWT** is a token protected by one JOSE layer placed inside another JOSE layer, commonly used when **signing then encrypting**.

Example outer JWE header:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "cty": "JWT",
  "kid": "rp-decrypt-key-01"
}
```

`cty` (content type) can indicate the inner content is a JWT per nested usage; when nested per JWT rules, `cty=JWT` has a dedicated role in the JOSE header. However, **a token-declared header cannot replace validation**.

### 9.1. "Sign Then Encrypt" Sequence

1. Issuer builds JWT claims.
2. Issuer signs claims with its **signing key** → inner JWS.
3. Issuer encrypts inner JWS for recipient using **recipient encryption key** → outer JWE.
4. Recipient checks outer JWE algorithm/key policy, decrypts, and verifies the authentication tag.
5. Recipient parses inner JWS and verifies **signature using trusted issuer signing key**.
6. Recipient checks JWT/OIDC/OAuth claims per token type/profile.
7. Only then creates a principal or authorizes the request.

### 9.2. Do Not Confuse the Two Key Roles

| Key | Owner | Purpose |
| --- | --- | --- |
| OP **signing private key** | Issuer/OP | Sign inner JWS |
| OP **signing public key** | RP/RS trusted verifier | Verify inner JWS |
| RP **encryption public key** | Known by OP to encrypt for RP | Encrypt/wrap CEK |
| RP **decryption private key** | Held only by trusted RP/recipient | Decrypt outer JWE |

Do not use the same keypair for signing and decryption unless design/policy explicitly permits it; key separation mitigates **cross-protocol use/key confusion** risks.

### 9.3. Why Not Just Decrypt Outer JWE and Trust the Payload?

If the outer JWE is encrypted to the RP's public key, an attacker can also encrypt a self-constructed payload to that public key. Without a **trusted inner JWS** or equivalent issuer-authenticated channel/profile, the RP does not know the real issuer authored the plaintext.

**Specifically for OIDC encrypted ID tokens:** the RP must follow **registered signing/encryption configurations** and OIDC ID Token Validation rules, never relaxing validation just because decryption succeeded.

### 9.4. Can the Reverse Order "Encrypt Then Sign" Be Used?

**Encrypt-then-sign** or other wrapping cryptographic designs exist. However:

- The outer signature protects the **ciphertext**, and does not replace decrypting and validating claims.
- The outer signature may expose issuer/metadata/key ID to outsiders if unhidden.
- Nested JWT rules and OIDC registration carry specific expectations.
- Do not arbitrarily reverse the order in a product under a "sign then encrypt" contract.

**Pick a standardized profile supported by participating parties**, rather than composing JOSE primitives ad hoc.

## 10. JOSE Algorithms: `alg`, `enc`, and Practical Algorithms

### 10.1. In JWS: `alg` Is the Signing/MAC Algorithm

| Example `alg` | Algorithm Family | Basic Trust Model |
| --- | --- | --- |
| `RS256` | RSA PKCS#1 v1.5 signature with SHA-256 | Private signs, public verifies |
| `PS256` | RSA-PSS signature with SHA-256 | Private signs, public verifies |
| `ES256` | ECDSA P-256 with SHA-256 | Private signs, public verifies |
| `EdDSA` | Edwards-curve signatures per JWA/profile | Private signs, public verifies |
| `HS256` | HMAC-SHA-256 | Shared symmetric secret |
| `none` | Unsecured JWS representation | No signature/MAC; **do not use for authenticated bearer/ID tokens when profile disallows** |

**Do not treat `alg` inside the token as an "allowed algorithms list."** The application must determine the allowlist from AS/OP trusted metadata and client/RS configuration.

### 10.2. In JWE: `alg` Is Key Management, `enc` Is Content Encryption

| Parameter | Example | Question It Answers |
| --- | --- | --- |
| JWE `alg` | `RSA-OAEP-256` | How is the CEK securely delivered to the recipient? |
| JWE `alg` | `ECDH-ES` / profile key agreement | How do two parties derive CEK/key material? |
| JWE `alg` | `A256KW` | How is the CEK wrapped with a shared key? |
| JWE `alg` | `dir` | Use a pre-shared symmetric key directly as the CEK |
| JWE `enc` | `A256GCM` | Which algorithm encrypts content with the CEK? |
| JWE `enc` | `A128GCM` | Another content encryption configuration |

Example protected header:

```json
{
  "alg": "dir",
  "enc": "A256GCM",
  "kid": "shared-cek-rotation-03"
}
```

With `alg=dir`, the receiver already possesses the CEK (shared symmetric key); the `encrypted_key` segment in Compact Serialization is **empty** per this mechanism. **Do not share one CEK across multiple clients/tenants without proper key separation and rotation design.**

### 10.3. Key Management Is Not Content Encryption

Saying "The token is encrypted with RSA-OAEP-256, so every plaintext byte goes through RSA" is typically a misdescription of JWE.

In the standard hybrid construction:

```text
RSA-OAEP-256:
   protects key material / CEK

A256GCM:
   encrypts plaintext and provides authentication tag
```

Parameters must remain consistent with key type/size, algorithm allowlists, OP/RP registration, and cryptographic providers. Never invent primitives or IV schemes from scratch.

### 10.4. AEAD IV/Nonce

Unsafe key/IV reuse in modes like AES-GCM can severely break security guarantees. Use a **verified JOSE library** to generate IV/CEK per algorithm/protocol.

Distinguish **JWE IV/nonce** from the **OIDC `nonce` claim**:

| Term | Location | Purpose |
| --- | --- | --- |
| JWE IV/nonce | Content encryption field/input | Satisfies security requirements of the encryption algorithm |
| OIDC `nonce` | JWT ID token claim / authorization request | Binds ID token to the authentication transaction |
| DPoP `nonce` | DPoP proof/protocol | Supports freshness/replay controls |

**These three are not interchangeable**, despite sharing the name "nonce."

## 11. JWK/JWKS Keys: Selecting Keys for the Right Purpose

### 11.1. What Is a JWK?

A JWK is a JSON representation of a key, which can be public, private, or symmetric depending on content/trust boundary.

**Illustrative public RSA JWK**:

```json
{
  "kty": "RSA",
  "use": "sig",
  "alg": "RS256",
  "kid": "issuer-signing-01",
  "n": "<base64url-modulus>",
  "e": "AQAB"
}
```

This is a structural example only; `n` must be a valid modulus in a real key.

- `kty`: key type.
- `use`: key usage, e.g., `sig` or `enc` when present.
- `alg`: associated algorithm per key metadata/profile.
- `kid`: key identifier.
- `n/e`: RSA public modulus/exponent.

**Never automatically trust a JWK public key embedded by an attacker inside a token.** Keys must originate from preconfigured trusted sources.

### 11.2. JWKS Typically Lives in Issuer Metadata

Example OIDC/OAuth provider metadata:

```json
{
  "issuer": "https://auth.example.com",
  "jwks_uri": "https://auth.example.com/.well-known/jwks.json"
}
```

A resource server can fetch/cache JWKS from the **trusted URL**, selecting a key by `kid` combined with `kty/use/alg` and policy.

**Never construct a JWKS URL by appending to an `iss` read from an unverified token.** If an attacker supplies a token with `iss=https://evil.example` and the server fetches the attacker's JWKS, the server may "successfully verify" the signature with the attacker's key and accept the wrong issuer.

### 11.3. `kid` Is Not Proof of Trust

```text
Header kid = "issuer-signing-01"
      |
      v
Find matching candidate from trusted JWKS
      |
      v
Check allowed algorithm, key type/usage, issuer binding
      |
      v
Verify signature
```

Do not:

```text
Header kid = "../../../secrets/key.pem"
      |
      v
load file named by kid
```

or:

```text
Header jku = "https://attacker.example/jwks"
      |
      v
fetch and trust those public keys
```

The latter two patterns create **file path/key injection, SSRF, or key substitution**. `kid` is normally only a selector, never a trusted path or URL.

### 11.4. Separate Signing Keys and Encryption Keys

Although both use the JWK representation, signing keys and encryption keys have **different roles**:

- AS/OP public signing keys can be published broadly so RPs/RSs can verify.
- RP public encryption keys can be registered with the issuer to encrypt tokens sent to the RP.
- An RP's **private decryption key** must never be published in a public JWKS.
- **Shared symmetric JWKs** must never be exposed on a public JWKS.
- The issuer's private signing key must be protected in a KMS/HSM or appropriate secret manager.

An external JWK containing private fields like `d` or symmetric `k` may represent a **key exposure incident**. Never log or return private JWKs during debugging.

## 12. When to Choose JWS, JWE, or Opaque Tokens?

### 12.1. Problem: "APIs Need Offline Token Verification"

The issuer grants access tokens to many microservices; resource servers can verify the issuer signature via public JWKS.

**Suitable:** JWS JWT access token with `iss/aud/exp/scope` and proper profile token-type validation.

**Remaining risks:** revoked tokens retain valid signatures until expiry; need TTL, introspection/state checks, or denylist per SLO. Claims are readable; minimize PII.

### 12.2. Problem: "RP Needs Personal Info, but Browser Should Not Read It"

An OIDC client holds a private decryption key on the backend, and the issuer needs to send an ID token with claims that intermediaries must not read.

**Potentially suitable:** encrypted ID token JWE per OP/RP registration, typically **signed-then-encrypted JWT** when independent issuer authentication is required.

**Remaining risks:** After decryption, the recipient backend still holds PII in memory/logs. Browsers must not hold private decryption keys; CSRF/XSS/session security are still required.

### 12.3. Problem: "Keep Token Data Hidden from the Client"

If the client only needs a bearer handle to call an API, AS/RS can use **opaque access tokens** and introspection (RFC 7662), rather than handing claims directly to the holder.

**Potentially suitable:** opaque token + AS-side metadata/policy + RS introspection/cache.

**Remaining risks:** Stolen opaque bearer tokens can still be replayed; must protect storage/TLS, audience/scope, PoP, and revocation.

### 12.4. Problem: "Refresh Token Must Be Easily Revocable"

A refresh token is a credential used with the AS to obtain new ATs. **It does not automatically need JWE** merely because it is long-lived. An opaque high-entropy RT whose digest and rotation/family/grant state are stored by the AS may be better suited.

If the RT is JWT/JWE, the AS must still check **revocation/rotation/reuse state** on use, rather than merely verifying JWS/decrypting JWE and issuing an AT.

### 12.5. Decision Matrix

| Requirement | Option Typically Considered | What Must Be Verified |
| --- | --- | --- |
| RS offline signature verification | JWS JWT | Issuer keys, aud/scope, expiry, type, current rights |
| Payload confidentiality to recipient with decryption key | JWE / nested JWS→JWE | Key management, inner signer authenticity, claims |
| Prevent client from seeing claims | Opaque token | Introspection access control, caching, revocation |
| RT rotation/reuse detection | Opaque RT + AS state | Single-use, family binding, client/sender proof |
| AT with minimal PII | Minimized JWS JWT | No JWE needed if no other confidentiality requirement |
| System with multiple RSs lacking shared decryption key | JWS or opaque per architecture | Never share private keys arbitrarily |
| High-risk multi-tenant | Audience/resource-specific tokens + policy | Never treat encryption as tenant authorization |

**Data sensitivity, trust boundaries, key custody, revocability, and client risk** determine the choice of technology; dot count does not.

## 13. Applying to OIDC: Signed or Encrypted ID Token?

In OpenID Connect, an **ID token is a JWT** intended for the Relying Party (RP). Checks the RP must perform include:

- `iss`: expected/trusted OP issuer.
- `sub`: subject identifier; pair with `iss` as the identity key.
- `aud`: contains the RP `client_id`.
- `exp`, `iat`, and clock skew policy.
- `nonce` if sent/required by the flow.
- `auth_time` if `max_age` was requested, plus `acr/amr/azp/at_hash/c_hash` per profile/flow.
- Registered JOSE signature/encryption rules.

### 13.1. A JWS ID Token

The RP typically receives a JWS whose payload can be decoded:

```text
OP private signing key
    -> Signed ID Token (JWS)
    -> RP verifies OP public signing key
    -> RP validates OIDC claims and transaction
```

The RP **must never create a session merely by decoding**. If a JWS has properly named claims but an invalid signature, wrong issuer/audience/nonce, it must be rejected.

### 13.2. A JWE ID Token

When an ID token is **encrypted** per registration, the RP must have the matching **private decryption key**, decrypt per the JWE profile, and perform **signature validation when required by the profile**.

```text
OP:
   sign ID token (inner JWS)
   encrypt for RP (outer JWE)

RP:
   decrypt JWE
   verify inner JWS
   verify iss/sub/aud/exp/nonce...
```

**Important:** In OIDC Core, ID token signing requirements and special exceptions depend on the flow and client registration algorithms. **Do not make up a rule that "any successful decrypt is trusted enough"** or "exactly one inner JWS signature is always required" across every profile without consulting the contract. Architectural defaults should clearly prioritize **issuer authentication and token validation**, using a certified OIDC library.

### 13.3. JWE Hides Info from the Browser, Not All Metadata

The protected header remains readable, and **size/timing/recipient key ID** can reveal system details. Content stays confidential **only when private keys and ciphertexts are handled properly**.

A system can achieve stronger privacy with a **minimal ID token + backend UserInfo** rather than packing large amounts of PII into an encrypted JWT.

## 14. Applying to OAuth Access Tokens

### 14.1. RS Receiving a JWS JWT Access Token

```mermaid
flowchart TD
    A["Client sends Bearer JWT"] --> B{"Valid format/size/allowed token type?"}
    B -- "No" --> X["401 invalid_token"]
    B -- "Yes" --> C["Trusted issuer/JWKS config"]
    C --> D{"JWS signature valid?"}
    D -- "No" --> X
    D -- "Yes" --> E{"iss/aud/exp/nbf/scope valid?"}
    E -- "No" --> X
    E -- "Yes" --> F{"PoP and state/revocation valid if required?"}
    F -- "No" --> X
    F -- "Yes" --> G{"Resource/tenant rights?"}
    G -- "No" --> Y["403 forbidden/insufficient_scope"]
    G -- "Yes" --> H["Execute API"]
```

A JWT access token profile like **RFC 9068** has different claims/JOSE requirements than an ID token. **Never bring an ID token with `aud=client_id` to a Resource Server to claim API access.**

### 14.2. RS Receiving a JWE JWT Access Token

An RS holding a private decryption key can decrypt JWE, then:

1. Verify JOSE and inner content per the agreed token profile.
2. Verify the right issuer/signature/authenticated origin contract.
3. Verify token purpose and claims.
4. Verify scope, audience, and resource authorization.
5. Check revocation if required by security SLO.

**Decrypting a token alone is not authorization.** If a JWE contains `{"scope":"admin"}` self-encrypted by an attacker to the RS's public key, the RS must not trust that claim as a grant from the AS.

### 14.3. Do Not Assume Every OAuth Token Carries JWT Claims

An opaque AT may lack three/five segments and still be valid if issued by the AS under contract; the RS uses introspection. Conversely, a three-part string may be a **forged JWS** or a JWS that is not an access token.

## 15. Validation Principle: Trust First, Parse/Decrypt/Verify Second

A common source of real-world vulnerabilities is letting the **token header decide how validation runs**. An unverified token header is purely input.

### 15.1. Trusted Configuration Known in Advance

```text
expected_issuer     = https://auth.example.com
expected_audience   = https://orders-api.example.com
accepted_token_type = OAuth access token profile
allowed_jws_algs    = [RS256, PS256] (example)
trusted_jwks_uri    = verified issuer metadata
allowed_jwe_algs    = [RSA-OAEP-256] (if RS accepts JWE)
allowed_jwe_encs    = [A256GCM] (if RS accepts JWE)
recipient_key_ids   = managed decryption keys
expected_scope      = orders:read for route
```

The list above is **illustrative only**, not the sole standard-permitted algorithm list. Implementations must pick algorithms based on threat model, provider support, and organizational cryptographic standards.

### 15.2. JWS Reception Workflow

```text
1. Extract exactly one expected token credential.
2. Reject overlarge/malformed/unsupported JOSE structure.
3. Parse protected header with strict key/alg/crit policy.
4. Obtain candidate verification key ONLY from trusted issuer JWKS.
5. Verify JWS signature/MAC over exact signing input.
6. Strictly parse claims and validate iss/aud/exp/nbf/iat/type.
7. Enforce scope, sender binding/revocation if required.
8. Check current resource-level authorization.
9. Never log raw token.
```

### 15.3. JWE/Nested Reception Workflow

```text
1. Extract expected encrypted token; bound size and depth.
2. Validate JWE alg/enc/key type/key ID against recipient policy.
3. Decrypt and authenticate JWE; fail closed on tag failure.
4. Identify expected inner content/type only via trusted profile.
5. If inner JWS required: verify with trusted issuer signing key.
6. Validate claims as for ID token/access token/logout token profile.
7. Enforce audience/resource rights and token lifecycle.
8. Avoid reflecting crypto failures and plaintext to attacker.
9. Never cache plaintext or keys in public logs.
```

### 15.4. Fail Closed

Wrong:

```text
try decrypt JWE:
    if succeeds:
        allow
catch:
    decode base64 payload and allow as fallback
```

Right:

```text
if required cryptographic validation fails:
    reject without granting access

if expected token type/profile not met:
    reject
```

Do not silently "downgrade" from signed+encrypted to unsigned JSON merely because legacy clients have not upgraded.

## 16. Comparing Signing Key Rotation and Encryption Key Rotation

The two operations have different blast radii.

### 16.1. Signing Key Rotation

The issuer changes the **private signing key** used for new JWSs; RS/RP refreshes the **trusted public JWKS**.

To avoid downtime:

- Publish the new public key before or during cutover per rollout plan.
- Sign new tokens with the new key once verifiers can fetch it.
- Retain the old public key to verify unexpired tokens per contract.
- Emergency-revoke if the private key is compromised, understanding the impact on active tokens.
- Monitor `kid`, signing algorithm allowlist, and JWKS cache TTL.

### 16.2. Encryption Key Rotation

The recipient swaps the **private decryption key/public encryption key pair**:

- The issuer must learn the **new public encryption key** to encrypt new JWEs.
- The recipient needs to keep the old private key long enough to decrypt unexpired JWTs during rollout when permitted.
- If the private decryption key is compromised, an attacker can decrypt previously recorded ciphertexts unless appropriate forward secrecy applies; later key rotation **does not erase readability of old ciphertexts** captured while the compromised key was used.
- Requires key retirement, HSM/KMS, backup, and destruction policies.
- Never return private encryption JWKs in a public JWKS.

### 16.3. `kid`/JWKS Cache Is Not Revocation State

When the issuer changes signing keys or the recipient changes encryption keys, the system may affect **verification/decryption capability**. However:

- Revoking a refresh token does not require rotating system-wide signing/encryption keys.
- Never use bulk key rotation as a way to "log out one device" unless a security incident justifies a broad blast radius.
- Issued access tokens and user sessions need their own **status/expiry/denylist/grant policy**.

## 17. Confidentiality: JWE Still Needs TLS and Storage Security

### 17.1. JWE Does Not Replace HTTPS

If a JWE is sent over unencrypted HTTP:

- A network attacker can see header metadata and token length.
- An attacker can **copy the raw JWE** to replay it if it is a bearer credential.
- There is no transport authentication to the legitimate endpoint.
- Other request headers/cookies may leak.
- Session operations and request/response metadata remain observable/modifiable.

**Always use HTTPS/TLS with proper certificate/hostname verification** for OAuth/OIDC/token endpoints and resource APIs.

### 17.2. JWE Does Not Prevent Replay of Intact Ciphertext

A valid encrypted token can still be resent **verbatim** to the RS if it is bearer. The AEAD tag remains valid because the attacker does not modify a single byte.

Preventing replay requires other mechanisms:

- Short token lifetimes.
- Audience/resource restrictions.
- Sender-constraining DPoP/mTLS.
- Single-use codes/RT rotation where appropriate.
- Nonce/jti/state/transaction binding per profile.
- Revocation/introspection and resource authorization.

### 17.3. Backend Decryption Can Create Plaintext Leakage

Risky places:

- Crash/heap dumps.
- Debug logging after decryption.
- APM traces, structured logging.
- Database caches storing full decrypted payloads.
- Exception messages on JSON parse errors.
- KMS/decryption service audits containing data.
- Support tickets/chat screenshots with tokens/claims.

JWE **keeps contents confidential on the path to the recipient**, not automatically after the recipient decrypts it.

### 17.4. Metadata and Traffic Analysis

Even with an encrypted payload, outsiders may observe:

- JWE header `alg/enc/kid`.
- Token length.
- Request path, timing, traffic volume (depending on TLS and network path).
- Recipient endpoint and client behavior.

Do not advertise JWE as "complete anonymity." Identity privacy also depends on identifier policy, logs, and data minimization.

## 18. Token Transport, Size, and Performance

### 18.1. JWE Is Usually Larger Than JWS

A JWS Compact JWT has three segments; JWE Compact has five segments, adding:

- Encrypted key.
- IV.
- Authentication tag.
- Key/content encryption header.
- If nested, **the entire inner JWS becomes the plaintext to encrypt**.

When embedded in `Authorization: Bearer <token>` or cookies, increased size can hit **header size limits** at CDNs, WAFs, reverse proxies, API gateways, or web servers.

### 18.2. Base64url Inflation

Base64url expands byte size by roughly **4/3** before dots/headers (depending on padding and structure). Adding an encryption layer does not exempt HTTP header limits.

An estimation formula:

```text
Authorization value bytes
  = byte_length("Bearer ")
    + byte_length(compact_token)

Total request headers
  ≈ sum of all header field sizes/values + protocol overhead
```

Per-field and total header-list limits **vary by hop/protocol/configuration**. Test through actual gateways/proxies; never rely on "the token parses locally."

### 18.3. Latency and Complexity Tradeoffs

JWS verification incurs signature and key-lookup overhead. JWE adds **key-management + authenticated decryption**, potentially involving HSM/KMS.

Operational concerns:

- Private key access/decryption rate limits.
- KMS outages/latency.
- Key rotation/old key compatibility.
- CPU, allocations, and JSON parsing limits.
- Logging/metrics must exclude plaintext.
- Compatibility across client libraries/JOSE profiles.

Choose **JWE based on real confidentiality requirements**, not because "encryption sounds safer."

## 19. Typical Security Vulnerabilities When Using JOSE

### 19.1. Accepting `alg=none` Outside Profile

An unsigned JWT may have the header:

```json
{"alg":"none","typ":"JWT"}
```

If an RP/RS trusts claims because the token has three segments and the parser reads JSON, an attacker can forge `sub`, `scope`, or `aud`. **Right:** token acceptance policy determines signing requirements and algorithms first; if the profile requires signed tokens, **reject `alg=none`**.

### 19.2. Algorithm Confusion: HS256 vs RS256

A classic bug:

```text
Server expects issuer RS256 token
Attacker changes header to HS256
Vulnerable validator treats public RSA key bytes as HMAC secret
Attacker MACs the token using publicly known RSA key bytes
Server mistakenly accepts
```

Defenses:

- Pin/allowlist **algorithms per issuer and token profile**.
- Bind **key type** to algorithm; an RSA public key must never become an HMAC secret.
- Use JOSE libraries patched against algorithm confusion.
- Separate validation pipelines for ID tokens, access tokens, and logout tokens.
- Reject unsupported `alg` or conflicting key metadata.

### 19.3. JWKS Key Substitution and `jku`/`x5u` Injection

If a validator reads `jku` or `x5u` from an unverified JWS header and downloads keys, an attacker can point to their own JWKS and forge tokens.

**Right:** JWKS URL, issuer, and trust policy come from trusted configuration/discovery. Never let tokens pick where keys are fetched. Block SSRF/redirects and apply network/size limits when fetching metadata.

### 19.4. `kid` Pointing to Unintended Files or Keys

Wrong:

```text
kid = "../../secrets/shared-key"
validator loads filesystem path derived from kid
```

Right: `kid` is purely a selector within a **trusted key set**, never used directly as a filename, URL, path, or unparameterized SQL string.

### 19.5. Token-Type Confusion

One issuer may sign multiple JWTs:

```text
OIDC ID Token:
  aud = orders-web (client ID)

OAuth Access Token:
  aud = https://orders-api.example.com

Back-Channel Logout Token:
  events = backchannel-logout
```

If an API only verifies the signature and reads `sub`, it can **mistake an ID token or Logout Token** for an access token. Separate validation profiles: issuer, audience, token purpose, required claims, `typ` when specified by profile, and endpoint context.

### 19.6. JWE Decrypts Successfully While Skipping Origin Authentication

Wrong:

```text
decrypt JWE -> {"role":"admin","sub":"attacker"}
no inner signature/issuer-binding checks
allow admin
```

Because a recipient's **public encryption key** may be publicly known, an attacker can construct a new JWE for the recipient with a valid authentication tag. **Right:** require **trusted issuer authentication**, such as an inner JWS signed by the AS/OP and verified per profile.

### 19.7. Skipping Authentication Tag Verification

If an application does "best-effort decryption" and parses plaintext before AEAD tag verification finishes, it risks integrity/malleability/oracle bugs.

**Right:** the JOSE library must authenticate all protected parts and release plaintext only after the tag passes. Never write a fallback that "ignores tag failure if data parses."

### 19.8. JWE Decryption Oracle

An endpoint returning distinct responses per failure:

```text
"RSA padding invalid"
"CEK length wrong"
"tag mismatch"
"plaintext JSON malformed"
```

can act as a decryption/padding oracle depending on algorithm. Protect by:

- Preferring modern key management/content encryption per profile (e.g., RSA-OAEP-256 and AES-GCM).
- Disallowing legacy `RSA1_5` unless an assessed interoperability requirement and mitigations exist.
- Never exposing cryptographic failure details to untrusted callers.
- Using vetted libraries/providers; rate-limiting/monitoring failed decryptions.
- Never hand-rolling RSA padding or skipping issuer authentication.

### 19.9. Reusing IV/Nonce in AES-GCM

IV reuse with the same content-encryption key can destroy AES-GCM security guarantees. Never reuse a fixed IV across tokens:

```text
IV = "000000000000" for every JWE
CEK = same long-lived symmetric key
```

Let the JOSE library generate/manage IVs per standard. **JWE IV differs from the OIDC `nonce` claim**: one pertains to content encryption, the other binds an ID token to an authentication request.

### 19.10. Compression and Zip Bombs

A JWE may carry a `zip` header when a profile supports compression:

```json
{"alg":"RSA-OAEP-256","enc":"A256GCM","zip":"DEF"}
```

Risks:

- Compression before encryption can leak a length side channel if an attacker controls part of the plaintext.
- Decompression can expand into huge data causing DoS.
- Not all JWT/OIDC profiles recommend or support `zip`.

**Avoid compression by default for tokens carrying secrets/PII**; enable only when genuinely needed with input/output bounds and a security review.

### 19.11. Unprotected Headers and `crit`

JOSE JSON Serialization can include unprotected headers. Never rely on unprotected values for trust/alg/key policy.

The `crit` header flags critical extensions:

```json
{
  "alg": "RS256",
  "crit": ["some-extension"],
  "some-extension": "special-value"
}
```

If the verifier does not understand an extension marked critical, it must **reject** rather than silently ignore it.

### 19.12. Duplicate JSON Keys and Type Coercion

Ambiguous claims example:

```json
{
  "aud": "https://orders-api.example.com",
  "aud": "https://payments-api.example.com"
}
```

One parser may keep the first value, another the last. Use **strict/consistent JSON parsing**, reject ambiguity per policy, and enforce exact types for `exp` (NumericDate), `aud` (string/array), and boolean claims.

Never rely on truthiness that turns string `"false"` into true or confuses Java milliseconds with Unix seconds.

### 19.13. Unbounded Nested JWE Depth

An attacker could send a JWE inside a JWE inside a JWS inside a JWE to exhaust CPU/memory. Bound token bytes, JOSE layer count, JSON nesting, key lookup attempts, decryption workload, header count, and decompressed output.

### 19.14. Key Reuse and Sign-Capable Verifiers

With HS256, every verifier holding the shared HMAC secret can also generate valid MACs. This differs from RSA/ECDSA/EdDSA with public verification keys. Maintain key separation, blast-radius policies, and avoid distributing signing-capable secrets broadly across RSs.

### 19.15. Algorithm Downgrade via Fallbacks

Anti-pattern:

```text
if RS256 verification fails:
   try HS256
if signature fails:
   try decryption
if decryption fails:
   accept raw JSON payload
```

Right: **expected token format and algorithms are fixed by profile**, never trying "any path that makes the token succeed" on error.

## 20. Java 17: Base64url Decoding Is for Inspection Only, Not Verification

The snippet below illustrates that JWS Compact normally has three segments and why **reading a JWT is not verifying a JWT**. This is a **learning tool**, never to be used to create sessions or grant access.

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public final class JwtPayloadInspector {
    private JwtPayloadInspector() {}

    public static void inspectUntrustedJws(String compact) {
        if (compact == null || compact.length() > 8192) {
            throw new IllegalArgumentException("Invalid token size");
        }

        String[] parts = compact.split("\\.", -1);
        if (parts.length != 3) {
            throw new IllegalArgumentException(
                    "Not a three-part JWS Compact input");
        }

        // Decode ONLY for INSPECTION, never for auth decisions.
        byte[] headerBytes = Base64.getUrlDecoder().decode(parts[0]);
        byte[] payloadBytes = Base64.getUrlDecoder().decode(parts[1]);

        String untrustedHeader = new String(
                headerBytes, StandardCharsets.UTF_8);
        String untrustedPayload = new String(
                payloadBytes, StandardCharsets.UTF_8);

        // Never log real token contents containing PII.
        System.out.println("Header is untrusted before verify");
        System.out.println("Payload is untrusted before verify");

        // Never extract user/role from these strings to grant access.
    }
}
```

This example **does not** verify signatures/MACs, fetch JWKS, check `iss/aud/exp/scope/type`, detect revocation, or handle JWE/nested content.

If a library returns `Map<String,Object>` from an unverified token and a developer writes:

```java
// WRONG: unverified payload.
String role = decodedPayload.get("role").toString();
if ("admin".equals(role)) {
    allowSensitiveOperation();
}
```

then an attacker can craft arbitrary JSON claims. Design security APIs so that **only a successful JOSE validator can construct `VerifiedClaims`**.

## 21. Java 17: Separating Trust Boundaries in APIs

An illustrative skeleton, not a cryptographic implementation:

```java
import java.time.Instant;
import java.util.Set;

public record ExpectedJwtProfile(
        String trustedIssuer,
        String expectedAudience,
        String expectedTokenType,
        Set<String> allowedJwsAlgorithms,
        Set<String> allowedJweKeyAlgorithms,
        Set<String> allowedJweContentAlgorithms) {}

public record VerifiedClaims(
        String issuer,
        String subject,
        Set<String> audiences,
        Set<String> scopes,
        Instant expiresAt,
        String tokenType) {}

public interface TrustedJoseProcessor {
    /**
     * Verify JWS with trusted issuer keys, then validate claims/profile.
     */
    VerifiedClaims verifySignedJwt(
            String compactJws,
            ExpectedJwtProfile policy) throws SecurityException;

    /**
     * Decrypt/authenticate JWE with configured recipient private key,
     * verify inner JWS via trusted issuer keys, then validate claims.
     */
    VerifiedClaims decryptAndVerifyNestedJwt(
            String compactJwe,
            ExpectedJwtProfile policy) throws SecurityException;
}
```

**Note:** Each public top-level Java declaration must reside in its appropriate file. The declarations above are shown together for educational purposes; they are not a compilable source file and contain no implementation.

### 21.1. The Business Layer Accepts Only Verified Claims

```java
public final class OrdersAuthorization {
    public boolean canReadOrder(
            VerifiedClaims verified,
            String tenantId,
            String orderId) {

        if (!verified.audiences().contains(
                "https://orders-api.example.com")) {
            return false;
        }
        if (!verified.scopes().contains("orders:read")) {
            return false;
        }

        // Must check current ACL/tenant/user/client policy at the authoritative source.
        return lookupCurrentOrderPermission(
                verified.issuer(), verified.subject(), tenantId, orderId);
    }

    private boolean lookupCurrentOrderPermission(
            String issuer, String subject,
            String tenantId, String orderId) {
        throw new UnsupportedOperationException(
                "Implement trusted authorization policy");
    }
}
```

This snippet is **not end-to-end executable**. Its purpose is to clarify: JOSE verification yields a **trusted input foundation**; resource authorization is the subsequent responsibility.

### 21.2. Do Not Use One Generic Parser to Accept Every Token Kind

Wrong:

```text
JoseUtils.parseOrDecrypt(rawToken)
   -> ClaimsMap
   -> any endpoint accepts any claims
```

Better:

```text
OidcIdTokenValidator.validate(...)
OAuthAccessTokenValidator.validate(...)
OidcLogoutTokenValidator.validate(...)
EncryptedNestedTokenValidator.validateForRegisteredClient(...)

Each validator knows:
   trusted issuer/audience
   algorithms and key purpose
   token-type profile
   required claims and transaction binding
```

When using **Nimbus JOSE + JWT**, **Spring Security OAuth2 Resource Server**, or **OIDC Client**, prefer proven processors configured with trusted keys/metadata. Example code does not replace a full JOSE library.

## 22. Headers: Parse First, Never Trust First

A processor must read `alg`/`kid` to pick a key, yet that is only **candidate selection**:

```text
read bounded untrusted JOSE header
      |
      v
check accepted format, alg/enc/crit/type profile
      |
      v
lookup candidate key ONLY in trusted key store/JWKS
      |
      v
verify JWS / authenticate JWE
      |
      v
validate claims and token usage
```

### 22.1. `typ` Does Not Differentiate Tokens Alone

`typ=JWT` is overly generic. The OAuth JWT access token profile can use `typ=at+jwt` per RFC 9068, while OIDC ID tokens/logout tokens follow their own rules. Issuer/audience/required claims/context checks are still required.

### 22.2. `cty=JWT` in Nested JOSE

`cty` can signal an inner JWT. Yet accept only nested layers/algorithm combinations **defined by the profile**:

1. Outer JWE decryption/tag verification.
2. Inner content parsed with bounded depth/size.
3. Inner JWS verified using trusted issuer signing key.
4. Token-type-specific claims validation.
5. Resource/session permission checks.

Never assume `cty=JWT` means the plaintext was issued by a trusted issuer.

### 22.3. Protected and Unprotected Header Conflicts

In JOSE JSON Serialization, unprotected header parameters do not share the protected header's integrity boundary. If protected/unprotected fields conflict, duplicate illegally, or violate the profile, reject. Never use unprotected values to override trusted key/algorithm policy.

## 23. Private Key Compromise and Key Rotation

### 23.1. Issuer Private Signing Key Compromised

- Attacker can generate JWSs with valid signatures under the compromised key.
- Verifiers must remove the compromised key from trusted acceptance per incident plan.
- Manage JWKS cache/propagation, already-issued tokens, and denylist/grant state.
- Cannot be solved merely by changing client secrets or enabling JWE.

### 23.2. Recipient Private Decryption Key Compromised

- Attacker can decrypt JWE ciphertexts recorded for that key, depending on algorithm/profile.
- Privacy/PII of past payloads may be affected; rotating the key later does not restore confidentiality to already-decrypted data.
- If nested inner JWS uses a trusted issuer signing key that is **not compromised**, an attacker holding only the decryption key still cannot forge issuer signatures per profile.
- Rotate the encryption key, assess data exposure, and protect decryption endpoints/heaps/logs.

### 23.3. Shared HS256 Secret Compromised

Because verifier and signer share the secret, a secret compromise lets an attacker forge MACs/JWSs. Rotate the secret, audit issued tokens, limit per-consumer privileges, and avoid sharing one symmetric key widely.

### 23.4. HSM/KMS Does Not Replace Validation

HSM/KMS helps limit key exposure and audit cryptographic operations, yet the application must still verify issuer/audience/type, key purpose, claims, token revocation, and resource authorization. A compromised app authorized to call a decrypt service can still leak plaintext via logs.

## 24. Content Protection Is Different from Permission Protection

Illustrative JWT:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "https://orders-api.example.com",
  "scope": "orders:read",
  "tenant_id": "tenant-alpha",
  "iat": 1900000000,
  "exp": 1900000600
}
```

Even when properly signed and encrypted:

- `scope=orders:read` does not prove permission to read **order 42**.
- `tenant_id` is a custom claim whose semantics depend on the AS/RS contract.
- `roles=admin` can be stale once the user's role is revoked.
- Unexpired `exp` does not prove the grant has not been revoked.
- `sub` is not a globally unique identity across all issuers.
- A bearer token does not prove the requester holds a private key even if the ciphertext is encrypted.

A secure system requires **multiple layers**:

```text
JOSE cryptography:
   signature or authenticated encryption

Protocol:
   issuer, audience, token type, transaction/context binding

Lifecycle:
   expiry, revocation, sender proof, grant state

Business:
   current user/client/tenant/resource authorization

Operations:
   key rotation, cache, redaction, monitoring
```

Increasing key length or adding JWE **cannot compensate** for a missing layer.

## 25. Case Study A: JWS Access Token Leaks Personal Data

The AS issues a JWS containing:

```json
{
  "sub": "user-123",
  "email": "user@example.com",
  "phone_number": "+84-000-000-000",
  "home_address": "Example Street",
  "groups": ["finance", "admin-ops"],
  "aud": "https://orders-api.example.com"
}
```

A debug logger records the `Authorization` header on network errors. The team thought that because the JWS is signed, the payload is unreadable; in reality an attacker easily decodes the PII and can replay the bearer token while unexpired.

**Fix:** drop unnecessary claims, stop logging raw bearer tokens/PII, consider UserInfo/backend lookups, use JWE per recipient if genuine confidentiality is needed, and use BFF or sender binding/short TTL/revocation as appropriate.

**Conclusion:** JWE can protect confidentiality, yet **does not justify stuffing excessive PII into tokens**.

## 26. Case Study B: Forged Encrypted Token Accepted as Admin

Payments API publishes an RSA public encryption key. Middleware:

```text
decryptJweWithPrivateKey(...)
if plaintext.role == "admin":
    allow()
```

An attacker encrypts JSON `{"role":"admin"}` using that public key. The JWE has a valid tag, so the API decrypts it cleanly despite **having no issuer signature whatsoever**.

**Fix:** require an authenticated issuer source per profile, such as the issuer signing an inner JWS and encrypting an outer JWE; RS decrypts + verifies inner JWS + validates `iss/aud/exp/scope/type` and current authorization.

**Conclusion:** **Decryption success ≠ authentication success.**

## 27. Case Study C: Signing Key and Encryption Key Rotate Out of Sync

OP issues nested encrypted ID tokens:

```text
OP signs inner JWS with signing key S2
OP encrypts outer JWE for RP key E2
RP only has decryption private key E1
=> JWE decrypt fails before inner signature can be verified
```

If the team applies a "quick fix" by disabling signature validation, they break security without even solving the decryption failure.

**Fix:** separate OP signing key rotation from RP recipient encryption key rotation; deploy E2 private key before OP uses E2 public key; keep E1 during the overlap window; update trusted signing keys S1/S2 separately; monitor decrypt/verify errors internally **without exposing ciphertext/plaintext**.

## 28. When **Not** to Use JWE?

1. **No payload-level confidentiality requirement**: a JWS JWT with minimal claims, protected TLS, and proper token validation can be simpler.
2. **To prevent token replay**: a bearer JWE token can still be replayed if copied. Use PoP, TTL, audience, and grant state.
3. **For instant token revocation**: requires AS/RS token state, introspection, denylist, and cache TTL, not JWE.
4. **To hide all metadata**: JWE headers, token length, and network timing remain observable.
5. **To skip TLS**: no. TLS protects endpoint identity, full requests/responses, and mitigates many MITM threats.
6. **To skip XSS/CSRF controls**: JWE does not stop malicious scripts from calling APIs via an active session.
7. **To avoid RS private decryption key management**: opaque tokens with introspection or JWS JWTs may fit better.
8. **Hitting HTTP header size limits**: nested JWE is typically larger than JWS; reduce claims or adjust architecture rather than cramming in more ciphertext.

**Choose JWE for real confidentiality and trust-boundary requirements, not because the word "Encryption" sounds more secure.**

## 29. JWS/JWE and Token Security Test Matrix

Matrix assumptions:

- Trusted Issuer/OP: `https://auth.example.com`.
- OIDC client: `orders-web`.
- Resource server: `https://orders-api.example.com`.
- Trusted issuer signing public JWKS is registered.
- JWE recipient keypair for backend/RP is managed separately.
- Allowed algorithms are **a configured list**, never taken arbitrarily from tokens.
- Application maintains separate access-token validation, OIDC ID-token validation, and session/grant state.

Select cases below according to the **actual profile/algorithms**. A system does not have to enable all of JWS, JWE, and nested JWE; if a format is unsupported, the right behavior is **reject**.

### 29.1. Structure, Encoding, and Data Types

| # | Test Case | Expected Result |
| --- | --- | --- |
| 1 | JWS Compact with 3 segments, valid alg/key/signature | Verify succeeds and claims validation proceeds |
| 2 | JWE Compact with 5 segments, `alg/enc` match key/profile | Decrypt + tag authentication succeeds |
| 3 | JWS with wrong segment count | Reject |
| 4 | JWE with wrong segment count | Reject |
| 5 | JWE `alg=dir` with valid empty `encrypted_key` segment | Do not reject solely for empty segment; enforce policy |
| 6 | Token uses non-Base64url characters in encoded segment | Reject |
| 7 | Protected header is not a valid JSON object | Reject |
| 8 | Malformed claims JSON or nesting exceeds limit | Reject |
| 9 | Duplicate `aud` in JWT claims | Reject / consistent strict parsing policy |
| 10 | Duplicate `alg` in JOSE header | Reject ambiguous header |
| 11 | `exp` is a string instead of NumericDate | Reject per strict JWT profile |
| 12 | `email_verified` is string `"true"` | Do not treat as boolean verified |
| 13 | Oversized JWT exceeding byte limit | Reject before expensive crypto/JSON parsing |
| 14 | Nested token exceeding maximum allowed depth | Reject |
| 15 | JWS Compact payload decodes via Base64url but signature is invalid | Do not treat decode as verify |
| 16 | JWE ciphertext decodes but tag is invalid | Do not return plaintext / do not authenticate |
| 17 | JWS JSON Serialization sent to Compact-only endpoint | Reject unsupported format |
| 18 | JWE JSON Serialization sent to Compact-only profile | Reject unsupported format |
| 19 | Unencoded JWS payload/`b64` extension unsupported by profile | Reject |
| 20 | Header has `crit` extension not understood by verifier | Reject |

### 29.2. JWS Signatures, Algorithms, and Trusted JWKS

| # | Test Case | Expected Result |
| --- | --- | --- |
| 21 | JWS signed RS256 with right issuer key | Verify passes, followed by claims/purpose checks |
| 22 | One byte of JWS payload altered after signing | Verify fails |
| 23 | JWS protected header altered after signing | Verify fails |
| 24 | JWS signature bytes altered | Verify fails |
| 25 | `alg=none` on API requiring signed AT | Reject |
| 26 | `alg=HS256` when policy accepts only RS256 | Reject |
| 27 | RS public key bytes used as HS256 secret | Algorithm confusion test must fail |
| 28 | `alg=RS256` with EC key type | Reject key/alg mismatch |
| 29 | `kid` matches key in trusted JWKS | Use only that key candidate, verify signature |
| 30 | `kid` points to non-existent key | Fail closed / key refresh per policy |
| 31 | Header `jku` points to attacker JWKS | Do not fetch/trust attacker JWKS |
| 32 | Header `x5u` points to internal/cloud metadata | Block SSRF and untrusted key URLs |
| 33 | `kid=../../...` as file path | Never load files from untrusted kid |
| 34 | JWS signed by issuer B when transaction requires issuer A | Reject even if signature matches key B |
| 35 | Multiple keys share `kid` in trusted set | Do not pick arbitrarily; check key type/alg and ambiguity |
| 36 | Signing key rotates with proper overlap | Old/new tokens handled per trusted key policy |
| 37 | Issuer signing private key compromised | Key removed from trust, incident flow |
| 38 | HS256 verifier treated as verify-only despite holding secret | Review flags verifier has signing capability |
| 39 | Valid signature, wrong `aud` | Reject |
| 40 | Valid signature, expired `exp` | Reject |

### 29.3. JWE Confidentiality, Key Management, and Authentication Tag

| # | Test Case | Expected Result |
| --- | --- | --- |
| 41 | Valid JWE `RSA-OAEP-256/A256GCM` and recipient key | Decrypt/tag verify pass, then content validation |
| 42 | Valid JWE `dir/A256GCM` per trusted shared-key profile | Decrypt passes when direct-key policy aligns |
| 43 | JWE uses `enc` outside allowlist | Reject |
| 44 | JWE uses `alg` outside allowlist | Reject |
| 45 | JWE has `kid` pointing to decryption key outside recipient's authority | Reject |
| 46 | Recipient uses wrong private key | Decrypt fails |
| 47 | Attacker alters one byte of ciphertext | Tag/authentication fails |
| 48 | Attacker alters IV | Tag/decrypt fails |
| 49 | Attacker alters protected header | Authentication/key policy fails |
| 50 | Attacker alters tag bytes | Reject |
| 51 | JWE lacks required authentication tag | Reject per algorithm/profile |
| 52 | JWE uses fixed IV with same CEK | Security test catches IV reuse |
| 53 | Content encryption key has wrong size | Reject |
| 54 | JWE `alg=dir` has non-empty encrypted-key violating algorithm structure | Reject |
| 55 | JWE public encryption key allows attacker to craft ciphertext | Never treat decrypt pass as issuer auth |
| 56 | JWE has `zip` outside profile | Reject |
| 57 | JWE decompressed output exceeds limit | Reject DoS |
| 58 | Endpoint returns granular padding/tag/key errors to attacker | Security review fails; mitigate oracle |
| 59 | JWE uses legacy key transport outside allowlist | Reject |
| 60 | Recipient encryption key rotates E1→E2 | Decrypt new E2 tokens; E1 overlap per policy |

### 29.4. Nested Tokens, OIDC, and OAuth Profiles

| # | Test Case | Expected Result |
| --- | --- | --- |
| 61 | Outer JWE contains inner JWS signed by trusted OP | Decrypt + verify + claims checks pass |
| 62 | Outer JWE decrypt passes, inner JWS signature invalid | Reject |
| 63 | Outer JWE decrypt passes, wrong inner issuer | Reject |
| 64 | Outer JWE decrypt passes, wrong inner audience | Reject |
| 65 | Outer JWE holds attacker-crafted plain claims lacking required inner signature | Reject |
| 66 | Outer `cty=JWT` but inner content mismatches expected profile | Reject |
| 67 | Nested JWE/JWS exceeds allowed layers | Reject |
| 68 | JWS ID token has valid issuer, `aud` is another client | RP rejects |
| 69 | OIDC ID token has wrong nonce compared to authentication request | RP rejects |
| 70 | OIDC request has `max_age`, ID token missing/stale `auth_time` | RP rejects per profile |
| 71 | ID token sent as Bearer to Orders API | Resource server rejects |
| 72 | JWT access token used as OIDC ID token | RP rejects |
| 73 | OIDC Logout Token used instead of access token | RS rejects |
| 74 | OAuth AT has right `aud`, insufficient scope | RS rejects (`insufficient_scope`) |
| 75 | OAuth AT has right scope, user lacks permission for order 42 | RS rejects resource ACL |
| 76 | Access token has valid issuer, aud, exp, yet revoked | RS rejects when contract requires state check |
| 77 | Bearer JWE copied and replayed by attacker | PoP/revocation/TTL controls must block per SLO |
| 78 | DPoP-bound AT has valid JOSE signature, proof has wrong `htm/htu/ath` | RS rejects |
| 79 | mTLS-bound AT with wrong certificate | RS rejects |
| 80 | Refresh token JWE/JWS still within `exp`, family revoked | AS rejects refresh |

### 29.5. Key Lifecycle, Privacy, Operations, and Logging

| # | Test Case | Expected Result |
| --- | --- | --- |
| 81 | Private signing JWK appears in public JWKS | Security incident; key removed/rotated |
| 82 | Private decryption JWK returned via debug API | Security incident; key rotated/exposure assessed |
| 83 | Shared `k` symmetric key published in JWKS | Reject deployment, treat as secret leak |
| 84 | KMS service outage during JWE decryption | Fail closed; appropriate service error |
| 85 | JWKS endpoint times out while valid cached key exists | Follow bounded cache/trust policy; never trust untrusted fallback |
| 86 | JWE plaintext with PII logged after decryption | Test fails; redact and review retention |
| 87 | Raw JWS access token logged in Authorization header | Test fails; bearer replay risk |
| 88 | Token header `jku` triggers redirect to untrusted host | Do not follow/send token credentials |
| 89 | Token exceeds HTTP proxy header limit | Test catches rejection; minimize claims/change architecture |
| 90 | Nested JWE token causes unbounded repeated key lookups | Rate-limit/key candidate bounds |
| 91 | New signing key not yet fetched by RS | Rollout/key distribution handled with controls |
| 92 | RP private decrypt key E1 compromised after E2 rotation | Assess decryptability of old ciphertexts |
| 93 | Decryption error response contains partially decrypted plaintext | Security fails; no leak |
| 94 | JWKS contains two keys with different `use` and same `kid` | Never misuse signing/decryption key purpose |
| 95 | Token carries unneeded PII despite JWE encryption | Data minimization review requires trimming claims |
| 96 | AS signs JWT AT with valid signature, user disabled | RS business/current policy still rejects |
| 97 | Session cookie/JWE unexpired after logout-all | Session epoch/state check rejects per SLO |
| 98 | Attacker presents token repeatedly across regions | Replay/issuer/aud/state/PoP controls aligned |
| 99 | AS changes issuer identifier while keeping the same key | RS must not skip issuer equality; migration contract needed |
| 100 | JWE tag valid, payload is not a validated JWT | Do not create principal/authorization |

### 29.6. End-to-End Pipeline Testing

```text
Step A:
  AS creates a minimal access-token claims set.

Step B:
  AS signs it with configured issuer key -> JWS AT.

Step C:
  Client sends AT to Orders API over TLS.

Step D:
  RS validates JWS, issuer, audience, expiry, scope, token type.

Step E:
  RS checks DPoP/mTLS/state if required, then current order ACL.

Optional encrypted profile:
  AS signs inner JWT -> JWS.
  AS encrypts inner JWS for recipient -> JWE.
  Recipient decrypts, verifies inner JWS and validates claims.

Attack simulations:
  tamper header/payload/tag,
  change issuer/audience/type,
  swap key/algorithm,
  replay token and revoke grant,
  test key rotation and logs.
```

A test asserting only "Base64url decodes to JSON" or "AES decrypts to text" is **insufficient** to prove a security token is safe.

## 30. Three Design Thought Exercises

### 30.1. Exercise A — Choosing Protection for Orders API

**Requirement:** RS needs to read `sub`, `aud`, `scope`, and `exp`; clients must not view personal data. No PII is inside the token.

**Question:** Is JWE needed?

**Suggested solution:** A JWS JWT access token with minimal claims, TLS, audience/scope validation, and token lifecycle policy may suffice. JWE adds little benefit without an additional confidentiality requirement. If the client should not see even minimal claims, **opaque tokens + introspection** are also worth considering.

### 30.2. Exercise B — RP Must Receive an Encrypted ID Token

**Requirement:** OP and RP agree under contract that an ID token carrying personal data may be read only by the RP backend.

**Appropriate conceptual sequence:**

```text
OP:
  1. Build ID token with required claims.
  2. Sign as required by OIDC/client registration.
  3. Encrypt for RP public encryption key.
  4. Send JWE via trusted OAuth/OIDC flow.

RP:
  1. Validate transaction/state/PKCE as appropriate.
  2. Decrypt JWE using registered private key.
  3. Verify OP's inner signature when required.
  4. Validate iss, aud, sub, exp, iat, nonce and conditions.
  5. Create app session, avoid PII leakage.
```

**Risk:** Decrypting JWE and immediately reading `email` to auto-link accounts without verifying trusted issuer/subject or accounting for email changes.

### 30.3. Exercise C — Stolen Refresh Token

**Requirement:** An issued RT leaks; AS uses refresh token rotation.

**Question:** Is switching the RT from JWS to JWE enough?

**Suggested solution:** No. If an attacker holds the raw encrypted RT, they can **present the raw token** to the AS if it is bearer. The AS needs client/grant binding, rotation/sender constraining, reuse detection, absolute/idle expiration, and revocation. JWE hides token contents if the payload holds secrets, not replacing server-side lifecycle controls.

## 31. Production Review Checklist

1. **Need:** JWS for integrity/authentication, JWE for confidentiality, or is an opaque token a better fit?
2. **Data minimization:** Do claims contain only truly necessary information?
3. **Format:** Exactly which Compact/JSON Serialization does the API support?
4. **Algorithms:** Are `alg/enc` allowlists pinned per issuer, recipient, and token profile?
5. **No downgrade:** Are `alg=none`, unsigned JSON fallbacks, and unsupported legacy algorithms blocked?
6. **Key trust:** Are trusted issuer/JWKS URIs configured/discovered safely rather than read from untrusted tokens?
7. **Key purpose:** Are JWK `kty/use/alg/kid` checked, never arbitrarily using signing keys as encryption keys?
8. **No key URL injection:** Do `kid/jku/x5u` avoid filesystem/SSRF/key substitution?
9. **JWS:** Is signature/MAC verified on exact signing input before trusting claims?
10. **JWE:** Is plaintext released only after authenticated decryption/tag checks succeed?
11. **Nested:** When issuer signature is required, is the inner JWS verified after JWE decryption?
12. **OIDC:** Does the ID token validate `iss/sub/aud/exp/iat/nonce/auth_time` per response type?
13. **OAuth:** Does the resource server accept access tokens only with exact audience/scope/type/profile?
14. **Type confusion:** Are ID/AT/RT/logout tokens prevented from crossing roles?
15. **Claims parser:** Are JSON duplicates, type errors, and NumericDate handled strictly?
16. **JOSE header:** Are `crit/cty/typ` enforced per profile; unknown critical extensions rejected?
17. **Depth/size limits:** Are nested tokens, claim counts, decoded length, and decompression bounded?
18. **IV/CEK:** Does the library generate/use CEK/IV per algorithm; never reusing AES-GCM IV with the same CEK?
19. **Compression:** Is `zip` disabled unless needed with side-channel/DoS controls?
20. **TLS:** Do OAuth/OIDC/RS endpoints use HTTPS with certificate/hostname verification?
21. **Key storage:** Are private signing/decryption keys in an appropriate KMS/HSM/secret store?
22. **Public JWKS:** Are private JWK fields and symmetric keys absent?
23. **Rotation:** Are separate rotation paths with overlap maintained for issuer signing keys and recipient encryption keys?
24. **Compromise:** Do playbooks exist for signing/decryption/symmetric key leaks and token revocation?
25. **Lifecycle:** Do AT/RT revocation, introspection, expiration, and cache TTLs meet SLOs?
26. **Sender proof:** Are DPoP/mTLS verified for bearer-replay risk when tokens are bound?
27. **Authorization:** Are scope/tenant/record-level permissions checked independently?
28. **Privacy:** Are raw tokens, ciphertexts, plaintexts, PII, and private keys kept out of logs/traces?
29. **HTTP headers:** Do JWE/nested token sizes fit within hop/proxy/header budgets?
30. **Monitoring:** Are key usage, decrypt failures, signature failures, replay, and suspicious token types audited?
31. **Error handling:** Do crypto failures avoid creating decryption oracles or leaking plaintext?
32. **Testing:** Are invalid alg, wrong key, tampering, wrong issuer/audience/type, key rotation, revocation, and the 100-case matrix executed?

## 32. Summary

**JWS and JWE are two JOSE tools with distinct purposes**:

- **JWS:** protects **integrity and authenticity under a signing/MAC key**, yet **does not encrypt the payload**. JWS Compact typically has **three parts**: protected header, payload, signature/MAC.
- **JWE:** protects **confidentiality and integrity of encrypted content**, yet **does not inherently prove the issuer** in a recipient-public-key encryption model. JWE Compact has **five parts**: protected header, encrypted key, IV, ciphertext, and authentication tag.
- **Nested signed-then-encrypted JWT:** when a profile requires both **issuer authentication** and **payload confidentiality**, the issuer signs an inner JWS and encrypts an outer JWE; the recipient decrypts, verifies the inner signature, and then checks token claims.

Regardless of mechanism, **a token is trusted only after fully validating issuer, audience, timestamps, token purpose, scope, and context**. JWS/JWE do not prevent bearer token theft/replay, replace revocation/refresh-token rotation, replace HTTPS, keep role/tenant claims fresh, or grant per-resource permissions.

To build secure tokens in OAuth 2.0/OIDC, **select the format according to trust boundaries and confidentiality requirements**, use vetted JOSE/OIDC libraries, restrict algorithms/keys, test key rotation, and keep **cryptography – authentication – authorization – token lifecycle** as separate layers.

## Further Standard References

- **RFC 7515 — JSON Web Signature (JWS):** protected header, signing input, Compact/JSON Serialization, signature verification.
- **RFC 7516 — JSON Web Encryption (JWE):** protected header, encrypted key, IV, ciphertext, authentication tag, AAD, and key management.
- **RFC 7517 — JSON Web Key (JWK):** representation of public/private/symmetric keys, JWKS, `kid/kty/use`.
- **RFC 7518 — JSON Web Algorithms (JWA):** JOSE `alg/enc`, cryptographic algorithms, and parameters.
- **RFC 7519 — JSON Web Token (JWT):** claims, NumericDate, nested JWT, issuer/audience/subject, and token validation.
- **RFC 8725 — JSON Web Token Best Current Practices:** algorithm confusion, cross-JWT confusion, key trust, cryptographic agility, and validation.
- **RFC 7797 — JWS Unencoded Payload Option:** `b64` extension and interoperability/protocol handling conditions.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** profile and token-type-specific validation for JWT ATs.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth grants, access/refresh tokens, and client/RS roles.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer replay risks and how tokens are presented to RSs.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** token leakage/replay, key/token lifecycle, and OAuth protections.
- **RFC 7662 — OAuth 2.0 Token Introspection:** confirming active status of opaque/JWT tokens when supported by AS.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token/grant revocation mechanisms.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained AT/RT and per-request proofs.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** certificate-bound tokens and client authentication.
- **OpenID Connect Core 1.0:** ID token signing/encryption, OIDC claims validation, and client registration.
- **OpenID Connect Discovery 1.0:** trusted OP metadata and `jwks_uri`.
- **OpenID Connect Dynamic Client Registration 1.0:** ID token signing/encryption algorithm preferences and recipient key configuration.
- **OWASP JSON Web Token Cheat Sheet / OAuth2 Cheat Sheet / Cryptographic Storage Cheat Sheet:** JOSE/JWT deployment, key management, logging, token storage, and crypto anti-patterns.
