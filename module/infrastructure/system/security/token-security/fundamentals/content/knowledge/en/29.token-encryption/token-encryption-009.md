# Checking algorithm policy

## Learning Objectives

After this lesson, you will be able to:

- Explain that an **algorithm policy** is a set of trust rules defined by the application before processing a token, rather than an algorithm choice dictated by the sender.
- Distinguish **JWE alg (key management algorithm)** from **JWE enc (content encryption algorithm)**, and distinguish both from **JWS alg (signature/MAC algorithm)**.
- Read the **five-part JWE Compact Serialization** structure; understand the protected header, encrypted key, IV, ciphertext, authentication tag, and the role of Additional Authenticated Data (AAD).
- Design an allowlist scoped by **issuer, token type, audience, recipient, key ID, key use, environment, and alg–enc pair**; enforce deny-by-default.
- Recognize risks when allowing **RSA1_5**, switching algorithms arbitrarily, using **alg=dir** under the wrong key model, selecting PBES2 based on weak passwords, or handling **zip/crit/jku/jwk/kid** unsafely.
- Explain why **successful JWE decryption does not prove that the Authorization Server issued the token**; an issuer authentication source is needed, such as an inner signed JWT in an appropriate nested JWT structure.
- Verify AEAD, nonce/IV uniqueness, key length, authentication tag, protected header, and decryption-oracle errors.
- Build an illustrative Java/Nimbus JOSE pipeline, negative tests, and a production checklist for OAuth 2.0/OIDC token encryption.

## 1. Why does token encryption need an algorithm policy?

Suppose a system receives an encrypted JWT from an identity service. The token may contain claims about the user, client, audience, scope, lifetime, or information that must remain confidential. The Resource Server or a party authorized to decrypt must ensure:

1. **Algorithms are pre-approved by internal policy**, never chosen solely from the caller-supplied header.
2. **Decryption keys belong to the right recipient and right purpose**, never fetched from an untrusted source.
3. **Ciphertext and protected header are integrity-authenticated** in the way required by the JWE profile.
4. **Decrypted contents were genuinely created by a trusted issuer**, rather than merely being data encrypted to a public key anyone can obtain.
5. **Claims satisfy token validation and authorization**, including issuer, audience, token type, exp, scope, principal, tenant, and resource policy.

An **algorithm policy** determines which algorithms and keys the application is allowed to use in that context. It is part of the **trust boundary**, not a performance knob or a “support as many algorithms as possible” list.

### Example of a token received from outside

A token has a protected header:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "orders-decrypt-key-2026-11",
  "cty": "JWT"
}
~~~

This is metadata describing how to process the token that **the sender can construct freely**. The recipient may follow the header only if it **matches the preconfigured policy** for Orders, issuer, recipient, key, and token format.

Do not use logic like:

~~~text
alg = incomingJweHeader.alg
enc = incomingJweHeader.enc
key = findAnyKeyByKid(incomingJweHeader.kid)
decryptUsingWhateverWasRequested(alg, enc, key)
~~~

This design turns an untrusted header into a command that dictates algorithm and key selection. The consequences can include **downgrade, key confusion, resource exhaustion, oracle exposure, or accepting the wrong token type**.

## 2. JWE and JWS have different properties

**JWS (JSON Web Signature)** provides integrity and origin authentication based on a signature/MAC tied to key trust. **JWE (JSON Web Encryption)** encrypts content and provides integrity/authenticity protection for the ciphertext according to the algorithm/key profile. The two mechanisms do not automatically replace each other.

| Mechanism | What does header alg mean? | Primary effect | What it does not guarantee by itself |
| --- | --- | --- | --- |
| **JWS HS256** | HMAC-SHA256 to create/verify a MAC. | Integrity and authentication of a party knowing the secret. | Payload confidentiality, replay protection, API permissions. |
| **JWS RS256/PS256/ES256** | Digital signature algorithm of the issuer. | Integrity and signing origin via private/public key trust. | Claim encryption, automatic token revocation. |
| **JWE RSA-OAEP-256** | Key management algorithm: protects the Content Encryption Key for the recipient. | Securely transports the CEK to the recipient holding the matching private key. | Automatically authenticating the sender as the AS. |
| **JWE dir** | Uses a preconfigured symmetric key directly as the CEK. | Protects content using the enc algorithm. | Creating a trust anchor by itself or staying safe if the secret is distributed too broadly. |
| **JWE ECDH-ES** | Key agreement to derive a key per JOSE. | Establishes keying material for the recipient. | Automatically authenticating the issuer of the claims. |

### Compact JWS: three parts

~~~text
BASE64URL(protectedHeader)
.
BASE64URL(payload)
.
BASE64URL(signature)
~~~

### Compact JWE: five parts

~~~text
BASE64URL(protectedHeader)
.
BASE64URL(encryptedKey)
.
BASE64URL(initializationVector)
.
BASE64URL(ciphertext)
.
BASE64URL(authenticationTag)
~~~

**Some JWE algorithms such as dir have an empty encryptedKey segment** per the specification. Do not treat that as a truncated token or automatically dangerous; inspect the exact algorithm/profile.

JWE also has **JSON Serialization**, which can support multiple recipients and representations different from Compact Serialization. Do not use a five-part parser arbitrarily for every variant; each endpoint must declare the exact serialization it supports.

## 3. JWE alg and enc must be checked both independently and as pairs

In JOSE, a JWE **alg** is not a signature like a JWS alg.

### alg: how the Content Encryption Key is provided

The **Content Encryption Key (CEK)** is the key used to encrypt the token content. The **alg** algorithm determines how the CEK is generated, transported, wrapped, or derived for the recipient.

For example:

- **RSA-OAEP-256:** The CEK is encrypted/wrapped for the recipient using RSA-OAEP with SHA-256 per JWA.
- **ECDH-ES:** The CEK is derived via ECDH-ES; in direct agreement mode, the encryptedKey part is empty.
- **ECDH-ES+A256KW:** Uses key agreement followed by AES-256-KW key wrapping to protect the CEK.
- **dir:** A preconfigured symmetric key becomes the CEK; there is no separate CEK wrapping step.
- **A256GCMKW:** An AES-GCM key wrapping algorithm; not A256GCM content encryption despite the similar name.

### enc: how the content is encrypted

**enc** specifies the content encryption algorithm, such as:

- **A256GCM:** AES-256-GCM, an AEAD algorithm with an IV and authentication tag.
- **A128GCM:** AES-128-GCM if permitted by the profile.
- **A128CBC-HS256/A256CBC-HS512:** Standardized JOSE authenticated encryption compositions; do not assume they are unauthenticated AES-CBC without MAC. However, do not enable them unless the system has a requirement/profile and a solid implementation.

### Example of valid pairs under a hypothetical policy

| Recipient/profile | Allowed alg | Allowed enc | Notes |
| --- | --- | --- | --- |
| Orders confidential JWE | **RSA-OAEP-256** | **A256GCM** | Recipient holds the private RSA decrypt key. |
| Internal BFF symmetric JWE | **dir** | **A256GCM** | Dedicated 256-bit key per recipient and purpose. |
| Partner JWE profile with ECDH | **ECDH-ES** | **A256GCM** | Only when key agreement, curve, and JOSE implementation are approved. |

**This table is a policy example**, not a recommendation that every application support all three pairs. A real system might **allow only a single pair**.

### Check pairs, not just two separate lists

Suppose the intended policy allows:

~~~text
Allowed pair 1: RSA-OAEP-256 + A256GCM
Allowed pair 2: dir          + A128GCM
~~~

If you only check:

~~~text
alg in {RSA-OAEP-256, dir}
AND enc in {A256GCM, A128GCM}
~~~

you may inadvertently allow **dir + A256GCM** or **RSA-OAEP-256 + A128GCM**, even though neither was evaluated in the profile. Enforce an **allowlist of alg–enc pairs**, combined with key identity and token purpose.

## 4. The pre-authentication header is untrusted input

A JWE recipient must read the header to know how to process the token, but **must not confuse reading the header with trusting the header**.

An attacker can craft a token containing:

~~~json
{
  "alg": "dir",
  "enc": "A128GCM",
  "kid": "some-other-key",
  "zip": "DEF"
}
~~~

**The header is only integrity-trusted after the token passes the corresponding cryptographic verification.** Before that, it may only be used as a **controlled hint** to select an algorithm/key within the pre-approved set.

Rules:

1. Check header syntax/length, token part count, and size limits.
2. Reject out-of-policy alg/enc names **before** performing expensive operations.
3. Bind kid to a **trusted recipient key registry**; never use it as a file path or URL.
4. Check key type/key use/key_ops, size, allowed algorithms, and revocation status.
5. Only use the plaintext after JWE authentication/decryption succeeds.
6. **After decryption**, still validate issuer and claims per the token profile.

### Protected header and AAD

For JWE Compact, the Base64URL-encoded protected header is used as **Additional Authenticated Data (AAD)** in the JWE authenticated encryption mechanism.

~~~text
AAD = ASCII(BASE64URL(UTF8(protectedHeaderJson)))
~~~

If an attacker modifies the protected header while keeping the old IV/ciphertext/tag, authenticated encryption verification must fail, barring a cryptographic forgery.

However, **AAD alone does not authenticate the identity of the token creator** when anyone can use the recipient's public encryption key to construct a new JWE with a valid tag. This is the difference between **ciphertext authenticity under the encryption key** and **issuer origin authentication**.

## 5. Write policy from the trust boundary, not from input

A sound policy needs to know in advance:

- **Expected issuer / source:** Which entity is authorized to issue this token?
- **Expected recipient:** Which service is actually authorized to decrypt?
- **Token purpose/type:** Access token, ID token, assertion, or an encrypted internal envelope?
- **Allowed serialization:** Compact JWE, JSON JWE, or nested JWT per profile?
- **Allowed alg–enc pairs:** Explicitly by pair.
- **Allowed key identities:** Recipient key fingerprint/key handle, issuer, environment, and key use.
- **Maximum token/header/plaintext sizes:** Prevent resource exhaustion.
- **Nested signature requirement:** Is an inner signed JWT or equivalent sender authentication mandatory?
- **Compression/critical header rules:** Are zip, crit, or extensions permitted?
- **Expiry/revocation rules:** Key rotation, token status, scope, audience, and business permission.

Example **internal** policy representation, not a JOSE standard:

~~~yaml
profile: orders-confidential-access-token
recipient: orders-api
expectedIssuer: https://identity.example.test
acceptedSerialization: JWE_COMPACT
allowedPairs:
  - alg: RSA-OAEP-256
    enc: A256GCM
    recipientKeyPurpose: token-decryption
    keyType: RSA
requireNestedSignedJWT: true
innerJwsAlgorithms:
  - PS256
expectedInnerTokenType: at+jwt
expectedAudience: https://orders.example.test/api
allowCompression: false
rejectUnknownCriticalHeaders: true
maxCompactTokenBytes: 16384
maxPlaintextBytes: 8192
~~~

**The numeric limits are illustrative examples** and must be tuned to the actual profile and resources. Policy must never be copied straight from client-asserted claims or headers.

### Why can't the issuer be taken solely from the JWE header?

A JWE encrypted for Orders using Orders' public key can be created by **any party that knows the public key**. Therefore, an issuer assertion inside the plaintext **must not be trusted merely because decryption succeeded**. An inner JWS signature from the issuer, dedicated sender authentication, or equivalent protocol provenance is required.

## 6. A strict allowlist configuration

~~~text
PROFILE orders-jwe-at:
  serialization = JWE Compact
  outer alg      = RSA-OAEP-256
  outer enc      = A256GCM
  outer recipient key = Orders decrypt key(s) from trusted registry
  outer cty      = JWT
  zip            = not allowed
  crit           = none unless explicitly supported
  inner format   = JWS signed JWT
  inner JWS alg  = PS256
  inner issuer   = https://identity.example.test
  inner type     = at+jwt
  inner audience = https://orders.example.test/api
  claims         = exp/nbf/iat/scope/client_id/sub per profile
  state          = active token and trusted keys according to policy
~~~

**Deny-by-default:** Reject any token that does not match the profile. There is no “try RSA, if that fails try dir, if that fails try another parser” sequence.

### Why is key purpose necessary?

A private RSA key might technically fit the format for multiple mechanisms, yet the system must separate:

- **AS signing key:** Used to sign access tokens/ID tokens.
- **Orders decryption key:** Used to decrypt JWEs intended for Orders.
- **mTLS private key:** Used for TLS client/server authentication.
- **Client assertion key:** Used for private_key_jwt.

Do not use the **AS signing private key** as a JWE recipient decrypt key just because both are RSA, unless there is an explicit profile and dedicated security review; separating keys limits blast radius when one purpose is compromised.

## 7. Example of a sound processing flow

~~~mermaid
sequenceDiagram
    participant AS as Authorization Server
    participant K as AS Signing Key
    participant RK as Orders Public Encryption Key
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant REG as Trusted Policy/Key Registry

    AS->>AS: Validate grant, scope, audience, token type
    AS->>K: Sign inner JWT with issuer signing key
    K-->>AS: Inner JWS
    AS->>RK: Encrypt inner JWS into JWE per allowlist
    RK-->>AS: Outer JWE Compact
    AS-->>C: Encrypted access token
    C->>RS: Token over HTTPS
    RS->>REG: Fetch policy and recipient trusted key state
    REG-->>RS: RSA-OAEP-256 + A256GCM only, right-purpose key
    RS->>RS: Check header alg/enc/kid/cty, sizes
    RS->>RS: Decrypt/authenticate outer JWE
    RS->>RS: Verify inner JWS using trusted issuer public key
    RS->>RS: Validate iss/aud/typ/exp/scope/permission
    RS-->>C: Authorized response or deny
~~~

This flow uses **sign-then-encrypt** for a sensitive JWT, which is a useful design pattern when both **confidentiality and issuer authentication** are required. Do not assume every JWE in every protocol must be a nested JWS; follow the agreed profile. If another model is chosen, a reliable mechanism is still needed to authenticate who sent the content.

## 8. RSA-OAEP-256: enforcing policy at the key-management layer

For JWE using **RSA-OAEP-256 + A256GCM**, there are two layers:

1. JWE generates a 256-bit **Content Encryption Key (CEK)** suitable for A256GCM.
2. The CEK is wrapped with **RSA-OAEP-256** under the recipient's public encryption key; the content is encrypted with AES-256-GCM.

~~~text
Issuer / encrypting party:
    CEK <- cryptographic RNG
    IV  <- unique nonce according to GCM policy
    encryptedKey <- RSA-OAEP-256(recipientPublicKey, CEK)
    ciphertext, tag <- AES-256-GCM(CEK, IV, plaintext, protectedHeaderAAD)
    emit Compact JWE

Recipient:
    trusted private key selection under issuer/recipient policy
    CEK <- RSA-OAEP-256-Decrypt(recipientPrivateKey, encryptedKey)
    plaintext <- GCM-Decrypt-and-Verify(CEK, IV, ciphertext, tag, AAD)
    if any step fails: reject uniformly
~~~

This is a conceptual model; **do not implement RSA padding, AES-GCM, or JWE serialization yourself** in application code.

### Conditions that must be checked

| Condition | Reason |
| --- | --- |
| **Exact alg RSA-OAEP-256** | Do not automatically accept RSA1_5 or other RSA-OAEP variants when policy allows only RSA-OAEP-256. |
| **Exact enc A256GCM** | CEK length/tag/IV and content confidentiality must match the profile. |
| **RSA key type and key size** | Do not use HMAC/EC keys or weak/wrong-purpose RSA keys. |
| **Recipient private key** | Only the service authorized to decrypt uses it; never mix with AS signing keys. |
| **kid in recipient key registry** | Never read files/keys from an arbitrary header path. |
| **Authenticated decryption** | Only use plaintext after verifying the authentication tag. |
| **Uniform error handling** | Limit differences across padding/CEK/tag errors that could act as a decryption oracle. |

### RSA1_5 and padding-oracle risk

JOSE historically defined **RSA1_5** for key management, but new deployments should **avoid selecting it** due to Bleichenbacher/padding-oracle risks when error handling is unsafe. For legacy migrations/tokens, conduct a threat review and follow JOSE/RFC 8725 guidance; do not enable RSA1_5 by default merely because the library supports it.

**RSA-OAEP-256 also requires a safe library, decryption error hygiene, and proper key sizes.** Never claim that merely changing an alg string is enough to eliminate every side channel.

## 9. ECDH-ES, dir, and AES Key Wrap: do not mix trust models

### ECDH-ES

**ECDH-ES** relies on Elliptic Curve Diffie-Hellman and a JOSE KDF to derive keying material. Recipient public/private keys may be EC/OKP per supported algorithms/profiles.

Two modes must be distinguished:

- **Direct ECDH-ES:** The derived key is used directly as the CEK for enc; the encryptedKey part is empty.
- **ECDH-ES+A256KW:** Derived keying material is used as a Key Encryption Key to wrap a separate CEK; encryptedKey carries the wrapped CEK.

Do not swap **ECDH-ES+A256KW** for **ECDH-ES** simply because both headers contain “ECDH”. Verify the exact curve, key type, ephemeral public key parameters, key derivation, and context per JWA.

**An ECDH-ES JWE created by someone using the recipient's public key still does not prove the origin of the claims.** Key agreement protects key establishment; an inner signed JWT or equivalent sender-authentication mechanism may still be required.

### dir: using a symmetric key directly as the CEK

With:

~~~json
{
  "alg": "dir",
  "enc": "A256GCM",
  "kid": "bff-direct-key-v2"
}
~~~

JWE uses a **preconfigured symmetric key** as the CEK, sized to match enc. There is no separate encrypted key in Compact Serialization.

Notes:

- Only accept dir if a **shared key already exists for the right purpose and recipient**.
- For A256GCM, the CEK must be exactly **256 bits**.
- **Never use a password or homemade string** as the CEK and claim AES-256 security.
- AES-GCM nonce/IV values must never repeat under the same key; manage encryption counts and rotation.
- When multiple services know the key, any of those services can produce a valid ciphertext/tag; it cannot uniquely prove the AS was the issuer.

**Never switch from RSA-OAEP-256 to dir simply because the JWE header asks for it.** That changes the trust model and key possession model, not just the formatting.

### AES Key Wrap and AES-GCM Key Wrap

Algorithms such as **A128KW/A256KW** and **A128GCMKW/A256GCMKW** are key management algorithms that wrap a CEK. They differ from **enc=A256GCM**, which encrypts the payload.

If a profile supports AES-GCM Key Wrap, validate the accompanying nonce/tag and JWE header parameters, and never reuse values intended for content encryption arbitrarily.

### PBES2 and password-derived keys

JOSE also defines **PBES2-HS256+A128KW** and related variants. They derive a key from a password using a salt and iteration count. An Internet-facing endpoint handling JWTs should not enable PBES2 just because the library offers it:

- Low-entropy passwords create an offline guessing surface.
- Header iteration counts and KDF parameters can be abused for **DoS** if accepted arbitrarily.
- Requires password policy, CPU/iteration limits, salt length checks, and a dedicated profile assessment.

For AS-managed OAuth access tokens, **strong random keys and pre-agreed key management algorithms** are generally much more suitable than open-ended password-based JWE.

## 10. A256GCM: authentication tag and nonce are not optional details

AES-GCM belongs to **AEAD: Authenticated Encryption with Associated Data**. It protects:

- **Confidentiality** of the plaintext.
- **Integrity of the ciphertext and AAD** when the tag is properly verified.

JWE A256GCM has a 256-bit key length, a GCM IV, and an authentication tag per profile. GCM typically uses a **96-bit IV** and **128-bit** tag for JWE AES-GCM algorithms per JWA.

### Why does IV uniqueness matter?

Reusing the same **(CEK, IV)** pair with AES-GCM can catastrophically break confidentiality and integrity. In JWE, generating a fresh CEK per token in many key-management modes lowers pair-collision risk, whereas **alg=dir** reuses the same CEK across many tokens and therefore especially demands nonce uniqueness management and key rotation.

~~~text
Bad:
    key = fixed-256-bit-key
    iv  = 12 zero bytes
    encrypt token T1
    encrypt token T2 with same key, same iv

Required:
    CEK and IV generated according to the chosen JOSE profile
    never repeat (same CEK, same GCM IV)
    rotate key / enforce message limits
~~~

Never construct an IV from collision-prone timestamps, PIDs, or unsynchronized counters across multiple replicas. A secure random IV can be appropriate within calculated invocation limits, but does not guarantee collision freedom across unbounded usage; evaluate the nonce strategy against your library/provider.

### The tag must be checked before using plaintext

Wrong:

~~~text
plaintext = AES_GCM_decryptWithoutCheckingTag(...)
parseClaims(plaintext)
grantAccess()
checkTagLater()
~~~

Right:

~~~text
plaintext = AuthenticatedDecrypt(key, IV, ciphertext, AAD, tag)
if decryptOrTagValidationFails:
    REJECT
else:
    parseAndValidateInnerToken(plaintext)
~~~

**Never stream unauthenticated data into business logic.** If a library supports streaming AEAD, ensure the application never makes decisions on bytes before tag verification finishes.

### AAD protects the header, not issuer authenticity

An attacker who has Orders' public encryption key can construct:

~~~text
new protected header
new CEK
new IV
new plaintext claims
new ciphertext + valid GCM tag
~~~

That can be a **cryptographically valid** JWE. Without an inner signature or designed sender-origin control, Orders must not trust the claims as issued by the AS.

## 11. Key selection policy: kid, key use, JWKS, and issuer

The JWE protected header may include **kid** (key identifier), but kid is **untrusted input prior to verification**.

### Safe key selection

~~~text
trustedProfile = Orders JWE AT
allowedPairs = {(RSA-OAEP-256, A256GCM)}
trustedRecipientKeyRegistry = Orders decrypt keys
allowedKeyUse = decrypt / enc
allowedIssuer = https://identity.example.test

1. Parse header with strict size/format limits.
2. Verify alg/enc exactly in allowedPairs.
3. Resolve kid only within trustedRecipientKeyRegistry.
4. Enforce algorithm, key type, purpose, status and recipient.
5. Decrypt/authenticate with a trusted private key.
6. Verify issuer origin of inner content and claims.
~~~

**A Key ID is neither a key nor an authorization.** Use kid only as an index into a preconfigured registry, never turning it into a file path, SQL clause, or remote URL.

Wrong:

~~~text
privateKey = readFile("/keys/" + header.kid)
publicKey = download(header.jku)
key = allIssuersGlobalMap[header.kid]
~~~

These patterns can lead to path traversal, SSRF, key confusion, or trust-boundary collapse.

### Embedded jwk, jku, x5u, x5c

JOSE header parameters for public keys/certificates have specific profiles. **Do not trust self-asserted keys inside a token as a trust anchor.** With JWE, a recipient should never pull a public key attached to the token to arbitrarily establish a decryption key or verify an issuer.

If a system supports trusted key URLs, those URLs must be configured/allowlisted from a trusted source, with TLS/hostname verification, SSRF protections, issuer/recipient binding, caching, and consistent policy. Never follow HTTP redirects to token-controlled hosts.

### Key use and key_ops

A JWK can specify:

- **use=enc:** Key for encryption/key management.
- **use=sig:** Key for signatures.
- **key_ops:** Operations such as encrypt/decrypt/wrapKey/unwrapKey or sign/verify.

The recipient must ensure metadata, algorithm, key type, and HSM/KMS permissions **do not conflict**; never use an AS signing RSA key as a private decrypt key just because it is technically also RSA.

### Key revocation

A compromised recipient key may require **disabling decrypt** and removing it from accepted JWE profiles, though deleting old keys will affect **as-yet-undecrypted JWEs**. A compromised signing key requires revoking **verification trust** at the RS; these are two distinct incident types.

## 12. JOSE protected header: typ, cty, crit, zip

### typ: token/container type

**typ** can help indicate the object type per profile, but does not replace cryptographic checks or semantic validation. If a system expects a JWE access token, explicitly define both the expected outer type and inner type, rather than treating caller-declared typ as a pass to skip validation.

### cty=JWT in a nested JWT

When JWE plaintext contains an inner JWT, the outer header typically uses:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "cty": "JWT",
  "kid": "orders-decrypt-key-v3"
}
~~~

**cty=JWT is only a protected content-type signal verified after JWE authentication**; it does not prove the inner payload is a validly signed JWT. You must actually parse, verify the inner JWS, and validate claims.

### crit: critical extensions

JOSE can use **crit** to list header parameters that the processor must understand. If a critical parameter is unsupported, you **must reject** per JOSE rules rather than ignoring it and still processing the token.

- Do not automatically enable out-of-profile extensions.
- Do not silently accept unrecognized fields in crit.
- Do not treat crit as a way for a sender to request bypassing alg/enc validation.
- If critical extensions are not permitted, adopt a simple policy: reject tokens that use crit.

### zip: compression can cause resource exhaustion

Some JWE profiles support **zip=DEF** to compress plaintext before encryption. Compression before encryption introduces risks:

- **Decompression bombs:** Small ciphertexts expanding into massive payloads.
- CPU/memory costs exceeding service budgets.
- Size-related side channels in certain threat models when compressing secrets alongside attacker-controlled data.

You should **reject zip unless the profile genuinely requires it**. If enabled, bound compressed size, decompressed size, ratio, and recursion/processing budgets, and **only decompress after authenticated decryption**.

### Do not normalize the header after malformed parsing

When a parser encounters a malformed JWE, it should not try to “fix” Base64URL, add missing segments, try JWS then JWE, or drop unknown headers. Determine serialization and profile from the endpoint and **reject malformed input**.

## 13. Nested JWT: encryption does not replace signature

A common structure:

~~~text
Inner Signed JWT:
    JWS protected header: alg=PS256, typ=at+jwt
    claims: iss, sub, aud, exp, scope, client_id
    signature: AS private signing key

Outer Encrypted JWT:
    JWE header: alg=RSA-OAEP-256, enc=A256GCM, cty=JWT
    plaintext: compact inner signed JWT
    encryption recipient: Orders public key
~~~

**Sign-then-encrypt** serves two distinct purposes:

- **Inner JWS:** Guarantees issuer authenticity/integrity via signing key trust.
- **Outer JWE:** Protects confidentiality of the inner signed JWT for the intended recipient and integrity of ciphertext/header.

### Why not JWE alone?

With public-key encryption, the public key is usually public. **Any party can encrypt data for the recipient.** If you decrypt and trust self-declared iss/sub/scope claims, an attacker can craft a valid JWE without needing the AS private signing key.

### Why not JWS alone?

An inner JWS is signed, but does not keep claims confidential. When it is necessary to restrict who can read token claims, outer encryption helps prevent the client/proxy or holder of the token string from reading its contents.

### Checking both layers

~~~mermaid
flowchart TD
    A["Receive Compact JWE from HTTP request"] --> B{"Outer alg+enc in allowlist?"}
    B -->|No| X["REJECT"]
    B -->|Yes| C{"Recipient key, kid, use, status valid?"}
    C -->|No| X
    C -->|Yes| D["JWE authenticated decryption"]
    D --> E{"Tag/decryption valid?"}
    E -->|No| X
    E -->|Yes| F{"Nested JWS matches format/profile?"}
    F -->|No| X
    F -->|Yes| G{"JWS alg/key trust and signature valid?"}
    G -->|No| X
    G -->|Yes| H{"iss, aud, typ, exp, scope, grant/permission valid?"}
    H -->|No| X
    H -->|Yes| I["ALLOW per authorization policy"]
~~~

**Do not let the caller choose layer order or omit the inner signature** by modifying the header. If the endpoint requires a nested JWT, reject plaintext that is not a signed JWT.

## 14. Algorithm confusion and downgrade in JWE

Several anti-patterns:

### Allowing out-of-profile algorithms via header

~~~text
if header.alg == "RSA-OAEP-256":
    use RSA decrypt key
else if header.alg == "dir":
    use fallbackSharedSecret
else:
    tryLegacyCipher
~~~

If Orders allows only RSA-OAEP-256 + A256GCM, every other branch must **reject**, never falling back to a convenient shared secret or unapproved “legacy” algorithm.

### Using JWS alg=none to skip issuer signature

An attacker can create a valid outer JWE for Orders containing plaintext JSON or an unsigned JWT, hoping Orders checks only JWE and grants access.

**If policy requires an inner signed JWT, reject inner alg=none or unsigned payloads.** JWS alg=none and JWE alg=dir are **completely different**; do not mistakenly ban JWE dir thinking it equals unsigned JWS. Conversely, never permit unsigned JWS simply because the outer JWE uses authenticated encryption.

### Using keys for the wrong purpose

- An HMAC signing secret for HS256 is **not** a default A256GCM CEK.
- The issuer's private RSA key used to sign PS256 is **not automatically** Orders' RSA decryption key.
- A public JWK fetched from a JWS issuer JWKS does not automatically become a recipient key.
- A key sharing the same kid in a different issuer/environment **must not be selected**.

### Enabling “all algorithms” because the library supports them

Just because a library supports 20 algorithms is no reason to enable all 20. Broader configuration widens the attack surface, test burden, and risk of forming an unreviewed alg/enc pair.

**A sound design typically accepts only a small number of thoroughly tested pairs**, rather than trying every combination and hoping decryption fails if dangerous.

## 15. Order of algorithm policy checks during token processing

A secure pipeline can be divided into layers:

~~~text
INPUT BOUNDARY
  1. HTTPS, request size, Authorization header, and rate limit.
  2. Strict parse of JWE serialization, part count, Base64URL, and header size.

POLICY BOUNDARY
  3. Load server-configured policy for endpoint and recipient.
  4. Check exact pair (alg, enc) in allowlist.
  5. Reject unsupported zip/crit/cty/typ/extensions.
  6. Resolve kid in trusted recipient-key registry, check key type/use/status.

CRYPTOGRAPHIC BOUNDARY
  7. Authenticated JWE decryption with the right recipient key.
  8. Fail closed if RSA key management/GCM authentication fails.
  9. Only after step 8, read plaintext.

ISSUER BOUNDARY
  10. If profile requires nested JWT, parse inner signed JWS.
  11. Check inner JWS alg + trusted issuer signing key.
  12. Verify inner signature and token type/profile.

AUTHORIZATION BOUNDARY
  13. Check iss, aud, exp, nbf, required claims.
  14. Check scope, client, subject, tenant, grant/revocation.
  15. Check sender proof if token is sender-constrained.
  16. Check resource-level permissions before returning data.
~~~

### What does “check alg/enc before decrypt” mean?

The header must be read while **unauthenticated** to pick the handler and key. What is safe is using it **strictly to compare against an allowlist and select a trusted key**, never to expand trust.

Once decryption/authentication succeeds, the protected header is integrity-protected under JWE. Still, a validly generated ciphertext **does not prove the AS issued it**. Hence the inner issuer verification step cannot be skipped when required by the profile.

### Where are timestamps and state checked?

Claims such as **exp, nbf, aud, scope** reside in the plaintext; they may only be used after JWE authenticated decryption succeeds, and where required, after inner JWS signature verification succeeds.

Never let an outer header carry a scope or user_id field used to make access decisions before verification. Matching an allowed algorithm does not make the content valid.

## 16. Java JCA: AES-GCM example to understand AEAD

This is a **raw AES-GCM** example illustrating IV, AAD, ciphertext, and tag. It is **not complete JWE creation/reading code**: JWE requires serialization, key management, and header formatting per RFC 7516/7518.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AesGcmUnderstandingDemo {

    private static final int IV_BYTES = 12;
    private static final int TAG_BITS = 128;

    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();

        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, random);
        SecretKey cek = generator.generateKey();

        byte[] iv = new byte[IV_BYTES];
        random.nextBytes(iv);

        // Illustrative AAD: in practice JWE specifies exact protected header bytes.
        byte[] aad = "example-protected-header"
                .getBytes(StandardCharsets.US_ASCII);

        byte[] plaintext = "example-private-token-claims"
                .getBytes(StandardCharsets.UTF_8);

        Cipher encryption = Cipher.getInstance("AES/GCM/NoPadding");
        encryption.init(
                Cipher.ENCRYPT_MODE, cek,
                new GCMParameterSpec(TAG_BITS, iv)
        );
        encryption.updateAAD(aad);

        // JCA doFinal returns ciphertext concatenated with tag for the provider.
        byte[] cipherWithTag = encryption.doFinal(plaintext);

        Cipher decryption = Cipher.getInstance("AES/GCM/NoPadding");
        decryption.init(
                Cipher.DECRYPT_MODE, cek,
                new GCMParameterSpec(TAG_BITS, iv)
        );
        decryption.updateAAD(aad);

        byte[] recovered = decryption.doFinal(cipherWithTag);

        if (!Arrays.equals(plaintext, recovered)) {
            throw new SecurityException("Authenticated decryption failed");
        }

        System.out.println("AES-GCM self-test PASS");

        // Never print raw keys, plaintext tokens, or production ciphertexts.
    }
}
~~~

### Limitations of the example

- **KeyGenerator** generates a demo CEK via the JCA provider; it does not construct a JWE protected header.
- Compact JWE **AAD** must be the exact Base64URL-encoded protected header per RFC 7516, not a sample string.
- With JWE, the JOSE library is responsible for **splitting tag, IV, ciphertext, and key management** in the proper compact structure.
- Reusing the same CEK/IV in GCM is a severe flaw; the demo runs **only a single encryption**.
- On decryption, an **AEADBadTagException** or cryptographic failure must result in **rejection**, never returning unauthenticated plaintext.
- If a system uses **alg=dir** to encrypt high volumes, it needs an IV uniqueness/message-limit policy and rotation, rather than assuming a random 12-byte IV remains safe indefinitely.
- Never store AES keys in source code, query strings, JWT headers, or shared logs.

### Why not assemble JWE manually from the AES-GCM demo?

Although AES-GCM is complete at the primitive level, JWE also involves:

- CEK wrapping/agreement algorithms.
- Protected headers with alg/enc/kid/cty/parameters.
- Exact JWE AAD and Base64URL encoding.
- Key type/key use policy and recipient identity.
- Error handling, format/size validation, and nested JWT.

**Use a vetted JOSE library** rather than rolling your own Compact JWE serializer.

## 17. Nimbus JOSE + JWT: illustrative nested sign-then-encrypt

The following example illustrates a **PS256 signed access token inside an RSA-OAEP-256 + A256GCM JWE**. It assumes the caller already obtained the proper keys from **trusted AS/recipient key stores**.

### Issuance: AS signs the inner JWT first, then encrypts for Orders

~~~java
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;

import com.nimbusds.jose.EncryptionMethod;
import com.nimbusds.jose.JOSEObjectType;
import com.nimbusds.jose.JWEAlgorithm;
import com.nimbusds.jose.JWEHeader;
import com.nimbusds.jose.JWEObject;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.Payload;
import com.nimbusds.jose.crypto.RSAEncrypter;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;

public final class NestedTokenIssuerDemo {

    public static String issue(
            JWTClaimsSet authorizedClaims,
            RSAPrivateKey asSigningKey,
            RSAPublicKey ordersEncryptionKey) throws Exception {

        SignedJWT inner = new SignedJWT(
                new JWSHeader.Builder(JWSAlgorithm.PS256)
                        .type(new JOSEObjectType("at+jwt"))
                        .keyID("as-signing-key-v3")
                        .build(),
                authorizedClaims
        );

        // Claims must first pass AS grant/scope/audience validation.
        inner.sign(new RSASSASigner(asSigningKey));

        JWEObject outer = new JWEObject(
                new JWEHeader.Builder(
                        JWEAlgorithm.RSA_OAEP_256,
                        EncryptionMethod.A256GCM
                )
                        .keyID("orders-decrypt-key-v3")
                        .contentType("JWT")
                        .build(),
                new Payload(inner.serialize())
        );

        outer.encrypt(new RSAEncrypter(ordersEncryptionKey));
        return outer.serialize();
    }
}
~~~

**The example code** does not fabricate claims from user input; the authorizedClaims parameter must come strictly from an **AS issuance policy that validated client/grant/resource/scope**. Never let a client submit a JWTClaimsSet with desired scopes directly to a signing service.

### Recipient: check outer policy first, decrypt, then verify inner

~~~java
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;
import java.util.Date;

import com.nimbusds.jose.EncryptionMethod;
import com.nimbusds.jose.JWEAlgorithm;
import com.nimbusds.jose.JWEHeader;
import com.nimbusds.jose.JWEObject;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.crypto.RSADecrypter;
import com.nimbusds.jose.crypto.RSASSAVerifier;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;

public final class NestedTokenRecipientDemo {

    private static final String ISSUER =
            "https://identity.example.test";

    private static final String ORDERS_AUDIENCE =
            "https://orders.example.test/api";

    public static JWTClaimsSet decryptAndVerify(
            String compactJwe,
            RSAPrivateKey ordersDecryptionKey,
            RSAPublicKey trustedIssuerSigningPublicKey)
            throws Exception {

        JWEObject jwe = JWEObject.parse(compactJwe);
        JWEHeader outer = jwe.getHeader();

        if (!JWEAlgorithm.RSA_OAEP_256.equals(
                outer.getAlgorithm())) {
            throw new SecurityException("Unsupported JWE alg");
        }

        if (!EncryptionMethod.A256GCM.equals(
                outer.getEncryptionMethod())) {
            throw new SecurityException("Unsupported JWE enc");
        }

        if (!"orders-decrypt-key-v3".equals(outer.getKeyID())
                || !"JWT".equals(outer.getContentType())
                || outer.getCompressionAlgorithm() != null
                || outer.getCriticalParams() != null) {
            throw new SecurityException("JWE header violates policy");
        }

        // ordersDecryptionKey must be selected from a trusted registry,
        // bound to recipient, use=enc, key type, status, and kid.
        jwe.decrypt(new RSADecrypter(ordersDecryptionKey));

        // NEVER read plaintext if JWE decryption/tag verification fails.
        SignedJWT inner = SignedJWT.parse(
                jwe.getPayload().toString()
        );

        if (!JWSAlgorithm.PS256.equals(
                inner.getHeader().getAlgorithm())) {
            throw new SecurityException("Unsupported inner JWS alg");
        }

        if (!"at+jwt".equals(
                inner.getHeader().getType() == null
                    ? null : inner.getHeader().getType().toString())) {
            throw new SecurityException("Wrong token type");
        }

        // Trusted public key must be chosen per issuer/key policy,
        // never from an untrusted jku or embedded jwk.
        if (!inner.verify(new RSASSAVerifier(
                trustedIssuerSigningPublicKey))) {
            throw new SecurityException("Invalid issuer signature");
        }

        JWTClaimsSet claims = inner.getJWTClaimsSet();

        if (!ISSUER.equals(claims.getIssuer())
                || !claims.getAudience().contains(ORDERS_AUDIENCE)
                || claims.getExpirationTime() == null
                || !claims.getExpirationTime().after(new Date())) {
            throw new SecurityException("Invalid JWT claims");
        }

        // MUST also add: nbf/iat, inner kid/key status,
        // required claims, scope, client, tenant, sender proof,
        // revocation, and business authorization.
        return claims;
    }
}
~~~

### What still needs to be done before production?

- Recipient private keys and issuer public keys cannot be arbitrary parameters chosen by the HTTP caller.
- Inner **kid** also requires an allowlist/trusted key selection; the example uses a single fixed issuer public key for simplicity.
- Check **outer/inner sizes, parse depth, critical params, token type, time/clock skew, audience cardinality**, and profile claims.
- **Decryption success does not replace inner signature verification.**
- The API must enforce scope/permissions rather than just returning claims and assuming authorization.
- Manage key rotation, revocation, KMS/HSM integration, caching, and retries.
- Normalize errors into a unified response without leaking hints like “right key but wrong tag” or recipient-specific internals.
- Actual Nimbus/JOSE versions may differ in APIs and supported algorithms; compile and test against your project's dependencies during integration.
- A system may use a different nested format if defined by contract; the example illustrates one secure implementation rather than a mandatory OAuth protocol wire format.

## 18. Spring Security and token encryption applications

Spring Security Resource Server is commonly used to verify **signed JWT access tokens (JWS)** or introspect opaque tokens. **Do not assume that configuring a JWT decoder with jwk-set-uri alone will automatically decrypt JWEs.**

If a service needs to accept encrypted JWTs:

1. Provide a **JWE processing layer** that receives, parses, matches exact alg–enc policy, and decrypts using the recipient key.
2. That layer yields the **inner signed JWT** only after decryption/tag validation succeeds.
3. An independent **JWT signature validator** verifies the issuer signing key, alg, token type, and claims.
4. The Resource Server enforces scope, tenant/resource permissions, and revocation/sender binding.
5. All failure cases return an appropriate authentication error response without exposing unverified claims.

~~~text
HTTP Bearer JWE
    -> JWE Policy Gate
    -> Authenticated Decrypt
    -> Extract inner Signed JWT
    -> JWT Issuer Signature and Claims Validation
    -> Granted Authorities / Resource Policy
    -> HTTP result
~~~

### Separating library responsibilities

- **JOSE library:** JWE/JWS cryptography and serialization, not business authorization.
- **Issuer metadata/JWKS source:** Config-driven trusted key discovery.
- **Recipient key manager:** KMS/HSM private decrypt keys and key status.
- **OAuth/JWT validator:** Token type, issuer, audience, timestamps, and claims.
- **Authorization layer:** Scope, ownership, tenant, and action.
- **Incident/revocation layer:** Token/grant/key state, SLO, and audit.

Never use a “accept any token” decoder that switches between JWE and JWS based on the token header just to save configuration effort. **The endpoint must define the token profile upfront**, rather than letting an attacker negotiate algorithms via input.

## 19. Decryption errors and preventing decryption oracles

A decryption mechanism can fail at multiple stages:

- Invalid Compact JWE format/Base64URL.
- Unsupported alg/enc or disallowed pair.
- Unknown kid/recipient key.
- RSA-OAEP unwrapping error.
- AES-GCM authentication tag mismatch.
- Invalid compressed payload.
- Inner JWT parse/signature/claims failure.

### Do not leak sensitive error distinctions to the caller

An API may log error categories internally at an appropriate level, but should never return overly detailed messages to an attacker such as:

~~~text
"RSA padding almost correct"
"CEK unwrap succeeded but authentication tag wrong"
"Recipient key version 3 exists and decryption reached payload"
~~~

Observable differences in response body, status code, or timing can contribute to a **chosen-ciphertext/decryption oracle** in weak designs.

### External response

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
~~~

This response pattern is context-dependent. Status 400 or 401 may fit depending on the API contract and error class, but avoid turning cryptographic errors into information that helps an attacker distinguish private key or payload state. Internally, attach a **correlation ID** for investigation without logging raw tokens, CEKs, or private keys.

### Resource limits before decryption

- Bound request, header, encryptedKey, ciphertext sizes, and segment count.
- Bound CPU/time spent on RSA/EC operations and retry attempts.
- Never iterate across the entire key registry attempting decryption with every private key when kid is unknown.
- Disallow zip decompression prior to authenticated decryption.
- Rate-limit callers, network paths, and invalid_token errors.
- Never cache plaintext/tokens in unprotected storage.

**Fail closed** does not mean suppressing all logging and monitoring. Keep sufficient telemetry for investigations without leaking oracle-enabling details.

## 20. Rotation and revocation of encryption keys

Token encryption typically uses at least two key categories when nested JWT is applied:

1. **Issuer signing key** used to sign the inner JWS.
2. **Recipient decryption key** used to decrypt the outer JWE.

These two keys have different lifecycles, access rights, and blast radii.

### Rotating the recipient encryption key

For example, Orders rotates from recipient key E-old to E-new.

~~~text
Before:
    AS encrypts JWE using public E-old
    Orders decrypts using private E-old

During rollover:
    AS learns trusted public E-new
    Orders can decrypt accepted E-old and E-new if policy allows

After switch:
    AS encrypts only to E-new
    Orders retains E-old decrypt ability for bounded lifetime
    then retires E-old securely
~~~

Unlike signing-key rotation, when switching public encryption keys, the **sender** must obtain public E-new to encrypt new tokens, and the **recipient** must already hold the matching private E-new. If the AS switches too early, Orders without the new private key cannot decrypt tokens, causing an outage.

### Accept only approved key versions

A policy may allow two recipient keys during the rollover window:

~~~yaml
allowedRecipientKeys:
  - keyId: orders-enc-v3
    alg: RSA-OAEP-256
    enc: A256GCM
    state: ACTIVE
  - keyId: orders-enc-v2
    alg: RSA-OAEP-256
    enc: A256GCM
    state: DECRYPT_OLD_ONLY
~~~

This is an illustrative internal configuration. **Never add an arbitrary RSA key to the registry just because a JWE header names that kid.**

### If the private decryption key is compromised

An attacker holding the E-old private key can decrypt stored/captured JWEs encrypted under E-old. **Rotating E-old to E-new does not erase plaintext the attacker already read**, nor does it restore confidentiality for historical ciphertexts.

Actions needed:

- Stop new encryption under E-old.
- Review exposure of ciphertexts in logs, queues, storage, and traffic captures.
- Switch to a clean E-new with proper ACL/HSM/KMS protections.
- Revoke/restrict E-old decrypt permissions as policy permits.
- Assess whether stored data must be re-encrypted, tokens refreshed/reissued, and incident notifications sent.
- Evaluate **retroactive impact**, because confidentiality is lost for captured ciphertexts.

**Do not confuse revoking a decryption key with revoking a JWT signing key.** Compromising an encryption key lets an attacker **read ciphertext**; compromising a signing key can let an attacker **forge tokens as the issuer**. Depending on the environment, both may be affected.

### Caution when deleting E-old

If unexpired tokens were encrypted by the AS to E-old, deleting private E-old too early can cause widespread decryption failures. Conversely, when E-old is compromised, leaving it active solely to avoid an outage may violate security policy. Decide based on risk and a controlled cutover plan.

## 21. Algorithm policy for key stores and HSM/KMS

An HSM/KMS may support many key types and algorithms. However, **having permission to call Decrypt** does not mean a service should be able to decrypt every token or every key handle in the organization.

### Permission matrix

| Component | Required permissions | Should not have |
| --- | --- | --- |
| **AS token issuer** | Retrieve trusted recipient public encryption key and sign inner JWT. | Read access to Orders' private decrypt key. |
| **Orders token processor** | Decrypt using the configured recipient key/alg. | Access to AS private signing key or Payments decrypt keys. |
| **Payments processor** | Decrypt using Payments keys. | Access to Orders keys just because kid matches. |
| **KMS administrator** | Create/rotate/disable keys under approval. | Default visibility of plaintext tokens or token issuance rights. |
| **Security responder** | Emergency revoke/rotate per incident policy. | Skipping audit or allowing arbitrary callers to decrypt with old keys. |
| **Untrusted HTTP caller** | Present token per API contract. | Specifying arbitrary key handles or enabling extra algs. |

### A key handle is a reference, not authority

Never build an API such as:

~~~json
{
  "jwe": "ENCRYPTED_TOKEN_PLACEHOLDER",
  "kms_key_handle": "any-key-in-production"
}
~~~

and let the caller dictate which key to decrypt with. **The server must choose the key from recipient policy.** A key handle may appear in internal configuration, never as an arbitrary caller-supplied parameter.

### KMS Sign/Decrypt and algorithm policy

Some KMS APIs require callers to send an **algorithm ID**; others infer it from key metadata. Regardless of provider:

- Enforce the exact **allowed alg/enc pair** before calling KMS.
- Verify key type, purpose, issuer/recipient, key state, and environment.
- Never fall back to RSA1_5 if RSA-OAEP-256 fails.
- Never let a caller switch from asymmetric key management to symmetric dir.
- Handle decrypt errors before parsing plaintext, and never log the CEK.
- Monitor KMS errors/latency/unauthorized decrypt calls and apply rate limiting.

**Application algorithm policy and KMS key policy must reinforce each other.** One side configured properly while the other allows key misuse can still cause an incident.

## 22. Token lifecycle: encryption does not solve expiration or revocation

A successfully decrypted JWE can still be a credential that is:

- **Expired**.
- **Not yet valid** (future nbf).
- **Wrong audience**.
- **Missing required scope**.
- **Revoked**.
- **Issued to a different client/tenant**.
- **Copied and replayed** if it is a Bearer token.
- **Validly signed, yet granted excessive permissions by an AS issuance policy bug**.

### Bearer replay

Suppose an attacker copies a Compact JWE verbatim from logs:

~~~text
JWE: integrity tag valid
inner signed JWT: signature valid
exp: not expired
aud: Orders
scope: orders:read
~~~

The attacker does not need to know the plaintext or the decryption key to **replay the exact Bearer token string** against Orders. If Orders accepts bearer tokens without sender proof, it can grant the same access to the attacker.

**Encryption does not prevent token theft or replay.**

Complementary controls:

- TLS across all relevant hops.
- Never place tokens in URLs, logs, exception messages, or analytics.
- Short access token TTLs, minimal scope and audience.
- Resource/tenant authorization checks at the RS.
- Token revocation/introspection/denylist when revocation before exp is needed.
- DPoP or mTLS certificate-bound tokens per profile when sender-constraining is required.
- Refresh token rotation and client credential security to prevent attackers from obtaining new tokens.

### Opaque tokens

An opaque AT may be a random string or reference token rather than a Compact JWE. Do not force every opaque token through a JWE parser. The RS can introspect the token per RFC 7662 and check active status, aud, scope, and security requirements.

### Refresh tokens

A refresh token is not by default a JWT or JWE. It is typically used only at the AS token endpoint and requires its own controls: storage, rotation/reuse detection, grant/session binding, and revocation.

A system may encrypt RTs for storage or transport, but **JWE encryption does not replace refresh grant validation**.

### OIDC ID tokens

An OIDC ID token is meant for the Relying Party, not automatically as an OAuth AT. If an ID token is encrypted, the RP must still verify issuer, audience=client_id, nonce/azp/auth_time as applicable, signature, or profile-mandated checks.

**Never let a Resource Server accept an ID token just because it can decrypt it with some key.**

## 23. Operational scenarios and policy failures

### Case A — Client chooses alg=dir instead of RSA-OAEP-256

Orders only supports RSA-OAEP-256 + A256GCM. An attacker sends header alg=dir, enc=A256GCM hoping the service uses an internal secret as the CEK.

**Correct:** Reject before decryption because **the alg–enc pair is not in the allowlist**. Never fall back to a secret or guess a key by kid.

### Case B — Allowing both algorithms without pair binding

Policy has two pairs:

~~~text
profile X: RSA-OAEP-256 + A256GCM
profile Y: dir + A128GCM
~~~

The verifier checks only alg in {RSA-OAEP-256, dir} and enc in {A256GCM, A128GCM}, thereby accepting unvetted dir+A256GCM.

**Correct:** Enforce **exact allowed pairs** paired with key identity/purpose per profile, not the cross product of two sets.

### Case C — Unsigned inner JWT

An attacker obtains Orders' public encryption key and builds a valid JWE containing JSON:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "admin",
  "scope": "orders:approve"
}
~~~

Orders decrypts it successfully.

**Correct:** If the profile requires an inner signed JWT, reject due to the missing **issuer JWS signature**. Public-key encryption to the recipient does not prove who authored the plaintext.

### Case D — Legacy RSA1_5 enabled

A service is configured to automatically retry RSA1_5 whenever RSA-OAEP-256 decryption fails, returning distinct padding error details.

**Risk:** Expands chosen-ciphertext/oracle attack surface and admits an out-of-policy key management algorithm.

**Correct:** Never fall back; reject out-of-allowlist algs and return uniform external errors. If legacy clients genuinely require a migration path, isolate it in a dedicated profile with security review and a sunset deadline.

### Case E — zip=DEF inflates plaintext

An attacker sends a valid JWE under a profile allowing zip=DEF, where a tiny compressed payload expands into many MB/GB.

**Correct:** Reject zip unless necessary. If supported, limit decompressed size, CPU, and memory; only decompress after authenticated decryption.

### Case F — kid points to Payments' key

Orders and Payments both name their keys kid=key-v2, using different private keys. A resolver searches a global kid map and hands Payments' key to Orders.

**Correct:** Bind key lookup to **recipient, environment, key purpose, and trusted registry**. Never resolve by global kid alone.

### Case G — JWE decrypts cleanly, but wrong issuer

Orders decrypts a valid nested JWE whose inner JWS carries a valid signature from a different AS that Orders does not trust.

**Correct:** Reject because expectedIssuer does not match, even though both cryptographic layers succeeded with different keys.

### Case H — GCM IV reuse under alg=dir

Two AS replicas share the same symmetric CEK and initialize a local IV counter at zero on startup. Both replicas can reuse the same (key, IV).

**Risk:** Catastrophic AES-GCM nonce reuse; confidentiality and integrity can be lost.

**Correct:** Use a JOSE library and nonce generation strategy reviewed for concurrency/replicas, message limits, and rotation; never hand-roll IVs from timestamps or uncoordinated local counters.

### Case I — KMS decrypt succeeds, but the access token is revoked

Orders decrypts the JWE, the inner signature is valid, and exp has not passed, yet the token jti/grant has been revoked.

**Correct:** Enforce **token revocation state/introspection/denylist** per policy. Algorithm policy and AES-GCM cannot automatically tell whether a token remains active.

### Case J — Outer encryption key rotation out of sync

The AS starts encrypting with recipient E-new before Orders distributes private E-new; all new requests fail with invalid_token.

**Correct:** Coordinate prepublishing and recipient readiness, activating encryption-to-E-new only once Orders can decrypt, backed by a safe rollback plan. Never relax alg or disable tag checks to recover from an outage.

### Case K — Debug logs expose Compact JWE

A team assumes JWE ciphertext is insensitive and writes full tokens to access logs. An attacker copies the JWE string and replays it to Orders.

**Correct:** Treat the **raw Bearer JWE as a credential**. Redact Authorization headers, avoid logging token strings, restrict log access, and revoke/reissue affected tokens/grants.

### Case L — Compromised key while tokens still decrypt

Private E-old is leaked. Operators simply switch the AS to encrypt with E-new and declare the incident closed.

**Insufficient:** The attacker can decrypt previously captured JWE ciphertexts. Investigate historical exposure, ciphertext storage locations, reissuance/re-encryption needs, and ongoing token confidentiality.

### Case M — JWE JSON and Compact parser confusion

An endpoint only permits Compact JWE, yet the library falls back to JSON Serialization whenever Compact parsing fails, hitting unreviewed header-handling code paths.

**Correct:** Explicitly pin allowed serialization per endpoint, use a strict parser, and fail closed. Enable JSON Serialization variants only in dedicated, tested profiles.

## 24. Observability, auditing, and policy drift

To detect relaxed algorithm policies or misused keys, track metrics such as:

~~~text
JWE_REJECT_UNSUPPORTED_ALG
JWE_REJECT_UNSUPPORTED_ENC
JWE_REJECT_DISALLOWED_ALG_ENC_PAIR
JWE_REJECT_WRONG_RECIPIENT_KEY
JWE_REJECT_UNTRUSTED_KID
JWE_REJECT_UNSUPPORTED_CRIT
JWE_REJECT_ZIP_POLICY
JWE_AUTHENTICATION_TAG_FAILURE
JWE_KMS_DECRYPT_DENIED
JWE_KMS_DECRYPT_ERROR
JWE_INNER_JWS_SIGNATURE_INVALID
JWE_INNER_ISSUER_MISMATCH
JWE_INNER_AUDIENCE_MISMATCH
JWE_INNER_TOKEN_TYPE_MISMATCH
JWE_DECRYPTION_RATE_LIMITED
JWE_KEY_ROTATION_READINESS_FAILURE
JWE_POLICY_CONFIG_VERSION_MISMATCH
~~~

These names are illustrative internal metrics, not standard JOSE error codes.

### What should be measured?

- Reject rate by **alg/enc pair**, not just alg alone.
- Request size, token size, CPU/decrypt latency, and rate-limit events.
- Unknown kid and key-use mismatches per recipient.
- Decryption/tag failures without **exposing secret-bearing details to callers**.
- Inner JWS signature and semantic failures.
- Share of traffic using old vs. new recipient encryption keys during rollout.
- KMS unauthorized decrypt attempts, key state, rotation, and audit events.
- Deployment drift: one replica accepting an out-of-policy alg while others reject it.

### Suggested audit record

~~~text
timestamp
requestId / correlationId
service, environment, profile_id
policy_version
recipient_key_id / trusted fingerprint
outer alg, outer enc (normalized to known names)
result category, latency, error code
inner issuer/audience validation result (without copying raw claims)
change/incident ID if applicable
~~~

**Never log raw JWE/JWS, CEK, private keys, HMAC secrets, full plaintext claims, or Authorization headers.** Enforce retention limits and telemetry access controls since metadata can still correlate with user/tenant activity.

### Controlling policy drift

A newly rolled-out service or upgraded library version can **implicitly enable additional algorithms** via defaults. Put in place:

1. Reviewed/versioned policy under configuration management.
2. Startup and integration tests asserting the allowlist does not change unexpectedly.
3. Canary checks across replicas/zones.
4. Alerts whenever an out-of-profile algorithm pair appears in accepted traffic.
5. Controlled rollback procedures—never slipping in RSA1_5/dir/zip as an unapproved hotfix.

**Algorithm policy configuration is part of security posture**, requiring the same review rigor as IAM or key custody changes, not just a minor parser tweak.

## 25. Negative tests for algorithm policy

Tests must run against **test keys, synthetic claims, and authorized environments**. Never commit production private keys or real user tokens as public fixtures.

| Test | Input or condition | Expected outcome |
| --- | --- | --- |
| **Allowed pair** | RSA-OAEP-256 + A256GCM, matching recipient key. | JWE authenticated decryption succeeds; proceed to inner JWT checks. |
| **Unexpected RSA-OAEP** | Policy allows only RSA-OAEP-256, token uses RSA-OAEP. | Reject alg outside exact pair. |
| **RSA1_5 downgrade** | Token uses RSA1_5. | Reject per safe profile. |
| **alg=dir downgrade** | RSA-only recipient receives dir. | Reject before decryption. |
| **alg=none in JWE** | Header declares an unsupported alg. | Reject; do not treat as plaintext. |
| **Inner JWS alg=none** | Valid outer JWE containing an unsigned inner JWT. | Reject for missing issuer signature. |
| **Unknown alg** | Key management algorithm not allowlisted. | Reject; no fallback. |
| **Unknown enc** | Content encryption method not permitted. | Reject. |
| **Cross-product pair** | Both alg and enc are individually listed, but the pair is not approved. | Reject via exact-pair validation. |
| **Swap enc strength** | A256GCM swapped to out-of-policy A128GCM. | Reject; do not weaken profile. |
| **Wrong key type** | RSA-OAEP-256 paired with oct/EC key. | Reject key-type mismatch. |
| **Wrong key use** | AS signing RSA key referenced as recipient decrypt key. | Reject key-purpose violation. |
| **Wrong recipient** | Token encrypted for Payments sent to Orders. | Orders rejects without trying Payments' key. |
| **Wrong environment** | Staging JWE sent to production. | Production rejects recipient/issuer/profile. |
| **Kid from another tenant** | Same kid exists in a global registry for a different tenant. | No cross-tenant key selection. |
| **Unknown kid** | Header kid missing from recipient registry. | Reject without falling back to all keys. |
| **Kid alias wrong material** | Header specifies kid, but fingerprint mismatches registered key. | Reject. |
| **Kid path traversal** | kid contains file path or SQL fragment. | No file access, no injection. |
| **Untrusted jku** | JWE header points to an attacker-controlled key URL. | Do not fetch or trust that URL. |
| **Untrusted embedded jwk** | Header embeds a self-asserted key. | Do not use as a trust anchor. |
| **Wrong key status** | Recipient decrypt key is revoked/disabled. | Do not decrypt out of policy. |
| **JWE malformed 4 parts** | Missing authentication tag segment. | Strict parse fails. |
| **JWE malformed 6 parts** | Extra segment present. | Strict parse fails. |
| **Invalid Base64URL** | Header/ciphertext contains invalid encoding bytes. | Reject. |
| **Oversized header** | Excessively large protected header. | Bounded prior to parsing/decryption. |
| **Oversized ciphertext** | JWE size exceeds profile limit. | Reject or rate-limit before cryptographic work. |
| **Too many nested layers** | JWE wraps multiple nested JWE/JWS beyond profile allowance. | Reject on parse depth. |
| **Unexpected JSON serialization** | Compact-only endpoint receives JWE JSON. | Reject. |
| **Unsupported crit** | Header crit contains an unknown extension. | Reject. |
| **zip not allowed** | Header zip=DEF under a non-compression profile. | Reject. |
| **zip bomb** | Valid compressed payload expands past limits. | Reject per size/CPU/memory budget. |
| **Modified protected header** | Altering enc/kid after JWE creation. | Header/policy check or AEAD authentication fails. |
| **Modified encrypted key** | Bit flip in wrapped CEK. | Decryption/authentication fails. |
| **Modified IV** | Bit flip in IV. | AEAD decryption/tag fails. |
| **Modified ciphertext** | Bit flip in ciphertext. | AEAD authentication fails. |
| **Modified tag** | Bit flip in authentication tag. | AEAD authentication fails. |
| **Truncated tag** | Tag missing bytes. | Strict JWE/AES-GCM validation fails. |
| **Empty encryptedKey with RSA** | RSA-OAEP-256 with empty encryptedKey. | Reject on format/key unwrap. |
| **Non-empty encryptedKey with dir** | dir profile with unexpected wrapped key. | Reject per JOSE rules. |
| **GCM wrong key length** | A256GCM with CEK shorter than 256 bits. | Reject; do not pad or truncate. |
| **GCM nonce reuse** | dir reuses same CEK/IV. | Encryption tests/design review detect and fix. |
| **GCM tag checked late** | Business layer reads plaintext before verifying tag. | Tests must detect and forbid pre-auth consumption. |
| **RSA padding error detail** | Caller observes distinct messages across decrypt failures. | Unified invalid_token without leaking oracle details. |
| **RSA error timing distinction** | Measurable timing gap across failure classes. | Review/mitigate side channel with library/controls. |
| **ECDH wrong curve** | Ephemeral public key uses wrong curve/profile. | Reject without adapting curve. |
| **ECDH missing epk** | ECDH-ES JWE omits required parameter. | Reject. |
| **ECDH invalid public point** | Invalid epk curve point. | Cryptographic validation fails. |
| **ECDH-ES vs ECDH-ES+A256KW** | Header switches key-management mode. | Reject if outside allowed pair/profile. |
| **PBES2 password guessing** | Out-of-profile password-derived JWE. | Reject; never accept user passwords here. |
| **PBES2 excessive p2c** | Request sets huge iteration count. | Bound/reject before KDF DoS. |
| **Nested plaintext JSON** | Valid outer JWE, but inner content is not a signed JWT. | Reject without constructing claims. |
| **Inner bad signature** | Inner JWS has valid claims but forged signature. | Reject issuer authentication. |
| **Inner wrong alg** | Issuer PS256-only receives HS256/RS256/none JWS. | Reject via inner algorithm policy. |
| **Inner untrusted kid** | JWS selects a public key outside the issuer trust set. | Reject. |
| **Inner wrong issuer** | Valid signature from a different AS. | Reject. |
| **Inner wrong audience** | Payments AT encrypted for Orders. | Orders rejects aud. |
| **Inner wrong typ** | ID token submitted as access token. | Reject profile/type mismatch. |
| **Inner expired exp** | Token expired. | Reject. |
| **Inner nbf future** | Token not yet valid. | Reject. |
| **Inner scope missing** | orders:read token calls approve endpoint. | Reject authorization. |
| **Inner cross-tenant** | Valid token for an order owned by another tenant. | Reject business permission. |
| **Inner revoked jti** | Unexpired JWT that has been revoked. | Reject per token state policy. |
| **Bearer JWE replay** | Replaying a copied token verbatim. | Demonstrates replay risk; apply sender-binding/revocation per profile. |
| **DPoP required but missing** | Bound access token sent without DPoP proof. | Reject. |
| **DPoP key mismatch** | Proof signed with a key different from cnf. | Reject. |
| **KMS decrypt unauthorized** | Service lacks KMS Decrypt permission. | IAM/policy denies and audits. |
| **KMS timeout** | Decrypt service unreachable. | Fail closed without trying non-registry keys. |
| **Rotate E-new too early** | AS encrypts with E-new before Orders readiness. | Canary/tests catch and halt rollout. |
| **Retired E-old** | Legacy token using a retired key. | Reject per key lifecycle policy. |
| **Policy drift** | One replica allows out-of-profile dir+A256GCM. | Deployment/security tests catch mismatch. |
| **Logging raw JWE** | Access logger records Authorization header. | DLP/secret scanner catches; enforce redaction. |
| **JWE decrypted without signature** | Outer AEAD valid, but lacks issuer origin auth. | Reject if profile requires nested signed JWT. |

### Six minimum checks for every release

~~~text
1. Unsupported alg or enc -> REJECT before decrypt.
2. Allowed alg and allowed enc but disallowed pair -> REJECT.
3. Wrong kid/recipient key/purpose -> REJECT.
4. Valid decrypt but invalid/missing inner JWS -> REJECT.
5. Valid nested token but wrong iss/aud/exp/scope -> REJECT.
6. Valid token in intended scope -> authorize only per resource policy.
~~~

## 26. Production deployment checklist

1. **Profile:** Does the endpoint explicitly define allowed token types and JWE serialization?
2. **Outer alg:** Is there an exact key management algorithm allowlist?
3. **Outer enc:** Is there an exact content encryption method allowlist?
4. **Pair binding:** Does the policy check exact alg–enc pairs rather than a cross product?
5. **Key type:** Does RSA/EC/OKP/oct match each algorithm?
6. **Key purpose:** Are encryption keys strictly separated from AS signing/mTLS/logging keys?
7. **Recipient:** Is the key selected from a trusted recipient registry scoped to environment?
8. **kid:** Used strictly as a registry hint/lookup, never as a path, URL, or trust anchor?
9. **jku/jwk/x5u:** Are token-supplied key sources untrusted and ignored?
10. **Key status:** Are recipient key active/retired/revoked states and versions checked?
11. **Algorithm downgrade:** Is automatic fallback from RSA-OAEP-256 to RSA1_5 or dir disabled?
12. **PBES2:** Are out-of-policy password-based JWEs disabled and bounded against resource exhaustion?
13. **AEAD:** Does content encryption verify an authentication tag properly?
14. **IV/nonce:** Is uniqueness guaranteed per CEK across concurrent replicas and message limits?
15. **CEK:** Are key size, entropy, and lifecycle aligned with alg/enc?
16. **AAD:** Is the protected header authenticated over exact JWE bytes?
17. **crit:** Are unsupported critical extensions rejected?
18. **zip:** Is compression disabled or strictly bounded for size/CPU/decompression?
19. **cty:** Does the nested-JWT profile mandate an inner signed token when required?
20. **Inner JWS:** Is there an allowlist of JWS signature algorithms and trusted issuer keys?
21. **Issuer:** Is iss verified after signature validation; is outer JWE never treated as issuer proof?
22. **Audience:** Does aud match the exact intended resource recipient?
23. **Token type:** Are ID tokens, access tokens, refresh tokens, and assertions strictly separated?
24. **Time:** Are exp/nbf/iat enforced per profile and clock skew rules?
25. **Scope:** Does the endpoint check exact scope and least privilege?
26. **Business permission:** Is tenant/ownership/record-level authorization enforced?
27. **Revocation:** Is token/grant/key revocation enforced where risk demands?
28. **Replay:** Is Bearer JWE never assumed replay-proof; are sender proofs enforced when needed?
29. **TLS:** Does transport use TLS with hostname and certificate verification?
30. **Input limits:** Are token/header/ciphertext/plaintext sizes and parse depth bounded?
31. **Parser:** Does the parser refuse to repair malformed tokens or silently fall back between formats?
32. **Errors:** Do decryption/key-unwrap/tag errors avoid leaking oracle details?
33. **KMS:** Are Decrypt/Sign/Generate/Disable permissions separated by service identity?
34. **Rotation:** Is there an E-old/E-new plan covering issuer/recipient readiness and safe rollback?
35. **Compromise:** Is there a private-decryption-key compromise playbook addressing historical ciphertext?
36. **Observability:** Are metrics tracking unsupported pairs, unknown kids, tag failures, and inner signature failures?
37. **Log hygiene:** Are raw JWE/JWS, CEKs, private keys, and sensitive plaintext claims kept out of logs?
38. **Policy drift:** Do all replicas run the same reviewed config/version without implicitly enabling algorithms?
39. **Negative tests:** Are tamper tests covering header, encryptedKey, IV, ciphertext, and tag?
40. **Review:** Do algorithms/parameters/profiles comply with RFC 7516/7518 and current policy?

## 27. Algorithm policy self-check exercises

### Exercise 1 — Relaxed algorithm pairing

A profile defines allowed pairs:

~~~text
RSA-OAEP-256 + A256GCM
dir + A128GCM
~~~

However, code checks alg and enc independently via two sets, allowing a dir+A256GCM token to proceed to decryption.

**Question:** Where is the bug?

**Analysis:** This is a **pair binding** bug. Two independent allowlist sets form a cross product of combinations, potentially admitting unapproved pairs. Store allowlists as **pairs bound to key profile and recipient**, disallowing arbitrary mixing.

### Exercise 2 — JWE succeeds, but lacks a signature

An attacker fetches Orders' public encryption key and constructs a JWE with inner claims sub=admin, scope=orders:approve. Orders successfully decrypts it with its real private key.

**Question:** Should access be granted?

**Analysis:** No. Public-key encryption protects messages for the recipient, yet **anyone knowing the public key can encrypt**. Orders must verify a trusted issuer source—such as an inner signed JWT per profile—followed by aud, exp, and permissions.

### Exercise 3 — JWE has an invalid tag, but parser already consumed claims

A developer streams plaintext out of AES-GCM decryption into a JSON parser, runs business logic, and checks the tag only when doFinal completes.

**Question:** Why is this unsafe?

**Analysis:** Unauthenticated content has already influenced application decisions. Wait for authenticated decryption/tag verification to **succeed completely** before using plaintext.

### Exercise 4 — RSA-OAEP-256 key rotation

The AS encrypts with public E-new, while Orders still only has private E-old. New tokens fail with unknown kid.

**Question:** Should Orders “try any key” or disable validation?

**Analysis:** No. Follow an approved rollout/rollback plan, distributing private E-new and trusted key metadata to Orders before activation. Only attempt keys from a **state-tracked recipient registry**, never brute-forcing every private key.

### Exercise 5 — Copied JWE token

A raw Compact JWE is discovered in access logs. The attacker lacks the private decryption key. The token is unexpired and bearer.

**Question:** Does encryption stop the attacker from using the token?

**Analysis:** No. The attacker can **replay the Bearer token verbatim** without needing to decrypt it. Treat raw JWEs as credentials requiring redaction, consider revocation, and evaluate sender-constraining based on risk.

### Exercise 6 — Confusing JWS alg with JWE alg

A filter inspects an outer JWE header containing alg=RSA-OAEP-256 and assumes the issuer used RSA-OAEP-256 to sign the JWT.

**Question:** Where is the filter wrong?

**Analysis:** **JWE alg is key management**; the JWS alg on the inner signed JWT specifies the signature algorithm. The two layers have distinct trust anchors and validators. Verify both the outer JWE and inner JWS rather than reusing one alg value for both.

### JWE checking decision tree

~~~mermaid
flowchart TD
    A["Receive encrypted token"] --> B{"Matches serialization/size policy?"}
    B -->|No| X["DENY"]
    B -->|Yes| C{"(alg,enc) in allowed pairs?"}
    C -->|No| X
    C -->|Yes| D{"Recipient key/kid/purpose/status trusted?"}
    D -->|No| X
    D -->|Yes| E{"JWE authenticated decryption passes?"}
    E -->|No| X
    E -->|Yes| F{"Profile requires inner signed JWT?"}
    F -->|Yes| G{"JWS signature/issuer/typ valid?"}
    G -->|No| X
    G -->|Yes| H["Validate semantic claims"]
    F -->|No| I["Verify provenance per alternate profile"]
    I --> H
    H --> J{"aud, time, scope, permission, state pass?"}
    J -->|No| X
    J -->|Yes| K["ALLOW within granted permissions"]
~~~

## Conclusion

**Checking algorithm policy** is a core requirement whenever an application accepts encrypted tokens. The JWE header describes algorithms, but **must never dictate which algorithms, keys, or trust anchors the application accepts**.

Key principles to maintain:

- **JWE alg** is the key management mechanism; **JWE enc** is content encryption; **JWS alg** is the signing-layer signature/MAC mechanism. Do not conflate the three.
- Enforce an **exact allowlist of alg–enc pairs**, bound to recipient, key type, purpose, issuer/trust domain, and token profile.
- Use **authenticated encryption** correctly: CEK/IV/tag/AAD per JOSE, never consume plaintext prior to tag verification, and never reuse a GCM nonce with the same key.
- **Successful JWE decryption does not automatically prove the issuer created the token**, especially with public-key encryption. Verify the inner signed JWT whenever required by the profile.
- Never fall back to RSA1_5, dir, password-based JWE, unknown key sources, zip, or JOSE extensions merely because a library supports them.
- After cryptographic validation, still check **iss, aud, typ, exp, scope, client/principal, revocation, sender proof, and business permission**.
- Encryption protects **confidentiality**; it does not by itself prevent **Bearer token theft/replay**.
- Maintain **key lifecycle controls, KMS ACLs, unified error handling, downgrade/tamper testing, and observability** to preserve policy across deployments.

A secure token system does not merely “decrypt a JWT”; it **accepts only the right token type, approved algorithms and trusted keys, verified issuer origin, expected audience, and authorized permissions**.

### References

- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 7797 — JWS Unencoded Payload Option](https://www.rfc-editor.org/rfc/rfc7797)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [NIST SP 800-38D — Recommendation for Block Cipher Modes of Operation: GCM and GMAC](https://csrc.nist.gov/pubs/sp/800/38/d/final)
- [NIST SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final)
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html)
- [OWASP Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html)
- [OWASP JSON Web Token Cheat Sheet for Java](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html)
