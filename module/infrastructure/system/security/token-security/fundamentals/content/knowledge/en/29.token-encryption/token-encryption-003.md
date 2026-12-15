# Sign-Then-Encrypt and Encrypt-Then-Sign

When a token-issuing system needs both **origin authentication and integrity** as well as **content confidentiality**, two cryptographic operations frequently appear together: **signing** and **encryption**. However, **the order in which they are composed matters**. Two expressions that sound linguistically equivalent:

- **Sign then encrypt:** create a signature over the content first, then encrypt **the entire signed content** for the recipient.
- **Encrypt then sign:** encrypt the content first, then sign **the ciphertext** (or a structure containing the ciphertext) so the recipient or a trusted party can verify the outer signature.

In the **JOSE/JWT** ecosystem, the two illustrative structures are:

~~~text
Sign-then-encrypt (StE):
  JWE( JWS( claims ) )
  outer object: JWE Compact (typically 5 parts)
  inner object: JWS Compact (typically 3 parts)

Encrypt-then-sign (EtS):
  JWS( JWE( claims ) )
  outer object: JWS Compact (typically 3 parts)
  inner object: JWE Compact (typically 5 parts)
~~~

**Both can be designed securely when adhering to the proper protocol**, yet they do not provide the same signature visibility, outer-layer verification, or third-party evidentiary properties. **RFC 7519, Section 11.2**, notes that absent application requirements to the contrary, it is normally **preferable to sign the message first and then encrypt the result**. This is guidance on **nested JWT** ordering, not a declaration that all forms of encrypt-then-sign are invalid or that an ad-hoc custom recipe can replace a JOSE library.

The lesson **"Sign-Then-Encrypt and Encrypt-Then-Sign"** belongs to the **Token encryption** chapter of module **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**. We will connect JWS/JWE composition to the trust model among **Authorization Server (AS), OAuth/OIDC client, and Resource Server (RS)**; verifying JWT, opaque/access/refresh tokens, claims, `scope`, `aud`, storage, signing/decryption keys, token revocation, and preventing theft/replay.

> **Key point:** **Signing does not encrypt; encryption does not inherently authenticate the issuer.** When using multiple layers, you must verify **every required layer** and **the entire token policy**. For JWTs needing both properties, a **signed JWT placed inside an encrypted JWE** is usually the cleaner design to express: the recipient decrypts, verifies the issuer signature, and checks `iss`, `aud`, `exp`, token type, `scope`, and resource permissions.

## 1. First: Signing and Encryption Solve Different Goals

Suppose the AS issues an access token for Orders API:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "iat": 1800000000,
  "exp": 1800000900,
  "jti": "at-unique-42"
}
~~~

The payload above illustrates claims only, **not a real signed JWT**. The system faces at least four questions:

| Question | Security Property | Common Mechanism |
| --- | --- | --- |
| Were the claims altered? | **Integrity** | JWS signature/MAC, AEAD tag within authenticated bounds |
| Were the claims actually issued by a trusted AS? | **Origin authentication** | JWS with issuer signing key and public-key trust policy, or suitable issuer authentication profile |
| Who can view `sub`, `scope`, PII? | **Confidentiality** | JWE or minimizing embedded data / opaque tokens; TLS protects each hop |
| Does the token have permission to call the API **right now**? | **Authorization/freshness** | `iss`, `aud`, `exp`, `nbf`, `scope`, tenant, object ownership, revocation, sender constraint |

Signing **does not hide contents**. A JWT access token protected by JWS Compact has a Base64url payload that anyone holding the token string can decode. Conversely, with **public-key encryption** to the RS's key, anyone knowing the public encryption key can encrypt a message to the RS; **being able to decrypt does not prove the AS authored the plaintext**.

### 1.1. When Is JWS Alone Sufficient?

Many OAuth resource servers accept a **signed JWT access token over HTTPS**, where claims are sufficiently minimal and allowed to be visible to the client/RS. The RS checks issuer signature, audience, expiry, token type, scope, and resource permissions. **Not all access tokens need JWE.**

### 1.2. When Is JWE Alone Insufficient?

Suppose the RS publishes its public encryption key. An attacker can also encrypt JSON:

~~~json
{
  "sub": "admin",
  "scope": "orders.delete"
}
~~~

The RS can **decrypt** that JWE using its own private key. If the RS treats the decrypted plaintext as an AS-issued access token **without verifying issuer provenance**, the attacker has granted themselves privileges. **For claims requiring proof of AS issuance, successful decryption does not replace issuer authentication.**

### 1.3. Authenticated Encryption Does Not Replace Authorization

JWE normally uses authenticated content encryption (such as `A256GCM`), meaning ciphertext and authenticated data are protected against tampering under the proper key-management scheme. Yet the AEAD tag **does not check** token `aud`, `scope`, expiration, principal, consent, or tenant rights. All of those are mandatory policies at the token-receiving layer.

## 2. JOSE Foundation: JWS, JWE, and JWT Are Not Interchangeable Terms

| Concept | Meaning | Compact Serialization | Readable via Base64url? |
| --- | --- | --- | --- |
| **JWT** (RFC 7519) | Claims set represented as JWT, either signed or encrypted | Depends on JWS/JWE | Depends on protection layer |
| **JWS** (RFC 7515) | Signed/MACed payload, protecting integrity/origin in a trust context | **3 parts** | **Payload usually readable** |
| **JWE** (RFC 7516) | Payload encrypted via key management + content encryption | **5 parts** | Header visible; ciphertext unreadable without key |
| **Nested JWT** | JWT with an outer JOSE object and an inner JWT | Depends on outer layer | Depends on encryption placement |

JWS Compact:

~~~text
BASE64URL(protected_header)
.
BASE64URL(payload)
.
BASE64URL(signature_or_mac)
~~~

JWE Compact:

~~~text
BASE64URL(protected_header)
.
BASE64URL(encrypted_key)
.
BASE64URL(iv)
.
BASE64URL(ciphertext)
.
BASE64URL(authentication_tag)
~~~

**Do not infer from segment count that a token is valid.** A three-segment string may be a JWS with a forged signature; a five-segment string may be an undecryptable JWE, wrong key, or disallowed profile. Notably, JWE `alg=dir` can have an **empty encrypted-key segment** per the standard.

### 2.1. JWS `alg` Differs from JWE `alg`

- `alg=RS256`, `PS256`, `ES256` in JWS: **signature algorithms** or corresponding HMACs.
- `alg=RSA-OAEP-256`, `ECDH-ES`, `dir` in JWE: **key-management algorithms**.
- `enc=A256GCM` in JWE: **content-encryption algorithm**, not a signing algorithm.

Common example:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "orders-recipient-enc-2026-11",
  "cty": "JWT"
}
~~~

Here the AS uses the recipient's public key with RSA-OAEP-256 to protect the **content encryption key (CEK)**, and then the CEK encrypts the **content** with AES-256-GCM. RSA is not used directly to encrypt a long JWT payload; JWE is a form of **hybrid encryption**.

### 2.2. Protected Headers Are Not Secret

Both JWS and JWE Compact headers are Base64url-encoded, **not encrypted**. With JWE, the protected header is integrity-bound via authenticated encryption, yet `alg`, `enc`, `kid`, and `cty` remain readable. **Never put secrets, PII, or token credentials into headers** just because the outer layer is JWE.

## 3. Sign Then Encrypt: Structure `JWE(JWS(claims))`

Workflow:

1. AS creates JWT claims matching the profile for RS.
2. AS signs claims using the issuer's **private signing key**, obtaining **JWS Compact**.
3. AS encrypts **the entire JWS string** for the recipient using a registered/trusted **public encryption key**, obtaining **JWE Compact**.
4. Client transmits the JWE to RS over HTTPS per token transport policy.
5. RS decrypts the JWE with its matching **private decryption key** and checks the authentication tag.
6. RS extracts the **inner JWS** and verifies its signature using the **AS's trusted public verification key**.
7. RS checks JWT token type, `iss`, `aud`, `exp`, `nbf`, `scope`, tenant, sender binding, revocation, and business authorization.

~~~mermaid
flowchart TD
    A["Claims built by AS"] --> B["Sign with AS private key"]
    B --> C["Inner JWS\nheader.payload.signature"]
    C --> D["Encrypt for RS public key"]
    D --> E["Outer JWE\n5 parts"]
    E --> F["Client sends to RS over HTTPS"]
    F --> G["RS decrypts with private key and verifies tag"]
    G --> H["RS verifies inner JWS with AS public key"]
    H --> I{"Valid issuer, audience,\nexp, scope, token type, rights?"}
    I -->|Yes| J["Allow operation"]
    I -->|No| K["Reject"]
~~~

### 3.1. Example Inner JWS Header

~~~json
{
  "alg": "PS256",
  "typ": "at+jwt",
  "kid": "as-signing-2026-11"
}
~~~

**`at+jwt`** is used for the **RFC 9068 JWT access tokens** profile. It helps distinguish an access token from an ID token, JWT client assertion, or DPoP proof, yet **does not replace issuer/audience/claims validation**.

### 3.2. Example Outer JWE Header

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "cty": "JWT",
  "kid": "orders-decryption-2026-11"
}
~~~

Outer JWE `cty=JWT` informs the receiver that the inner content is a JWT per nested JWT profile. The **JWE** `kid` selects the **recipient decryption key**, not the issuer signing key. A single token can carry **two different `kid` values** belonging to two completely separate trust domains.

### 3.3. From Each Party's Perspective

| Party | What Can It See? | What Can It Do? |
| --- | --- | --- |
| **AS** | Claims, signed JWS, newly created JWE | Sign with AS private key and encrypt for recipient public key |
| **OAuth client** | Outer JWE string + JWE header; typically cannot see plaintext | Deliver token to right destination; can **replay if Bearer** |
| **Reverse proxy without decryption key** | Outer JWE header, size, and ciphertext string | Cannot read inner JWS/claims; can still steal the **ciphertext credential** |
| **RS holding private decryption key** | Inner JWS after decryption | Verify issuer signature, evaluate claims and permissions |
| **Party with only AS public signing key** | Cannot read inner JWS without decrypting JWE | Cannot verify inner signature **without having the inner JWS** |

**Key advantage:** not only the claims, but **both the issuer signature and inner JWS header** are hidden from parties lacking the decryption key. If the model requires a third party to verify the signature immediately **without viewing claims**, this structure does not permit them to do so directly.

### 3.4. Why Is This Order Usually Preferred for Nested JWTs?

It preserves signing evidence **over the plaintext claims themselves** inside a standalone JWS. An authorized decrypting recipient can retain/verify the inner JWS and prove the issuer signed those exact claims per trust policy. At the same time, the outer encryption layer restricts who can **see** the evidence and data.

Do not assume any party holding the inner JWS may share or reuse it as a token at another resource: audience, token type, and data-handling policies still apply.

## 4. Encrypt Then Sign: Structure `JWS(JWE(claims))`

Another JOSE composition can be designed as follows:

1. AS builds claims and encrypts them into an **inner JWE** for RS.
2. AS signs **the entire serialization of the inner JWE** with its private signing key, creating an **outer JWS**.
3. Client sends the outer JWS to RS.
4. RS verifies the **outer JWS signature** with the AS's trusted public verification key **before decrypting**.
5. After verifying the signature and outer profile, RS decrypts the **inner JWE** with its private decryption key.
6. RS checks claims and API permissions per profile.

~~~mermaid
flowchart TD
    A["Claims built by AS"] --> B["Encrypt for RS public key"]
    B --> C["Inner JWE\n5 parts"]
    C --> D["Sign JWE serialization\nwith AS private key"]
    D --> E["Outer JWS\n3 parts"]
    E --> F["Client sends to RS over HTTPS"]
    F --> G["RS verifies outer JWS\nwith AS public key"]
    G --> H["RS decrypts inner JWE\nand verifies encryption tag"]
    H --> I{"Valid token type, issuer,\naud, exp, scope, rights?"}
    I -->|Yes| J["Allow operation"]
    I -->|No| K["Reject"]
~~~

### 4.1. Does the Outer JWS Expose Claims?

**Not necessarily.** In this structure, **the outer JWS payload is the encrypted inner JWE string**. Anyone decoding the JWS payload sees a JWE Compact string, **not the raw JSON claims**. However, **the outer JWS header and signature** are visible, and any party with the trusted issuer public key can verify that **the AS signed that ciphertext** without decrypting claims.

### 4.2. What Does the Inner JWE Protect?

The inner JWE protects claim confidentiality against parties without the recipient decryption key. It also carries an authentication tag over ciphertext/AAD per JWE profile. **However, after decrypting, RS must trust claims only if it verified the outer JWS issuer signature and proper binding**; never strip the inner JWE out of the outer JWS and accept it standalone as an access token.

### 4.3. What Does the Outer Signature Prove?

The outer signature proves **the issuer key signed that specific ciphertext serialization**, not a JWS directly over plaintext JSON claims. If an auditor needs a **signature directly verifiable over unencrypted claims content**, EtS has no standalone plaintext inner JWS to hand over immediately. You may need to retain both outer JWS and inner JWE with their verification steps, or choose StE depending on evidentiary/protocol needs.

### 4.4. Is EtS Non-Standard?

No. JOSE can represent a **JWS containing a JWE**, and **RFC 7519** discusses both orders. Yet when an application needs both signature protection on claims and content hiding, the RFC recommends **normally preferring sign-then-encrypt**. If choosing encrypt-then-sign, establish an **explicit profile** for outer/inner headers, validation ordering, key trust, token types, and safeguards against bypassing one layer.

## 5. Direct Comparison of the Two Orders

| Criterion | **Sign then encrypt**: JWE(JWS(P)) | **Encrypt then sign**: JWS(JWE(P)) |
| --- | --- | --- |
| **Outer layer** | JWE | JWS |
| **Inner layer** | JWS | JWE |
| **Issuance order** | Sign P → encrypt JWS | Encrypt P → sign JWE |
| **RS processing order** | Decrypt → verify signature | Verify signature → decrypt |
| **Are claims hidden?** | Yes, via outer JWE | Yes, via inner JWE |
| **Is issuer signature hidden?** | Yes, inside JWE | No, outer signature is visible |
| **Can a party without decryption key verify issuer signature?** | Not directly, since inner JWS is encrypted | Yes, if trusted with issuer public key and allowed by profile |
| **Does signature attach directly to plaintext claims?** | Yes, inner JWS | Not in that manner; outer JWS signs serialized inner JWE |
| **Can issuer be checked before decryption?** | Not via inner JWS; sender can be authenticated via separate channel | Yes, via outer JWS |
| **Which layer carries `cty=JWT`?** | Typically outer JWE | Typically outer JWS |
| **Risk if only outer layer is checked** | JWE decrypts OK yet inner signature skipped | Outer JWS verifies OK yet decryption/claims checks skipped |
| **RFC 7519 general guidance** | Usually preferred absent other requirements | Choose only for specific objectives/protocols |

\(P\) denotes plaintext claims. The table illustrates **compact nested JOSE** and does not cover every JWE JSON Serialization/multi-recipient profile.

### 5.1. Do Not Infer "EtS Is Always Less Secure" from the Table

Security depends on **cryptographic algorithms, key custody, provenance checks, message binding, parsers, and error handling**. EtS has advantages when needing to **verify the outer signature before decrypting**, yet may not satisfy requirements to hide **signer identity/key metadata** or provide a direct signature over claims. StE hides the signature better, while RS must execute decryption safely before checking the inner issuer signature.

### 5.2. Who Can Verify the Signature Is a Privacy Decision

If an organization wants a proxy or auditor to verify "the AS signed this encrypted payload" **without seeing `sub` or `scope`**, EtS may fit better. If policy permits only the RS to view both claims and signing proof, StE generally constrains information exposure better.

### 5.3. When Can the Two Layers Be Independent?

In StE, the inner JWS is a signed JWT that a verifier can process standalone **after decryption by an authorized recipient**. In EtS, the inner JWE is encrypted claims that **do not inherently carry an inner issuer signature**; if someone strips the JWE from its outer signature and reuses it, provenance protection can be lost.

## 6. Separating Origin, Recipient, and Usage Rights

In a three-party system:

~~~text
Authorization Server (AS):
  - owns PRIVATE SIGNING KEY
  - responsible for claims/provenance of access token

Orders Resource Server (RS):
  - owns PRIVATE DECRYPTION KEY
  - obtains AS PUBLIC VERIFICATION KEY from trusted source
  - validates access token then enforces resource authorization

OAuth Client:
  - typically only holds/sends access token over HTTPS
  - does not need AS private signing key
  - does not need RS private decryption key
~~~

**Two distinct asymmetric key pairs** serve different roles. With StE, AS uses its private signing key to sign and the recipient's public encryption key to encrypt; RS uses its private decryption key to decrypt and the issuer's public signing key to verify. With EtS, the same role pairs can be used, while operation order and signature placement flip.

### 6.1. Recipient Authentication Differs from Issuer Authentication

- **Issuer authentication:** Signature verified with the public key of a **trusted configured AS**; verify `iss`, token type, and issuance profile.
- **Recipient binding:** JWE is encrypted to **Orders RS's exact public key**, not arbitrarily to another service's key; RS enforces allowed encryption key, `kid`, `alg`, `enc`, and context.
- **Authorization:** Only principals with the right `scope`, audience, tenant, and record permissions may execute the request.

A party able to decrypt JWE **does not automatically gain permission** to issue issuer JWTs. Conversely, a signer permitted to sign tokens **does not necessarily possess the private decryption key** to view data encrypted for another recipient.

### 6.2. A Public Encryption Key Does Not Authenticate the Sender

Suppose an attacker knows RS's public encryption key. They can create a **cryptographically valid inner JWE**. In StE, that token still lacks a **trusted inner JWS signature**. In EtS, the attacker lacks a **trusted outer JWS signature**. An RS that decrypts successfully and builds an `Authentication` object **skips the single most important trust boundary**.

### 6.3. HMAC/Symmetric Encryption Has a Different Trust Domain

With `HS256`, both issuer and verifier know the **MAC secret**, enabling the verifier to forge valid MACs. With JWE `alg=dir`, parties share the content-encryption key per contract; the authentication tag protects integrity under the shared key yet **cannot prove a unique sender** if multiple parties hold the key.

You cannot replace the two public/private key pairs in the diagram with **a single shared secret** and retain the same separation of privileges and attribution. With multiple RSs, broadcasting an HS256 secret or shared CEK widens the blast radius.

## 7. JOSE Headers: `typ`, `cty`, `alg`, `enc`, `kid`

Recognizing which **profile** a token carries is just as critical as verifying/decrypting.

| Field | Layer | Role | Mandatory Policy Checks |
| --- | --- | --- | --- |
| **`alg` JWS** | Signature | Selects signature/MAC algorithm | Allowlist per issuer/key type; never let header self-authorize |
| **`alg` JWE** | Encryption | Key management/CEK algorithm | Allowlist, match recipient key type/strength |
| **`enc` JWE** | Encryption | Content-encryption algorithm | Allowlist and authenticated encryption |
| **`kid` JWS** | Signature | Hints issuer public verification key | Select within JWKS of trusted issuer |
| **`kid` JWE** | Encryption | Hints recipient decryption key | Select within authorized recipient registry |
| **`typ`** | JOSE | Object type per profile, e.g., `at+jwt` | Explicit type validation; prevent cross-JWT confusion |
| **`cty`** | JOSE | Content type inside payload (nested `JWT`) | Bind expected nesting/inner object |
| **`crit`** | JOSE | Critical header extensions | Must understand/process extension, never silently ignore |
| **`zip`** | JWE | Plaintext compression before encryption | Accept only when permitted; prevent decompression bombs/oracles |

### 7.1. `typ` Is Not `cty`

`typ` helps identify what kind of **current JOSE object** this is per application profile. `cty` indicates what kind of object lies **inside the content**; for nested JWTs, RFC 7519 requires `cty=JWT` on the outer layer per nested JWT rules.

StE example:

~~~text
Outer JWE header:
  alg = RSA-OAEP-256
  enc = A256GCM
  kid = orders-decryption-key
  cty = JWT

Decrypted inner JWS header:
  alg = PS256
  typ = at+jwt
  kid = auth-signing-key
~~~

EtS example:

~~~text
Outer JWS header:
  alg = PS256
  kid = auth-signing-key
  cty = JWT

Verified payload is inner JWE:
  alg = RSA-OAEP-256
  enc = A256GCM
  kid = orders-decryption-key
~~~

**Never accept an outer JWS carrying `cty=JWT` directly as an access token** before decrypting the inner JWE and checking claims. `cty` is a nesting-handling hint protected at its respective layer, not proof that inner claims are valid.

### 7.2. Token Type Must Be Verified at the Right Layer

In StE, the inner JWS can carry `typ=at+jwt` for an RFC 9068 access token. In EtS, the inner JWE may hold encrypted JWT claims per profile, while the outer JWS may act as an **application-specific signed envelope**, which does not automatically make the inner JWE payload an RFC 9068 profile without an explicit processing contract.

A system supporting both orders must **declare explicitly which profile is permitted on which API**. Never let a library "guess" from dot counts and bypass token-substitution checks.

### 7.3. Never Accept `alg=none` as an Issuer Signature

When the application requires an issuer-signed token, `none` provides neither integrity nor authentication. Never fall back to it when JWKS is unavailable or signature checks fail. Nor accept `HS256` arbitrarily if issuer policy allows only `PS256` or `RS256`.

### 7.4. `kid` Does Not Grant Authority to Pick Arbitrary Keys

`kid` is an identifier, **not proof of trust**. Never fetch `jku`/`x5u` supplied by an unverified token to inject keys, avoiding attacker-controlled JWKS and SSRF. Public signing keys must bind to a **trusted issuer**, decryption keys must bind to **recipient/purpose**, and key rotation must maintain proper allowlists.

## 8. StE Verification Flow: Decrypt Safely Before Trusting Inner JWS

A **Resource Server** receiving JWE(JWS) should separate states cleanly:

~~~mermaid
flowchart TD
    R["Receive Bearer outer JWE"] --> F["Check size, compact syntax, allowed type"]
    F --> H["Check protected JWE header:\nalg, enc, cty, kid, crit, recipient"]
    H --> D["Decrypt JWE, verify AEAD tag"]
    D --> P["Parse inner JWS, exact structure and nesting depth"]
    P --> S["Check JWS alg/type, trusted issuer key\nVerify signature"]
    S --> C["Validate iss, aud, exp, nbf,\nscope, principal/tenant, revocation"]
    C --> B{"Business authorization passes?"}
    B -->|Yes| A["Permit request"]
    B -->|No| X["Reject"]
    D -. "Bad tag, wrong key" .-> X
    S -. "Bad signature, wrong issuer" .-> X
~~~

### 8.1. Do Not Treat Successful Decryption as a Valid Access Token

Even when the AES-GCM tag is valid, that proves only ciphertext/AAD alignment under the used key-management context. With public-key recipient encryption, **an attacker knowing the public key can craft a new JWE**. Therefore **an inner signed JWT or explicit issuer authentication profile is mandatory**. Parsing JSON and skipping JWS verification opens **token forgery**.

### 8.2. Do Not Process Claims Before Verifying Issuer Signature

After decryption, the inner JWS payload is readable via Base64url. Yet **claims remain untrusted data** until signature, issuer key, and JWT profile are verified. Never read `scope=admin` and execute logic before invoking the verifier.

### 8.3. Limit Decryption Oracle Exposure

With StE, the RS must decrypt before it can verify the **inner** issuer signature. Hence **the decryption endpoint must be hardened**:

- Bound payload length, nesting depth, and allowed algorithms/key types;
- Apply rate limiting and authentication/context constraints where suitable;
- Never return overly granular responses distinguishing "RSA unwrap failed," "GCM tag failed," or "inner signature failed" to untrusted callers;
- Never expose raw plaintext when inner verification fails;
- Never decompress payloads beyond configured limits;
- Use a JOSE library that executes authenticated encryption properly and never returns unauthenticated plaintext.

**Do not treat the decrypt-before-verify ordering as an inherent bug**; it is a property of StE requiring safe decryption implementation and never acting on data before inner issuer verification.

### 8.4. Outer and Inner Layer Policies Must Remain Independent

Outer JWE `kid` selects the recipient key, whereas inner JWS `kid` selects the issuer's public key. **A valid key at one layer does not compensate for an invalid key at the other.** The system must reject if:

- Outer JWE was encrypted for a different recipient;
- Inner JWS uses an untrusted issuer;
- Inner JWT is an ID token, client assertion, or DPoP proof presented instead of an access token;
- Inner access token has wrong audience, is expired, or lacks scope;
- Token is revoked per state policy, even if all crypto layers pass.

## 9. EtS Verification Flow: Verify Outer Signature Before Decrypting

With JWS(JWE), the minimal order is:

~~~mermaid
flowchart TD
    R["Receive Bearer outer JWS"] --> F["Check syntax, size, expected outer type"]
    F --> H["Check outer JWS alg, kid, cty\nand trusted AS public key"]
    H --> V["Verify outer JWS signature"]
    V --> I["Parse payload as inner JWE"]
    I --> J["Check inner alg, enc, kid,\nrecipient/purpose"]
    J --> D["Decrypt inner JWE, verify tag"]
    D --> C["Validate plaintext claims:\niss, aud, exp, scope, type"]
    C --> B{"Business authorization passes?"}
    B -->|Yes| A["Allow"]
    B -->|No| X["Reject"]
    V -. "Bad signature" .-> X
    D -. "Bad ciphertext/tag" .-> X
~~~

### 9.1. Verifying Signature Before Decrypting Is Not "Verify Only"

The outer signature authenticates the **serialized inner JWE** under the issuer key. It does not say the inner encrypted claims have `aud=orders-api`, valid `exp`, or ownership of the order. Those are **known only after decryption**. If middleware returns 200 right after checking the outer signature, that is an **authorization bypass**.

### 9.2. Do Not Allow Inner JWE to Bypass Outer JWS

If an API supports JWS(JWE), an attacker could strip the inner JWE from its outer signature and submit the inner JWE alone (or inject it into another protocol). **Never accept the inner JWE as an AS-issued access token** without equivalent issuer-authenticity evidence permitted by profile.

### 9.3. What Exactly Is Signed?

The JWS signature covers the **JWS Signing Input** per RFC 7515:

~~~text
BASE64URL(UTF8(outer_protected_header))
  + "."
  + BASE64URL(UTF8(inner_JWE_compact_string))
~~~

It is a **signature over the serialized ciphertext envelope**, not simply calling `Sign(ciphertext_segment_only)`. Outer header, key/version, algorithm, and every byte of the payload are protected under JWS semantics. **Never hand-roll JSON serialization/canonicalization and re-sign under custom rules.**

### 9.4. An Intermediary Checking the Signature Cannot Authorize Access

A gateway can verify the outer JWS to reject forged ciphertexts early. Yet if the gateway **lacks the decryption key**, it cannot inspect `aud`, `scope`, or permissions inside the ciphertext. "Gateway verified the signature" is not enough for a downstream RS to skip token validation or business authorization.

## 10. Nested JWTs Require Context Binding Against Substitution

A major risk is not just weak algorithms, but **using a valid object in the wrong place**.

### 10.1. ID Token ≠ Access Token

An OIDC ID token usually carries `aud=client_id` for the OIDC client; an access token targets an RS and checks audience/resource scopes. A properly signed ID token encrypted into a JWE for an application **does not become an access token**.

### 10.2. JWT Client Assertion ≠ Resource Credential

A JWT client assertion (e.g., `private_key_jwt`) is signed with a client key so the AS authenticates the OAuth client at the token endpoint. Its `aud` targets the AS/token endpoint; **Orders API must not accept it as a Bearer access token**, even with identical signing algorithms and nesting depth.

### 10.3. DPoP Proof JWT ≠ Access Token

A DPoP proof is a JWS containing `htm`, `htu`, `iat`, `jti`, `ath`, and key binding; it is signed with the **client proof key**, not the AS issuer signing key. Encrypting a DPoP proof or wrapping an outer signature does not turn it into an access token. When RS enforces DPoP, **both the proof and access token must be validated separately**.

### 10.4. Prevent Cross-Tenant and Cross-Audience Reuse

A valid JWT for Payments API or tenant A, even when properly signed/encrypted, **grants no access** to Orders API or tenant B records. `aud`, scope, and object-level authorization must be checked **after cryptographic layers succeed**.

### 10.5. Avoid a "Generic JWT Parser" That Ignores Type

A parser might accept any 3- or 5-part string and return claims. This is dangerous when services share **the same issuer/key** across ID tokens, access tokens, and assertions. Enforce explicit profiles, allowed nesting depth, and expected inner types rather than relying on "valid signature suffices."

## 11. Do Signing/Encryption Replace the OAuth Token Lifecycle?

No. A nested JWT with both JWS and JWE remains a **credential with a lifecycle**:

| Aspect | What Must Be Handled |
| --- | --- |
| **Issuance** | AS issues tokens only for valid grant/client/resource; proper signer/encrypter keys |
| **Validation** | Verify/decrypt both layers and claims for right type/issuer/audience |
| **Expiry** | RS enforces `exp`/`nbf` and clock policy, not crypto alone |
| **Authorization** | Scope, tenant, object owner, current role/entitlement |
| **Storage** | Token is a sensitive credential; keep out of logs/URLs and guard against XSS/leaks |
| **Revocation** | Short `exp`, denylist/introspection/session version when needed |
| **Replay** | Bearer ciphertext can still be copied/re-presented; use DPoP/mTLS where suitable |
| **Rotation** | Signer key and recipient decryption key have independent lifecycles |

### 11.1. An Access Token Can Remain Bearer Even When Encrypted

If an RS accepts the raw JWE or outer JWS as a **Bearer credential**, an attacker needs neither claims nor decryption keys to **replay that exact token string**. Encryption protects **contents**, not against stolen token copies retaining power. Use HTTPS, storage hygiene, revocation, and sender binding per threat model.

### 11.2. Refresh Tokens Do Not Automatically Need JWE

A refresh token is normally an opaque credential managed by the AS; some ASs use structured tokens. Signing/encrypting a refresh token does not replace **rotation, family reuse detection, client binding, expiry, and revocation**. Never send refresh tokens to an RS as access tokens.

### 11.3. Opaque Tokens Can Also Be Strong

An opaque access token exposes no claims to clients; RS can introspect via RFC 7662 with the AS. In return, the system requires **caller authentication, online trust, caching/availability, and revocation semantics**. Do not overcomplicate into JWS→JWE solely to hide claims when opaque tokens + introspection fit the threat model better.

## 12. Java 17 with Nimbus JOSE + JWT: Building StE `JWE(JWS)`

In the Spring Security/JVM ecosystem, **Nimbus JOSE + JWT** handles JOSE/JWS/JWE instead of hand-assembling JSON and cryptographic primitives. The example below shows **issuance** of a signed JWT encrypted for a recipient:

~~~java
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;

import com.nimbusds.jose.EncryptionMethod;
import com.nimbusds.jose.JWEAlgorithm;
import com.nimbusds.jose.JWEHeader;
import com.nimbusds.jose.JWEObject;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.JOSEObjectType;
import com.nimbusds.jose.Payload;
import com.nimbusds.jose.crypto.RSAEncrypter;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;

public final class SignThenEncryptIssuer {
    private SignThenEncryptIssuer() {}

    public static String issue(
            JWTClaimsSet trustedClaims,
            RSAPrivateKey issuerSigningPrivateKey,
            RSAPublicKey recipientEncryptionPublicKey)
            throws Exception {

        // Layer 1: AS signs claims -> inner JWS.
        JWSHeader jwsHeader = new JWSHeader.Builder(
                JWSAlgorithm.PS256)
            .type(new JOSEObjectType("at+jwt"))
            .keyID("as-sign-2026-11")
            .build();

        SignedJWT signed = new SignedJWT(jwsHeader, trustedClaims);
        signed.sign(new RSASSASigner(issuerSigningPrivateKey));

        // Layer 2: encrypt entire JWS for Orders RS -> outer JWE.
        JWEHeader jweHeader = new JWEHeader.Builder(
                JWEAlgorithm.RSA_OAEP_256, EncryptionMethod.A256GCM)
            .contentType("JWT")
            .keyID("orders-decrypt-2026-11")
            .build();

        JWEObject encrypted = new JWEObject(
            jweHeader,
            new Payload(signed.serialize()));
        encrypted.encrypt(
            new RSAEncrypter(recipientEncryptionPublicKey));

        return encrypted.serialize(); // JWE Compact: 5 parts.
    }
}
~~~

**Scope of example:**

- This illustrates **composition only**, assuming both keys come from proper trust registries; never generate keys per request.
- `trustedClaims` must be created by the AS after **OAuth grant/client/resource authorization**; never sign arbitrary claims from a request.
- Having `typ=at+jwt` in the inner JWS **does not automatically satisfy all RFC 9068 requirements**; profiles must be checked by a validator separately.
- Private signing keys and private recipient decryption keys **do not live on the same service in real architectures**.
- Nimbus APIs can vary across versions; compile and integration-test against your project's dependency version. Do not copy this snippet for production issuance without KMS/HSM, key-size/policy, time/audience/TTL, and error handling.

### 12.1. During Serialization, What Becomes Ciphertext?

~~~text
inner = SignedJWT(...).serialize()
  => compact JWS, contains claims + signature

outer = JWEObject(payload = inner).encrypt(...)
  => compact JWE, inner payload becomes ciphertext

deliver = outer.serialize()
~~~

The Client receives the **outer JWE** and lacks the private key to read the inner signed JWT. If the client merely Base64url-decodes the outer protected header, it sees only `alg`, `enc`, `kid`, `cty`, and related metadata.

## 13. Java 17 with Nimbus: Verifying StE Safely

The Resource Server processes the outer layer first, inner layer second:

~~~java
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;

import com.nimbusds.jose.EncryptionMethod;
import com.nimbusds.jose.JWEAlgorithm;
import com.nimbusds.jose.JWEObject;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.crypto.RSADecrypter;
import com.nimbusds.jose.crypto.RSASSAVerifier;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;

public final class SignThenEncryptResourceServer {
    private SignThenEncryptResourceServer() {}

    public static JWTClaimsSet validateCryptographicEnvelope(
            String outerCompact,
            RSAPrivateKey trustedRecipientPrivate,
            RSAPublicKey trustedIssuerPublic) throws Exception {

        JWEObject outer = JWEObject.parse(outerCompact);
        if (!JWEAlgorithm.RSA_OAEP_256.equals(
                outer.getHeader().getAlgorithm())
                || !EncryptionMethod.A256GCM.equals(
                    outer.getHeader().getEncryptionMethod())
                || !"JWT".equals(outer.getHeader().getContentType())
                || !"orders-decrypt-2026-11".equals(
                    outer.getHeader().getKeyID())) {
            throw new SecurityException("Unapproved JWE profile");
        }

        // Must verify authentication tag; library rejects on failure.
        outer.decrypt(new RSADecrypter(trustedRecipientPrivate));

        // Only after decrypt is JWS visible; data remains untrusted
        // until issuer signature verification passes.
        SignedJWT inner = SignedJWT.parse(
            outer.getPayload().toString());

        if (!JWSAlgorithm.PS256.equals(
                inner.getHeader().getAlgorithm())
                || inner.getHeader().getType() == null
                || !"at+jwt".equals(
                    inner.getHeader().getType().toString())
                || !"as-sign-2026-11".equals(
                    inner.getHeader().getKeyID())) {
            throw new SecurityException("Unapproved inner JWS");
        }

        if (!inner.verify(new RSASSAVerifier(trustedIssuerPublic))) {
            throw new SecurityException("Untrusted issuer signature");
        }

        // Request is still NOT authorized yet.
        return inner.getJWTClaimsSet();
    }
}
~~~

### 13.1. No API Authorization Happens Here Yet

The method checks **only one specific nested envelope configuration**. You must add JWT claim validation, max token lifetime, issuer/audience, scope/tenant, sender constraints, and revocation. In particular, `trustedIssuerPublic` must come from a **trusted issuer/JWKS registry**, never from an unverified token's `jku` or embedded `jwk`.

### 13.2. Hardcoded `kid` Is for Illustration Only

In production, key rotation may keep an **active key K2 and a retired verify-only key K1**. The verifier must select **the right key from an allowed key set by issuer/purpose/`kid`**, potentially accepting both K1 and K2 during overlap, without trying arbitrary keys from other issuers. Likewise, the recipient may retain private decryption keys E1 (retired decrypt-only) and E2 (active) for a bounded period.

### 13.3. `getType()` May Be Absent

In implementations handling untrusted input, apply explicit **null guards** before dereferencing header fields; never let a `NullPointerException` become an error/trace oracle. The snippet checks `getType() == null` before calling `toString()`. This check can be extracted into a helper:

~~~java
var innerType = inner.getHeader().getType();
if (innerType == null
        || !"at+jwt".equals(innerType.toString())) {
    throw new SecurityException("Invalid access token type");
}
~~~

The longer example above focuses on illustrating processing order and **is not a fully hardened library wrapper**. Fields, nesting structure, token sizes, and key types still require validation by policy validators.

### 13.4. Do Not Leak Content via Exception Types

On public APIs, RSA unwrap failures, bad GCM tags, inner JWS parse errors, and inner signature failures should all result in **deny** with a brief message compliant with the token error contract; never return plaintext, internal private `kid`s, or stack traces to callers. Backend audits may store a sanitized **reason category**.

## 14. Java 17 with Nimbus: Building EtS `JWS(JWE)`

With EtS, the inner JWE holds encrypted claims and the outer JWS carries the **serialized JWE** as its payload:

~~~java
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;

import com.nimbusds.jose.EncryptionMethod;
import com.nimbusds.jose.JWEAlgorithm;
import com.nimbusds.jose.JWEHeader;
import com.nimbusds.jose.JWEObject;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.JWSObject;
import com.nimbusds.jose.Payload;
import com.nimbusds.jose.crypto.RSAEncrypter;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jwt.JWTClaimsSet;

public final class EncryptThenSignIssuer {
    private EncryptThenSignIssuer() {}

    public static String issueEnvelope(
            JWTClaimsSet trustedClaims,
            RSAPrivateKey issuerSigningPrivateKey,
            RSAPublicKey recipientEncryptionPublicKey)
            throws Exception {

        // Layer 1: JOSE ciphertext.
        JWEHeader encHeader = new JWEHeader.Builder(
                JWEAlgorithm.RSA_OAEP_256, EncryptionMethod.A256GCM)
            .keyID("orders-decrypt-2026-11")
            .build();

        JWEObject inner = new JWEObject(
            encHeader,
            new Payload(trustedClaims.toString()));
        inner.encrypt(
            new RSAEncrypter(recipientEncryptionPublicKey));

        // Layer 2: sign entire compact JWE as JWS payload.
        JWSHeader signHeader = new JWSHeader.Builder(
                JWSAlgorithm.PS256)
            .contentType("JWT")
            .keyID("as-sign-2026-11")
            .build();

        JWSObject outer = new JWSObject(
            signHeader,
            new Payload(inner.serialize()));
        outer.sign(new RSASSASigner(issuerSigningPrivateKey));

        return outer.serialize(); // JWS Compact: 3 parts.
    }
}
~~~

**Important:** This snippet illustrates **an application-specific EtS envelope**, not an RFC 9068 JWT access token profile supported out of the box by all Resource Servers. Both sides must agree on how to classify EtS, claims serialization, `typ`/`cty`, and allowed algorithms. If an RS's library/framework accepts only standard signed JWT access tokens, **it will not automatically extract claims from an inner JWE**.

### 14.1. Never Sign Plaintext Modified "After Decryption" While Dropping Outer Context

The issuer signs the **inner JWE Compact Serialization**. A consumer cannot decrypt, re-serialize JSON claims in an arbitrary format, and reuse the outer JWS signature to verify that plaintext; **the signature was not computed over the plaintext**.

### 14.2. What Is the Advantage of Encrypting Before Signing?

A gateway authorized to verify the public issuer signature can validate the outer JWS before forwarding the payload to an RS holding the decryption key. The gateway **does not need to see the contents**; yet it also **must not assume it has verified claims or permissions**.

## 15. Java 17 with Nimbus: Verifying EtS in the Right Order

~~~java
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;

import com.nimbusds.jose.EncryptionMethod;
import com.nimbusds.jose.JWEAlgorithm;
import com.nimbusds.jose.JWEObject;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSObject;
import com.nimbusds.jose.crypto.RSADecrypter;
import com.nimbusds.jose.crypto.RSASSAVerifier;
import com.nimbusds.jwt.JWTClaimsSet;

public final class EncryptThenSignResourceServer {
    private EncryptThenSignResourceServer() {}

    public static JWTClaimsSet validateCryptographicEnvelope(
            String outerCompact,
            RSAPublicKey trustedIssuerPublic,
            RSAPrivateKey trustedRecipientPrivate) throws Exception {

        JWSObject outer = JWSObject.parse(outerCompact);
        if (!JWSAlgorithm.PS256.equals(
                outer.getHeader().getAlgorithm())
                || !"JWT".equals(
                    outer.getHeader().getContentType())
                || !"as-sign-2026-11".equals(
                    outer.getHeader().getKeyID())) {
            throw new SecurityException("Unapproved outer JWS");
        }

        // Outer issuer signature: verify BEFORE decrypting.
        if (!outer.verify(
                new RSASSAVerifier(trustedIssuerPublic))) {
            throw new SecurityException("Untrusted issuer signature");
        }

        JWEObject inner = JWEObject.parse(
            outer.getPayload().toString());
        if (!JWEAlgorithm.RSA_OAEP_256.equals(
                inner.getHeader().getAlgorithm())
                || !EncryptionMethod.A256GCM.equals(
                    inner.getHeader().getEncryptionMethod())
                || !"orders-decrypt-2026-11".equals(
                    inner.getHeader().getKeyID())) {
            throw new SecurityException("Unapproved inner JWE");
        }

        inner.decrypt(new RSADecrypter(trustedRecipientPrivate));

        // JSON claims may be read only after verifying outer signature
        // AND decrypting/verifying tag of inner JWE.
        return JWTClaimsSet.parse(inner.getPayload().toString());
    }
}
~~~

### 15.1. EtS Does Not Exempt Plaintext Claims Validation

Valid outer signature and inner AES-GCM tag **still do not prove the user may access Orders API**. After the method returns `JWTClaimsSet`, validate `iss` matches AS, `aud` matches Orders API, `exp`/`nbf`, scope, revocation, and object-level authorization.

### 15.2. Assert Origin by Both Key and Claims

If the outer header uses AS key K1 yet plaintext claim `iss` says issuer B, **do not consider B to have issued the token**. Issuer identity must bind to the **actual trusted outer signer** and match the claim in the plaintext. A signature valid under key A does not legitimize `iss=B`.

### 15.3. Never Mix EtS and StE Verifiers Arbitrarily

An RS allowing only StE must reject an outer JWS containing a JWE if that profile is unsupported. If an RS supports both, **route explicitly by allowed profile and endpoint**, rather than chaining decrypt-then-sign, sign-then-decrypt, plaintext JWT, and opaque token attempts until one branch "succeeds." Ambiguous fallbacks invite **algorithm confusion and cross-format token substitution**.

## 16. Java: Validating Claims After Both Cryptographic Layers Pass

A shared validator for results verified by a **trusted cryptographic verifier** can be structured as follows. This remains a **policy sketch**; RFC 9068 profiles and token storage/revocation still require separate handling.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Date;
import com.nimbusds.jwt.JWTClaimsSet;

public final class OrdersClaimsPolicy {
    private static final String ISSUER =
        "https://auth.example.com";
    private static final String AUDIENCE =
        "https://api.example.com/orders";
    private static final Duration MAX_LIFETIME =
        Duration.ofMinutes(15);
    private static final Duration SKEW =
        Duration.ofSeconds(30);

    private OrdersClaimsPolicy() {}

    /** Call ONLY after BOTH SIGNATURE and ENCRYPTION layers are verified. */
    public static void validate(JWTClaimsSet claims, Instant now) {
        if (!ISSUER.equals(claims.getIssuer())) {
            throw new SecurityException("Invalid issuer");
        }
        if (claims.getAudience() == null
                || !claims.getAudience().contains(AUDIENCE)) {
            throw new SecurityException("Invalid audience");
        }

        Date issuedAt = claims.getIssueTime();
        Date notBefore = claims.getNotBeforeTime();
        Date expiresAt = claims.getExpirationTime();

        if (issuedAt == null || expiresAt == null) {
            throw new SecurityException("Missing required time claim");
        }
        Instant iat = issuedAt.toInstant();
        Instant exp = expiresAt.toInstant();

        if (!exp.isAfter(now.minus(SKEW))) {
            throw new SecurityException("Expired token");
        }
        if (iat.isAfter(now.plus(SKEW))) {
            throw new SecurityException("Token issued in future");
        }
        if (notBefore != null
                && notBefore.toInstant().isAfter(now.plus(SKEW))) {
            throw new SecurityException("Token not yet active");
        }
        if (!exp.isAfter(iat)
                || Duration.between(iat, exp).compareTo(
                    MAX_LIFETIME) > 0) {
            throw new SecurityException("Disallowed token lifetime");
        }
    }
}
~~~

**What is not yet implemented above:** checking `scope`/authorities, `typ`, grant/principal, `client_id`, tenant, owner, revocation/denylist, DPoP/mTLS sender constraint, and other RFC 9068 profile claims. Moreover, an application may pick **clock skew smaller than or equal to 0** depending on SLA; 30 seconds is illustrative. Leverage standard framework validators instead of replacing everything with custom code.

### 16.1. Errors in Claim Validators Must Not Expose Crypto Details

API responses may be `401 invalid_token` when a token is unacceptable or `403 insufficient_scope` when the principal is authenticated yet lacks permission per contract; never return the raw JWT, key IDs, inner claims, stack traces, or decrypt/signature distinctions for an attacker to probe.

### 16.2. Object Authorization Is a Separate Check

A token passing both crypto layers with `scope=orders.read` still does not grant access to every order:

~~~sql
SELECT id, total, status
FROM orders
WHERE id = :requested_order_id
  AND tenant_id = :verified_authorized_tenant;
~~~

`:verified_authorized_tenant` must originate from the verified principal/entitlement, never from a caller-spoofable `X-Tenant-Id` header. Defending against **Broken Object Level Authorization** requires business policy and data-layer enforcement.

## 17. Key Management When Using Both Signing and Encryption

An StE or EtS token may depend on **two key pairs and two rotation schedules**:

~~~text
AS:
  signing private key Ksign-active
  signing public keys Ksign-active + Ksign-retired on JWKS

Orders RS:
  recipient private decryption key Kenc-active
  recipient retired decrypt-only key Kenc-old (if old JWEs remain)

AS must know:
  registered recipient PUBLIC encryption key

RS must know:
  trusted issuer PUBLIC signing keys
~~~

### 17.1. Signing-Key Rotation

Suppose AS transitions from **S1** to **S2**:

1. Publish public signing key **S2** to issuer JWKS before cutover.
2. Wait for RS/clients to obtain S2 per refresh/rollout policy.
3. AS stops signing new tokens with private **S1**, starts signing with **S2**.
4. RS continues verifying S1-signed inner/outer JWSs during **overlap** if tokens remain unexpired and the key is uncompromised.
5. After *actual last S1 issuance + max token lifetime + clock/operations margin*, stop trusting S1.

For StE, S1/S2 belong to the **inner JWS**. For EtS, S1/S2 belong to the **outer JWS**. **Which key signs does not change the recipient decryption key**, unless the system deliberately rotates both simultaneously.

### 17.2. Encryption-Key Rotation

Suppose Orders RS transitions from recipient encryption/decryption pair **E1** to **E2**:

1. RS provisions private decryption key **E2** securely inside KMS/HSM.
2. AS receives/registers **public encryption key E2** via a verified trust registry.
3. AS begins encrypting new JWEs to E2.
4. RS retains private **E1** in **decrypt-only** state for unexpired older JWEs.
5. Once E1 ciphertexts/tokens no longer need acceptance, disable decryption and archive/destroy E1 per policy.

**Do not delete E1 prematurely just because S1 retired.** Signing and encryption have distinct lifetimes, consumers, and cutover points.

### 17.3. Two Different Key IDs Can Appear in One Token

~~~text
StE:
  Outer JWE kid=orders-enc-E2
  Inner JWS kid=auth-sign-S1

EtS:
  Outer JWS kid=auth-sign-S2
  Inner JWE kid=orders-enc-E1
~~~

Those combinations **can be valid during overlap** if key policies permit. Do not mark a token invalid simply because signing `kid` and decryption `kid` do not share the same "November version." Conversely, never accept an old key once its trust state transitions to **DISABLED** due to compromise.

### 17.4. Private Signing and Private Decryption Keys Require Separate Permissions

| Workload | Permissions It Should Have | Should Not Have |
| --- | --- | --- |
| **AS issuer** | KMS **Sign** with active signing key; read public recipient encryption key | Export recipient private decryption key |
| **Orders RS** | KMS **Decrypt/Unwrap** with recipient key; read issuer public JWKS | KMS **Sign** with AS private signing key |
| **Key custodians/security** | Approve rotation/distrust, audit permissions | Automatic permission to export private keys |
| **OAuth client** | Store/transmit access token properly | AS private signer or RS private decrypt key |

With KMS/HSM, `Sign` / `Decrypt` APIs can be granted without permitting key-material export. Grant only the exact operation, with auditing, deletion/backup governance, and restricted caller endpoints.

### 17.5. Compromised Signing Key vs Compromised Decryption Key Have Different Impacts

- **Private signing key leaked:** Attacker can craft valid JWS/outer signatures for forged tokens. Requires **emergency distrust** of the signer key on RS, without waiting for normal overlap.
- **Private decryption key leaked:** Attacker can read collected JWE contents (including historical ones if ciphertexts exist) under that key. Requires rotation and **confidentiality breach** assessment; if the attacker holds only the decryption key, they **do not gain AS signing capability**.
- **Both leaked:** Attacker can both forge issuer evidence and decrypt tokens; combined impact is severe and requires isolating trust domains.

**You cannot "re-encrypt old JWTs" to erase data an attacker already decrypted after a private key leaked.** Key rotation prevents further leakage of future tokens but does not restore confidentiality to past copies.

## 18. Encryption Does Not Replace TLS or Token Storage Protection

Suppose:

~~~text
Browser -> HTTPS -> API gateway -> mTLS -> Orders RS
               outer JWE token in Authorization header
~~~

JWE can keep claims hidden from the gateway if the gateway lacks the recipient decryption key. Yet **the gateway still sees the full JWE token string**; if logged or copied, an attacker can replay the ciphertext as a Bearer token.

### 18.1. Distinguishing TLS and JWE

| Mechanism | Protects | Does Not Solve |
| --- | --- | --- |
| **TLS/HTTPS** | Confidentiality/integrity between two TLS endpoints | Tokens in logs/memory after termination, compromised endpoints |
| **JWE** | Confidentiality of JOSE plaintext for recipient | Bearer replay, resource rights, key custody flaws |
| **JWS** | Signature/integrity under trusted issuer key | Hiding payload or preventing verbatim token replay |
| **Disk/DB encryption** | Storage media/backups per key boundary | Compromised app authorized to decrypt, JWT validation |
| **DPoP/mTLS binding** | Limits token-only replay when proof/cert checked | Revoked grants, business authorization |

### 18.2. Do Not Put Tokens in URLs

Wrong:

~~~http
GET /download?access_token=<outer-JWE-compact> HTTP/1.1
Host: reports.example.com
~~~

Tokens can end up in access logs, browser history, referer headers, or analytics. **Even though JWE contents are unreadable, the full string remains a credential.** Prefer transport per OAuth profile, such as `Authorization: Bearer` over HTTPS; with DPoP, send the matching proof/header.

### 18.3. Rules for Storing Access/Refresh Tokens

Backend/BFF applications can keep tokens server-side while browsers hold `HttpOnly`, `Secure`, `SameSite` session cookies per risk/CSRF model. Native apps use OS secure storage. Public SPAs must evaluate XSS, persistent storage, and refresh-token policies. **Encrypting a JWT does not make `localStorage` completely safe** and does not stop attackers executing JavaScript in the origin.

### 18.4. HTTP Header/Cookie Size Limits

Nested JWS/JWE introduces overhead:

- Two JOSE headers, key IDs, and Base64url encodings;
- JWS signature;
- JWE encrypted key, IV, and authentication tag;
- Possible certificate/x5c/JWK metadata (avoid unnecessary embedding).

An access token can grow large enough to exceed `Authorization` header limits at gateways, CDNs, or service meshes, causing `400`, `431 Request Header Fields Too Large`, or proxy errors. **Measure real serialized length along the deployment path** rather than assuming "claims JSON is only 200 bytes so the token must be small."

### 18.5. Do Not Unconditionally Compress to Force Size Savings

Some JWEs use `zip`, yet **compressing secrets alongside attacker-controlled data** can introduce length-oracle risks, and unbounded decompression creates DoS vectors. When a nested token gets too big, prefer **claim minimization**, opaque tokens/introspection, or another protocol design before enabling compression.

## 19. Token Revocation and Replay After Sign/Encrypt

**Unchanged:** if a token is a Bearer credential, an attacker holding the outer JOSE string can replay it repeatedly within its valid lifetime.

### 19.1. Signed and Encrypted JWTs Do Not Automatically Know They Were Revoked

The AS may revoke a grant/refresh token at 10:05 while Orders RS already received a JWT with `exp=10:15`. If RS only verifies/decrypts offline, the JWT may still be accepted until expiry. JWE or an outer signature **carries no fresh revocation signal**.

Additional mechanisms may include:

- Short access token TTL aligned with threat model;
- Denylist keyed by trusted issuer + token `jti`/HMAC fingerprint;
- Session/grant version checked by RS against a trusted authority;
- RFC 7662 introspection or online authorization for sensitive resources;
- Event-driven revocation propagation with controlled consistency/cache/partition handling;
- DPoP/mTLS sender-constrained access tokens to curb replay if only the token is copied.

### 19.2. Refresh Token Rotation Is a Separate Concern

Refresh tokens are used at the AS/token endpoint and normally have their own rotation/reuse detection and client binding. Even if a refresh token is protected with JWS/JWE, **old rotated refresh tokens** must still be rejected by the AS per state/family policy. Never assume a JWT having `jti` makes an access token single-use.

### 19.3. Sender Constraints and Nested JWTs

If an access token carries a sender confirmation claim `cnf` and DPoP/mTLS binding per profile, the RS must enforce **a separate proof/certificate check** after validating the token:

~~~text
Nested access token validated cryptographically
  + correct aud/scope/time
  + DPoP proof signature, htm, htu, iat, jti, ath
  + token cnf.jkt matches DPoP key
  + replay cache and nonce policy
  + tenant/resource authorization
    -> may allow request
~~~

**Decrypting JWE is not sender proof.** Anyone holding the ciphertext might lack permission to read claims, yet if the token remains Bearer, they can still present it. Sender-constrained tokens establish **who may use the token**, not just who may **read claims**.

### 19.4. Key Rotation Is Not Token Revocation

Normal rotation transitioning active signing key S1→S2 and recipient decryption key E1→E2 typically retains verification/decryption capability for old tokens. **Emergency revocation** of a private signer key or compromised token requires a dedicated distrust/denylist process, not simply rotating keys for new issuances.

## 20. Staying Safe Against Decrypt/Verify Errors and Oracles

An attacker can send thousands of tokens with crafted headers/ciphertexts and observe:

~~~text
Response A: RSA padding invalid
Response B: GCM tag invalid
Response C: Signature invalid for K1
Response D: Audience invalid, user exists
Response E: 200
~~~

If the API exposes differing messages/timings/statuses, an attacker can exploit **format, key-selection, padding/decryption oracles, user enumeration**, or resource exhaustion.

### 20.1. Fail Closed at Every Layer

~~~text
StE:
  bad JWE alg/key/tag -> deny
  bad inner JWS signature -> deny
  invalid claims -> deny
  revoked token -> deny

EtS:
  bad outer JWS signature -> deny
  bad inner JWE alg/key/tag -> deny
  invalid claims -> deny
  revoked token -> deny
~~~

Never include a branch like:

~~~java
// WRONG PATTERN — DO NOT USE:
try {
    validateNestedToken(token);
} catch (Exception error) {
    return allowForAvailability();
}
~~~

If KMS/HSM/JWKS is unavailable, the application may return a dependency error (`503`) or token error per contract, yet **never allow an action requiring token validation when mandatory checks have not passed**.

### 20.2. Constrain Parser Options

For an endpoint, define:

- **Allowed outer type** (JWE StE or JWS EtS), never accepting arbitrary serializations;
- Allowed inner object type/nesting depth;
- Allowed `alg`, `enc`, curves, key IDs, and key strengths;
- Maximum token byte length, decompressed size, JSON nesting/depth, header size;
- Maximum key lookup/refresh attempts;
- Never fetch arbitrary external URLs in JOSE headers;
- Never log raw tokens, decrypted plaintext, or private keys in errors/traces.

### 20.3. Verification Timing Matters

**StE:** Never read/apply claims before **decryption + inner signature verification**. Since decryption must precede issuer authentication, harden the decryption path.

**EtS:** Verify **outer signature** before decrypting; never trust inner plaintext until decryption tag and claims validation pass. Never call a `signatureVerified()` method and build a security principal immediately.

### 20.4. Error Handling for Clients and Logs

| Condition | Security Decision | Internal Record |
| --- | --- | --- |
| Bad outer/inner signature | Reject token | `signature_invalid`, known issuer alias |
| Bad JWE auth tag/decryption | Reject token | `decrypt_failed`, recipient key alias |
| Unsupported alg/enc/cty | Reject token | `profile_not_allowed` |
| Wrong `aud`/expired | Reject token | `audience_mismatch`/`expired` |
| Valid token but missing scope | Deny resource action | `insufficient_scope` |
| KMS/JWKS unavailable | Fail closed | `crypto_dependency_unavailable` |
| Revocation state unavailable when required | Fail closed | `revocation_state_unavailable` |

**Never emit attacker-supplied raw `kid` as a metric label** or leak "private key E1 exists yet decryption failed." Internal logs need redaction, non-credential correlation IDs, and appropriate retention.

## 21. Operating Across Gateways, BFFs, and Multiple Resource Servers

Suppose a token travels through:

~~~text
Browser / Mobile Client
        |
      HTTPS
        v
API Gateway
        |
       mTLS
        v
Orders Resource Server
        |
        v
Orders Database
~~~

### 21.1. With StE, Gateways Generally Cannot Verify Inner JWS

A gateway lacking the RS's decryption key cannot see the inner signed JWT. It can enforce **TLS, rate limits, token syntax/size, client certificates, routing**, or rely on another authority if designed into the architecture. It **must not mark "token verified"** without checking the inner issuer signature/claims.

If the gateway must validate exact claims before routing, consider opaque tokens/introspection, trusted token exchange, or an architecture authorizing the gateway to decrypt (with its own tradeoffs) instead of arbitrarily sharing the RS's private decryption key.

### 21.2. With EtS, Gateways Verify Outer JWS Yet Lack Full Authorization

The gateway can verify the outer issuer signature, shedding junk traffic before the decryption service. Yet it cannot see audience/scope if claims sit inside the inner JWE. It lacks enough data to decide which orders a user may view. **Orders RS must still decrypt, validate claims, and check resource permissions.**

### 21.3. What If Both Gateway and RS Hold the Private Decryption Key?

That represents a **trust expansion**: both gateway and RS can read claims. Define who may read PII/claims, KMS access controls, auditing, isolation, and re-encryption/token exchange. **Never share private keys merely to "make debugging easier."**

### 21.4. One Token for Two Resource Servers?

If AS encrypts a JWE for Orders RS's public key, Payments RS lacks Orders' private key and **cannot decrypt it**. If business needs multiple recipients, evaluate **JWE JSON Serialization with multiple recipients** or **issuing separate tokens per audience/resource**. Never assume a Compact JWE can be decrypted by every service holding the issuer's public JWKS.

In OAuth, **resource indicators** and audience-scoped tokens generally curb token misuse better than issuing one overly broad `aud` token and distributing decryption keys across many RSs.

### 21.5. Cached Authorization Must Never Exceed `exp`

A gateway/RS may cache verification or introspection results, yet caching must never keep a token valid past `exp` or the revocation SLA. Never treat "outer JWS verified the first time" as an indefinite server-side session for subsequent requests.

### 21.6. Latency and Scalability

Both StE and EtS incur:

- Two-layer JOSE processing;
- RSA/ECDH key operations and AES-GCM tag verification;
- JWKS/public-key caching and KMS private-key access;
- Larger token bytes compared to a single JWS.

**Do not choose an ordering based on micro-benchmarks alone**: evaluate threat model, decryption placement, key lifecycle, latency, failure domains, cache behavior, and operational recovery. When confidentiality is needed at millions of requests per second, consider opaque tokens/gateway/BFF architectures or local decryption protected by HSM policy as requirements dictate.

## 22. Common Pitfalls When Combining Signing and Encryption

### 22.1. "A Signed JWT Hides Its Payload"

**False.** JWS Compact usually has a readable Base64url payload; minimize claims or apply a confidentiality layer like JWE per exact recipient profile.

### 22.2. "Successful JWE Decryption Means AS Definitely Signed the Token"

**False when JWE uses public-key encryption for RS.** Anyone knowing the recipient's public encryption key can produce a cryptographically valid JWE. Verify the **StE inner JWS** or **EtS outer JWS** per issuer trust policy.

### 22.3. "StE Needs Only Decryption, Not Inner Signature Verification"

**Token forgery vulnerability.** An attacker can encrypt chosen JSON claims to RS's public key; JWE decrypts cleanly while the inner JWS does not come from AS.

### 22.4. "EtS Needs Only Outer Signature Verification for API Access"

**False.** The outer signature in EtS signs the ciphertext envelope. You must decrypt the inner JWE and validate issuer/audience/time/scope/tenant/permissions.

### 22.5. "Both Orders Are Equivalent Since Both Have a Signature and Ciphertext"

**False.** They differ in processing order, signature visibility, ability to verify before decrypting, and whether the signature binds plaintext or ciphertext. Never swap the operation sequence casually while ignoring profile.

### 22.6. "Encrypt Then Sign Means Signing Only the Ciphertext Segment"

**Incorrect for JWS(JWE) Compact as described here.** JWS signs `BASE64URL(outer_header).BASE64URL(serialized_inner_JWE)`. Both the **header and serialization** belong to the outer JWS signing input.

### 22.7. "Base64url Encoding Is Encryption"

**False.** Decoding a JWS payload needs no key; decoding outer JWS in EtS yields only the inner JWE ciphertext. Distinguish encoding from cryptographic decryption.

### 22.8. "An AES-GCM Tag Proves the Issuer"

**Not by default.** The tag authenticates ciphertext/AAD under the key-management context. With public-key encryption, anyone holding the recipient public key can still produce a valid ciphertext/tag; issuer signature/trust is required.

### 22.9. "Reusing the Same AES-GCM Nonce/Key Is Fine Because the Payload Is Signed"

**Severe flaw.** Key/nonce reuse in GCM can break confidentiality and integrity even when the inner payload is signed. Guarantee nonce uniqueness per encryption key.

### 22.10. "Having a `kid` Means the Key Is Trusted"

**False.** `kid` merely hints at key selection within a **trusted key set for the exact issuer/recipient**. Never fetch arbitrary `jku`/`x5u` from an unverified JWT.

### 22.11. "Pick `alg` from the Header and Let the Library Handle It"

**False.** Both `alg` and `enc` require profile allowlists; reject `none`, HS/RS confusion, weak/unapproved algorithms, and mismatched key types.

### 22.12. "Reuse One Public/Private Key Pair for Both Signing and Decryption to Save Effort"

**Should not be the default.** Issuer signing and recipient decryption are **two distinct key purposes** with different operational privileges and compromise impacts. Separate keys by cryptographic use and trust boundary.

### 22.13. "Any RSA Key Can Encrypt the JWT Payload Directly"

**False.** RSA-OAEP has plaintext size limits. JWE uses **CEK + AES-GCM** or an equivalent content-encryption mode for payload bytes; RSA/ECDH manages the key.

### 22.14. "`cty=JWT` Proves a Nested JWT Is Valid"

**False.** `cty` routes the parser; it does not make inner signatures/claims/trust valid. Validate the actual nested structure and token profile.

### 22.15. "If the Inner JWE Decrypts, Dropping the Outer JWS Is Fine"

**False under an EtS profile requiring the outer signature.** Stripping the outer layer removes issuer-authenticated provenance, opening arbitrary claim injection.

### 22.16. "An StE Inner JWS Works at Any Audience Once Decrypted"

**False.** The signed JWS carries `aud`, `typ`, `scope`, and issuer policy; even after valid decryption, never accept an Orders token at Payments.

### 22.17. "An Encrypted Nested JWT Doesn't Need HTTPS"

**False.** The outer ciphertext can still be **replayed** if stolen; TLS protects transport and other headers/cookies/metadata. Use HTTPS on every hop.

### 22.18. "A JWE Token Cannot Be Stolen Because Attackers Can't Read Claims"

**False.** For a Bearer token, merely **possessing the ciphertext credential string** suffices to present the token unless sender constraints/revocation block it.

### 22.19. "Nested JWTs Enable Instant Token Revocation"

**False.** Offline RS verification cannot learn new revocations without state checks. Use TTL, denylists, introspection, or grant/session versions with fail-closed policy.

### 22.20. "A Framework JWT Decoder Supports All JWE/JWS Nesting Automatically"

**False.** Standard Spring Security JWT decoders validate **signed JWS JWTs**. Accepting JWE(JWS) or JWS(JWE) requires integrating JOSE processing and an authentication converter checking all layers. Never treat successful JWT parsing as an accepted access token.

### 22.21. "When KMS/JWKS Fails, Allow Stale JWTs to Preserve Uptime"

**Dangerous.** If required keys/trust cannot be verified, **fail closed** or use an approved unexpired cache; never trust claims from unverified tokens.

### 22.22. "Signing Key Rotation Equals Encryption Key Rotation"

**False.** AS signer S1→S2 and recipient decryption E1→E2 run on independent schedules. An StE/EtS token can validly carry signing `kid=S1` and recipient `kid=E2` simultaneously during overlap.

### 22.23. "A JWE with `alg=dir` Means the Payload Is Unencrypted"

**False.** `dir` indicates direct use of a shared CEK; the JWE payload is still encrypted per `enc`, with an empty encrypted-key segment in Compact form.

### 22.24. "More Encryption Layers Are Better, No Need to Cap Nesting"

**False.** Unbounded nesting/recursion, huge headers, and compression invite DoS and format confusion. Accept only the exact defined layer count and serialization.

## 23. Practical Scenarios for Choosing the Order

**Scenario A — AS issues an access token for Orders RS; client must not see claims.**

AS signs claims with its private signing key, then encrypts the inner JWS for Orders' public encryption key. Client passes JWE to RS.

**Analysis:** StE **JWE(JWS)** fits when both signed payload and claims must stay hidden from the client; RS decrypts, verifies issuer signature, and checks audience/scope/expiry. Skip JWE if an opaque access token/introspection meets the goal more simply.

**Scenario B — Gateway may check only that AS signed the payload, without reading `sub`/scope.**

Gateway holds the trusted AS public verification key but lacks Orders' private decryption key.

**Analysis:** EtS **JWS(JWE)** allows the gateway to verify the outer JWS over ciphertext before forwarding to RS. The gateway **must not authorize order actions** because it has not seen the plaintext claims.

**Scenario C — RS only decrypts StE and reads `scope=orders.write`.**

An attacker uses RS's public key to craft a JWE wrapping a self-signed JWS with `scope=orders.write`.

**Analysis:** If RS skips verifying the inner issuer signature, the attacker can grant themselves permissions. Verify the trusted AS signing key after decrypting rather than just parsing the payload.

**Scenario D — RS verifies only outer EtS and returns data.**

Outer JWS signature is valid, yet inner claims are expired or `aud=payments-api`.

**Analysis:** A signature over ciphertext does not replace plaintext token validation. RS must decrypt the inner JWE and verify claims plus business authorization.

**Scenario E — Client reverses the JOSE ordering.**

AS sends StE outer JWE, yet RS assumes outer JWS and tries reading claims through a JWS parser.

**Analysis:** Reject profile mismatch rather than trying every variant until one parser succeeds. Define accepted outer types explicitly per endpoint.

**Scenario F — Client retains a copy of an encrypted access token from logs.**

An attacker obtains the JWE Compact string, cannot read claims, yet presents `Authorization: Bearer <JWE>` to Orders RS.

**Analysis:** If the Bearer token remains active, RS may accept it. Use redaction, TTL, revocation, and sender-constrained tokens where suitable.

**Scenario G — AS private signing key is leaked.**

An attacker signs inner JWS (StE) or outer JWS (EtS) depending on profile, then encrypts for RS's public key.

**Analysis:** Compromising the issuer signing key enables forged tokens. Emergency-distrust the key and audit acceptance, rather than merely rotating recipient encryption keys.

**Scenario H — RS private decryption key is leaked.**

An attacker reads recorded JWE copies encrypted to that key, yet lacks the AS private signing key.

**Analysis:** Severe confidentiality breach; rotate E1→E2 and assess exposed data. Yet possessing only the decryption key **does not forge valid issuer signatures** if the signer key remains safe.

**Scenario I — RS rotates E1 to E2 and deletes E1 while older JWTs remain unexpired.**

An access token encrypted under E1 is before `exp` yet RS cannot decrypt it.

**Analysis:** Maintain a **decrypt-only overlap** or proactively reissue/expire E1 tokens per contract. JWE key rotation differs from public JWS verification-key overlap.

**Scenario J — AS rotates signing S1 to S2; RS holds both public keys.**

New S2 tokens and unexpired S1 tokens are processed concurrently.

**Analysis:** This can be normal rotation. Check `kid` in the trusted issuer key set, `exp`, and profile; reject S1 immediately if emergency-distrusted.

**Scenario K — Attacker sets `jku=https://attacker.example/jwks` in outer JWS.**

Application downloads keys from the header URL and verifies.

**Analysis:** Key-injection/SSRF. Use only trusted issuer JWKS URIs/registries with bounded refresh; token-declared `kid`/`jku` never establish new trust.

**Scenario L — Attacker crafts a JWE with `enc` outside the allowlist.**

The library parser supports that algorithm yet the application never reviewed it.

**Analysis:** Reject per algorithm policy even if the decrypt library can handle it. Never enable an algorithm merely because the runtime supports it.

**Scenario M — Valid signed ID token is wrapped in nested JWE.**

Application sends the ID token to Orders API; RS decrypts and verifies signature cleanly.

**Analysis:** Not an access token. RS must enforce token type/`aud=orders-api`/scope; an ID token with `aud=client_id` is for the OIDC client, not an OAuth access token.

**Scenario N — Claims carry large PII; token exceeds gateway header limit.**

A long JWS JWT wrapped in JWE causes total serialized size to exceed header budgets.

**Analysis:** Use data minimization, opaque tokens, or backend permission lookups; avoid enabling compression unconditionally, cut unnecessary nesting, and check sizes before deployment.

**Scenario O — A JWE built for Orders is sent to Payments API.**

Payments lacks Orders' private decryption key; attacker tries reusing Orders' key ID in the header.

**Analysis:** Reject recipient mismatch. Even if Payments could decrypt via a shared key, it **must still reject** if `aud` does not permit Payments. Never share keys indiscriminately.

**Scenario P — Issuer signs inner JWS, yet another client obtains a token issued for user A.**

Token has valid `sub=user-A`, `aud=orders-api`, and scope, yet caller holds permissions for a different object.

**Analysis:** JOSE ensures only cryptographic claims; RS still needs authorization over the order/tenant and context. Token theft can still happen even when signer and encryption keys remain secure.

**Scenario Q — Gateway verifies EtS outer signature; backend skips checks assuming "gateway authenticated it."**

Backend receives plaintext after an intermediate decryption component without authenticated delegation proof and trusts caller-injectable `X-User-Id`.

**Analysis:** Gateway-to-backend trust must authenticate and bind principal/claims, e.g., via mTLS/signed internal assertions or end-to-end verification. Never trust client-supplied headers.

**Scenario R — JWE decrypts then decompresses unbounded data.**

An attacker builds an encrypted compressed payload with extreme compression ratio to exhaust RAM.

**Analysis:** Cap input/decompressed sizes, restrict supported `zip`, nesting depth, and resource budgets; reject arbitrary inner types.

**Scenario S — Shared HS256 secret across RSs.**

A verifier holds the shared MAC secret and can forge signatures/MACs identical to the issuer.

**Analysis:** There is no public-only verifier with HS256. Consider asymmetric JWS when multiple trust domains exist and signing must stay exclusively at AS.

**Scenario T — User logs out and AS revokes refresh token, yet access JWE remains unexpired.**

RS verifies/decrypts access token offline without checking revocation state.

**Analysis:** Nested tokens do not learn about logout automatically. Use short TTLs, denylists/introspection/session versions, or another policy for concrete revocation guarantees.

**Scenario U — Outer JWT has `cty=JWT`, yet content lacks a valid inner JOSE object.**

Attacker supplies a matching header with random payload or hundreds of nested encryption layers.

**Analysis:** Header is not structural proof; parser must check nesting/profile/size and reject malformed formats.

**Scenario V — An auditor needs a signature directly over decrypted claims.**

The auditor can decrypt the JWE, yet the outer EtS signature covers only the serialized ciphertext with no signed plaintext artifact.

**Analysis:** Consider StE or an audit-designed plaintext attestation mechanism. Do not take an outer ciphertext signature and claim it directly signs JSON claims.

## 24. Do Not Confuse Nested JWT Ordering with Primitive-Level "Encrypt-Then-MAC"

In cryptography literature, **Encrypt-then-MAC (EtM)** refers to **composing symmetric encryption and a Message Authentication Code**: encrypt plaintext first, then MAC the ciphertext in a provably secure construction. That differs from **"Does JWS sit inside JWE, or JWE inside JWS?"** at the JOSE application-object layer.

### 24.1. Why Are These Two Different Problems?

| Question | AE Primitive Layer | JOSE Token Layer |
| --- | --- | --- |
| Need ciphertext confidentiality and integrity? | Use proper AEAD/EtM construction | JWE `enc` uses an authenticated content-encryption scheme |
| Need proof AS issued claims? | MAC/shared-key auth or digital signature per trust model | JWS verified with trusted issuer signing key |
| What is the sign/encrypt order? | Primitive encrypt/MAC order per security proof | StE JWE(JWS) or EtS JWS(JWE) |
| Who can verify signature before decrypt? | Depends on key sharing | EtS has outer JWS; StE encrypts inner JWS |

**Never conclude:** "Encrypt-then-MAC is best, so every JWT must be Encrypt-then-Sign." They solve different problems. JWE with AES-GCM **already** uses authenticated encryption to protect ciphertext. You are deciding **where to place the JWS issuer signature** in a nested token.

### 24.2. Never Hand-Assemble AES-CBC and Arbitrary Signatures

A custom design encrypting with AES-CBC and signing select JSON fields while omitting IV/algorithm/version from authenticated data invites **malleability, padding oracles, or cross-protocol confusion**. Use a **JOSE library and approved algorithms** rather than inventing a custom token format simply from understanding both orders.

### 24.3. Do Not Rely on an Outer Signature to Fix GCM Nonce Reuse

If an inner JWE uses AES-GCM and reuses **(key, IV/nonce)**, confidentiality/integrity can break catastrophically. An EtS outer signature can help RS reject ciphertexts lacking AS signatures, yet **cannot make AES-GCM nonce reuse safe** or restore leaked plaintext confidentiality. Key/nonce lifecycle remains an independent requirement.

## 25. Workflow for Choosing the Right Design

Instead of defaulting to "just sign then encrypt," start from **the threat model and each party's permissions**:

~~~mermaid
flowchart TD
    A["Who does the token serve?\nAS, client, RS, and gateway"] --> B{"Must claims be hidden from\nclient/intermediate hops?"}
    B -->|No| C["Signed JWT JWS + TLS\nor opaque token"]
    B -->|Yes| D{"Must a party without decryption\nverify issuer signature first?"}
    D -->|No| E["Prefer StE:\nJWE(JWS(claims))"]
    D -->|Yes| F["Consider EtS:\nJWS(JWE(claims)) with dedicated profile"]
    C --> G["Check audience, type,\nexpiry, scope, authorization"]
    E --> G
    F --> G
    G --> H{"Token theft, revocation,\nlarge headers, key custody?"}
    H --> I["TTL/revocation, TLS,\nsender binding, KMS, logging, tests"]
~~~

### 25.1. When Signed Claims Are Needed Without Hiding Content

A **JWS signed JWT** is the simpler solution. Do not add JWE just because "more crypto feels safer." Minimize claims, enforce HTTPS, and write strict validators.

### 25.2. When Claims Must Be Hidden from Client Without Distributing Private Keys Across Many RSs

Consider **opaque tokens + introspection**, BFF/central token exchange, or a **trusted gateway** with clear decryption/authorization boundaries. Switching token format can be a better architectural choice than nested JWTs.

### 25.3. When Choosing StE

- Inner JWS must carry the issuer signature and exact token type.
- Outer JWE must be encrypted for the **right recipient**, preserving AEAD tag protection.
- RS must **decrypt then verify inner JWS** before trusting claims.
- Mitigate decrypt oracles/DoS and never leak plaintext on signature failure.
- Bind all key IDs, profiles, algorithms, and token authorizations.

### 25.4. When Choosing EtS

- Inner JWE holds claims encrypted for the exact recipient.
- Outer JWS signs the **serialization of the inner JWE**, not bare plaintext.
- RS/gateway verifies the outer issuer signature **before decrypting**.
- RS must still decrypt inner JWE, check the tag, and validate claims/authorization.
- Never accept standalone inner JWE as an issuer-authenticated access token.
- Maintain clear application profiles and compatibility tests; never assume every framework supports RFC 9068 this way.

### 25.5. Across Multiple Tenants/Resources

Prefer access tokens with clear audience/resource scope rather than sharing recipient private keys broadly. When a token needs multiple recipients, evaluate **JWE JSON Serialization** or issue per-resource/per-recipient tokens; never assume a single-recipient Compact JWE serves multiple recipients. Do not reuse the same token across multiple APIs when `aud` does not match.

## 26. StE and EtS Security Test Matrix

| Test Case | Expected Behavior |
| --- | --- |
| StE issued with valid JWS signing key and JWE recipient key | RS decrypts/verifies, then evaluates claims |
| StE inner JWS signature valid, outer JWE bad tag | Reject |
| StE outer JWE decrypts cleanly, inner JWS bad signature | Reject |
| StE outer JWE decrypts cleanly, inner JWS signed by attacker key | Reject issuer trust |
| StE outer JWE decrypts cleanly, inner JWS unsigned (`none`) | Reject |
| StE outer JWE contains non-JWS inner object | Reject nesting/profile |
| StE inner JWS missing `typ=at+jwt` when profile requires it | Reject |
| StE inner JWS signed with retired key during normal overlap | Accept only if policy still trusts and token is valid |
| StE inner JWS signed with compromised distrusted key | Reject even if token is before `exp` |
| StE JWE encrypted for a key other than Orders | Orders rejects recipient mismatch |
| StE JWE has modified `kid`, `alg`, or `enc` | No bypass; crypto/policy rejects |
| StE JWE wrong `cty` when profile requires JWT | Reject |
| StE JWE RSA-OAEP decryption error | Leak no oracle details or plaintext |
| StE JWE GCM tag error | Reject; do not parse inner JSON |
| EtS outer JWS signature valid and inner JWE decrypt valid | Proceed to claims/authorization |
| EtS outer JWS bad signature | Reject **before decrypting** |
| EtS outer JWS signed by untrusted issuer | Reject |
| EtS outer JWS payload has one byte of inner JWE altered | Signature verification fails |
| EtS outer JWS wrong/missing `cty` per profile | Reject |
| EtS outer JWS `alg` outside allowlist | Reject |
| EtS inner JWE wrong encryption key | Reject after outer signature |
| EtS inner JWE bad GCM tag while outer signature valid | Reject |
| EtS inner JWE stripped from outer JWS and sent standalone | Reject as access token under EtS profile |
| EtS outer signature valid, plaintext claims wrong `iss` | Reject |
| EtS outer signature valid, plaintext claims past `exp` | Reject |
| EtS outer signature valid, claims wrong `aud` | Reject |
| StE/EtS valid crypto, missing `scope` | Deny resource action |
| StE/EtS valid crypto, valid `scope`, wrong tenant | Deny object authorization |
| StE/EtS wrapping ID token sent to Orders API | Reject token type/audience |
| StE/EtS wrapping JWT client assertion instead of access token | Reject token purpose |
| StE/EtS wrapping DPoP proof as access token | Reject proof/token confusion |
| JWT `alg=none` appears in layer requiring signature | Reject |
| RSA signing public key misused as HS256 secret | Disallow key/alg confusion |
| JWT `jku` points to attacker-hosted JWKS | Never fetch untrusted URL; reject |
| `kid` collision between signing issuers A and B | Never pick key from wrong trust domain |
| `kid` collision between JWS signing and JWE recipient | Never mix key roles |
| AS signing S1→S2 while RS has not prefetched S2 | Deployment test catches before cutover |
| RS accepts S1-signed token during valid overlap | Accept only per trust policy and `exp` |
| RS receives S1-signed token after emergency distrust | Reject on all nodes |
| RS rotates decryption E1→E2 while old E1 JWEs remain unexpired | Decrypt-only overlap works |
| E1 private key deleted before old ciphertexts expire | Lifecycle test fails |
| HMAC secret leaked yet still trusted by verifiers | Threat/incident review fails |
| AES-GCM IV reused with same key | Crypto/security test fails |
| JWE `zip` decompresses to huge payload | Bounded size and rejected |
| Nested payload constructs 20 layers of JWE/JWS | Reject exceeding allowed depth |
| Token exceeds max HTTP header size | Load/deployment test fails; redesign required |
| KMS unavailable at decrypt step | Fail closed; never allow |
| JWKS unavailable for unknown signing key | Fail closed; never skip signature |
| Opaque token sent to nested-JWT-only endpoint | Reject format/profile; no arbitrary fallback |
| Valid signed/encrypted JWT token revoked | Reject per revocation policy/SLA |
| Bearer JWE copied and replayed before expiry | Test confirms need for sender constraint/revocation when risk high |
| DPoP-bound AT missing proof or wrong `ath` | Reject |
| mTLS-bound AT missing matching cert | Reject |
| Gateway verifies outer EtS while RS skips authorization | Integration test **must fail** |
| Plaintext inner claims appear in gateway logs despite no gateway decrypt | Privacy test fails |
| Tokens/private keys appear in application logs | Security review fails |
| Unencrypted HTTP carries outer JWE Bearer | Security transport policy rejects |
| 401 vs 403/503 returned without leaking internals | Error contract intact; access denied |

### 26.1. Unit Tests for the JOSE Layer

Generate **test-only keys** in isolation. Test:

1. Issue StE/EtS from a test key registry and verify exact outer serialization.
2. Verify/decrypt in required order and assert expected claims.
3. Try wrong recipient key, wrong issuer key, tampered ciphertext/tag, tampered signature.
4. Try missing/incorrect `cty`, `typ`, `alg`, `enc`, `kid`.
5. Try unknown `jku`, malformed inner object, excessive nesting depth, huge payload.

**Never use production private keys in unit test fixtures**, and never log raw tokens/keys on assertion failures.

### 26.2. AS/RS Integration Tests

1. AS issues token only after validating grant/client/scope/audience.
2. RS accepts only exact outer JOSE format; decrypts/verifies all layers.
3. RS enforces claims/time/token type and order/tenant permissions.
4. Rotate issuer signing key and recipient encryption key **independently**.
5. Simulate JWKS/KMS outages and verify fail-closed behavior.
6. Simulate token theft/replay and revocation.
7. Verify gateways/brokers/tracing never leak inner claims/private keys.

### 26.3. Re-Run Negative Tests After Every Library Upgrade

JOSE parsers can change behavior across versions, especially around `typ`/`cty`, supported algorithms, key selection, and JSON serialization. When upgrading Nimbus/Spring, test **both valid tokens and intentionally corrupted tokens**. Never check only "login still works."

### 26.4. Concurrency/Scale Tests

Test multiple RS nodes and KMS versions concurrently:

- Load K1/K2 signing public keys, E1/E2 recipient private keys;
- Staggered JWKS cache refresh, KMS failover;
- Unknown `kid` floods triggering refresh storms;
- Large tokens/headers across CDN, proxy, service mesh;
- Revocation propagation lag and stale authorization caches.

**The metric to measure is whether requests are authorized accurately after all layers and business policies complete**, not merely decryption success rate.

## 27. Production Checklist: Sign-Then-Encrypt and Encrypt-Then-Sign

1. **Map trust boundaries:** Who is issuer, who is recipient, which clients/gateways may see claims, and which services may sign/decrypt?
2. **Choose profile deliberately:** Absent special requirements, nested JWTs needing both properties typically prefer **JWE(JWS(claims))** per RFC 7519; never flip order arbitrarily.
3. **Define outer/inner formats:** StE outer JWE + inner JWS; EtS outer JWS + inner JWE; bound nesting depth.
4. **Enforce `typ`/`cty`:** Classify nested JWTs clearly; access tokens, ID tokens, assertions, and DPoP proofs are not interchangeable.
5. **Independent algorithm allowlists:** JWS `alg`, JWE `alg`, and `enc` match profile, key types, and lengths; never accept `none` for signed access tokens.
6. **Never trust token-supplied key sources:** Issuer public keys come from trusted JWKS/registry; recipient private keys from authorized KMS/keystore; no arbitrary `jku`/`x5u`.
7. **Separate signing and decryption keys:** AS private signer never moves to RS; RS private decrypt key never goes to OAuth clients/gateways arbitrarily.
8. **StE enforces both layers:** Decrypt outer JWE, verify tag; then verify inner JWS with AS public key and validate claims.
9. **EtS enforces both layers:** Verify outer JWS first, then decrypt inner JWE, check tag, and validate claims.
10. **Reject layers stripped from their envelope:** EtS inner JWE lacks issuer signature on its own; StE inner JWS works only where profile/audience allow.
11. **Exact JWS Signing Input:** Use a JOSE library; never hand-sign plaintext or just the ciphertext segment and call it JWS Compact.
12. **Proper JWE AEAD:** Unique nonce/IV per key, verified tag, AAD/protected header integrity, valid key management.
13. **Never hand-roll JWE crypto:** Use a maintained library and review algorithms/`crit`/`zip`/key selection and security advisories.
14. **Minimize token claims:** Never embed passwords, raw client secrets, private keys, or recovery codes; consider opaque tokens or backend lookups for PII.
15. **Exact issuer/recipient binding:** Right RS public encryption key; right AS public verification key; verify issuer claim matches actual trusted signer.
16. **Complete resource authorization:** `iss`, `aud`, `exp`, `nbf`, `scope`, principal/client identity, tenant, row-level ownership, and business policy.
17. **Enforce max lifetime:** Prevent an attacker with a compromised key from minting infinite-`exp` JWTs; validator enforces upper bounds per issuer profile.
18. **Protect Bearer tokens over TLS:** Claim encryption does not prevent copying/replaying outer credentials; keep tokens out of URLs/logs.
19. **Separate refresh token policy:** Secure storage, rotation, reuse detection, family/consent/grant revocation; never use refresh tokens at RS.
20. **Sender constraints when needed:** DPoP/mTLS binding and replay checks per RFC; nested JWE does not replace proof.
21. **Clear revocation SLA:** Offline JWTs do not auto-revoke; use TTL/denylist/introspection/version and fail-closed policy when required.
22. **Signing-key rotation:** Prepublish S2, switch new signings, keep S1 verify-only for full horizon, emergency-distrust on compromise.
23. **Recipient encryption-key rotation:** Encrypt new tokens with E2, retain E1 decrypt-only for active horizon, address past data if E1 leaks.
24. **Gateways never self-authorize:** Verifying outer EtS filters forged ciphertexts, yet RS must still decrypt/validate permissions.
25. **Resource limits:** Max token/header/claims size, nesting depth, decompressed bytes, cryptographic operation budgets, and rate limits.
26. **Control crypto errors:** Bad signature/tag/issuer/profile must deny; never expose private key internals or plaintext in exceptions.
27. **Never fail open for availability:** JWKS/KMS/revocation failures must not accept tokens; return `503` if appropriate per API contract.
28. **Privacy/observability:** Never log raw access tokens, refresh tokens, inner JWS/JWE plaintexts, private JWKs, full DPoP proofs, or user PII.
29. **Versioned deployment profiles:** When changing serialization/order, roll out producer and consumers deliberately without uncontrolled fallbacks.
30. **Test both happy paths and attack paths:** Wrong recipient, wrong signer, tag tampering, outer stripping, token substitution, JWT expiry, key compromise, and replay.
31. **Prove compatibility:** Verify actual Spring/Nimbus versions parse/validate the exact nested token; do not rely on default JWT decoders for encrypted tokens.
32. **Re-evaluate if over-engineered:** A plain signed JWT or opaque token + introspection may meet the goal with fewer keys and risks.

## 28. Self-Check Questions

**Q1.** In `JWE(JWS(claims))`, when RS receives a token, which step runs first?

**Answer:** Validate outer JWE profile, **decrypt and verify the AEAD tag** using the right recipient key, then **verify the inner JWS** using the trusted issuer signing public key. Follow with claims/authorization checks.

**Q2.** In `JWS(JWE(claims))`, why can RS verify the issuer signature before decrypting?

**Answer:** The issuer signature is the **outer layer**, signing the serialized inner JWE. An RS/gateway with the issuer public key can verify the outer JWS without needing the recipient private decryption key. Yet it cannot yet verify permissions inside encrypted claims.

**Q3.** With StE, the OAuth client cannot read claims. Does that mean the client cannot use the token either?

**Answer:** No. If the token remains **Bearer**, a client or attacker holding the outer JWE can present it to RS without decrypting. Confidentiality and possession/replay are separate properties.

**Q4.** With EtS, a gateway verifies the outer signature successfully. Can the user be assumed to hold `scope=orders.write`?

**Answer:** No. The gateway knows only that an AS key signed the serialized ciphertext. RS must still decrypt, validate `iss/aud/exp/scope`, status, and business authorization.

**Q5.** Why is sign-then-encrypt generally preferred by RFC 7519?

**Answer:** It keeps the JWS signature **over the plaintext claims themselves** inside the encryption layer; an authorized decryptor can verify the signed JWT while the outer layer hides claims and signature from unauthorized parties. Nonetheless, specific application requirements can make EtS appropriate.

**Q6.** StE outer JWE decrypts cleanly, while inner JWS was self-signed by an attacker. Is it valid?

**Answer:** **No.** Public-key encryption does not authenticate the issuer. RS must reject because the inner signature does not match a trusted AS signing key.

**Q7.** EtS outer JWS signature is valid, yet inner JWE decryption fails the tag check. Is it valid?

**Answer:** **No.** Both outer provenance and inner decryption/integrity are mandatory. Never fall back to reading unauthenticated plaintext.

**Q8.** If AS signs claims then encrypts with Payments RS's public key, can Orders RS use that token?

**Answer:** No if Orders is not the recipient / lacks an allowed decryption key; and even if Orders could decrypt via shared keys, `aud`/resource authorization must still block tokens meant for Payments.

**Q9.** What roles do `alg=RSA-OAEP-256` and `enc=A256GCM` play in JWE?

**Answer:** `RSA-OAEP-256` manages/wraps the **CEK**, and `A256GCM` encrypts and authenticates the payload with the CEK. They are **not** JWS signing algorithms.

**Q10.** The signing key is compromised while the encryption private key remains safe. What actions are needed?

**Answer:** Emergency-distrust the signing key on verifiers, revoke signing capability, rotate the key, and assess forged tokens. Rotating only the recipient encryption key cannot restore issuer authenticity.

**Q11.** The recipient private decryption key leaks while the AS signing key stays safe. What is the main risk?

**Answer:** **Confidentiality** of JWEs encrypted under that key, including previously captured copies. The attacker cannot forge AS signatures without the signing key, though token theft/replay and data exposure still demand response.

**Q12.** Why does a nested JWT not replace token revocation?

**Answer:** Signatures and ciphertexts are static artifacts from issuance; if the AS revokes a grant later, an offline RS receives no automatic signal. You need status lookups/events/denylists or short token lifetimes matching the guarantee.

**Q13.** A third party wants proof AS signed the ciphertext without learning claims. Which design is more convenient?

**Answer:** EtS has an outer JWS, allowing a party with the trusted AS public key to verify the signature over the inner JWE serialization without decrypting. **That does not mean** that party is authorized to grant API permissions.

**Q14.** Why can't you read just the outer `kid` to find the key for both signing and encryption?

**Answer:** StE outer `kid` typically identifies the recipient **encryption** key, whereas inner JWS carries the issuer signing `kid`. In EtS, outer is signing `kid` and inner is encryption `kid`. Key roles and trust registries are distinct.

**Q15.** Does a Spring Resource Server configured with just `issuer-uri` and a signed JWT decoder automatically accept encrypted nested JWTs?

**Answer:** Do not assume so. Verify library support and configure the JOSE decrypt/verify layer explicitly before integrating Spring Security policies.

## 29. References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): Nested JWT, security considerations; **Section 11.2** on signing and encryption order.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS Compact, signing input, protected headers, and signature verification.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWE Compact, `alg`, `enc`, CEK, IV/tag, protected header, and recipient key.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS, `kid`, `use`, `key_ops`, and key trust.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): Approved JOSE algorithm identifiers, RSA-OAEP, AES-GCM, and signature algorithms.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): Explicit typing, allowed algorithms, key confusion, cross-JWT substitution.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): Access-token `typ`/issuer/audience/expiry/scope and resource server validation.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS/RS/client roles, access/refresh token lifecycle, and grants.
- [RFC 8414 — Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): Trusted issuer discovery, JWKS URI metadata.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): Resource/audience-specific token issuance.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): Revoking refresh/access tokens; distinct impact from key rotation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): Active token check, RS caller authentication, caching, and privacy.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credentials and transport; encryption does not prevent credential replay.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): Token theft, refresh-token protections, sender constraints.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof, `ath`, and sender binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705): Certificate-bound access tokens and client authentication.
- [NIST SP 800-38D — GCM and GMAC](https://csrc.nist.gov/pubs/sp/800/38/d/final): AES-GCM IV uniqueness and authenticated encryption.
- [NIST SP 800-57 Part 1 Rev. 5 — Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): Key purposes, cryptoperiod, custody, rotation, and compromise response.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): Signed/encrypted ID tokens, issuer/audience/`nonce` validation.
- [Nimbus JOSE + JWT](https://connect2id.com/products/nimbus-jose-jwt): JOSE/JWS/JWE Java library and documentation.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): Signed JWT resource server configuration, issuer/JWKS, validators.
- [Spring Security — OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): Introspection alternative for opaque/reference tokens.
- [OWASP JWT for Java Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html): JWT hardening, token storage, and security pitfalls.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): Encryption, key custody, rotation, and implementation hygiene.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): JWT validity does not replace resource ownership checks.

**Key takeaway:** **Sign then encrypt** yields **JWE(JWS(claims))**: the issuer **signs the claims themselves** first and then encrypts the whole signed JWT for the recipient; RS **decrypts outer JWE, verifies inner JWS**, and then checks permissions. **Encrypt then sign** yields **JWS(JWE(claims))**: the issuer **encrypts claims** and signs the serialized ciphertext; RS **verifies outer JWS, decrypts inner JWE**, and then checks permissions. The two orders differ in **who sees the signature, who can verify before decrypting, and whether the signature binds plaintext or ciphertext**. For nested JWTs needing both goals, RFC 7519 normally prefers **sign-then-encrypt** unless application requirements dictate otherwise. Whichever direction you choose, a token is accepted only when **every cryptographic layer, issuer, audience, token type, expiry, scope, tenant, revocation, and business authorization check** succeeds; JWE does not replace TLS, does not prevent Bearer replay, and does not replace key-management policy.
