# Validating Signature and Encryption Ordering

An API receives an **encrypted** JWT string. After decrypting the payload, the API sees `sub=user-123`, `scope=payments.approve`, and an unexpired `exp`, then immediately grants permission. The flaw here is equating **successful decryption** with **confirming a trusted authorization server issued the token**. When a resource server uses **JWE with a public encryption key**, any party knowing that public key can craft a cryptographically valid JWE; simply because JWE decrypts and its authentication tag passes **does not prove who issued the token**. If the token profile requires a signed JWT inside, the server must also verify the **inner JWS signature**.

The reverse failure also happens: a system receives a **JWS wrapping an inner JWE**, verifies the JWS, and **reads access permissions from the protected header** without decrypting, or decrypts without checking the inner JWT's purpose/audience. Signatures and encryption protect **different boundaries**; **validation order depends on the wire protection nesting order and the token contract**.

This lesson belongs to the **Token encryption** chapter of module `SECURITY_TOKEN_SECURITY_FUNDAMENTALS`. The focus is identifying and validating **sign-then-encrypt** and **encrypt-then-sign**, **nested JWT/JWS/JWE** structures, signing/decryption key management, preventing token confusion, OAuth 2.0/OIDC token protection, Java/Nimbus JOSE test cases, and resource server deployment workflows. The broader context covers **JWTs, opaque tokens, access tokens, refresh tokens, ID tokens**, claims, scope, audience, lifetimes, storage, revocation, and replay prevention.

> **Principle:** Never grant access from any payload until you have validated **every cryptographic protection layer required by the profile**, verified **key provenance**, **token purpose**, **issuer/audience**, **timestamps**, **scope/permissions**, and **revocation status**.

## 1. Defining Two Objectives: Authenticity and Confidentiality

Tokens may require different security properties:

| Objective | Typical Mechanism | Guarantees | Does Not Guarantee Alone |
|---|---|---|---|
| **Integrity and issuer authentication** | Asymmetric JWS signature or MAC within an appropriate trust domain. | Signed content was not modified; signature matches a key the verifier **trusts**. | Hiding payload, matching audience, action permissions, anti-replay. |
| **Confidentiality** | JWE with approved encryption algorithms. | Parties without the decryption key cannot read plaintext. | That a trusted issuer authored the token if anyone can encrypt with a public key. |
| **Authenticated encryption integrity** | JWE AEAD such as `A256GCM`. | Detects modification of ciphertext/protected AAD under valid key and nonce. | Issuer identity independent of recipient/public-key encryption. |
| **Token authorization** | `iss`, `aud`, `scope`, type, `exp`, ownership/tenant policy. | Token fits the request context. | Integrity if cryptographic checks are skipped. |
| **Revocation/replay control** | Grant status, denylist, introspection, DPoP/mTLS, TTL. | Limits continued use or stolen copies by design. | Automatically derived from JWS/JWE without extra policy. |

**JWS does not encrypt**: a JWS Compact payload is readable via Base64URL decoding. **JWE is not automatically an AS signature**: JWE authenticates contents via encryption mechanics, yet may fail to authenticate the **issuer** if encryption uses a recipient or public key.

If a system needs only to keep a JWT confidential without JWS-based issuer authentication, a **valid JWE-only profile** may be explicitly defined, especially when sender and receiver share a different trust boundary. However, **never assume JWE-only is a valid OAuth access token**; adhere to the exact token profile and origin-authentication mechanism.

## 2. JWS, JWE, JWT, and Opaque Tokens

**JWS (RFC 7515)** represents signed or MACed data; **JWE (RFC 7516)** represents encrypted data; **JWT (RFC 7519)** represents a claims set protected with JOSE per profile.

| Format | Typical Compact Serialization | What Is Externally Visible? |
|---|---|---|
| **JWS Compact** | 3 segments: `protected.payload.signature` | Base64URL header and payload; signature in segment 3. |
| **JWE Compact** | 5 segments: `protected.encrypted_key.iv.ciphertext.tag` | Encryption header, key/IV/ciphertext/tag; plaintext hidden. |
| **Nested JWT sign → encrypt** | **Outer 5-segment JWE**; plaintext after decryption is **inner 3-segment JWS**. | Externally shows mainly JWE header, hiding JWS claims. |
| **Nested JWT encrypt → sign** | **Outer 3-segment JWS**; JWS payload holds **inner JWE**. | Externally shows JWS header and signed serialized JWE. |
| **Opaque access token** | String not necessarily following JWS/JWE. | RS typically introspects/checks state with AS; never infer format from dots. |

**Segment count is only a structural hint, not proof of validity.** Forged tokens can intentionally carry three or five segments. Parse strictly, verify algorithms/keys, and enforce the exact profile.

### Commonly Confused Key Names

- **Signing key:** AS/OP uses its private key to create JWS; RP/RS holds a trusted public key to verify.
- **Encryption key:** recipient holds the decryption private key (or symmetric secret); issuer holds the encryption public key (or secret).
- **JWE key management algorithm `alg`:** how the content-encryption key is established/wrapped, e.g., `RSA-OAEP-256`.
- **JWE content encryption algorithm `enc`:** e.g., `A256GCM`.
- **JWS `alg`:** signature/MAC algorithm, e.g., `RS256`.

**JWE `alg` is not JWS `alg`.** Never use the same enum/allowlist to govern both.

## 3. "Sign Then Encrypt" (Sign-Then-Encrypt): The Common Pattern

Token creation order:

1. Issuer builds valid JWT claims for a token profile.
2. Issuer **signs** claims into an **inner JWS Compact** using its signing key.
3. Issuer **encrypts that entire JWS string** into an **outer JWE Compact** using the recipient's key/algorithms.
4. Client forwards the outer JWE to the receiver, typically over HTTPS.

```text
claims JSON
    |
    v
JWS.sign(issuer_private_signing_key)
    |
    v
inner JWS Compact: H1.P1.S1
    |
    v
JWE.encrypt(recipient_encryption_key, plaintext=H1.P1.S1)
    |
    v
outer JWE Compact: H2.EK.IV.CIPHERTEXT.TAG
```

The **recipient validation** order reverses the wrapping:

1. Parse **outer JWE** per allowed structure and policy.
2. Select a **trusted recipient decryption key**; reject out-of-contract algorithms/extensions.
3. **Decrypt and verify the JWE authenticated-encryption tag** (never expose plaintext to business logic if integrity fails).
4. Verify plaintext matches the **inner JWS** shape expected by the profile.
5. Select trusted **issuer signing public key** from configuration/JWKS and **verify JWS signature**.
6. Once verified, check **typ/token purpose, iss, aud, exp, nbf, iat, scope**, and required claims.
7. Check subject, client, tenant, object ownership, and revocation per policy.
8. Only then construct an authenticated principal and allow the operation.

```mermaid
sequenceDiagram
    autonumber
    participant AS as Authorization Server
    participant CLIENT as OAuth Client
    participant RS as Resource Server
    participant KEYS as Trusted key stores/JWKS
    AS->>AS: Claims -> JWS signed with issuer private key
    AS->>AS: Encrypt inner JWS into outer JWE for RS
    AS-->>CLIENT: Nested JWT outer JWE
    CLIENT->>RS: Authorization: Bearer outer JWE
    RS->>KEYS: Resolve recipient decrypt key per policy
    RS->>RS: Parse JWE, decrypt and verify AEAD tag
    RS->>KEYS: Resolve trusted issuer verify key
    RS->>RS: Parse inner JWS, verify signature
    RS->>RS: Check typ/iss/aud/exp/scope/revocation
    RS-->>CLIENT: Response per authorization
```

This is the **widely recommended pattern for nested JWTs**, matching RFC 7519 §11.2 on **sign then encrypt** when both signatures and encryption are needed. Still, individual token profiles **may specify a different layout**; never accept extra layouts solely because a library can parse them.

## 4. Why Must the Recipient Decrypt First Before Verifying the Inner Signature?

Because **the inner JWS is encrypted inside ciphertext**, the recipient lacks the JWS bytes to verify the signature yet. Proper processing:

```text
Outer JWE (5 segments)
      |
      |  Resolve recipient key + allowed JWE alg/enc
      v
Decrypt and CHECK authentication tag
      |
      v
Plaintext = inner JWS (3 segments)
      |
      |  Resolve issuer signing public key + allowed JWS alg
      v
Verify inner JWS signature
      |
      v
Validate JWT claims + API authorization
```

**Do not**:

- Base64URL-decode the ciphertext segment standalone and treat it as JSON claims.
- Trust "inferred" claims from the JWE protected header or query parameters.
- Decrypt and authorize immediately while **skipping the inner JWS**.
- Treat `JWS.parse()` succeeding as proof of a valid signature.
- Trust `kid` inside the JWE to locate the issuer's signing key — **outer JWE `kid` normally identifies the decryption key**.
- Write plaintext/tokens into logs to debug decryption failures.

Recipient encryption and issuer signing can use **two completely separate key sets and trust domains**.

## 5. Structure of Outer JWE and Inner JWS

Example **outer JWE protected header** using RSA key transport and AES-GCM:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "rs-decrypt-2026-11",
  "cty": "JWT"
}
```

Example **inner JWS protected header**:

```json
{
  "alg": "RS256",
  "kid": "issuer-sign-2026-11",
  "typ": "at+jwt"
}
```

Example **inner JWT payload** after verification:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "iat": 1795410000,
  "nbf": 1795410000,
  "exp": 1795410900,
  "jti": "access-reference-123"
}
```

These are **illustrative fixtures**, not real tokens or keys.

### Meaning of Each Field

| Field | Location | Safe Interpretation |
|---|---|---|
| Outer `alg=RSA-OAEP-256` | JWE header | Key-management/wrapping algorithm for recipient's decryption key. |
| Outer `enc=A256GCM` | JWE header | Content encryption algorithm with authentication tag. |
| Outer `kid=rs-decrypt…` | JWE header | Hint to select **recipient private decryption key** in trusted key store. |
| Outer `cty=JWT` | JWE header | Profile hint indicating plaintext is a **nested JWT**; a label that must be enforced. |
| Inner `alg=RS256` | JWS header | Issuer signature algorithm permitted by verifier. |
| Inner `kid=issuer-sign…` | JWS header | Hint to select trusted **issuer public verification key**. |
| Inner `typ=at+jwt` | JWS header | Explicit typing for access JWTs per profile when applicable. |
| Inner `iss` | JWT claims | Actual issuer that must match trusted issuer config. |
| Inner `aud` | JWT claims | Orders API must appear as the valid audience. |

**`cty=JWT` does not prove by itself that plaintext is a valid JWT**, nor that the signature holds. After decrypting, parse and verify the inner layer per policy.

## 6. JWE Compact: Five Segments and the Authentication Tag

JWE Compact Serialization has the form:

```text
BASE64URL(UTF8(protected_header))
.
BASE64URL(encrypted_key)
.
BASE64URL(iv)
.
BASE64URL(ciphertext)
.
BASE64URL(authentication_tag)
```

With AEAD JWE (like `A256GCM`), the protected header serves as **Additional Authenticated Data (AAD)** per JWE rules, so modifying protected values invalidates the authentication tag.

**Important:** Before decryption/tag verification completes, the protected header remains **caller-controlled input** guiding parser path selection. Use it only to check against allowlists and pick **keys inside the recipient's trust store**; never treat `alg`, `kid`, or `cty` as self-verifying authority.

### With `RSA-OAEP-256 + A256GCM`

- Content is symmetrically encrypted via CEK and AES-GCM.
- The CEK is encrypted/wrapped for the **recipient's RSA public key** per the specified algorithm.
- Recipient uses its private decryption key to unwrap the CEK, then AES-GCM verifies the tag and decrypts.
- The issuer signing key **does not participate in RSA-OAEP decryption**; it verifies the **inner JWS** afterward.

Do not confuse `alg=RSA-OAEP-256` with `alg=RS256`: they belong to two different families of cryptographic operations.

## 7. Why Do Valid JWE Decryption + Tag Not Prove the Issuer?

Suppose Orders API publishes its RSA **public encryption key** in metadata so AS can send encrypted JWTs. Public keys are not secret; another party can use that public key to build a ciphertext validly encrypted for Orders API.

If the API executes:

```text
JWE.decrypt(...); // Authentication tag valid
claims = parseJSON(plaintext);
if (claims.scope == "orders.approve") {
    allow();
}
```

then anyone crafting a JWE with the public encryption key can insert forged claims, unless an **additional issuer authenticity mechanism** required by the token profile is enforced by the RS.

### Proper Defenses for Sign → Encrypt Nested JWTs

- Require plaintext to be a valid **signed JWS JWT** per profile.
- Verify the inner JWS with a public signing key **belonging to the trusted issuer**, never a key declared by the JWE payload/header.
- Reject `alg=none`, algorithm confusion, and key injection.
- Validate issuer/audience/token type/scope/timestamps/revocation.

**Never claim all JWE-only tokens are invalid.** If a system relies on another authenticated origin mechanism, or uses symmetric authenticated encryption within a defined trust boundary whose profile permits JWE-only, requirements differ. The point is **never inferring origin merely from decrypting with a recipient private key under public-key encryption**.

## 8. "Encrypt Then Sign" (Encrypt-Then-Sign): The Reverse Structure

Another profile may mandate:

1. Construct claims/token payload to encrypt.
2. Encrypt into an **inner JWE** for the recipient.
3. Sign the **JWE string** with the issuer signing key, creating an **outer JWS**.
4. Deliver JWS to recipient.

```text
claims JSON
    |
    v
JWE.encrypt(recipient_key)
    |
    v
inner JWE Compact: H2.EK.IV.CIPHERTEXT.TAG
    |
    v
JWS.sign(issuer_private_signing_key, payload=innerJweCompact)
    |
    v
outer JWS Compact: H1.P1.S1
```

At the recipient, **verify the outer JWS before decrypting the inner JWE**:

```mermaid
flowchart TD
    I[Receive outer JWS] --> H[Parse protected header under strict policy]
    H --> K[Resolve issuer verification key from trusted source]
    K --> S{Verify outer JWS signature?}
    S -- No --> DENY[Reject]
    S -- Yes --> N{Payload is required nested JWE?}
    N -- No --> DENY
    N -- Yes --> D[Decrypt inner JWE and validate AEAD tag]
    D --> A{JWE alg/enc/recipient binding valid?}
    A -- No --> DENY
    A -- Yes --> C[Validate claims, type, audience, time, scope]
    C --> O[Apply revocation and object authorization]
```

**Never reverse this order** by trying to decrypt the outer JWS string as a JWE. You must know the **outer profile/serialization** in advance.

### Key Differences from Sign-Then-Encrypt

| Criterion | Sign → Encrypt | Encrypt → Sign |
|---|---|---|
| Outer Compact | 5-segment JWE | 3-segment JWS |
| First crypto operation at recipient | JWE decrypt + AEAD tag | JWS signature verify |
| Second crypto operation | Inner JWS signature verify | Inner JWE decrypt + AEAD tag |
| Who can verify issuer signature before decrypting? | No one, absent an auxiliary mechanism. | Any verifier with issuer public key can verify outer JWS without decryption key. |
| Can issuer/`kid` leak outside ciphertext? | Outer header mainly describes recipient encryption key; inner JWS issuer stays hidden. | Outer JWS header/signature metadata can expose issuer key ID/profile. |
| Suitable for typical nested JWTs? | Usually recommended when both signing and encryption are needed, absent other profiles. | Accept only when the token contract defines it and threat model allows. |

**Do not turn these differences into an absolute claim of "which is unconditionally more secure."** Follow the **exact agreed order between issuer and recipient**, matching JOSE structure and threat model.

## 9. Never Automatically Accept Both Orders

A dangerous pattern is implementing:

```text
try { decryptOuterJweThenVerifyInnerJws(); }
catch { try { verifyOuterJwsThenDecryptInnerJwe(); } }
if (anyPathSucceeds) accept();
```

"Try every format until one passes" introduces:

- **Downgrade**: attacker selects whichever profile omits checks.
- **Type confusion**: ID tokens and access tokens share keys while serving different purposes.
- **Ambiguous validation**: one branch checks `aud`, the other skips it.
- **Algorithm confusion**: one path uses HMAC, another RSA, lacking consistent policy.
- **Resource exhaustion**: repeated decryption/signature trials on oversized forged inputs.

### Policy Should Be Explicit

```text
orders-api:
    accepted_profile: nested JWT sign-then-encrypt
    outer_format: JWE Compact
    outer_alg: RSA-OAEP-256
    outer_enc: A256GCM
    outer_cty: JWT
    inner_format: JWS Compact
    inner_alg: RS256
    inner_typ: at+jwt
    trusted_issuer: https://id.example.test
    expected_audience: orders-api
```

These choices are set by **server config/registration**, **never read from token headers to broaden accepted formats**.

## 10. Validation Must Bind Issuer, Recipient, and Resource

A nested JWT protects two independent relationships:

- **Encryption recipient:** who is allowed to decrypt the ciphertext?
- **Issuer signing:** who issued the trusted token?
- **OAuth audience:** which API/client may use the token?
- **OAuth client/grant:** under which grant and privileges was it issued?

Example:

```text
Signing issuer:     https://id.example.test
JWS signing kid:    issuer-rsa-2026-11
JWE recipient:      orders-api
JWE recipient kid:  orders-decrypt-2026-11
JWT audience:       orders-api
Client ID:          orders-web
Scope:              orders.read
```

**Having the right decryption key does not replace having the right `aud`.** A JWE encrypted for Orders API whose inner JWT says `aud=payments-api` must still be rejected.

Likewise, an inner JWS with a valid issuer signature yet **encrypted for a different recipient** must never be decrypted via a "try-all keys" keyring; each recipient keyring must stay isolated per tenant/trust boundary.

## 11. `cty`, `typ`, and Nested-JWT Typing

Per JWT/JWE profiles:

- `cty=JWT` in the outer JOSE header normally **signals the payload is a nested JWT**, and is required by RFC 7519 when nesting JWTs.
- `typ` provides **explicit typing**, e.g., `at+jwt` in the RFC 9068 JWT access token profile.
- With sign → encrypt, outer JWE `cty=JWT` indicates decrypted payload is a nested JWT; inner JWS may carry `typ=at+jwt` per profile.
- With encrypt → sign, outer JWS may carry `cty=JWT` when payload is a nested JWE JWT; **exact header `typ`/`cty` must match registered profile**.
- `typ`/`cty` headers are cryptographically protected at their respective JOSE layers **once signature/tag verifies**; prior to that, they remain untrusted data.

**A token with `cty=JWT` does not prove plaintext is actually a valid JWS/JWE.** Parse and verify the inner JWT. **A token with `typ=at+jwt` does not prove it is usable at the RS** without checking `iss`, `aud`, `scope`, and authorization.

### Example Confusion Attack

OP issues a validly signed ID token JWT using a public key known to the resource server. An attacker wraps that ID token inside a JWE encrypted for Orders API. If the RS only decrypts and verifies signature while **omitting token-purpose/audience checks**, the ID token could be accepted as an access token.

Prevent this with **layer-appropriate token profile validation**; never treat wrapping an ID token in encryption as converting it into an access token.

## 12. When Can Claims Be Read as Trusted Data?

Implementations often parse headers/claims preliminarily to route keys. Yet **parse ≠ validate**.

| Stage | What Can Data Be Used For? | What Is Forbidden? |
|---|---|---|
| Raw compact token received | Bound size, format, configured route/profile. | Granting access from payload. |
| Parse unauthenticated outer header | Match allowlist, select known recipient key; bound size/charset. | Fetching keys from caller-chosen URLs, altering policy. |
| After decrypt + AEAD tag passes | Parse inner JWS, prepare verification with trusted issuer key. | Trusting inner claims as identity before signature verification. |
| After inner JWS verifies | Read claims to check type/issuer/audience/time. | Accepting invalid claims or revoked tokens. |
| After claims + authorization | Create principal / permit operation. | Emitting raw tokens or private data into logs. |

With encrypt → sign, **outer signature verification** must complete before extracting and decrypting the inner JWE. JOSE type checks and key-source constraints still follow server policy.

## 13. Key Management and Algorithms: Never Mix Signing and Encryption Keys

| Category | Example Algorithm | Key Used | Role |
|---|---|---|---|
| JWS signing | `RS256` | Issuer RSA private key. | Produce signatures. |
| JWS verification | `RS256` | Trusted issuer RSA public key. | Verify signatures. |
| JWE key management | `RSA-OAEP-256` | Recipient RSA public/private key. | Wrap/unwrap content-encryption key. |
| JWE content encryption | `A256GCM` | Content-encryption key. | Encrypt/decrypt + authentication tag. |
| JWS MAC | `HS256` | Shared secret. | Integrity under shared secret. |
| JWE symmetric direct | `dir` with `A256GCM` | Protected symmetric key. | Encrypted content within shared-secret boundary. |

**JWS `kid` and JWE `kid` may have distinct values**, belonging to separate key rings. Never use a private JWE decryption key as a JWS verification key or vice versa.

### Algorithm Allowlist

A contract may permit:

```text
Outer JWE:
  allowed key management alg = RSA-OAEP-256
  allowed content enc = A256GCM

Inner JWS:
  allowed signature alg = RS256
  trusted issuer = https://id.example.test
```

Avoid legacy `RSA1_5` or sub-baseline algorithms, reject `alg=none` on inner JWSs, and never auto-fallback to whatever algorithms a library supports. **Exact rules come from policy and profile.**

## 14. JWE Authenticated Encryption: Never Skip the Integrity Tag

**AES-GCM** protects confidentiality and integrity of ciphertext/AAD when keys/nonces are managed properly. When `tag` or the protected header is modified, decryption must fail.

Implementation hazards:

- Returning plaintext prior to **tag verification** and passing it to business logic.
- Catching tag-failure exceptions and returning JSON claims from prior memory/caches.
- Reusing GCM IV/nonce under the same CEK during unsafe issuance.
- Using "AES/ECB" or unauthenticated CBC outside proper JOSE composition.
- Ignoring `crit` or unsupported JWE headers.
- Trusting `jku`/`x5u` in the outer header and fetching arbitrary keys.
- Returning distinct granular error responses by key/format failure, creating information oracles.

### Error Handling Rules

- **Authentication tag fails:** reject the entire token; never rescue it via inner signature verification.
- **Wrong recipient key:** reject or resolve exact key inside trusted keyring per header/key policy.
- **Unsupported `alg`/`enc`:** reject; no downgrade.
- **Malformed IV/tag lengths:** reject before allocating large resources.
- **Decryption key unavailable:** fail closed; never accept ciphertext as claims.

**Use a reputable JOSE library** instead of hand-wiring AES-GCM/CBC and RSA and calling it JWE.

## 15. Preventing Encryption Oracles, Key Confusion, and Key Injection

JWE decryption touches private keys/secrets, creating its own attack surface.

| Flaw | Impact | Defense |
|---|---|---|
| Overly detailed decryption errors. | Leaks key/format/tag distinctions enabling oracle attacks. | Uniform error responses, controlled internal telemetry. |
| Using `kid` as a file path. | Path traversal / unauthorized key reads. | Map issuer/recipient → allowed keys; strict identifiers. |
| Letting token pick arbitrary `jku`. | SSRF and attacker-controlled key sources. | Pin key sources; never fetch arbitrary URLs. |
| Trying all decrypt keys on bad `kid`. | CPU DoS and cross-tenant key confusion. | Bounded trusted key selection. |
| Accepting `alg=dir` when profile demands RSA-OAEP. | Unintended shift to shared-secret trust boundary. | Algorithm/profile allowlist. |
| Using private JWE key as signing key. | Role violation and potential issuer-auth bypass. | Separate key stores and key purposes. |
| Using unauthenticated plaintext before tag check. | Parser/authorization processes tampered bytes. | Verify AEAD before trusting plaintext. |
| Logging ciphertext, decrypted JWT, or key material. | Leaks sensitive credentials or personal data. | Redaction, reference IDs, and least privilege. |

### Preventing Nested-Depth DoS

If a profile requires **outer JWE → inner JWS**, the parser must reject **another nested inner JWE** or unregistered extra layers. An attacker could send deeply nested layers to trigger repeated RSA ops, decompression, and JSON parsing. Cap depth, size, key counts, and processing time, rejecting non-matching profiles.

## 16. Claims Validation Remains an Independent Requirement

After completing the entire cryptographic chain, the RS must validate the OAuth 2.0/OIDC context.

| Check | Why Required |
|---|---|
| `iss` | Accept tokens only from AS/OP on trusted issuer allowlist. |
| `aud` | Token targets **this resource server**, not another API. |
| `exp` | Reject expired tokens even with valid signatures/encryption. |
| `nbf`, `iat` | Block tokens not yet active or violating age/issued-at policies. |
| `typ`/token-use | Prevent ID tokens or refresh tokens from acting as API access tokens. |
| `scope`/`scp` | Granted permissions must cover the operation; match tokenized scopes. |
| `client_id`/`azp` | Match OAuth client/authorized party context per token profile. |
| `sub`/tenant/owner | Subject authorized to access the business object. |
| `jti`/grant status | Revocation/replay checks where needed. |
| `cnf` + DPoP/mTLS proof | For sender-constrained tokens, verify caller holds the bound key. |

### Encryption Does Not Fix Audience Confusion

A JWE encrypted for Orders API can contain an inner JWT signed by the issuer **for Payments API**. Decryption belongs to Orders API and the issuer signature may verify, yet `aud=payments-api` ⇒ Orders API must reject.

### Signatures Do Not Fix Stolen Tokens

A copied bearer nested JWT still decrypts and verifies cleanly while recipient and issuer keys remain valid. Hence TTL, revocation status/denylists, and sender-bound tokens remain necessary when applicable; JOSE cryptography **does not block replay by itself**.

## 17. What Extra Checks Do OIDC ID Tokens Need?

An OIDC ID token proves an **authentication event at the RP**, not API access authority at an RS. When OP and RP use an encrypted ID token profile:

- RP decrypts the JWE with **its own decryption key** per registered algorithms.
- For nested signed ID tokens, RP verifies the inner JWS with the **trusted OP signing key**.
- Validate `iss`, `aud` containing the RP client ID, and `azp` where applicable.
- Validate `exp`, `iat`, and `nonce` when sent in the Authentication Request.
- Validate `auth_time` when `max_age`/freshness is required.
- Validate `at_hash`/`c_hash` when required by flow/profile.
- Never forward the decrypted ID token to Orders API for use as a bearer access token.

**Do not assume every encrypted ID token always carries an inner JWS**, because profile/registration options vary; acceptance must follow **OIDC client registration and negotiated algorithms**, not "decryption suffices."

## 18. What About Opaque Access Tokens and Refresh Tokens?

**Opaque access tokens** may carry no JWS/JWE Compact structure. RS should use **RFC 7662 Token Introspection** or a trusted status mechanism:

```http
POST /oauth2/introspect HTTP/1.1
Host: id.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic INTROSPECTION_CLIENT_AUTH_PLACEHOLDER

token=OPAQUE_ACCESS_TOKEN_PLACEHOLDER&token_type_hint=access_token
```

Sample response:

```json
{
  "active": true,
  "iss": "https://id.example.test",
  "aud": "orders-api",
  "scope": "orders.read",
  "sub": "user-123",
  "exp": 1795410900
}
```

Here RS **does not decrypt-and-verify JWS** on the opaque string. It authenticates the introspection endpoint/caller over TLS with client auth and validates `active`/audience/scope/tenant/token type per response policy. Positive caching can delay revocation.

**Refresh tokens** are used at the token endpoint to issue new access tokens per grant, never at resource APIs. If a system uses self-defined encrypted refresh tokens, **the AS is the party permitted to decrypt and verify grant state**, not Orders API. Refresh token rotation/reuse detection requires dedicated policies beyond JWE+JWS.

## 19. What Happens When Tokens Are Revoked or Issuers Rotate Keys?

Signatures and encryption remain valid for revoked tokens; status enforcement is needed separately when required.

| Event | Cryptographic Impact | What Else Is Needed? |
|---|---|---|
| Local user logout. | Does not alter JWS/JWE bytes. | Clear sessions/credentials and revoke per policy. |
| AS revokes refresh grant. | Existing nested access JWT still decrypts/verifies. | RS denylist/introspection/grant status or wait out TTL. |
| Issuer rotates signing K1 → K2. | New inner JWS uses K2; old K1 tokens may remain valid. | Trusted issuer JWKS overlap and key retirement. |
| Recipient rotates decryption D1 → D2. | New outer JWE uses D2; old D1 ciphertexts need D1 while unexpired. | Decryption keyring overlap, reissue/re-encrypt, or invalidate. |
| Issuer signing private K1 compromised. | Attacker can forge inner JWSs under K1. | Emergency signer disable and trusted verification key removal. |
| Recipient private D1 compromised. | Ciphertexts encrypted for D1 may be decrypted by attacker. | Emergency decryption key rotation, exposure review, and reissuance. |

**Signing-key rotation and encryption-key rotation are two distinct workflows.** Inventory separately by `issuer signing kid` and `recipient encryption kid` with separate owners and retirement schedules.

## 20. Why Validation Order Must Be a "Contract," Not Guesswork

A token profile must specify explicitly:

- **Outer serialization**: JWE Compact or JWS Compact.
- **Inner serialization**: JWS/JWE/JWT JSON per profile, nested or not.
- **Allowed layer count**, e.g., strictly two.
- **Allowed algorithms** separately for JWE `alg`/`enc` and JWS `alg`.
- **Sources** for decryption keys and issuer signature verification keys.
- **Expected `typ`/`cty` values**.
- **Issuer/audience/client/tenant** allowed for the API.
- **Required claims** and validation rules.
- **Revocation/sender-constraint/replay policies**.
- **Failure behavior**: reject whenever any required layer is missing.

```yaml
accepted-token-profile:
  outer: JWE-compact
  order: sign-then-encrypt
  outer-alg: RSA-OAEP-256
  outer-enc: A256GCM
  outer-cty: JWT
  inner: JWS-compact
  inner-alg: RS256
  inner-typ: at+jwt
  trusted-issuer: https://id.example.test
  audience: orders-api
  nesting-depth: 2
```

This is an **illustrative configuration**, not built-in Spring Security properties. Never paste this YAML and assume Spring handles nested JWEs automatically.

## 21. Java 17 + Nimbus JOSE: Sign Then Encrypt, Then Decrypt Then Verify

The example below illustrates **sign-then-encrypt nested JWTs** using `com.nimbusds:nimbus-jose-jwt`. It generates **in-memory test RSA keys** so the lesson example is self-contained, never using production private keys.

Sample design:

- Issuer owns **private signing key** `issuerSign`.
- Orders API owns **private decryption key** `ordersDecrypt`.
- Issuer knows Orders API's **public encryption key**.
- Orders API knows issuer's **public signing key** via verified trust config/JWKS.
- Outer JWE: `RSA-OAEP-256` + `A256GCM`, `cty=JWT`.
- Inner JWS: `RS256`, `typ=at+jwt`.
- After verifying both layers, RS checks issuer/audience/expiry/scope.

```java
import com.nimbusds.jose.EncryptionMethod;
import com.nimbusds.jose.JOSEObjectType;
import com.nimbusds.jose.JWEAlgorithm;
import com.nimbusds.jose.JWEHeader;
import com.nimbusds.jose.JWEObject;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.Payload;
import com.nimbusds.jose.crypto.RSADecrypter;
import com.nimbusds.jose.crypto.RSAEncrypter;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jose.crypto.RSASSAVerifier;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.gen.RSAKeyGenerator;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;

import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;
import java.util.Date;
import java.util.UUID;

public final class SignThenEncryptDemo {

    private static final String ISSUER = "https://id.example.test";
    private static final String AUDIENCE = "orders-api";
    private static final String ISSUER_SIGN_KID = "issuer-sign-1";
    private static final String RECIPIENT_ENC_KID = "orders-decrypt-1";

    private SignThenEncryptDemo() {}

    // Demo issuer: sign JWT first, then encrypt the full JWS Compact.
    public static String issue(
            RSAPrivateKey issuerSigningPrivate,
            RSAPublicKey recipientEncryptionPublic) throws Exception {

        Date now = new Date();
        Date expires = new Date(now.getTime() + 600_000L);

        JWTClaimsSet claims = new JWTClaimsSet.Builder()
            .issuer(ISSUER)
            .subject("user-123")
            .audience(AUDIENCE)
            .issueTime(now)
            .notBeforeTime(now)
            .expirationTime(expires)
            .jwtID(UUID.randomUUID().toString())
            .claim("scope", "orders.read")
            .build();

        SignedJWT innerJws = new SignedJWT(
            new JWSHeader.Builder(JWSAlgorithm.RS256)
                .keyID(ISSUER_SIGN_KID)
                .type(new JOSEObjectType("at+jwt"))
                .build(),
            claims);

        innerJws.sign(new RSASSASigner(issuerSigningPrivate));

        JWEObject outerJwe = new JWEObject(
            new JWEHeader.Builder(
                JWEAlgorithm.RSA_OAEP_256,
                EncryptionMethod.A256GCM)
                .keyID(RECIPIENT_ENC_KID)
                .contentType("JWT")
                .build(),
            new Payload(innerJws.serialize()));

        outerJwe.encrypt(new RSAEncrypter(recipientEncryptionPublic));
        return outerJwe.serialize();
    }

    // Demo recipient: cryptographic chain followed by claims.
    // Private decrypt key and public issuer key are TRUSTED INPUTS
    // supplied by config/keystore, never taken from JWT headers.
    public static JWTClaimsSet accept(
            String compactJwe,
            RSAPrivateKey trustedRecipientDecryptionKey,
            RSAPublicKey trustedIssuerSigningPublicKey) throws Exception {

        JWEObject outer = JWEObject.parse(compactJwe);

        if (!JWEAlgorithm.RSA_OAEP_256.equals(
                outer.getHeader().getAlgorithm())
                || !EncryptionMethod.A256GCM.equals(
                    outer.getHeader().getEncryptionMethod())
                || !"JWT".equals(outer.getHeader().getContentType())
                || !RECIPIENT_ENC_KID.equals(
                    outer.getHeader().getKeyID())) {
            throw new SecurityException("Invalid JWE profile");
        }

        // Nimbus checks authentication tag during JWE decrypt.
        // If invalid, abort and DO NOT parse business claims.
        outer.decrypt(new RSADecrypter(trustedRecipientDecryptionKey));

        SignedJWT inner = SignedJWT.parse(
            outer.getPayload().toString());

        if (!JWSAlgorithm.RS256.equals(
                inner.getHeader().getAlgorithm())
                || !new JOSEObjectType("at+jwt").equals(
                    inner.getHeader().getType())
                || !ISSUER_SIGN_KID.equals(
                    inner.getHeader().getKeyID())) {
            throw new SecurityException("Invalid JWS profile");
        }

        if (!inner.verify(
                new RSASSAVerifier(trustedIssuerSigningPublicKey))) {
            throw new SecurityException("Invalid issuer signature");
        }

        JWTClaimsSet claims = inner.getJWTClaimsSet();
        Date current = new Date();

        if (!ISSUER.equals(claims.getIssuer())
                || !claims.getAudience().contains(AUDIENCE)
                || claims.getExpirationTime() == null
                || !claims.getExpirationTime().after(current)
                || (claims.getNotBeforeTime() != null
                    && claims.getNotBeforeTime().after(current))
                || !"orders.read".equals(
                    claims.getStringClaim("scope"))) {
            throw new SecurityException("Invalid token claims");
        }

        return claims;
    }

    public static void main(String[] args) throws Exception {
        // Ephemeral test keys for DEMO only.
        RSAKey issuerSign = new RSAKeyGenerator(2048)
            .keyID(ISSUER_SIGN_KID).generate();
        RSAKey ordersDecrypt = new RSAKeyGenerator(2048)
            .keyID(RECIPIENT_ENC_KID).generate();

        String nested = issue(
            issuerSign.toRSAPrivateKey(),
            ordersDecrypt.toRSAPublicKey());

        JWTClaimsSet verified = accept(
            nested,
            ordersDecrypt.toRSAPrivateKey(),
            issuerSign.toRSAPublicKey());

        System.out.println(verified.getAudience());
        // [orders-api]
    }
}
```

### What the Snippet Gets Right Illustratively

- **Signs first**, placing the **complete serialized `SignedJWT`** inside the JWE plaintext.
- Before decrypting, checks outer JWE header matches expected algorithm, content type, and key ID.
- Uses recipient private key to decrypt JWE while the library verifies the tag.
- **Parses inner JWS only after decrypting**; checks `alg`, `typ`, `kid` and verifies using the **public issuer key**.
- **Extracts claims only after signature verification** and validates issuer/audience/expiry/scope.

### Why the Demo Is Not Yet Production-Ready

- Keys are generated inside `main` for simplicity; production must separate issuer signer and RS recipient using **KMS/HSM/JWKS trust**.
- Demo handles only **one trusted issuer/recipient key**. Production systems with multiple keys/rotation need resolvers keyed by issuer + key ID + algorithm + key status.
- Validation omits full `iat`, max-age, token subtype, `jti` revocation, token audience/list policy, tenant/owner, delegated consent, and step-up checks.
- Checks a single fixed scope string for illustration; production parses granted scopes into a privilege set rather than using substring matching.
- Demo omits `crit`/unsupported header checks, max token sizes, nesting limits, error/log redaction, network trust, and other JWE modes.
- Use only with Nimbus JOSE versions supporting matching APIs; manage dependencies via vetted builds/BOMs.
- **Never treat `accept()` returning as final authorization** without object, tenant, revocation, and complete token-type/profile checks.

**Crucially:** A library verifying a signature succeeds meaningfully only when the public issuer key **was already trusted beforehand**. Swapping `trustedIssuerSigningPublicKey` for a public key read from `jwk`/`jku` inside the token destroys that boundary.

## 22. Java/Nimbus: Encrypt-Then-Sign and Reversed Validation

For a profile defining **outer JWS → inner JWE**, encryption and signing invert:

```java
// Pseudocode showing steps, not full implementation:
String innerJwe = encryptionService.encryptClaimsForRecipient(
    claims, trustedRecipientPublicKey, allowedJweProfile);

// Outer JWS signature signs the exact serialized inner JWE bytes.
String outerJws = issuerSigner.signPayload(
    innerJwe, trustedIssuerSigningPrivateKey, allowedJwsProfile);
```

Recipient:

```java
// Pseudocode: never trust payload before outer JWS verification.
VerifiedPayload signedPayload =
    issuerVerifier.verifyOuterJws(
        outerJws,
        trustedIssuerSigningKeySet,
        allowedOuterJwsProfile);

String innerJwe = signedPayload.asRequiredNestedJwe();
VerifiedPlaintext plaintext =
    recipientDecryptor.decryptAndAuthenticate(
        innerJwe,
        trustedRecipientKeySet,
        allowedInnerJweProfile);

JwtClaims claims = claimsParser.parseStrict(plaintext);
claimsValidator.validate(claims, expectedIssuer, expectedAudience);
authorizationService.enforce(claims, request);
```

In this case, **never skip outer JWS verification**, and outer signed content must cover **the exact serialized JWE bytes** that the recipient subsequently decrypts. Never sign one representation and decrypt an attacker-altered representation.

**Never use this pseudocode to "auto-support both formats."** Enable encrypt-then-sign only when the token profile/trust contract mandates it.

## 23. Spring Security Resource Server: Never Assume Automatic Nested JWE Support

Spring Security's common JWT decoders like `NimbusJwtDecoder` are typically configured for **signed JWS JWTs** via `issuer-uri`/`jwk-set-uri`. Do **not assume** they automatically handle every outer JWE Compact and inner JWS nested JWT just from JWT resource-server config.

Standard JWS configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: "https://id.example.test"
```

**Insufficient for a nested-JWE profile.** Choose one explicit strategy:

1. **AS and RS communicate via opaque tokens + RFC 7662 introspection** if architecture prioritizes server-side token validity without RS decrypting nested JWTs.
2. **Custom decoder/adapter** at RS enforcing JWE decrypt → inner JWS verify → claims validation before creating Spring Security `Authentication`.
3. **Trusted gateway token processing** delivering a new authenticated/integrity-protected identity assertion to RS, not raw user headers.
4. **AS token-exchange/format contract** issuing JWS suited to the receiver when JWE is unnecessary.

Sample adapter illustrating the boundary:

```java
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtException;

public final class NestedJweJwtDecoder implements JwtDecoder {

    private final NestedTokenValidationService validator;

    public NestedJweJwtDecoder(NestedTokenValidationService validator) {
        this.validator = validator;
    }

    @Override
    public Jwt decode(String bearerToken) throws JwtException {
        // Service must:
        // 1. enforce configured outer JWE profile and trusted keys;
        // 2. decrypt JWE + verify authentication tag;
        // 3. enforce inner JWS type/alg/issuer-key profile;
        // 4. verify JWS signature;
        // 5. validate claims: iss, aud, exp, nbf, scope, etc;
        // 6. apply token revocation policy as required.
        // Never build Jwt from unverified payload.

        VerifiedNestedToken verified =
            validator.decryptVerifyAndValidate(bearerToken);

        // Pseudocode result: verified signed inner JWT headers
        // and validated claims.
        return new Jwt(
            bearerToken,
            verified.issuedAt(),
            verified.expiresAt(),
            verified.verifiedSignedHeaders(),
            verified.verifiedClaims());
    }
}

// NestedTokenValidationService and VerifiedNestedToken
// are custom system-defined interfaces/domain types.
// Snippet does not implement the validator.
```

**This is an illustrative API sketch**, not a production Spring bean. `JwtDecoder` receives the outer JWE bearer token; the service ensures the entire chain passes before constructing `Jwt`. Spring must still map authorities from claims and enforce endpoint/tenant/object authorization. When parsing/validation fails, map errors cleanly to `JwtException`/`invalid_token` without leaking plaintext or key details.

### With WebFlux or Gateways

In Spring WebFlux, choose the corresponding reactive decoder/adapter rather than copying servlet configuration into reactive contexts. If a Gateway decrypts for RS, **enforce a trust contract preventing header spoofing and securing gateway–RS traffic**; never accept plain `X-User-Role` headers from the Internet once a gateway "verified" the token.

## 24. Key Rotation Across Two Key Layers

Sign → encrypt nested JWTs typically carry two `kid` values:

```text
Outer JWE:
  kid = orders-decrypt-D1

Inner JWS:
  kid = issuer-sign-S1
```

Both key pairs can rotate **independently**:

| Target | Changing D1 → D2 | Changing S1 → S2 |
|---|---|---|
| Outer JWE | New ciphertexts encrypt to public D2; recipient needs D2 private key. | Recipient encryption key may remain unchanged. |
| Inner JWS | May stay signed with S1 if issuer has not rotated signing keys. | New JWTs signed with S2; issuer JWKS publishes trusted S2. |
| RS decrypt trust | May retain D1 in bounded overlap to decrypt older tokens. | Unaffected directly. |
| RS signature trust | Unaffected directly. | May retain S1 public verify-only for older tokens if key is clean. |
| If D1 private leaks | Confidentiality exposure; requires exposure response. | Cannot be solved by rotating S1 alone. |
| If S1 private leaks | Does not leak D1. | Forged JWT risk; RS must distrust S1. |

### Coordinating Rollouts

- Prepublish **recipient public D2** so issuer can encrypt new tokens to the right recipient.
- Prepublish **issuer public S2** on trusted JWKS so RS can verify S2 inner JWSs after decryption.
- Maintain separate overlap windows for D1 and S1 between AS and RS.
- Size windows from max token lifetime + bounded skew + propagation, never one arbitrary duration across all keys.
- If a private signing key is compromised, **allow no normal grace period for S1**.
- If a recipient private decryption key is compromised, evaluate prior ciphertexts whose plaintext may leak; key rollover does not erase copied data.

**Decryption-key rotation is not JWT signature-key rotation.** A `kid` error on outer JWE normally points to the decryption keyring, whereas a `kid` error on inner JWS points to the issuer signing JWKS.

## 25. Never Let Unverified Claims Control Key Selection

A subtle pitfall: a service wants tenant/issuer context to pick a decryption key, so it tries reading `tenant_id` from the inner JWT before decrypting/verifying, or lets outer JWE `kid` fetch any tenant's key.

Safe design requires:

- Route/API determines **recipient/trust domain** beforehand from trusted configuration.
- Pick decryption keys solely within that recipient's **allowed keyring**; outer `kid` is only a bounded hint.
- After decryption, pick issuer verification keys from a **trusted issuer allowlist**. If inner `iss` must be peeked for multi-issuer routing before verification, use it **only as a hint within a fixed allowlist**, then verify exact `iss` equality afterward.
- Only after the full chain verifies may `tenant_id`/`sub` drive authorization.
- Multi-tenancy: bind account owner/issuer/tenant server-side; never trust caller-supplied URLs/queries/headers.

### Wrong Example

```text
client sends header X-Tenant=finance
outer JWE kid=finance-key
server uses X-Tenant to select arbitrary private key
decrypts then treats inner claims as trusted
```

This creates cross-tenant key lookup/authorization risks. Never treat user-controlled headers as authority to choose trust domains.

## 26. Preventing Cross-JWT Confusion and Profile Substitution

One OP can sign multiple JWT types, sometimes with the same signing key:

- **ID token** for RP user authentication.
- **Access token** for RS.
- **Logout Token** for RP Back-Channel Logout.
- **Client assertion** for OAuth client authentication.
- **Security event token** per dedicated profile.

If RS checks only that inner JWS signature passes and outer JWE decrypts, it can accidentally accept a **wrong-purpose token**.

| Input | Accepted at Orders API? | Why |
|---|---|---|
| Encrypted **JWT access token** `aud=orders-api`, `typ=at+jwt` matching profile. | Possibly. | Still requires scope/object/revocation checks. |
| Encrypted **OIDC ID token** `aud=orders-web-client`. | **No.** | Audience and token purpose target RP. |
| Encrypted **Logout Token** with logout `events`. | **No.** | Security event, not an API credential. |
| **Refresh token** sent as bearer access credential. | **No.** | Handled solely by AS token endpoint per grant. |
| JWT signed by a different issuer yet encrypted for Orders. | **No.** | Outer encryption never legitimizes an untrusted issuer. |
| Access JWT for Payments audience encrypted for Orders. | **No.** | Wrong audience. |

**Explicit typing** per RFC 8725/RFC 9068 combined with **mutually exclusive validation rules** per token kind reduces confusion. Checking only inner `typ` while skipping `aud`/claims remains insufficient.

## 27. Nested JWTs, Replay, and Lifetimes

Encryption and signatures **do not turn a Bearer token into a one-time token**.

When an attacker captures an unexpired outer JWE:

1. They need not read plaintext to **replay the raw ciphertext** if they can reach the recipient.
2. RS still decrypts JWE and verifies inner JWS cleanly.
3. If bearer rights apply, the request succeeds unless revoked or sender-constrained.

### Dedicated Mitigations

- Short access-token lifetimes, strict `exp` checking.
- Minimal `aud` and `scope`, subject/tenant/object authorization.
- Never log raw JWE, JWS, or Authorization headers.
- Token revocation/denylist/grant-state checks per risk policy.
- DPoP/mTLS sender-constrained tokens where supported, with RS enforcing proofs.
- For ID tokens, enforce `nonce` and OIDC transaction binding where applicable.

**JWE ciphertext hides payload contents yet never stops a copy-holder from replaying a Bearer token.**

## 28. Error Handling: Never Turn the Service into an Oracle

Crypto sequencing yields multiple error types:

| Error | Client-Facing Behavior | Secret-Free Internal Telemetry |
|---|---|---|
| Unsupported outer JWE `alg`/`enc` | `401 invalid_token` or API-contract equivalent. | `OUTER_ALG_REJECTED`. |
| JWE key absent from trusted ring | Reject. | `RECIPIENT_KEY_NOT_FOUND`, normalized key reference. |
| Invalid JWE authentication tag | Reject. | `JWE_AUTH_FAILURE`. |
| Plaintext is not profile-expected inner JWS | Reject. | `INNER_FORMAT_REJECTED`. |
| Invalid inner JWS signature | Reject. | `INNER_SIGNATURE_INVALID`. |
| Invalid inner issuer/audience/type/time | Reject. | `CLAIMS_VALIDATION_FAILED` with reason code. |
| Crypto valid yet missing scope | Typically `403 insufficient_scope` per contract. | `ACCESS_DENIED_SCOPE`. |
| Revoked token/grant | Reject. | `TOKEN_REVOKED`. |

**Never return distinct responses exposing key contents, decryption plaintext, key-source internals, or raw tokens.** While distinguishing 401 vs 403 per OAuth Bearer error semantics, avoid leaking sensitive details. Protect logs/APM/traces and apply request rate limiting.

### Availability Never Overrides Security

If the decryption key store or JWKS is temporarily unavailable, **never drop a verification layer** to avoid an outage. Use protected cached trust keys and KMS HA per policy; if insufficient checks can complete, fail closed.

## 29. Test Matrix: "Validating Signature and Encryption Ordering"

Key assumptions:

- Orders API accepts **outer JWE Compact → inner JWS Compact** (sign-then-encrypt) exclusively.
- Outer JWE profile: `alg=RSA-OAEP-256`, `enc=A256GCM`, `cty=JWT`.
- Inner JWS profile: `alg=RS256`, `typ=at+jwt`, trusted issuer `https://id.example.test`.
- Required audience: `orders-api`; GET requires `orders.read`, POST approve requires `orders.approve`.
- Recipient private decryption key and issuer public signing key originate from **trusted stores**.
- A separate test suite exercises a separately configured **encrypt-then-sign profile**; never make Orders API auto-accept both orders.

### 29.1. Structure and Operation Ordering

| ID | Scenario | Expected Result |
|---|---|---|
| V01 | Valid outer JWE holding valid inner JWS with right claims. | Decrypt/tag verify → JWS verify → claims/auth pass. |
| V02 | 5-segment outer JWE with tampered tag. | Reject before reading plaintext. |
| V03 | Valid outer JWE tag, plaintext is unsigned JSON claims. | Reject for missing mandatory inner JWS. |
| V04 | Valid outer JWE tag, inner JWS payload modified. | Reject inner signature. |
| V05 | Outer JWE holds inner JWS with `alg=none`. | Reject; no unsigned fallback. |
| V06 | Outer JWE holds inner JWS with non-allowlisted algorithm. | Reject. |
| V07 | Outer JWE `RSA-OAEP-256`/`A256GCM`, inner JWS RS256, valid token. | Crypto and separate policies pass. |
| V08 | Plain unencrypted JWS Compact sent to endpoint requiring nested JWE. | Reject wrong outer format. |
| V09 | JWE Compact carries unsigned claims yet `cty=JWT`. | Reject missing inner signing layer. |
| V10 | Outer JWS wrapping inner JWE sent to sign-then-encrypt endpoint. | Reject wrong nesting order. |
| V11 | Separately configured encrypt-then-sign endpoint receives valid outer JWS. | Verify outer JWS **before** inner JWE decrypt. |
| V12 | Encrypt-then-sign endpoint receives outer JWS with tampered signature. | Reject before decryption. |
| V13 | Encrypt-then-sign valid outer JWS, invalid inner JWE tag. | Reject inner JWE decryption/authentication. |
| V14 | Encrypt-then-sign valid outer JWS, plaintext claims have wrong `aud`. | Reject claims even though both crypto layers pass. |
| V15 | Attempt fallback between profiles when primary profile fails. | Reject; never loosen accepted formats. |
| V16 | Inner JWE nests another JWE outside registered structure. | Reject excessive/unsupported nesting. |
| V17 | JWE JSON Serialization sent to Compact-only endpoint. | Reject wrong serialization. |
| V18 | Compact JWE segment empty/bad dot count. | Reject malformed serialization. |
| V19 | Invalid Base64URL characters or unparseable JSON header. | Reject before granting access. |
| V20 | Headers contain conflicting/duplicate `alg` fields. | Reject ambiguous policy input. |

### 29.2. Algorithms, Decryption, Signatures, and Key Trust

| ID | Scenario | Expected Result |
|---|---|---|
| V21 | Outer JWE declares `alg=RSA1_5` when policy allows only RSA-OAEP-256. | Reject algorithm downgrade. |
| V22 | Outer JWE declares `alg=dir` in RSA-OAEP-256-only profile. | Reject. |
| V23 | Outer JWE declares `enc=A128CBC-HS256` when policy allows only A256GCM. | Reject unsupported content encryption. |
| V24 | Outer JWE AES-GCM IV or tag altered. | Reject authenticated decryption. |
| V25 | One byte of outer JWE protected header altered. | Reject tag/format mismatch. |
| V26 | Outer JWE uses recipient public key not belonging to Orders API. | Orders private key fails decryption; reject. |
| V27 | Outer `kid` is issuer signing key ID. | Reject wrong recipient key; never cross-use keys. |
| V28 | Inner `kid` is recipient decryption key ID. | Reject wrong issuer signing key selection. |
| V29 | Inner JWS signed with attacker private key. | Reject when verifying against trusted issuer public key. |
| V30 | Inner JWS has unknown issuer signing `kid`. | Controlled issuer JWKS refresh or reject; never fetch attacker key. |
| V31 | Outer JWE `kid` contains path traversal. | Strict lookup; no token-driven file access. |
| V32 | Inner JWS has `jku` pointing to attacker domain. | Never fetch/trust attacker JWKS. |
| V33 | Outer JWE has `jku` or `x5u` pointing to internal network. | SSRF policy blocks. |
| V34 | Inner JWS header `alg=HS256` when only RS256 allowed. | Reject algorithm confusion. |
| V35 | Outer JWE has `cty=JWT` yet decrypted payload is not a JWT. | Reject; content type is not proof. |
| V36 | Inner JWS `typ=JWT` when profile mandates `at+jwt`. | Reject per explicit-type policy. |
| V37 | JWS signature valid with issuer B's public key while token claims issuer A. | Reject cross-issuer trust. |
| V38 | Duplicate `kid` across issuers A and B. | Resolver binds issuer; no global key fallback. |
| V39 | Recipient private key D1 compromised. | Incident test enforces key rotation/exposure review; JWS signature does not keep it secret. |
| V40 | Issuer private signing key S1 compromised. | Distrust S1 at RS; JWE encryption does not prevent issuer forgery. |

### 29.3. Claims, Scope, Type, Revocation, and Replay

| ID | Scenario | Expected Result |
|---|---|---|
| V41 | Both outer JWE/inner JWS valid, wrong `iss`. | Reject. |
| V42 | Valid crypto, `aud=payments-api` at Orders API. | Reject wrong audience. |
| V43 | Valid crypto, token past `exp`. | Reject expired. |
| V44 | Valid crypto, `nbf` in future. | Reject not yet valid. |
| V45 | Valid crypto, `iat` too far in future per token-age policy. | Reject or handle per strict policy. |
| V46 | Valid crypto, GET needs `orders.read` yet scope missing. | Deny `insufficient_scope`. |
| V47 | Valid crypto, POST needs `orders.approve` yet token has read only. | Deny. |
| V48 | Valid crypto, order belongs to different tenant. | Deny object/tenant authorization. |
| V49 | Inner token is valid ID token with `aud=orders-web-client`. | Reject token type/audience at API. |
| V50 | Inner token is Logout Token encrypted for Orders API. | Reject wrong token purpose. |
| V51 | Encrypted refresh token sent as Bearer access token. | Reject at RS. |
| V52 | Unexpired JWT whose `jti`/grant was revoked. | RS rejects per revocation policy. |
| V53 | Nested Bearer token copied verbatim and replayed. | Crypto still passes; test sender-bound/revoke/TTL policies separately. |
| V54 | DPoP-bound access token without DPoP proof. | RS rejects despite nested crypto passing. |
| V55 | mTLS-bound access token with wrong certificate. | RS rejects binding mismatch. |
| V56 | OIDC ID token wrong `nonce` when RP requested nonce. | RP rejects login. |
| V57 | Token has `scope=orders.read-all`, route needs `orders.read`. | No substring match; deny. |
| V58 | Token encrypted for Orders yet `aud` is Payments. | Reject; encryption recipient does not override audience. |
| V59 | Token signed by trusted issuer yet `client_id` unauthorized for audience/profile. | Deny per issuer/client policy. |
| V60 | Fake opaque token with three dots sent to JWT endpoint. | Do not rely on dots; reject format/profile. |

### 29.4. Availability, Operations, and Processing Security

| ID | Scenario | Expected Result |
|---|---|---|
| V61 | Recipient decryption key D2 rotated; old D1 tokens unexpired. | Normal bounded overlap per policy or controlled reissue; never use wrong key. |
| V62 | Issuer signing key S2 rotated; S1 inner JWTs unexpired. | Trusted issuer JWKS retains S1+S2 during normal overlap. |
| V63 | Issuer signs with S2 before RS loads S2. | Controlled refresh; fail closed if trusted key unavailable. |
| V64 | Decryption key store outage. | Fail closed or approved trusted cache; never skip decrypt. |
| V65 | Issuer JWKS outage when inner `kid` unknown. | Reject; never skip signature. |
| V66 | Very large JWE ciphertext. | Request size/nesting limits prevent CPU/memory DoS. |
| V67 | Inner JWT has deeply nested JSON or duplicate critical claims. | Strict parser rejects; no ambiguous acceptance. |
| V68 | JWE `zip` inflates plaintext massively. | Reject unsupported compression or bound expansion. |
| V69 | Bad JWE authentication tag, server serves cached claims anyway. | Security test fails; never fall back to cached principal. |
| V70 | Backend returns raw decryption exception to client. | Security test fails; normalize errors. |
| V71 | Logs/telemetry contain full JWE, inner JWS, or private keys. | Security/redaction test fails. |
| V72 | Gateway decrypts then forwards identity via unauthenticated header. | Security test fails; require trusted assertion/channel. |
| V73 | Spring Security Test `jwt()` passes route while decoder skips JWE decryption. | Do not count as nested-crypto integration test. |
| V74 | JWE crypto test passes while scope/tenant logic is untested. | E2E auth test fails; insufficient validation coverage. |
| V75 | AS revokes token, RS permits via stale state cache. | Measure revocation lag; never equate crypto pass with active. |
| V76 | GCM IV reused against policy on same CEK. | Crypto issuance test fails; audit nonce management. |
| V77 | Payload nested past depth limit. | Reject prior to recursive processing. |
| V78 | Flood of unknown key IDs triggering JWKS/decrypt-key lookups. | Bounded lookup/rate limits; no DoS. |
| V79 | Wrong recipient tenant sharing key ID with another tenant. | Reject cross-tenant key lookup. |
| V80 | Normal key rotation escalates to compromised-key incident. | Halt unsafe overlap, distrust across all RSs. |

### Test Layers Must Stay Distinct

- **Crypto unit:** JWE tag verification, inner JWS signature, wrong key/algorithm, per-segment tampering, strict parsing.
- **Profile integration:** sign → encrypt and encrypt → sign as **two isolated contracts**, `cty`/`typ`/nesting-depth enforcement.
- **OAuth/RS integration:** issuer, audience, scope, exp/nbf, type confusion, tenant/owner, DPoP/mTLS, and revocation.
- **OIDC/RP integration:** encrypted/signed ID tokens, client audience, nonce, time/hash claims per flow.
- **Key management:** independent signing JWKS and recipient decryption key rotation, caches, emergency compromise.
- **Resilience:** JWKS/KMS downtime, unknown `kid` floods, size caps, compression bombs, and rate limits.
- **Forensics/privacy:** normalized errors, zero raw token/key logs, tracing boundaries.

**Include at least one end-to-end test using a real outer JWE and real inner JWS**, with **separate issuer/recipient test keys**; mocking `Jwt` or claims alone never proves cryptographic validation ordering.

## 30. Runbook: Issuing Nested JWTs Safely

An AS issuing sign-then-encrypt access JWTs should:

1. **Define token profile** and target: issuer, client, RS audience, token class.
2. **Build minimal claims**: `iss`, `sub` when user-scoped, `aud`, `exp`/`iat`, `scope`/`client_id` per profile.
3. **Sign inner JWS** with exact issuer private signing key, allowlisted algorithm, and `kid`.
4. **Encrypt the full inner JWS** using the recipient's public encryption key trusted/registered by AS; never take arbitrary public keys from client requests.
5. Set outer `alg`/`enc`/`cty`/`kid` per JOSE profile.
6. Verify output JWE serialization, IV/CEK randomness, and library integrity.
7. Deliver token over **TLS**, keeping raw tokens out of logs/URLs/referrers.
8. Persist grant/token references to support revocation, auditing, and key rotation.
9. Monitor algorithm and key-version usage per token class without logging ciphertexts/claims.

For encrypt-then-sign, the issuer must **switch profiles explicitly**: encrypt first then sign serialized JWE, rather than adding a signature at an inconsistent layer. **Never emit multiple formats without explicit agreement**, as receivers easily suffer downgrades.

## 31. Runbook: Resource Server Receiving Nested JWTs

### Before Production Deployment

- [ ] One **accepted outer format** and protection order defined per API.
- [ ] Trusted issuer store and trusted recipient decryption key store configured.
- [ ] Separate allowlists for outer JWE `alg`/`enc` and inner JWS `alg`.
- [ ] Explicit `cty`/`typ`/key ID/token profile policies.
- [ ] Size/nesting-depth/critical-header limits enforced.
- [ ] Unit/integration tests run against genuinely signed and encrypted tokens.
- [ ] Revocation, audience, scope, and tenant/owner authorization implemented.
- [ ] Key rotation runbooks and KMS/JWKS failure handling documented.
- [ ] Log redaction and error normalization verified.

### When Processing a Request

- [ ] Reject oversized or unexpected token shapes early.
- [ ] Resolve outer decryption key inside trusted recipient keyring.
- [ ] Decrypt + verify outer JWE authentication tag.
- [ ] Verify inner signature with trusted issuer signing key.
- [ ] Validate inner token type, `iss`, `aud`, `exp`/`nbf`, and scope.
- [ ] Enforce revocation, sender constraints, and object authorization.
- [ ] Only then construct the principal and execute the API operation.
- [ ] Never cache unverified claims or log raw plaintext into telemetry.

### When an Error Occurs

- [ ] Halt at the failing layer; never fall back to unsigned/unencrypted tokens.
- [ ] Never try a different sign/encrypt order disallowed by profile.
- [ ] Never reveal plaintext, private keys, or `kid` trust details to callers.
- [ ] Emit uniform invalid-token error codes; alert internally.
- [ ] On key compromise, execute emergency trust removal rather than relaxing algorithms.

## 32. Practice Scenarios

### Scenario A — Decryption Passes, Inner JWT Lacks Signature

An integrator encrypts JSON claims directly using Orders API's RSA public key. The API decrypts cleanly, AES-GCM tag passes, and it sees `role=ADMIN`.

**Question:** Should it accept under the nested sign-then-encrypt profile?

> **No.** The JWE authentication tag proves only ciphertext validity under the encryption scheme, not that the issuer signed the claims. The profile requires an **inner JWS signature**; missing JWS violates the security format.

### Scenario B — Inner JWS Valid, Outer JWE Sent to Wrong Recipient

Issuer signs an access JWT with `aud=orders-api` yet encrypts it with Payments API's public key.

**Question:** Can Orders borrow Payments' shared private key to decrypt?

> **No** unless an explicit trust contract permits it. Recipient decryption keys define separate boundaries. Reissue the token under Orders' key or use policy-approved token exchange/registered recipients.

### Scenario C — Sign Then Encrypt, API Verifies "Outer Signature" First

Valid token is a 5-part JWE wrapping an inner JWS. A developer calls `SignedJWT.parse(outerToken)` first.

**Question:** What is wrong?

> The outer format is JWE, so there is no outer JWS to verify. You must **decrypt outer JWE + verify tag**, then parse/verify inner JWS. Never "fix" it by skipping signatures.

### Scenario D — Encrypt Then Sign, API Decrypts First

An encrypt-then-sign token has a 3-part outer JWS. The API tries decrypting the raw outer string as JWE.

**Question:** Is this the right processing order?

> **No.** Outer JWS must be verified with the trusted issuer key first; the verified payload is the serialized inner JWE to decrypt. Never use a sign-then-encrypt parser for a different profile.

### Scenario E — ID Token Wrapped Inside API's JWE

OP validly signs an ID token, and an attacker (or sloppy client) encrypts it for Orders API; RS decrypts and sees matching `sub`.

**Question:** Is it an access token?

> **No.** ID tokens target the RP client, not resource servers. The API must verify token type/profile and audience, never letting encryption alter intended usage.

### Scenario F — Bearer JWE Copied

An attacker cannot read the ciphertext yet holds an intact copy of an unexpired JWE access token.

**Question:** Must they break encryption to call the API?

> **No.** For Bearer tokens, presenting the exact string to RS works unless sender constraints block it. JWS/JWE both remain valid. Guard storage, revocation, TTL, scope/audience, and apply DPoP/mTLS where suitable.

### Scenario G — Issuer Signing Key Rotates While Recipient Decryption Key Stays Unchanged

AS switches S1 → S2 while Orders keeps decryption D1. New tokens decrypt cleanly at JWE, yet inner JWS `kid=S2` is not found.

**Question:** Where should you check?

> **Issuer signing JWKS** and signing-key grace/prepublication, **not** recipient decryption key D1. The two key rings are independent.

### Scenario H — Recipient Private Key D1 Leaked

Orders API leaks private decryption key D1 while issuer signing key S1 stays secure.

**Question:** Are the JWTs guaranteed to stay confidential?

> **No.** Anyone holding D1 and captured ciphertexts encrypted for D1 can read plaintext, including inner JWTs. Execute emergency decryption-key rotation, reissue tokens, assess exposure, and continue checking issuer JWS signatures. Rotating S1 alone does not revoke decryptability of already-copied data.

### Scenario I — Gateway Decrypts, Microservice Trusts `X-User-Role`

Gateway processes nested JWTs and forwards `X-User-Role: ADMIN` to an internal service. Internet clients can also inject that header via another path.

**Question:** What protection is missing?

> Missing **identity assertion/channel binding** from gateway to RS. Strip/overwrite user headers, restrict ingress, authenticate mutual service identity, and sign/attest assertions across trust boundaries; never trust caller-controlled headers instead of verifying tokens.

### Scenario J — Tag Fails Yet System Serves Cached Claims

A JWE has a tampered tag, yet the system looks up old claims in a `jti` cache and permits access.

**Question:** Is that acceptable?

> **No.** The JWE failed authentication, so the current token must be rejected. Unverified ciphertexts/headers must never serve as keys to restore a principal bypassing the required crypto chain.

## 33. Self-Assessment

1. What security properties differentiate JWS and JWE?
2. Why does Base64URL decoding or successful decryption not mean the issuer signed the token?
3. What outer/inner formats make up a sign-then-encrypt JWT?
4. Why must the recipient decrypt outer JWE before verifying inner JWS?
5. In encrypt-then-sign, which cryptographic operation runs first?
6. Which fields of an outer JWE header differ from an inner JWS header?
7. How does JWE `alg` differ in role from JWS `alg`?
8. Why does `cty=JWT` not prove an inner JWT is valid?
9. Why must both `typ=at+jwt` and `aud` be checked?
10. When an RSA public encryption key is public, who can construct valid encrypted ciphertexts for the recipient?
11. When is JWE-only acceptable, and what profile/issuer-auth guarantees does it require?
12. Why should you never "try both orders" on the same endpoint?
13. Why must outer JWE `kid` never pick the issuer signing key?
14. What risks stem from `jku`/`x5u`/unknown `kid`?
15. What must JWE authentication tag verification precede?
16. Do nested JWTs prevent Bearer replay or token theft on their own?
17. How do signing-key rotation and decryption-key rotation differ in impact?
18. Is Spring's default `issuer-uri` enough to process nested JWEs?
19. Can an OIDC ID token act as an access token if inner JWS passes and outer JWE decrypts?
20. Which end-to-end tests prove proper sign/encrypt ordering and resource authorization?

## 34. Takeaways

- **Validation order mirrors protection wrapping in reverse**: sign → encrypt means recipient **decrypts JWE/tag then verifies JWS**; encrypt → sign means **verify outer JWS then decrypt inner JWE**.
- **Never auto-accept both orders**. Token profiles, outer formats, key/algorithm allowlists, and nested depths must be explicitly configured.
- **JWE confidentiality + integrity do not automatically prove AS issued the token**, especially when a recipient's public encryption key lets anyone encrypt.
- **Inner issuer JWS signatures must be verified using trusted issuer public keys** when required by profile.
- **`cty=JWT`/`typ=at+jwt` are profile signals requiring validation**, not self-granting access rights.
- **Issuer signing keys and recipient decryption keys are separate trust boundaries**; never mix `kid`/`alg`/JWKS or fetch from attacker-controlled URLs.
- **Never use claims before every mandatory protection layer verifies.** Parsing is not authentication.
- **Passing crypto still requires validating `iss`, `aud`, `exp`, `nbf`, type, `scope`, tenant/owner, revocation, and sender proofs**.
- **ID tokens belong to RPs, access tokens belong to RSs**; encrypting an ID token never converts it into a bearer access token.
- **Opaque tokens use introspection/status**, never guessing dot counts to apply a JOSE parser.
- **Nested JWTs remain replayable when copied verbatim**; TLS, storage hygiene, scope/audience, TTL, revocation, and DPoP/mTLS are complementary layers.
- **Standard Spring Security JWT decoders must not be assumed to validate nested JWEs**; implement per profile and test with real cryptography.
- **On key compromise or JWKS/KMS failure, fail closed**; never drop signatures, decryption tags, or switch token formats to avoid 401s.
- **Never log outer JWEs, inner JWSs, sensitive plaintext claims, or private keys.**

### Standard References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS Compact Serialization, signing input, protected headers, and signature validation.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWE Compact, `alg`/`enc`, authentication tag, encryption/decryption.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JWS signing and JWE key management/content encryption algorithms.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and §11.2 **Signing and Encryption Order**.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): issuer signing keys, recipient public/private keys, `kid`.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): validate all cryptographic operations, explicit typing, algorithm/key confusion, mutually exclusive JWT rules.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): `at+jwt`, issuer/audience/scope, RS access-token validation.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): trusted issuer and JWKS discovery.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): token theft, replay, refresh-token rotation, and sender constraints.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer transport, `invalid_token`, `insufficient_scope`, token leakage.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662) and [RFC 7009 — Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): opaque tokens/status/revocation.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): encrypted/signed ID tokens, registration/validation, issuer/audience/nonce.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449) and [RFC 8705 — OAuth 2.0 mTLS](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained access tokens.
- [Spring Security — JWT Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JwtDecoder, trusted issuer/JWKS, and claims validation.
- [Nimbus JOSE + JWT documentation](https://connect2id.com/products/nimbus-jose-jwt): JOSE/JWT parsing, JWS signing/verification, and JWE encryption/decryption APIs.
