# Never roll your own crypto protocol

A sound cryptographic algorithm **does not by itself make a sound security protocol**. An application can use AES-256, SHA-256, RSA-3072, or Ed25519 syntactically correctly and still leak data, allow identity impersonation, or suffer token replay if it **combines steps wrongly**, reuses nonces, omits identity/context bindings, exposes differing error responses, or lets an untrusted party dictate verification algorithms.

Suppose a team invents a login mechanism:

```text
Client:
  token = base64(userId + ":" + expiresAt + ":" + SHA256(secret + userId))

API:
  decode token
  if expiresAt > now and hash matches -> "authenticated"
```

On the surface, the system has a "secret", a "hash", and an expiration timestamp. Yet this is **not a standardized OAuth/OIDC/JWT protocol**—it fails to define a proper MAC algorithm, canonical encoding, field separation, audience, issuer, replay protection, key rotation, session management, token purpose, or revocation. It may also suffer from **ambiguous serialization**, misusing a plain hash for authentication, or accepting tokens across unintended APIs. Such a scheme **must not be deployed** as an authentication system.

A far safer design relies on **publicly analyzed, standardized protocols**, paired with **trusted libraries and explicit mandatory configuration**:

```text
Browser / Native App                  Authorization Server
        |                                      |
        | Authorization Code + PKCE           |
        |------------------------------------->|
        | authenticated subject + consent     |
        |<-------------------------------------|
        | authorization code (short-lived)    |
        |------------------------------------->|  token endpoint over TLS,
        | code + PKCE verifier                 |  client auth where appropriate
        |<-------------------------------------|
        | access token for orders-api          |
        |
        | Authorization: Bearer access_token
        v
     Resource Server
        |
        +-- verify issuer/key or introspect opaque token
        +-- verify token type, audience, expiry, scope
        +-- verify tenant/object-level authorization
        +-- check sender binding if required
        +-- reject invalid/revoked/replayed credentials
```

Even when following OAuth 2.0/OIDC properly, applications still must establish sound **trust boundaries, algorithm policies, issuer/audience checks, and token management**. **"Never roll your own crypto protocol" does not mean merely installing a library makes every vulnerability vanish**. It means never inventing custom encryption structures, key exchanges, authentication algorithms, token formats, or message sequences just to save effort; instead, **reuse standards plus vetted implementations, then configure and verify application-level decisions carefully**.

This lesson belongs to the **Cryptography** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Module scope covers trust models and lifecycles of JWT/opaque tokens and access/refresh tokens across authentication, authorization, and OAuth 2.0/OIDC; issuance, claim/scope/audience verification, storage, revocation, and preventing token theft or replay. The core theme is **"Never roll your own crypto protocol"** across the entire lifecycle of issuing and using security tokens.

## 1. Learning objectives

After studying this lesson, you will be able to:

1. Distinguish **cryptographic primitives**, **cryptographic constructions**, **protocols**, and **security application profiles**.
2. Explain why strong algorithms alone cannot guarantee **confidentiality, integrity, authenticity, freshness, authorization, and replay resistance**.
3. Describe the **threat model** of a token system: network attackers, malicious clients, token theft, compromised RSs, compromised keys, and misconfigurations.
4. Spot anti-patterns: custom `hash + secret` concatenation, unauthenticated encryption, DIY JWTs, custom OAuth callbacks, algorithm confusion, signature stripping, and token substitution.
5. Choose **TLS 1.3, OAuth 2.0 Authorization Code + PKCE, OpenID Connect, JOSE/JWT, JWE, mTLS/DPoP** for their intended roles instead of bespoke protocols.
6. Separate **encryption** from **signing/MAC** and **authentication/authorization**; enforce JWS/JWE and JWT/opaque boundaries.
7. Design **message bindings** tying client, issuer, audience, session, nonce, state, code verifier, key, endpoint, and HTTP method.
8. Understand how **canonicalization, encoding, nonce reuse, downgrades, error oracles, and side channels** break protocols.
9. Implement Java/Spring using **trusted frameworks and providers** instead of building custom token protocols; write security tests covering negative paths.
10. Know when to require **security review, protocol specialists, and interoperability testing**, and how to migrate legacy protocols safely.

## 2. Primitives, constructions, protocols, and profiles are four separate tiers

| Tier | Examples | Responsibility | Does not guarantee on its own |
| --- | --- | --- | --- |
| **Primitive** | AES block cipher, SHA-256, RSA, elliptic-curve operations | Base cryptographic math | Message formatting, nonces, handshakes, identities |
| **Construction / mode** | AES-GCM, HMAC-SHA256, HKDF, RSA-PSS | Combines primitives for AEAD, MAC, KDF, signatures | Who holds rights, protocol replay resistance |
| **Protocol** | TLS 1.3, OAuth 2.0 Authorization Code + PKCE, OIDC, mTLS | Message rules, roles, ordering, and bindings | Application business permissions or ops policies |
| **Application profile** | OIDC client registration, RFC 9068 JWT access-token profile, DPoP profile | Constrains algorithms, claims, endpoints, and use cases | Does not prevent XSS, log leaks, or broken object authorization |

### 2.1. Three distinct questions

1. **Are the primitive and construction safe under usage constraints?** For example, does AES-GCM avoid nonce reuse under the same key?
2. **Does the protocol uphold the intended security properties?** For example, is a request bound to the right session, client, nonce, and audience, or can a valid message from session A be accepted in session B?
3. **Does the application enforce authorization policy properly?** For example, an access token carries `scope=orders:read`, yet the API skips tenant validation and returns another tenant's orders.

A failure at any tier breaks security. You can never declare "we used AES-256 so the login protocol is secure."

### 2.2. Security properties to define precisely

| Property | Verification question |
| --- | --- |
| **Confidentiality** | Can a party lacking the key read the contents? |
| **Integrity** | Are data modifications detected reliably? |
| **Message authentication** | Was the message truly produced by a party holding the expected key/identity? |
| **Entity authentication** | Was the peer genuinely authenticated as the expected client, server, or end user? |
| **Freshness** | Does the message belong to the current transaction/time rather than an old copy? |
| **Replay resistance** | Can a previously captured valid copy be reused without authorization? |
| **Key confirmation / binding** | Were the right key, peer, and session agreed upon? |
| **Authorization** | Is this subject/client permitted to perform this action on this resource? |
| **Revocability** | Once revoked, how long can a token still pass RS checks? |
| **Downgrade resistance** | Can an attacker force peers onto weaker algorithms or profiles? |

A **digital signature** verifies message authenticity under a key, yet **does not stop replay**: a past request's signature remains valid when re-sent byte-for-byte. **TLS** protects transport yet **cannot determine which orders a client may read**. **OAuth consent** grants scopes yet **does not turn a bearer token into a sender-constrained credential**.

## 3. Why DIY protocol design carries hidden security costs

Cryptographic protocols must hold against **active adversaries**, not merely pass tests where "both client and server behave nicely." Attackers will:

- Submit malformed, out-of-order, duplicate-field, or oversized messages.
- Observe and copy valid messages to **replay** or mix across concurrent sessions.
- Mutate `client_id`, `redirect_uri`, `aud`, `alg`, `kid`, `scope`, or URLs to find weak bindings.
- Push systems into **outages, retries, race conditions**, or half-finished handshakes.
- Exploit parsers, timing/error oracles, and Unicode/URL/JSON/JWT encodings.
- Compromise one component like a browser, RS, or client **without** holding the AS private key.
- Abuse legacy algorithms kept alive during key rotation or migration.

When a newly invented protocol is tested only on happy paths, bugs hide inside **sequencing**, **missing bindings**, **cross-step state**, and **negative paths** rather than raw cipher math.

### 3.1. Both "rolling your own crypto" and "rolling your own crypto protocol" carry high risk

Two common mistakes:

```text
DIY primitive:
  Write custom AES/RSA/HMAC from scratch.

DIY protocol:
  Use standard AES/HMAC libraries,
  but invent handshake, nonce format, key exchange,
  packet order, token grant rules and replay semantics.
```

**Avoid both** in standard engineering projects. Truly novel protocols (research or specialized domains) demand formal security architecture, formal/informal cryptanalysis, peer review, test vectors, independent audits, and strict migration criteria—**never a hurried CRUD sprint task**.

### 3.2. Sound parts assembled wrongly

Suppose an API does:

```text
1) Encrypt userId with AES-CBC.
2) Send ciphertext to client.
3) Client returns ciphertext as login token.
4) Server decrypts and trusts userId.
```

Flaws: **AES-CBC encryption provides no ciphertext authentication**, no issuer/audience/expiry/scope, no anti-replay, and no grant/revocation semantics. Even though raw AES is unbroken, **this token design fails basic authentication requirements**.

Likewise, signing properly with an RSA API while ignoring algorithm/type or trust anchors still lets attackers submit forged JWTs signed by rogue keys. **Strong keys cannot rescue a broken protocol.**

## 4. Start from a threat model before picking technologies

You cannot evaluate a protocol from an algorithm list alone. First establish **who trusts whom, what assets need protection, and what the attacker controls**.

### 4.1. Example: API calls authenticated with an access token

```mermaid
flowchart LR
    U[End User] --> B[Browser or Native Client]
    B -->|Authorization Code + PKCE| AS[Authorization Server / OP]
    AS -->|Access token| B
    B -->|Authorization: Bearer| GW[API Gateway]
    GW --> RS[Orders Resource Server]
    RS --> DB[(Orders Data)]
    AS -->|JWKS or Introspection| RS
```

**Trust boundaries:**

1. **User-agent ↔ AS:** user authentication, login UX, state/nonce/PKCE, redirect URI.
2. **Client ↔ token endpoint:** TLS, single-use authorization code, PKCE verifier, client authentication when confidential.
3. **Client ↔ RS:** token transport, audience/scope, session, bearer theft / sender proof.
4. **RS ↔ AS/JWKS/introspection:** issuer trust, key validation, token active state.
5. **RS ↔ data:** tenant, ownership, object-level authorization.
6. **Services ↔ logs/telemetry:** prevent credential and PII exposure during debugging.

### 4.2. Explicitly document assumptions

| Assumption | Consequence if violated |
| --- | --- |
| AS private signing key remains secret | Attacker can forge tokens trusted under its public key |
| Client ties PKCE verifier to exact transaction | Intercepted authorization codes can be exchanged without PKCE |
| RS trusts only configured issuer's public keys | Attacker swaps JWKS/keys to forge accepted tokens |
| Token audience is enforced | Tokens for API A get accepted at API B |
| User consent/step-up finishes before issuance | Tokens issue prior to completed auth/authz gates |
| RS never logs raw bearer tokens | Leaked tokens replay outside legitimate channels |
| Active/revoked state stays fresh enough | Revoked tokens remain accepted due to stale cache |

### 4.3. Never bet security on "internal network secrecy"

Custom protocols often assume services trust each other simply by sharing a VPC. SSRF, a compromised service, leaked credentials, CI access, lateral movement, or proxy misconfiguration quickly breaks that assumption. **Network segmentation lowers blast radius, never replacing entity authentication, TLS, audience checks, or authorization**.

## 5. Prefer standardized, actively maintained protocols and profiles

Whenever a concrete security need arises, reach first for a **publicly reviewed matching standard**, never a homebrew "mini OAuth" or "TLS lite".

| Purpose | Sound standard choice | Avoid homebrewing |
| --- | --- | --- |
| Protecting client/server network traffic | **TLS 1.3** or policy-compliant TLS config | Custom XOR/AES+JSON over raw HTTP |
| External user login via OP | **OIDC Authorization Code + PKCE** with trusted client library | Email/hash strings passed in query parameters |
| Delegated API user authorization | **OAuth 2.0** under current security BCPs | Packing unverified `role=admin` inside tokens |
| Service-to-service authentication | OAuth Client Credentials / mTLS / workload identity per architecture | Shared "internal" password in a custom header |
| JWT signatures / interoperability | **JWS/JWT per JOSE**, RFC 8725, vetted libraries | Hand-rolled JSON + SHA-256 + Base64 "signatures" |
| Confidential JWT claims | **JWE** when profiled, or omit secrets/PII from JWTs | Raw AES-CBC ciphertext treated as identity proof |
| Checking token active status | **RFC 7662 introspection** | Caching boolean `tokenExists=true` with no revocation model |
| Revoking tokens | **RFC 7009** + grant/token-family policies | Deleting a frontend cookie and calling it revoked |
| Binding tokens to key holders | **mTLS-bound tokens / DPoP (RFC 8705/9449)** | Signing a custom `Device-ID` header with a guessable string |
| Deriving independent subkeys | **HKDF (RFC 5869)** / vetted KDFs where fitting | Ad-hoc `SHA256(master + purpose)` concatenation |
| Application-layer data encryption | **AEAD (AES-GCM / ChaCha20-Poly1305)** via managed crypto SDKs | Unauthenticated AES-ECB/CBC or reused IVs |
| Password storage | **Argon2id or PBKDF2/bcrypt/scrypt per policy** | Unsalted `SHA-256(password)` used like credentials |

**"Standard" does not mean turning everything on out of habit**: TLS 1.3, OAuth 2.0, and OIDC solve different problems; skip components you do not need. A pure service-to-service system may use mTLS/workload identity and OAuth Client Credentials **without any OIDC end-user login**.

### 5.1. Standards also carry versions and profiles

For example:

- OAuth 2.0 defines multiple grant types; **Implicit Flow** and Resource Owner Password Credentials are no longer default choices for modern applications.
- PKCE requires `S256` per best practice; sending a custom `code_verifier` header in your own API is not PKCE.
- JOSE/JWT supports numerous algorithms and serializations; **RFC 8725** governs validation, algorithm policy, and cross-JWT confusion.
- TLS requires strict trust anchors, cipher policies, and hostname verification; enabling HTTPS while disabling certificate verification breaks security.
- JWE lists many key-management and content-encryption algorithms; never enable legacy options solely for "compatibility".

Prefer **current specs and maintained implementations backed by security advisories and compatibility matrices**, never copying stale blog snippets and treating them as modern protocols.

## 6. Risk #1: building tokens from Base64, plain hashes, or raw encryption

### 6.1. Base64 provides zero security

```text
payload = base64url("{\"sub\":\"user-42\",\"role\":\"admin\"}")
```

Anyone holding the token can decode and fabricate new payloads. **Encoding is neither signing nor encryption.** Trusting payloads simply because they decode lets attackers rewrite roles freely.

### 6.2. Plain hashes cannot authenticate origin

```text
token = base64url(payload) + "." + hex(SHA256(payload))
```

Because SHA-256 is public, an attacker modifies the payload and recomputes the hash. **HMAC** uses a secret key to produce a MAC, yet rolling a custom HMAC token still forces you to design keys, serialization, issuer, audience, expiry, and replay policies; in OAuth, use a **vetted token service** instead of inventing formats.

### 6.3. `SHA256(secret || message)` is not HMAC

A frequent shortcut concatenates `secret + message` and takes SHA-256. That is **not standard HMAC**, and naive prefix-MACs built on Merkle–Damgård hashes risk length-extension flaws when misused. **HMAC** was standardized specifically to avoid that flaw class; when a MAC is needed, use library HMAC with high-entropy keys rather than ad-hoc constructions.

### 6.4. Encryption does not prove who issued a token

Encrypting a `user_id` string with AES and calling it a "session token" often lacks:

- **Integrity/authentication** if using non-AEAD modes.
- **Purpose/audience**: which API may accept it?
- **Time/TTL**: when does it expire?
- **Anti-replay**: how are old copies rejected?
- **Revocation**: how do RSs learn after logout/revocation?
- **Key rotation**: which key decrypts older tokens, and when does trust end?

Applications can use **high-entropy opaque reference tokens** issued and tracked server-side by the AS, or proper JOSE JWS/JWE standards. **Never invent raw ciphertexts as bearer authorization credentials.**

### 6.5. A signed JWT does not automatically authorize an API request

For a JWT:

```text
header.payload.signature
```

An RS must verify the **signature against pinned algorithm/key trust**, then check `iss`, `aud`, `exp`/`nbf`, token `typ`/purpose, scope/client/tenant, and resource authorization. A JWT validly signed for `profile-api` **must not work** at `payments-api` just because both share the AS.

## 7. Risk #2: hand-rolling encryption and authentication combinations

### 7.1. AES-ECB leaks structure

AES-ECB encrypts identical plaintext blocks into identical ciphertext blocks under the same key, exposing patterns. **Never use ECB for application data or token formats.** When confidentiality and integrity are needed, choose a standard AEAD.

### 7.2. Unauthenticated AES-CBC enables tampering and oracles

Encryption **does not automatically provide integrity**. If an API decrypts AES-CBC and distinguishes "bad padding" from "unknown user" errors, attackers can exploit an **error oracle** in certain models.

```text
BAD:
  ciphertext = AES-CBC(key, iv, plaintext)
  server accepts decrypted plaintext without authenticating it

PREFERRED:
  use vetted AEAD construction with key, nonce/IV, ciphertext,
  authentication tag and authenticated associated data (AAD).
```

Never invent ad-hoc "encrypt-then-hash", "MAC-then-encrypt", or "encrypt-then-MAC" packet formats. Each composition order carries subtle security conditions; **use standardized AEAD primitives and formats** instead of bespoke serialization.

### 7.3. AES-GCM imposes critical nonce invariants

With AES-GCM, **never reuse a `(key, nonce/IV)` pair**. Even a 256-bit key **cannot rescue nonce reuse**. Under AEAD, you must:

- Follow **library/protocol nonce strategies** enforcing strict per-key uniqueness.
- Verify the authentication tag **before touching plaintext**.
- Pass unencrypted authenticated context in `AAD` (such as version, tenant context, message type) per profile.
- Manage key rotation and persistent sequences when using counter-based nonces.
- Never slice or assemble tags, IVs, keys, or ciphertexts arbitrarily.

### 7.4. JWE is far more than calling `Cipher.doFinal`

JWE specifies key-management `alg`, content-encryption `enc`, protected headers, encrypted keys, IVs, ciphertexts, authentication tags, and serialization. Trying to mimic JWE by stuffing raw AES bytes into a 3-part JWT **breaks interoperability and profile guarantees**.

In nested signed-and-encrypted JWTs, content is typically JWS-signed first and then JWE-encrypted per profile. **Successful JWE decryption does not prove the issuer authored the claims**, since anyone holding a public encryption key can encrypt ciphertext; the RP must validate the inner JWS and claims per trust contract.

## 8. Risk #3: nonces, freshness, and anti-replay lacking bindings

A valid signature or MAC proves a **message was not modified**, not that it belongs to the **current transaction**. Attackers can copy valid requests or tokens and replay them.

### 8.1. A nonce is not just "any random number"

A nonce acts under **protocol-specific semantics**:

- In **AES-GCM**, the rule is a **unique `(key, nonce)` pair**.
- In **OIDC**, `nonce` binds an ID token to the RP's authentication request when used/required.
- In **DPoP**, the AS may issue server nonces for proofs, alongside proof `jti`/`iat` and HTTP bindings.
- In standardized challenge–response protocols, nonces stop stale responses from replaying in fresh sessions.

Adding a `"nonce"` JSON field proves nothing on its own. **The verifier must generate, track, or validate uniqueness/session binding per policy**.

### 8.2. Timestamps alone cannot prevent replay

```text
request = {
  "action": "transfer",
  "amount": 1000000,
  "timestamp": now
}
signature = Sign(privateKey, request)
```

If a server accepts signatures across a 5-minute window **without tracking one-time request IDs/nonces**, attackers can replay the exact request repeatedly during those 5 minutes. **Timestamps bound message age; they never enforce at-most-once execution.**

### 8.3. Request replay vs. token replay

- **Bearer access tokens:** copying an unexpired token lets an attacker send newly authorized requests unless sender constraints or other controls intervene.
- **Authorization codes:** short-lived, single-use, and PKCE/client-bound; stolen codes cannot be swapped outside their client/transaction.
- **Refresh tokens:** rotation, client binding, reuse detection, and revocation per policy.
- **DPoP proofs:** validate `htu`, `htm`, `iat`, `jti`, server nonce when required, and `ath`/key binding—not just signature.
- **Business commands:** idempotency keys and transactional guards may also be needed to avoid double-charging even under valid authentication.

**Never treat an access token's `jti` as a single-use per-API-request nonce**: access tokens normally authorize many API calls. Replay defenses must match **the credential and its semantics**.

### 8.4. State machines clarify when tokens may be issued

```mermaid
stateDiagram-v2
    [*] --> REQUEST_VALIDATED
    REQUEST_VALIDATED --> AUTHENTICATION_PENDING
    AUTHENTICATION_PENDING --> AUTHENTICATED: Subject verified
    AUTHENTICATED --> CONSENT_PENDING: Need consent
    CONSENT_PENDING --> APPROVED: Consent and policy complete
    AUTHENTICATED --> APPROVED: Valid pre-existing grant
    APPROVED --> CODE_ISSUED: Registered redirect + binding
    CODE_ISSUED --> CODE_CONSUMED: Valid one-time PKCE exchange
    AUTHENTICATION_PENDING --> DENIED: Fail or cancel
    CONSENT_PENDING --> DENIED: Deny or timeout
    DENIED --> [*]
    CODE_CONSUMED --> [*]
```

This is a simplified OAuth/OIDC code-flow state machine. Systems requiring MFA/step-up need dedicated states: **no edge may jump from `AUTHENTICATION_PENDING`, `CONSENT_PENDING`, or `STEP_UP_PENDING` straight to token issuance** before policy completion. Minting a cryptographically valid JWT **prior** to finishing auth/consent is a protocol state-machine bug, not a signing bug.

## 9. Risk #4: weak bindings to identity, channel, and context

### 9.1. Fields that must be bound

A sound protocol defines **exactly what a signature/MAC protects**:

| Binding | Example | Impact if omitted |
| --- | --- | --- |
| **Issuer** | `iss=https://id.example.test` | Tokens from another AS may be accepted |
| **Recipient/audience** | `aud=orders-api` | Tokens for API A accepted at API B |
| **Client** | `client_id=storefront-web` | Code/grant/token diverted to another client |
| **Subject** | `sub=user-42` after auth | Account/tenant swapping |
| **Transaction** | `state`, PKCE verifier, OIDC nonce | Cross-session callback/login replay |
| **HTTP method/URL** | DPoP `htm`/`htu` | Proof for GET replayed against POST/another endpoint |
| **Token hash** | DPoP `ath` | Valid proof paired with a different token |
| **Expiry/not-before** | `exp`, `nbf` | Tokens/messages live beyond intended lifetime |
| **Grant/scope** | `orders:read` | Privileges expanded post-issuance |
| **Tenant/resource** | Tenant A, order 42 | Cross-tenant / object ownership bypass |
| **Sender/key** | mTLS cert/`cnf`, DPoP thumbprint | Copied bearer token replayed off-device |

**An HMAC covering `amount` while omitting `currency` or `recipient` fails to protect the payment instruction.** Adopt standardized message-binding protocols or sign canonical payloads covering **every security-relevant field**.

### 9.2. Unknown key-share / identity misbinding

In key-exchange or federated login protocols, two parties can share a seemingly valid key or session while **disagreeing on who the peer is** if identities and transcripts are poorly bound—known in protocol analysis as **identity misbinding / unknown key-share**.

Rely on **TLS with hostname/certificate validation**, OAuth client registrations, redirect-URI/issuer bindings, and standardized proofs rather than inventing "server sends nonce, client signs it, done" handshakes.

### 9.3. Never derive trust from user-controlled key IDs

JWT `kid` picks a public key **from a configured trust set**; it is not a self-certified credential. Fetching external URLs from `jku`/`x5u` without pinning risks **key substitution, SSRF, and data exfiltration**.

```text
BAD:
  read JWT header.jku from unverified token
  download that JWKS
  verify signature using attacker's key

GOOD:
  trusted issuer/profile configured out-of-band
  JWKS URI pinned to issuer registration / trusted discovery
  key selected by kid inside that trusted key set
  algorithm, type, issuer, audience and claims all checked
```

### 9.4. Channel binding is not everything

TLS encrypts and authenticates the transport channel, yet if a bearer token leaks through browser XSS, logs, or analytics, an attacker replays it over **another TLS session**. When threat models require copy resistance, mTLS-bound access tokens or DPoP bind tokens to sender keys/certificates. **Both still require proof verification**, not merely reading `cnf` inside a token.

## 10. Risk #5: protocol downgrades and algorithm confusion

### 10.1. Header algorithms are not policy

```text
JWT header:
  alg = HS256 | RS256 | PS256 | ES256 | none
  kid = arbitrary-string
```

Headers are parsed **before signature verification** and come from the sender. Verifiers must treat `alg`/`kid` purely as **values to match against trusted policy**, never letting them widen the algorithm allowlist or pick keys arbitrarily.

### 10.2. `alg=none` and HS↔RSA confusion

Well-known failure modes:

- Accepting `alg=none` and treating unsigned JWTs as authenticated.
- Accepting `HS256` when expecting asymmetric RSA, passing **public RSA key bytes** as the HMAC secret.
- Picking algorithms/keys from an attacker's JWT without pinning issuer or token type.
- Accepting an OIDC ID token in place of an OAuth access token due to shared issuer/keys.

**Defenses:** pin allowed algorithms per issuer/profile, enforce key types and minimum sizes, remove generic HMAC secret fallbacks, validate `typ`/audience, and guard against cross-JWT confusion per **RFC 8725**.

### 10.3. Never create silent protocol version fallbacks

Retrying `HS256` after `PS256` verification fails—or "skipping signatures for legacy providers"—is a **security downgrade**. Migrations may temporarily permit two algorithms **only with explicit issuer, key ID, token profile, expiration dates, and security approval**.

### 10.4. Watch out for canonicalization bugs

Two systems can view **logically identical JSON objects** yet sign different byte sequences:

```json
{"amount":100,"currency":"VND"}
```

and

```json
{ "currency": "VND", "amount": 100 }
```

Field order, whitespace, number formatting, Unicode normalization, duplicate JSON keys, and character encodings all alter bytes. Rolling a custom "canonical JSON signer" invites **parser differentials** between client and server.

**JWS signs the exact JOSE-encoded byte segments**; libraries construct and verify the true signing input. Never "parse then re-serialize JSON as you like before verifying" outside explicit specs. For custom signed business messages, adopt a **standardized canonical format with test vectors and security review**, never an invented one.

## 11. Risk #6: homemade key derivation and weak key separation

A master secret can derive child keys, yet you **must not** write:

```text
tokenKey = SHA256(masterKey + "token")
cookieKey = SHA256(masterKey + "cookie")
dbKey = SHA256(masterKey + "database")
```

This is an unproven custom construction with ambiguous serialization. When deriving keys from high-entropy key material, use **HKDF (RFC 5869)** or a standardized profiled KDF with proper **salt, context/info, and output length**. For user passwords, **never substitute HKDF for slow password hashing**; use memory-hard hashing like Argon2id or an approved password KDF.

### 11.1. What is domain separation?

**Domain separation** keeps one piece of key material from serving unintended functions. Example:

```text
master key (KMS-managed, high entropy)
  |
  +-- HKDF context: "jwt-signature-v1" -> K_sign
  |
  +-- HKDF context: "audit-mac-v1"     -> K_audit
  |
  +-- HKDF context: "token-digest-v1"  -> K_lookup
```

This is a **conceptual diagram**, not an instruction to derive all signing keys via HKDF. For RSA/EC private signing keys, **keypair generation must follow algorithm/provider procedures**, never slicing raw HKDF bytes into RSA/EC keys. Often the cleanest, safest pattern is provisioning **independent purpose-scoped keys inside KMS/HSM**.

### 11.2. Key reuse erodes trust boundaries

Never share a single HMAC secret simultaneously for:

- JWT HS256 signing.
- Webhook signatures.
- Cookie session integrity.
- Opaque token database lookups.
- Password-reset link MACs.

If a webhook verifier knows the shared secret, it could forge MACs for other functions sharing format/keys. **Isolate keys by use case, environment, issuer, client, and trust boundary**, rather than adding string prefixes while sharing universal signing authority.

### 11.3. Key size/entropy cannot save leaked keys

A 32-byte CSPRNG HS256 secret resists brute force, yet fails immediately if **logged in CI, bundled in a mobile binary, or shared across dozens of RSs**. Key management requires:

- Generating/rotating via CSPRNG or proper KMS/HSM.
- Keeping secrets in a secret manager and signing keys non-exportable where supported.
- Granting **sign** solely to issuers and **verify** to RSs (public keys with asymmetric crypto).
- Separating dev, test, staging, and production keys.
- Keeping secrets out of backups, logs, metrics, crash dumps, traces, and tickets.
- Maintaining emergency distrust/rotation runbooks.

### 11.4. Random bytes and IDs

Cryptographic randomness requires a **CSPRNG**—never `Math.random()` or predictable timestamps for access tokens, session secrets, nonces, or challenges. Yet CSPRNG **alone does not guarantee uniqueness** for counter-based AEAD IVs or anti-replay tracking; enforce protocol-specific state and quotas too.

## 12. Risk #7: processing order and error channels

Even when every primitive is standard, **check ordering** matters.

### 12.1. Never trust plaintext before tag authentication finishes

In an AEAD flow:

```text
Receive: header + nonce + ciphertext + tag
    |
    v
Validate message/frame length and allowed algorithms
    |
    v
Authenticated decryption: verify tag
    |
    +--> failure: reject without using any plaintext
    |
    v
Process plaintext only after integrity/authenticity succeeds
```

Never decrypt CBC and run business logic before checking the MAC. Never discard tag verification because "the JSON parsed cleanly." With streaming AEAD, check carefully when plaintext becomes authenticated per **library and profile**.

### 12.2. Never turn an unverified JWT parse into an authenticated principal

Libraries may expose **unverified JWT parsing** to inspect headers or debug. That data remains **untrusted**.

```java
// WRONG: decoding claims directly into a session.
var claims = decodeJwtPayloadWithoutVerification(token);
if (claims.containsKey("sub")) {
    createUserSession(claims.get("sub"));
}
```

Instead, **verify JWS under trusted keys/algorithms, issuer, audience, expiry, token type, and policy** before creating any authenticated principal. A well-formatted `sub` proves nothing about identity.

### 12.3. Error messages are part of the protocol

If a server responds:

```text
"wrong RSA key"        -> 401
"padding invalid"      -> 400 with long detailed body
"user identifier valid"-> 403
"token MAC wrong"      -> 500
```

then **differing error shapes, timings, and side effects** can leak oracle signals under some threat models. Do not broadcast distinctions like "token exists", "bad signature", or "valid user" publicly. Log **safe audit reason codes** internally while returning standardized public errors (such as RFC 6750 `invalid_token`) devoid of credentials or key material.

### 12.4. Constant-time comparison and side channels

Whenever comparing **secret MACs/digests** directly, use timing-resistant platform APIs rather than early-return byte loops. Even so, **constant-time comparison cannot fix a flawed protocol**; use full vetted crypto libraries and ensure error/branch paths do not leak outcomes separately.

### 12.5. Invalid states must fail closed

All of the following must **deny access**:

- Unreachable trusted keys or JWKS.
- Invalid signature, MAC, or AEAD tag reported by crypto library.
- Algorithm outside the allowlist.
- Missing or mismatched audience, issuer, or token type.
- Mismatched PKCE verifier, `state`, or OIDC `nonce`.
- Incomplete consent or MFA/step-up gates.
- Introspection outage lacking trusted active state when mandated.

Never write a fallback `"catch (Exception e) -> allow as internal request"`.

## 13. Never hand-write OAuth/OIDC flows

OAuth 2.0/OIDC are full **authorization and authentication protocols**, not just "mint a JWT after checking a password".

### 13.1. Authorization Code + PKCE enforces multiple bindings

Key steps:

```mermaid
sequenceDiagram
    actor U as End User
    participant C as OAuth Client / RP
    participant AS as Authorization Server / OP
    participant RS as Resource Server
    C->>C: Generate state + S256 code_verifier/challenge
    C-->>U: Redirect to trusted /authorize
    U->>AS: Authorization request + registered redirect
    AS->>U: Authentication + MFA/consent as required
    U-->>AS: Complete required steps
    AS->>AS: Check client/subject/scope/resource/policy
    AS-->>C: Authorization code + state through callback
    C->>C: Validate state and expected issuer/transaction
    C->>AS: POST /token, code + verifier + client authentication if required
    AS->>AS: Consume one-time code, verify PKCE, bindings, grant state
    AS-->>C: Access token (+ ID/refresh token if allowed)
    C->>RS: Send access token for RS audience
    RS->>RS: Verify issuer/type/audience/time/scope/policy
    RS-->>C: Authorized response or deny
```

When hand-rolling a callback that "reads `?code=...` and posts to `/token`", developers routinely omit:

- `state` and browser transaction binding for login CSRF defense.
- `code_verifier`/`code_challenge=S256` and single-use code checks.
- Exact registered `redirect_uri` enforcement against open redirects.
- Expected authorization server issuer binding for multi-AS mix-up defense.
- Confidential client authentication at the token endpoint.
- User auth, MFA/step-up, consent, and grant authorization gates.
- OIDC `nonce` and ID token validation where required.
- Token storage, rotation, revocation, and callback URL/referrer/log hygiene.

### 13.2. `state`, `nonce`, and PKCE do not substitute for one another

| Element | Binding / role | Does not replace |
| --- | --- | --- |
| **`state`** | Client binds authorization response to transaction/user-agent state and defends against CSRF | PKCE verifier / token audience |
| **PKCE** | Binds code exchange to the client holding `code_verifier` | User consent, OIDC nonce, client identity |
| **OIDC `nonce`** | Binds ID token to authentication request when sent/required | Exact redirect URI, PKCE |
| **`iss` / AS binding** | Prevents authorization server / issuer mix-up | Scope / resource authorization |
| **`aud`** | Designates target client or RS | Revocation, sender proofs |

Never "optimize" by reusing **one random string** across all fields when profiles assign distinct semantics. Maintain separate transaction artifacts with proper TTLs and storage.

### 13.3. Standard protocol structure at the token endpoint

Typical OAuth 2.0 token endpoint request:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic CLIENT_CREDENTIALS_TEST_PLACEHOLDER

grant_type=authorization_code&code=CODE_TEST_ONLY&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=VERIFIER_TEST_ONLY
```

This is an **illustrative pattern** using non-functional placeholders. Never invent custom JSON token-endpoint formats while claiming OAuth compliance, and never leak codes, verifiers, or refresh tokens in URLs or logs.

### 13.4. Start with standardized client SDKs and AS frameworks

**In Java/Spring**, adopt Spring Security OAuth2 Client / OIDC Login for RPs, Spring Security Resource Server for APIs, and a maintained Authorization Server framework if you genuinely operate an AS. **Never hand-code JWT minting inside a `/login` controller** when federated OAuth 2.0/OIDC is the goal.

You still must configure properly:

- Environment-specific issuer URIs and client registrations.
- Exact redirect URIs and trusted reverse-proxy headers.
- PKCE `S256` matching library version and profile.
- Secret persistence and HTTP/TLS timeouts.
- Audience, scope, and tenant validation.
- Logout, refresh rotation, and revocation/fail-closed behavior.

## 14. Java/Spring: OIDC RP example instead of custom login schemes

A server-side Spring Boot application might configure:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          corporate-id:
            provider: corporate-op
            client-id: storefront-web
            client-secret: REPLACE_WITH_MANAGED_SECRET
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - profile
        provider:
          corporate-op:
            issuer-uri: https://id.example.test
```

This is an **illustrative config** without real secrets. Spring Security versions vary in PKCE/nonce/provider defaults—verify **PKCE `S256`** is active per security profile even for confidential clients. Never use `http://localhost` callbacks in public production.

### 14.1. Filter chain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OidcLoginSecurity {
    @Bean
    SecurityFilterChain web(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/", "/public/**", "/error").permitAll()
                .anyRequest().authenticated())
            .oauth2Login(Customizer.withDefaults());

        return http.build();
    }
}
```

This filter chain is **not complete production config**. Configure session cookies, CSRF, forwarded headers, token security, app roles, and tenant rules. **Never graduate from "hand-rolled OAuth" to "installing a framework and disabling CSRF, state, nonce, or JWT verification to silence errors".**

### 14.2. Using framework-verified `OidcUser`

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class IdentityController {
    @GetMapping("/me/identity-key")
    String identityKey(@AuthenticationPrincipal OidcUser user) {
        if (user == null || user.getIdToken() == null) {
            throw new IllegalStateException("OIDC login required");
        }
        // Illustration: identity requires both issuer and subject.
        // Production should map to an internal user ID, avoiding raw exposures.
        String issuer = user.getIdToken().getIssuer().toString();
        String subject = user.getSubject();
        return issuer + "|" + subject;
    }
}
```

**Never use email as an immutable identity key**, as emails change or collide across OPs. `OidcUser` here reflects a **verified OIDC login**, never unvalidated JSON input.

### 14.3. Successful login does not grant API permissions automatically

OIDC tells you the OP authenticated the user; resource access still requires membership, scopes, and tenant/object ownership. Never treat `name`, `email_verified`, or an unmapped role claim as admin authorization.

## 15. Java/Spring: Resource Servers never hand-roll JWT verifiers

For JWT access tokens, **never `split(".")` and trust claims**. Spring Resource Server handles signature/issuer/time verification via `JwtDecoder` and validators, while your app pins audience, algorithms, and token types per policy.

### 15.1. Issuer configuration for a JWT RS

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.test
```

Declaring `issuer-uri` alone **does not guarantee** audience, `typ`, or organizational crypto policies are enforced. Add explicit validators and configuration.

### 15.2. Pinning algorithm and audience

```java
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

@Configuration
public class OrdersJwtValidation {
    private static final String ISSUER = "https://id.example.test";

    @Bean
    JwtDecoder ordersDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri("https://id.example.test/oauth2/jwks")
            .jwsAlgorithm(SignatureAlgorithm.PS256)
            .build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
            JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audience = jwt ->
            jwt.getAudience().contains("orders-api")
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error("invalid_token", "Wrong audience", null));

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(issuerAndTime, audience));
        return decoder;
    }
}
```

**Limits of this example:** pinning `PS256` and issuer/aud does not automatically enforce JWT access-token `typ`, tenant isolation, action scopes, resource ownership, sender proofs, or revocation. RSA modulus policy, key usage, and JWKS rotation also need review against your Spring/Nimbus versions. Pair it with **endpoint security rules**:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/v1/orders/**").hasAuthority("SCOPE_orders:read")
    .anyRequest().denyAll())
.oauth2ResourceServer(oauth -> oauth.jwt(
    org.springframework.security.config.Customizer.withDefaults()))
```

This is a **DSL fragment**, not a complete class, and does not cover write methods. Production APIs must validate `aud`, `typ`, method/action scopes, and tenant/ownership checks. A validly signed token that expired or targets a different API must still be rejected.

### 15.3. Opaque access tokens via introspection

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://id.example.test/oauth2/introspect
          client-id: orders-api-introspector
          client-secret: TEST_PLACEHOLDER_FROM_SECRET_MANAGER
```

The RS needs no custom opaque-token format or JWT parsing. It invokes RFC 7662 introspection with **RS authentication**, checks `active` plus metadata/policy, and honors caching/revocation budgets. **`active=true` does not replace `aud`, scope, or tenant authorization**, and introspection outages must never default to allow.

### 15.4. Frameworks still require negative-path tests

One test for "valid access JWT → 200" proves little. Test `alg=none`, wrong issuer/audience/type, expired tokens, insufficient scope, mismatched `kid`, JWKS outages, ID tokens sent to RSs, inactive opaque tokens, and revoked access tokens.

## 16. Java/JCA: use AEAD properly without turning it into a custom token protocol

When **application data encryption** (such as data at rest) is genuinely needed and no higher-level SDK applies, use **authenticated encryption** from a maintained JCA provider instead of custom ciphers. The snippet below shows a **single in-process encryption**, not a complete storage/transport token protocol:

```java
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import java.security.SecureRandom;
import java.nio.charset.StandardCharsets;

final class SingleMessageAeadExample {
    static final int GCM_IV_BYTES = 12;
    static final int GCM_TAG_BITS = 128;

    static byte[] encryptOnce(
        byte[] plaintext,
        byte[] authenticatedContext,
        SecretKey key
    ) throws Exception {
        byte[] iv = new byte[GCM_IV_BYTES];
        new SecureRandom().nextBytes(iv);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
            new GCMParameterSpec(GCM_TAG_BITS, iv));
        cipher.updateAAD(authenticatedContext);

        byte[] ciphertextWithTag = cipher.doFinal(plaintext);

        // Illustrates encrypting one message only. Never assemble into a custom token.
        // Production needs version/format/keyId/IV/AAD framing, replay/rotation policies,
        // and full decryption/authentication handling.
        return ciphertextWithTag;
    }
}
```

**Important boundaries:** this example **does not even return `iv`**, since it illustrates only the AEAD call rather than a decryptable production wire format. Persisting or transmitting ciphertext demands a structured envelope carrying IV, key reference, version, and AAD framing while guaranteeing `(key, IV)` **is never reused** across restarts or multiple nodes. For high-throughput workloads risking random-IV collisions, evaluate volume bounds or adopt **managed envelope encryption / a JWE SDK** rather than inventing a wire format. Never use raw `Cipher` directly to mint bearer access tokens.

### 16.1. AEAD tag failures must reject outright

```text
Decrypt with correct key, IV and exact AAD.
If authentication fails:
   reject message, do not expose plaintext,
   do not retry without tag or switch to CBC.
```

Crypto APIs throw exceptions like `AEADBadTagException`; never catch them and proceed with unverified output. When AAD encodes a tenant ID, **pass the trusted tenant context** resolved by the application—never read tenant IDs straight out of untrusted ciphertext envelopes to bypass isolation.

### 16.2. KDFs, keys, and providers

Never derive AES keys via `SHA256(password)` and claim AES-256 security. Provision keys from a CSPRNG/KMS or standardized KDF anchored in high-entropy secrets, enforce rotation/ACLs, and verify provider support. Separate keys across message domains wherever practical.

## 17. JOSE: follow JWS/JWE profiles instead of inventing serialization

### 17.1. JWS Signing Input follows strict bytes

In JWS compact serialization, signing input is:

```text
BASE64URL(UTF8(protected_header)) + "." + BASE64URL(payload)
```

Special profiles/options apply their defined semantics. **Never parse JSON and re-serialize/normalize arbitrarily before verifying** outside the spec; the signature covers the **exact transmitted byte representation**, not an "equivalent JSON object".

### 17.2. JWK/JWKS and trust anchors

```json
{
  "kty": "RSA",
  "kid": "issuer-signing-key-1",
  "use": "sig",
  "alg": "PS256",
  "n": "PUBLIC_MODULUS_BASE64URL_PLACEHOLDER",
  "e": "AQAB"
}
```

This is an illustrative public JWK; the placeholder `n` is not a real modulus. RS/RP instances select keys **within a trusted issuer's JWKS**, checking key type/length/algorithm policy, signature, and claims. **Never fetch `jku` from attacker tokens**, and never expose RSA private fields (`d`/`p`/`q`) in public JWKS.

### 17.3. Token type separation

| Token | Intended consumer | Must never be used as |
| --- | --- | --- |
| **OIDC ID token** | RP/client verifying user authentication | Bearer access token calling business APIs |
| **OAuth access token** | Target RS matching `aud` and scopes | RP login proof solely by reading `sub` |
| **Refresh token** | Client sending to AS token endpoint | Credential calling business RSs |
| **Client assertion JWT** | AS authenticating OAuth client | User/API access token |
| **DPoP proof JWT** | AS/RS checking per-request proof | Replacement for an access token |
| **Signed webhook message** | Webhook receiver authenticating producer | Proof a user may access APIs |

**Sharing ES256 or PS256 never makes tokens interchangeable.** Profiles need distinct explicit `typ`/claims, audience, issuer, key trust, and validation logic.

### 17.4. JWE key management differs from JWS signing

In JWE, `alg` specifies **key management** and `enc` specifies **content encryption**:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "typ": "JWT"
}
```

A JWE decrypted by an RP's private key **does not prove the OP signed the claims**. If the profile requires issuer authentication, verify the nested JWS or an equivalent standardized guarantee. Reject legacy `RSA1_5`, AEAD tag bypasses, and dynamic algorithm downgrades.

## 18. Protocol composition: bugs hide in the seams between systems

An app can assemble **TLS + OAuth + JWT + API gateway** yet wire the pieces together unsafely:

```text
Browser obtains access token for profile-api
    |
    v
API Gateway verifies signature and exp only
    |
    v
Orders API trusts gateway header "X-User-ID"
    |
    v
Orders API returns cross-tenant order because audience/tenant unchecked
```

Nothing broke in "AES" or "RSA"—the flaw sits at **trust boundaries and protocol composition**.

### 18.1. Gateway-asserted headers require strict provenance

If a gateway injects `X-User-ID` or `X-Scopes` for downstream services:

- Only backends **isolated behind the trusted gateway** may accept those headers.
- The gateway must **strip/overwrite** identically named headers coming from external callers.
- Backends must enforce mTLS/network authentication proving the gateway origin, or validate tokens directly.
- Gateway/RS must verify issuer, audience, token type, expiry, and policy.
- Tenant/ownership authorization remains mandatory even with an asserted user-ID header.

Naming a header `X-Secure-Principal` does not turn it into cryptographic proof.

### 18.2. HTTP request signing must cover all meaningful context

When business logic genuinely requires signed HTTP requests outside OAuth, never sign only the body while leaving HTTP method, path, host, and context unsigned. Prefer **RFC 9421 HTTP Message Signatures** or a reviewed profile specifying covered components per threat model, timestamps, nonces, key IDs, signature algorithms, canonicalization, and replay tracking.

**Never roll** `X-Signature = SHA256(secret + body)` as universal request authentication; equally, HTTP Message Signatures alone do not replace OAuth authorization or tenant policies.

### 18.3. Message queues and async jobs

A validly signed/MACed `orderPaid` event can still be replayed across a queue if consumers lack **event ID/idempotency state**, issuer/producer trust, tenant binding, and retention policies. Never treat "signed JWT" as a guarantee of exactly-once event processing.

### 18.4. File uploads, callbacks, and redirects

During OAuth callbacks, `code`/`state` pass through browser navigation; loading third-party scripts or logging full callback URLs leaks authorization codes. **Protecting token transport and callbacks** is core protocol engineering—stronger signatures alone cannot fix it.

## 19. Is it ever acceptable to invent a new protocol?

For typical commercial or learning applications, **the default answer is no**. Only when specialized constraints genuinely defy existing standards should a team escalate from an implementation task to a **dedicated security protocol engineering project** with independent review.

### 19.1. Minimum bar before designing a new protocol

1. **Written business/security justification** proving existing standards fall short.
2. **Complete threat model:** adversaries, capabilities, trust anchors, assets, and operational assumptions.
3. **Formal security goals:** authentication, secrecy, integrity, freshness, replay, forward secrecy if needed, compromise blast radius.
4. **Exact message spec:** serialization/canonicalization, versions, transcripts, identities, channels, key IDs, nonce rules, bounds.
5. **Cryptographic design:** standardized primitives/constructions only—never bespoke math.
6. **Independent cryptographic review** plus qualified red-team and peer review.
7. **State-machine tests**, fuzzing, test vectors, interop fixtures, negative paths, and formal verification where warranted.
8. **Full key lifecycle:** generation, distribution, rotation, compromise recovery, algorithm agility.
9. **Migration, versioning, downgrade defense**, and invalidation of legacy sessions/tokens.
10. **Operational readiness:** log redaction, rate limits, monitoring, incident runbooks, clear policy ownership.

Even after all these steps and formal sign-off, a custom protocol demands far greater assurance and maintenance effort than adopting an established standard.

### 19.2. Do not confuse custom business workflows with rolling your own crypto

Applications freely design business APIs like `POST /orders`, state machines, and access rules. Whenever you need:

- **Authentication:** use standardized OIDC / mTLS / workload identity.
- **Authorization:** use OAuth access tokens, scopes, and object-level policy.
- **Network confidentiality/integrity:** use TLS or managed messaging security.
- **Credential signing:** use JOSE/JWS or standardized message signing.
- **Encryption at rest:** use KMS / AEAD SDKs / envelope encryption.

Designing an order workflow is application engineering; inventing a custom handshake, cryptographic token format, or key-exchange scheme is **rolling your own crypto protocol**.

## 20. Pre-code design review checklist

During architecture review, verify every item with **documented artifacts and test criteria**:

| Question | Evidence required |
| --- | --- |
| Does an existing standard cover this? | Selected RFC/profile/library and rationale |
| Who are issuer, client, RS, RP, and end user? | Roles and trust-boundary diagram |
| Which inputs are attacker-controlled? | Threat model and untrusted-input inventory |
| Which keys/credentials are truly secret? | KMS/HSM/IAM trust matrix |
| Which messages require protection? | Confidentiality, integrity, and auth properties |
| How are nonces and replays handled? | State/TTL/single-use/replay cache per profile |
| What exact bytes are signed/MACed? | Message-binding and canonicalization spec |
| Where do `alg` and keys come from? | Explicit algorithm policy and trusted issuer registry |
| Can tokens cross contexts? | Token-type, audience, and issuer tests |
| Where sits the authentication gate? | State machine blocking pre-auth issuance |
| Where sit consent and authz gates? | Grant, scope, and resource policies |
| How do key rotation and revocation work? | End-to-end tests and time-to-deny budgets |
| How are errors and outages handled? | Fail-closed behavior and bounded retries |
| Can secrets leak into logs? | Redaction tests and retention controls |
| How are migration and legacy interop handled? | Time-bounded deprecation path and test vectors |

### 20.1. Red flags that should halt implementation for review

Stop immediately if anyone says:

- "It's just an internal token; we don't need OAuth."
- "Base64 already looks unreadable."
- "AES-256 is super strong, so we don't need a MAC."
- "`SHA256(secret + payload)` is enough; HMAC is overkill."
- "Writing an OAuth callback by hand is only 30 lines."
- "The JWT header says `alg`, so we verify with whatever it asks for."
- "The whole company uses one provider, so skip issuer/audience checks."
- "We have a timestamp, so replay is impossible."
- "TLS is enabled, so copied tokens can't work elsewhere."
- "JWTs don't need revocation because the signature stays valid."
- "If KMS times out, fall back to a hardcoded signing key."
- "Allow requests when introspection fails so uptime never drops."

Every statement hides a **broken assumption about security properties or trust boundaries**. Return to established standards, formalize requirements, and cover them with tests.

## 21. Even standard libraries fail when misused

### 21.1. A dependency is not a security policy

A JOSE library might implement `HS256`, `RS256`, `PS256`, `ES256`, and `none`. Applications **must never permit all of them**; policy selects valid algorithms/types and enforces issuer, key, and claim checks. Similarly, TLS libraries offer flags to skip hostname verification—flipping that flag destroys server authentication.

### 21.2. Versioning and patching matter

OAuth/OIDC/JOSE libraries receive advisories covering parsers, JWT validation, redirects, JWKS fetching, and caching. Maintain:

- A dependency inventory and SBOM.
- Pinned dependency versions with regular security updates.
- Auditing of transitive dependencies.
- Monitoring of upstream security advisories.
- Regression test suites before and after upgrades.

Never fork a library to rip out validations just to "save CPU cycles".

### 21.3. Interoperability tests must go beyond happy logins

When AS and client run different vendor stacks, verify:

- PKCE `S256`, `state`, `nonce`, and issuer bindings.
- Client authentication at the token endpoint.
- Algorithm/key registrations and JWKS rotation.
- ID token claims, `azp`, and `auth_time` where profiled.
- Access JWT `typ`/`aud`/scope or opaque introspection.
- Refresh rotation/reuse detection, revocation, and logout flows.
- Standard error behaviors (`invalid_grant`, `invalid_client`, `invalid_token`, `consent_required`).

Providers differ slightly in exact error payloads or optional logout details when left open by specs—yet **every validation failure must fail closed**.

## 22. Test matrix: catching "right crypto, wrong protocol"

Confirm the system **has not built a weak bespoke protocol** by running **positive and negative tests** across boundaries: parser, crypto, trust, transactions, replay, authorization, revocation, errors, and deployment. These rows represent **design targets**, not a turnkey automated suite.

| # | Scenario | Expected outcome |
| --- | --- | --- |
| 1 | Valid OIDC Authorization Code + PKCE S256 | RP checks transaction + ID token and establishes login per policy |
| 2 | Authorization callback omits `state` | Never exchanges code or creates session |
| 3 | Callback `state` mismatches | Rejected; no login |
| 4 | Session A authorization code replayed in session B | Transaction/PKCE binding fails |
| 5 | Authorization code submitted a second time | AS token endpoint rejects |
| 6 | Wrong PKCE `code_verifier` | No tokens issued |
| 7 | PKCE `plain` used where policy mandates `S256` | Rejected or never accepted |
| 8 | Unregistered `redirect_uri` | AS refuses redirect |
| 9 | Authorization response naming unexpected issuer | RP rejects mix-up |
| 10 | User authentication incomplete | AS issues no code or token |
| 11 | MFA/step-up still pending | No token minted prior to assurance gate |
| 12 | User declines consent | Corresponding grant denied |
| 13 | Consent preview shown pre-login | No durable grant stored before verified subject |
| 14 | `prompt=none` when consent is required | Returns OIDC error; never silently approves |
| 15 | Client Credentials issues service token | RS never treats service token as an end-user login |
| 16 | Active access token with valid `iss`/`aud`/scope | RS authorizes per resource policy |
| 17 | Access token with invalid signature | RS rejects |
| 18 | JWT `alg=none` | RS/RP rejects protected token |
| 19 | JWT `alg=HS256` when `PS256` expected | Algorithm confusion rejected |
| 20 | 1024-bit RSA key under JWS policy | Weak key rejected |
| 21 | ES256 token with mismatched EC curve | Rejected |
| 22 | `kid` missing from trusted issuer JWKS | Fails closed after bounded refresh |
| 23 | Issuer A and B share `kid` | Issuer B's key never verifies Issuer A |
| 24 | JWT `jku` points to attacker host | Never fetches or trusts rogue key URL |
| 25 | Public JWKS exposes private key fields | Security gate FAILS; rotate/incident response |
| 26 | ID token sent to RS instead of access token | Wrong token type/audience rejected |
| 27 | Refresh token sent to RS | Rejected |
| 28 | DPoP proof sent instead of access token | Rejected |
| 29 | Access JWT `aud=profile-api` sent to Orders API | Rejected |
| 30 | Access JWT `scope=orders:read` calls write endpoint | 403 / insufficient scope |
| 31 | Valid access JWT for wrong tenant | Denied by resource policy |
| 32 | ID token `aud` names another client | RP rejects |
| 33 | OIDC ID token valid signature with mismatched `nonce` | RP rejects when nonce required |
| 34 | OIDC UserInfo `sub` differs from ID token `sub` | RP refuses to merge identities |
| 35 | Expired JWT `exp` | Rejected |
| 36 | Future JWT `nbf` | Rejected |
| 37 | JWT missing mandatory profile claim | Rejected per profile |
| 38 | Validly signed JWT whose grant was revoked | RS denies per revocation-aware security goal |
| 39 | Opaque token introspection `active=false` | RS denies despite HTTP 200 response |
| 40 | Introspection returns string `active="true"` | Strict parser rejects |
| 41 | AS introspection times out | Never fails open |
| 42 | JWKS endpoint outage | Never disables signature validation |
| 43 | HSM signing outage | AS refuses fallback to unsigned/weak key |
| 44 | Hardcoded predictable HMAC secret | Static/config review FAILS |
| 45 | Signing secret shared between webhooks and JWTs | Key-separation policy FAILS |
| 46 | JWT parser receives duplicate JSON claims | Strict parser/profile prevents ambiguity |
| 47 | Unsupported `crit` header parameter | Rejected |
| 48 | JSON keys reordered without re-signing | Never "fixes" or overlooks invalid signature bytes |
| 49 | Divergent Unicode normalization across signer/verifier | Rejected or unified under canonical profile |
| 50 | AES-GCM reuses `(key, nonce)` | Crypto protocol check FAILS |
| 51 | Corrupted AES-GCM tag | Rejects without exposing plaintext |
| 52 | Observable difference between CBC padding vs. MAC errors | Security review rejects oracle |
| 53 | Valid JWE decrypts to invalid inner JWS | RP rejects identity per signed profile |
| 54 | `enc=A256GCM` with wrong CEK length | Rejected |
| 55 | JWE `alg`/`enc` outside allowlist | Rejected |
| 56 | Valid DPoP proof signature with wrong `htu` | RS rejects |
| 57 | DPoP proof wrong `htm` | RS rejects |
| 58 | DPoP proof wrong `ath` | RS rejects access-token binding |
| 59 | Replayed DPoP `jti` | RS/AS anti-replay rejects per profile |
| 60 | mTLS-bound token presented with wrong cert | RS rejects |
| 61 | mTLS cert info supplied only via client HTTP header | Untrusted raw header rejected; require TLS/trusted proxy |
| 62 | Business request replayed inside valid timestamp window | Business idempotency/replay control denies duplicate |
| 63 | Webhook signs body only; attacker swaps recipient/method | Test catches message-binding gap |
| 64 | API gateway receives forged `X-User-ID` header | Stripped/replaced; backend ignores untrusted caller headers |
| 65 | Access token leaked in URL/referrer/logs | Security test FAILS |
| 66 | Planned key rotation K1 → K2 | Verifiers accept overlap cleanly |
| 67 | Compromised K1 cached at RS | Emergency distrust / time-to-deny test catches stale cache |
| 68 | Client refreshes successfully after refresh-token revoke | Fails AS revocation/family policy test |
| 69 | Reverse proxy derives callback URL from untrusted `Host` | Host/header injection blocked |
| 70 | Oversized JOSE token accepted by parser | Size, depth, and rate limits enforced |
| 71 | Authenticated user lacks object permission | Denied / 403 |
| 72 | Client tricks callback into picking wrong issuer/JWKS | Only registered trusted AS accepted |
| 73 | User logs out of RP while access token remains active | Outcome honors explicit revocation/logout contract |
| 74 | Regions diverge on rejecting a revoked JWT | Bounded propagation measured; caches/state fixed |
| 75 | Two clients share email under distinct `(iss, sub)` | Never auto-links accounts |
| 76 | Third-party script reads browser bearer token | Threat model mandates token storage / BFF / XSS controls |
| 77 | Mismatched TLS cert hostname | Hostname verification never disabled |
| 78 | Verbose protocol error reveals token existence | Mitigate error oracle; keep detailed reason codes in audit |
| 79 | Secret/ID token printed in exception or `toString()` | Log redaction test FAILS |
| 80 | Vetted library upgraded | Regression suite preserves all `alg`/issuer/aud/replay blocks |

### 22.1. Test oracles should separate two layers

```text
Cryptographic/protocol validity:
  expected key/algorithm/issuer/transaction/token-type checks PASS

Authorization validity:
  expected audience/scope/tenant/resource policy PASS

Any mandatory failure:
  NO authenticated principal / NO access/refresh token issuance /
  NO authorized business side effect.
```

A `scope=orders:read` token hitting a `DELETE` endpoint returns `403` even though **the token is cryptographically valid and authenticated**. Tests should separate **invalid token (`401`)** from **insufficient privileges (`403`)** instead of misattributing policy denials to cryptography.

### 22.2. Always use synthetic test fixtures, never real credentials

Generate sandbox tokens with isolated test issuers, keys, and clients:

```text
Sandbox AS: https://id.test.example
Sandbox RS: https://orders.test.example
Safe fixture labels: ACCESS_VALID, ACCESS_REVOKED, ID_WRONG_AUD

No production tokens, private keys or user PII in CI output.
```

Verify log sinks, APM, proxies, build artifacts, and crash dumps using synthetic sentinel values to catch leaks. Never run brute-force probes against production systems without explicit authorization and change control.

## 23. From happy-path checks to adversarial state-machine testing

Protocol security lives in **message sequences**, so testing individual methods in isolation falls short.

### 23.1. Normal sequence

```text
REGISTER CLIENT
-> START AUTH REQUEST
-> LOGIN + REQUIRED MFA
-> CONSENT
-> ISSUE ONE-TIME CODE
-> EXCHANGE WITH PKCE
-> ISSUE ACCESS TOKEN
-> RS VALIDATION
-> ACCESS GRANTED IF POLICY ALLOWS
```

### 23.2. Cross-session mixed sequence

```text
START AUTH REQUEST (session A)
START AUTH REQUEST (session B)
CALLBACK FROM A delivered to B
-> EXPECT state/issuer/PKCE/nonce binding rejection
```

If an application keeps only one global `code_verifier` variable overwritten across tabs, callbacks collide or misbind. **Separate transaction records**, enforce TTLs, and bind sessions—never drop PKCE over multi-tab complexity.

### 23.3. Replayed sequence

```text
CODE ISSUED
-> FIRST EXCHANGE (success)
-> SECOND EXCHANGE with same code (reject)

REFRESH R1
-> ROTATE TO R2
-> REUSE R1 (detect and apply family policy)

DPoP proof JTI=P1
-> FIRST request (if valid, process)
-> REPLAY P1 (deny according to replay policy)
```

Never force every access-token `jti` to be single-use: Bearer access tokens normally execute multiple requests. Enforce anti-replay **tailored to each artifact type**, never an ambiguous global rule.

### 23.4. Failover/outage sequence

```text
JWKS K1 cached
AS publishes K2
AS starts signing K2
RS cannot reach JWKS
-> Expected: fail closed for unknown K2, not skip signature
-> Operational fix: prepublish/warm caches, controlled recovery

Opaque access token
RS introspection times out
-> Expected: no unauthorized allow
-> May return 503 under API contract
```

### 23.5. Transaction/consent races

```text
AUTHENTICATION_PENDING
-> user clicked consent preview
-> MFA challenge sent
-> user cancels
-> late MFA callback success
-> EXPECT: no code/token issued for cancelled transaction
```

Bespoke protocols easily break on **late callbacks**, double submits, concurrent refreshes, and eventually consistent grant state. Enforce atomic/idempotent state transitions so `CANCELLED`/`REVOKED` never flips back via a delayed callback.

## 24. Java/JUnit: policy test examples

Examples below use **domain pseudocode**; helpers like `TokenFixtureIssuer`/`OAuthTestHarness` represent test harnesses rather than built-in Spring/JUnit APIs. Focus on **security assertions**, not rolling custom crypto.

### 24.1. Reject algorithms outside allowlist

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

final class JoseAlgorithmPolicyTest {
    @Test
    void forgedTokenCannotSelectHs256WhenRsRequiresPs256() {
        var fixture = TestTokenFixtures.jwtWithAlgorithm("HS256");

        assertThrows(InvalidTokenException.class,
            () -> ordersTokenValidator.validate(fixture));

        assertEquals(0, businessSideEffects.createdCount());
    }

    @Test
    void unsecuredJwtIsNotAcceptedForApiAuthentication() {
        var fixture = TestTokenFixtures.unsecuredJwtWithSub("admin");

        assertThrows(InvalidTokenException.class,
            () -> ordersTokenValidator.validate(fixture));
    }
}
```

**Never craft custom forgery code outside isolated test harnesses**; JOSE test fixtures suffice. Invalid signatures/algorithms must produce zero principals and zero business side effects.

### 24.2. Reject cryptographically valid tokens targeting another audience

```java
@Test
void validJwtForProfileApiIsNotValidForOrdersApi() {
    var token = issuerFixtures.issueSignedAccessToken(
        "PS256", "profile-api", "profile:read");

    var response = ordersApi.getOrders(token);

    assertEquals(401, response.statusCode());
    assertEquals(0, ordersRepository.unauthorizedReadCount());
}
```

This tests **token purpose and audience binding**, not key length, demonstrating cryptographic validity is **necessary yet insufficient**.

### 24.3. Incomplete logins must not mint tokens

```java
@Test
void pendingMfaCannotProduceAuthorizationCode() {
    var tx = oauthFixtures.authorizationRequestWithPkce();
    oauthFixtures.authenticatePasswordOnly(tx);

    assertThrows(AuthenticationIncompleteException.class,
        () -> authorizationService.finalizeAndIssueCode(tx));

    verifyNoInteractions(authorizationCodeIssuer);
    verifyNoInteractions(accessTokenIssuer);
}
```

Classes and fixtures here are illustrative. Tests should verify **database and issuer side effects**, not just HTTP 400. When finalization relies on external callbacks, test late, replayed, and racing paths too.

### 24.4. Revoked tokens rejected despite valid signatures

```java
@Test
void revokedJwtCannotAuthorizeApiAfterPropagationBound() {
    var token = testAs.issueJwtAccessToken("orders-api", "orders:read");
    assertEquals(200, ordersApi.getOrders(token).statusCode());

    testAs.revokeGrantFor(token);
    testAs.awaitGrantInactive(token);
    ordersApi.awaitRevocationPropagation(token);

    assertEquals(401, ordersApi.getOrders(token).statusCode());
}
```

This test applies only when the **RS supports revocation awareness** with a defined propagation SLA; pure offline JWT RSs cannot guarantee pre-`exp` rejection absent supporting mechanisms. Issue fixtures with generous lifetimes so natural `exp` cannot mask revocation behavior.

### 24.5. Never fail open on dependency errors

```java
@Test
void introspectionOutageNeverMakesUnknownTokenAuthenticated() {
    testAs.introspectionEndpointReturns503();
    var response = ordersApi.getOrders("TEST_OPAQUE_TOKEN");

    assertNotEquals(200, response.statusCode());
    assertEquals(0, ordersRepository.unauthorizedReadCount());
}
```

Responses may be `401` or `503` depending on RS contract; the invariant is **zero authenticated principals and zero business side effects when active status cannot be trusted**.

## 25. Practical scenarios and safe alternatives

### 25.1. "Let's build a mini JWT to avoid installing OIDC"

The team invents:

```text
userId.expiry.sha256(sharedSecret+userId+expiry)
```

They miss client registration, consent, scopes, issuer, audience, key rotation, logout, refresh, replay, and security telemetry.

**Right approach:** for a standalone web app with server-side state, use a **hardened session framework**; for federated login, use **OIDC Code + PKCE**; for API calls, use OAuth access tokens with proper RS/scope checks. **Not every session needs to be a JWT.**

### 25.2. "Use AES-CBC to hide the role"

A developer encrypts `{"sub":"alice","role":"admin"}` and only decrypts server-side, skipping authentication tags and token lifecycles.

**Right approach:** use standard session or AS issuance; when contents genuinely need secrecy, use **AEAD/JWE** per profile alongside independent issuer/authorization checks, never trusting plaintext simply because decryption succeeded.

### 25.3. "Sign API calls with `SHA256(secret + body)`"

Missing method, path, query, recipient, nonce, and context bindings; JSON parsers can even diverge across client and server.

**Right approach:** use **OAuth/mTLS** where fitting; for standalone signed HTTP messages, adopt **RFC 9421 HTTP Message Signatures** with reviewed profiles and anti-replay defenses.

### 25.4. "Let tokens carry their own JWKS URL"

The RS fetches `jku` from an unverified JWT and validates the signature against that downloaded key.

**Right approach:** resolve issuer/JWKS trust from pinned configuration; lock algorithms, key types, and sizes; block SSRF; check `iss`/`aud`/token type. A signature verified with an **attacker-chosen key** proves nothing about a trusted AS.

### 25.5. "We already use TLS, so skip PKCE"

Authorization codes can leak via OS redirects, callbacks, browser logs, extensions, or custom URI handlers in multiple threat models. TLS protects transport yet cannot replace **authorization code binding**.

**Right approach:** Authorization Code + PKCE `S256`, `state`, strict redirect URIs, and issuer binding per OAuth security profiles.

### 25.6. "A timestamp stops replay"

A validly signed webhook accepts a 5-minute timestamp window with no event ID or anti-replay tracking. Replaying within that window repeats the business action.

**Right approach:** pair standardized message signing with nonce/event-ID anti-replay and **business idempotency**; timestamps never guarantee single execution.

### 25.7. "Mint the token early before MFA finishes to cut latency"

The AS issues codes/access tokens upon password verification and asks for MFA afterward.

**Right approach:** gate token issuance strictly behind **completed authentication assurance and consent/authorization policies**. Even `PS256` signatures cannot fix a bypassed state machine.

### 25.8. "ID tokens are signed by the same OP, so any API can trust them"

An RS accepts an RP's ID token simply because signature verification succeeds against the shared OP JWKS.

**Right approach:** separate token types and purposes; ID tokens authenticate end users for RPs, while access tokens authorize APIs via `aud`, `typ`, scopes, and resource policies.

### 25.9. "Revoked, yet the JWT signature still checks out"

The AS revokes a grant while offline RSs keep accepting the JWT until `exp`.

**Right approach:** design **revocation-aware enforcement** (introspection, denylists, grant versions, sender constraints, and short TTLs matching objectives) and measure time-to-deny. Never call signatures broken or rotate global keys on every logout.

### 25.10. "KMS failed, so fall back to a shared secret"

The AS uses an HSM `PS256` key normally, yet falls back to `HS256` with a hardcoded secret on KMS errors.

**Right approach:** **fail closed on issuance** or use a reviewed, approved backup signing path; never downgrade algorithms silently or let verifiers accept non-allowlisted algorithms.

### 25.11. "Encrypt with AES-GCM using a fixed IV"

A developer pairs a 32-byte AES-256-GCM key with an all-zero nonce on every message.

**Right approach:** managed AEAD/JWE SDKs, strict `(key, nonce)` uniqueness, one-time encryption policies, tag checks, rotation, and reuse detection tests. 256-bit keys do not mitigate reused nonces.

### 25.12. "Feed RSA public key bytes as an HMAC secret"

A generic verifier accepts `HS256` where `RS256` was intended, passing RSA public key bytes to HMAC.

**Right approach:** pin algorithm, key type, and issuer trust; never let an untrusted `alg` pick the verification key type.

### 25.13. "One corporate issuer means audience checks are optional"

Orders and Payments trust the same AS; Payments accepts `aud=orders-api` tokens solely because signatures match.

**Right approach:** enforce explicit resource audiences and scopes; a shared issuer is never global authorization.

### 25.14. "Return 200 on introspection errors to maximize uptime"

The RS permits requests whenever AS introspection times out.

**Right approach:** fail closed; if a **bounded stale cache** is approved after security review for low-risk reads, constrain TTL, support emergency revocations, and enforce authorization rules explicitly—never blindly allow.

## 26. Migrating away from custom legacy protocols

Legacy systems may rely on proprietary token or cipher formats. Abruptly dropping them without planning can trigger outages or break authorization data.

### 26.1. Inventory before migrating

1. Map all **issuers, consumers**, clients, RSs, gateways, token TTLs/refreshes, formats, keys, and storage.
2. Document **what the old protocol protects**: encryption/MAC/signature, audience, scope, expiry, replay, revocation, client/user binding.
3. Classify **critical flaws** needing immediate cutoff (token forgery, unauthenticated encryption, fail-open paths, leaked keys).
4. Choose **target standards**: server-side sessions, OIDC, OAuth access/opaque tokens, JWS/JWE, mTLS/DPoP.
5. Plan a bounded **compatibility window** and hard sunset for legacy tokens—never leave legacy open forever.
6. Test end-to-end flows, outages, revocations, key rotations, and log hygiene.

### 26.2. Dual-read introduces downgrade risk

Consider a migration window:

```text
Issuer new: OAuth JWT access tokens PS256
Legacy old: base64+custom-MAC tokens

RS temporarily accepts both.
```

Never let a verifier "try new JWT validation and fall back to legacy on failure" for **every** input. Enforce explicit routing/format discriminators, user/client/resource constraints, hard deadlines, rate limits, and tests ensuring attackers cannot coerce new tokens down into legacy parsing. If legacy format permits trivial forgery, **safe dual-read is impossible**—force reauthentication/re-issuance or shut down legacy access.

### 26.3. Planned deprecation

```text
Phase A: Stop issuing legacy tokens.
Phase B: Issue standardized tokens; deploy policy-aware verifiers.
Phase C: Accept old tokens only in short reviewed transition
         if safe and necessary, with an explicit end date.
Phase D: Invalidate old grant/session/token formats.
Phase E: Remove legacy parsers/keys; add tests for permanent reject.
```

Never adopt `alg=none` or "skip signatures for old clients" as migration shortcuts. Verify both **old tokens rejected post-deadline** and **new tokens enforced with full issuer/audience/policy**.

### 26.4. Rollbacks must preserve trust boundaries

If rolling back application code re-enables weak legacy tokens, that is a **security regression**. Operational rollbacks should keep unsafe algorithms and legacy formats disabled by separating crypto policies and trust configs as independently change-controlled assets where appropriate.

## 27. Responding when vulnerable DIY crypto is found

### 27.1. When bespoke tokens can be forged

1. **Shut off the weak acceptance path** commensurate with incident severity; rotating a secret while keeping a broken parser solves nothing.
2. **Scope impact** across affected clients, users, tenants, endpoints, and token families.
3. **Rotate/revoke keys, tokens, and grants**, flushing trust states at RSs and gateways.
4. **Audit logs** via request IDs and safe metadata—never paste raw tokens into tickets.
5. **Inspect unauthorized business actions**, prioritizing admin operations, payments, data exports, and cross-tenant calls.
6. **Replace the protocol** with a standard, vetted implementation backed by negative tests.
7. **Monitor convergence**: confirm all RSs refuse old or forged tokens.
8. **Address root causes**: missing threat models, security reviews, CI gates, library governance, or allowlist policies.

### 27.2. When a private signing key leaks

Attackers can **sign fresh tokens** under the trusted public key. Simply adding a new key does not keep RSs caching the old public key from trusting forged tokens.

- Disable signer K1 and revoke/restrict key-access permissions.
- Execute **emergency distrust of K1** across JWKS/verifiers, invalidating caches and pinned stores.
- Issue fresh K2 via a trusted process.
- Audit impacted tokens, sessions, and grants, triggering reauthentication/denylists per policy.
- Measure time-to-deny across every region and RS rather than stopping once JWKS publishes.

### 27.3. When AEAD nonce reuse is detected

Impact depends on algorithm/mode, key scope, message count, and protected data; involve **cryptographic specialists**. Rotate encryption keys, shut down the buggy scheme, assess confidentiality/integrity exposure of existing ciphertexts, and re-encrypt safely. **Never patch only future nonces and assume older ciphertexts are harmless.**

### 27.4. When OAuth flows lack `state` or PKCE bindings

Check for login CSRF, session swapping, code interception, improper account linking, and unauthorized issuance. Enforce PKCE `S256` and `state`/issuer/nonce bindings per profile, revoke exposed sessions/grants, and test callback races and multiple tabs.

### 27.5. Incident reports should separate algorithm bugs from protocol bugs

```text
incident_classification:
  crypto_primitive_or_provider_error
  key_management_error
  protocol_message_binding_error
  token_type_or_audience_confusion
  authorization_policy_error
  replay_or_revocation_gap
  information_leak_or_error_oracle

artifacts:
  safe_request_ids
  affected_issuer_client_resource_refs
  timeline_of_key_policy_state
  verification_test_results
  no raw credentials / private keys
```

This is an illustrative investigative template, not a standard schema. Distinct bug classes need distinct fixes: **bumping RSA from 2048 to 4096 will not fix missing audience validation; adding PKCE will not fix a leaked key; adding AEAD will not automatically prevent replay**.

## 28. Hands-on exercises

### Exercise A — Classify security tiers

Given these mechanisms:

```text
AES-256
AES-GCM
HMAC-SHA256
HKDF
TLS 1.3
OAuth 2.0 Authorization Code + PKCE
OIDC ID token validation
JWS compact serialization
Spring Security Resource Server
Object-level authorization in Orders API
```

Classify each into **primitive/construction**, **protocol/profile**, **framework implementation**, or **application policy**, and explain why no single item achieves the whole security objective alone.

### Exercise B — Fix a homemade token

A developer proposes:

```text
token = BASE64(userId + "|" + expiry + "|" + SHA256(secret+userId))
```

Identify **at least eight** flaws spanning integrity, serialization, token purpose, issuer, audience, scope, client, replay, expiry, key management, revocation, or authorization, then choose the proper alternative:

1. A server-side session framework for single-app web login.
2. OIDC for authenticating via an external OP.
3. OAuth opaque/JWT access tokens when calling RSs with scopes and audiences.

**Do not redesign a custom token format**; the goal is architectural selection.

### Exercise C — Is "AES-256" enough?

A team encrypts login state:

```text
AES mode = CBC
IV = constant
No authentication tag/MAC
Token contains user role
Server trusts decrypted JSON
```

Pinpoint the failures: unauthenticated encryption mode, constant IV reuse, missing identity/grant binding, and missing anti-replay/revocation. Recommend standard sessions/tokens plus **AEAD/JWE when confidentiality is genuinely required**, without turning raw ciphertext into a bearer token protocol.

### Exercise D — Signed yet replayable

A payment request is signed with a private key and includes an amount and a 5-minute timestamp window. Explain why replaying the identical request inside the window triggers duplicate execution, and how **idempotency keys, event IDs, and replay caches** pair with existing protocols to stop double processing.

### Exercise E — Compare `state`, PKCE, and `nonce`

Three incidents occur:

1. A callback from login session A is delivered to browser session B.
2. An authorization code is intercepted and an attacker tries exchanging it for tokens.
3. An old ID token is replayed into a different authentication request.

Assign **state/transaction binding**, **PKCE S256**, and **OIDC nonce / ID token validation** appropriately, and explain why one mechanism cannot substitute for all three.

### Exercise F — Cross-JWT confusion

The AS issues:

```text
id_token:
  iss = https://id.example.test
  aud = storefront-web
  typ = JWT

access_token:
  iss = https://id.example.test
  aud = orders-api
  typ = at+jwt
  scope = orders:read
```

Both carry valid `PS256` signatures from the trusted issuer. Why must Orders API reject the ID token, and why must the RP never treat the access token as an ID token merely because `sub` is present? Describe the matching **profile validators**.

### Exercise G — Key substitution via `jku`

An RS pins a JWKS URI for issuer A, yet its library allows fetching `jku` from JWT headers by default. Propose how to **pin the trusted issuer registry**, disable arbitrary key URLs, enforce `kid`/`alg`/key types, and test SSRF. Why does a valid signature under a token-supplied public key **not prove AS A signed it**?

### Exercise H — Fix a fail-open catch block

```java
// Wrong code: crypto error grants privileges.
try {
    return tokenValidator.verify(token);
} catch (Exception ex) {
    return AuthenticatedPrincipal.adminFallback();
}
```

Design proper fail-closed handling: `401` on invalid tokens, `503` per service contract when dependencies fail, audited reason codes, and **no authenticated principal created**. Keep raw tokens out of exceptions and logs.

### Exercise I — JCA AES-GCM is not a protocol

Evaluate `SingleMessageAeadExample`:

1. Does it verify the tag via JCA `doFinal`?
2. Is the nonce/IV returned so the message can even be decrypted?
3. Across multiple nodes and billions of messages, does a random 96-bit IV need collision/quota limits?
4. How do you manage key IDs, rotation, AAD/metadata versioning, and canonical encoding?
5. Why shouldn't raw ciphertext from that snippet act as an access token?

Explain when managed envelope encryption or JWE libraries provide necessary interoperable framing.

### Exercise J — KDF and domain separation

An organization reuses one secret for HS256 access tokens, webhook HMACs, and cookie integrity. Identify the **cross-protocol key reuse** risk, propose separating independent keys in KMS/HSM or via HKDF per specification when source entropy suffices, and explain why **HKDF never replaces password hashing**.

### Exercise K — Spring Resource Server

Building on `OrdersJwtValidation`:

1. Validate trusted issuer and `PS256`.
2. Require audience `orders-api`.
3. Enforce token type/claims/profile checks when using RFC 9068.
4. Restrict `orders:read` to GET and `orders:write` to POST/PATCH/DELETE per policy.
5. Enforce tenant and resource ownership.
6. Test wrong `alg`/issuer/audience/type, expired JWTs, and JWKS outages.
7. Explain why revocation-aware enforcement remains necessary when JWTs can be revoked before `exp`.

### Exercise L — OIDC account mapping

Two OPs return identical `email=alice@example.test` with different `(iss, sub)` pairs, and the RP auto-links accounts by email. Define safe identity mapping/linking rules and explain why valid ID token signatures **do not prove** two identities belong to the same internal account.

### Exercise M — Migrating off a legacy protocol

A legacy system issues `Base64(user|timestamp|hash)` tokens, while a new RS targets OAuth `PS256` access JWTs:

1. Inventory legacy clients, RSs, keys, and session TTLs.
2. Assess whether legacy tokens can be forged.
3. Select migration, reauthentication, and re-issuance steps.
4. Enforce a hard cutoff rejecting legacy tokens past the deadline.
5. Never fall back `JWT verify failed → legacy` across all inputs.
6. Test no-downgrade, key rotation, and revocation.

If the legacy format allows uncontained forgery, **never retain dual-read purely for backward compatibility**.

### Exercise N — DPoP and request binding

A client holds a DPoP private key and a thumbprint-bound access token. A validly signed proof carrying `htu=/orders` and `htm=GET` is replayed against `POST /payments`.

Explain why **signature verification alone fails**, and specify checks for `htu`, `htm`, `ath`, `jti`, `iat`, server nonces if present, and `cnf` key thumbprints. When are mTLS sender-bound tokens preferable?

### Exercise O — Threat modeling

Draw the architecture:

```text
Browser -> RP -> AS -> RS -> Database
                    \-> JWKS/introspection
```

Mark potential adversary control over **browser JavaScript**, a **compromised client**, a **compromised RS**, and a **network proxy**. Identify which security boundaries still hold if one RS is breached while the AS signing private key stays inside an HSM and RSs hold only public JWKS.

### Exercise P — Incident drill

Private signing key K1 leaks in a CI log while some RSs still cache public K1. Outline steps to:

- Halt K1 signing and rotate trusted keys.
- Distrust K1 in an emergency and purge JWKS caches.
- Revoke/reissue affected tokens and grants per policy.
- Prove RSs across all regions reject K1-signed JWTs.
- Audit API actions while keeping secrets out of logs and tickets.

Explain why simply generating K2 or tightening `exp` checks fails to block forged K1 JWTs right away.

## 29. Production design and deployment checklist

- [ ] Document **security objectives, threat model, trust boundaries, adversary capabilities, and assumptions**.
- [ ] Pick reviewed, maintained standard protocols and implementations; never invent authentication token, cipher, or handshake formats.
- [ ] Distinguish primitives, constructions, protocols, and application authorization policies.
- [ ] Never use Base64, URL encoding, or public hashes as authentication/signature proof.
- [ ] Never replace HMAC with `SHA256(secret + message)`; use standard MAC constructions with high-entropy keys.
- [ ] Never use passwords or clocks as signing secrets; protect CSPRNG/KMS/HSM usage.
- [ ] Never use AES-ECB, unauthenticated CBC, or bare ciphertext as bearer authorization tokens.
- [ ] With AEAD, maintain **key–nonce uniqueness, tag validation, and AAD/context bindings** per library/protocol.
- [ ] Never invent JWE/JWS serializations; use JOSE libraries with explicit algorithm policies and profiles.
- [ ] Never let JWT `alg`, `jku`, `x5u`, or embedded JWKs choose algorithms or trust anchors.
- [ ] Pin JOSE verifier algorithms, key types/lengths/curves, issuer JWKS, `kid` namespaces, and key usage.
- [ ] Reject `alg=none` on protected JWTs; block HS↔RSA algorithm confusion.
- [ ] Separate JWT access and ID tokens via `typ`, issuer, audience, and mandatory claims.
- [ ] Never decode unverified JWTs into authenticated principals from `sub`/`role`.
- [ ] RS validates signatures or introspection `active`, expiry, audience, scopes, and resource policies.
- [ ] OIDC RPs verify `iss`, `aud=client_id`, `exp`, `nonce` when applicable, `azp`/`auth_time` as needed, and `(iss, sub)` mapping.
- [ ] OAuth Authorization Code + PKCE `S256`, exact registered redirect URIs, state/transaction binding, and issuer validation.
- [ ] Gate token issuance strictly after **completed authentication/MFA/consent/authorization**.
- [ ] Keep codes, PKCE verifiers, refresh/access/ID tokens, and secrets out of URLs, logs, referrers, analytics, and tickets.
- [ ] Enable TLS certificate and hostname verification; never disable validation for debugging.
- [ ] Enforce DPoP/mTLS sender proofs/certs at RSs rather than merely checking `cnf`.
- [ ] Match nonces, timestamps, and `jti`/request IDs to **exact protocol semantics** alongside proper anti-replay state.
- [ ] Protect sensitive business commands with idempotency/re-checks; signatures alone do not prevent double execution.
- [ ] Separate keys per use case, environment, and issuer; avoid broadly distributing shared signing secrets to verifiers.
- [ ] Enforce least-privilege KMS/HSM/secret manager policies; RS verifies while AS signs under asymmetric crypto.
- [ ] Plan key rotation with pre-publishing, bounded overlap windows, and emergency compromise procedures.
- [ ] Enforce **fail closed** on outages, parse errors, bad signatures/tags, and nonce mismatches—never allow or downgrade.
- [ ] Use strict parsers with caps on message/header/token size, duplicate fields, and unsupported `crit`/algorithms.
- [ ] Restrict JWKS/introspection endpoints and outbound calls via trusted configs to block SSRF and token leaks.
- [ ] Define refresh token rotation, reuse detection, revocation, consent, and logout boundaries explicitly.
- [ ] Align JWKS/introspection cache TTLs and invalidation with security objectives so revoked keys/tokens do not persist.
- [ ] Cover trust boundaries with **unit, integration, E2E, adversarial state-machine, and negative-path tests**.
- [ ] Exclude keys, tokens, and secrets from logs/APM/CI/dumps; store safe reason codes and audit references.
- [ ] Track maintained dependencies, monitor advisories, and verify upgrades with regression suites.
- [ ] Assign owners, versions, approvals, migration timelines, and no-downgrade tests for crypto/algorithm policies.
- [ ] Consider bespoke protocols only after full threat modeling, independent crypto review, formal/peer analysis, and explicit sign-off.

## 30. Self-assessment questions

**1. Why shouldn't you invent a crypto protocol even when using AES-256?** Because protocol security hinges on message authentication, nonces, key exchange, identity binding, message sequencing, replay defense, authorization, and error handling—AES alone guarantees none of those.

**2. How does a primitive differ from a protocol?** A primitive performs a foundational mathematical operation; a protocol defines roles, ordering, bindings, and state handling across participants.

**3. How does HMAC differ from `SHA256(secret + message)`?** HMAC is a standardized MAC engineered for keyed integrity; ad-hoc prefix hashes do not substitute for HMAC and introduce structural weaknesses.

**4. Is Base64 encryption?** No. It is merely an encoding format.

**5. Does a JWS-signed token hide its payload?** No. JWS protects integrity and authenticity; payloads are normally readable.

**6. Does decrypting a JWE prove the AS signed the claims?** Not automatically. You still need issuer authentication, an inner signature, or an equivalent profiled assurance.

**7. Why avoid unauthenticated AES-CBC for login tokens?** It omits integrity protection as well as identity, audience, expiry, anti-replay, and revocation semantics.

**8. Does a 256-bit AES-GCM key permit reusing nonces?** No. Reusing `(key, nonce)` breaks confidentiality and integrity.

**9. Do timestamps stop replay on their own?** No. Identical messages replayed inside the valid time window still execute without replay state or idempotency policies.

**10. Is an access token's `jti` a one-time request nonce?** Not by default; access tokens may serve multiple API calls, with `jti` serving as a token identifier.

**11. Do `state` and PKCE serve the same function?** No. `state` binds callbacks/transactions against CSRF; PKCE protects authorization code exchanges.

**12. What is OIDC `nonce` for?** Binding the ID token to its originating authentication request when sent or required by the OIDC profile.

**13. Why is `alg=none` dangerous in a verifier expecting protected JWTs?** Because unsigned attacker-crafted tokens get treated as authenticated if the verifier lacks strict signing enforcement.

**14. What is HS256↔RS256 algorithm confusion?** A verifier mistakenly treats a public RSA key as a shared HMAC secret, breaking the asymmetric trust boundary.

**15. May a verifier trust a `kid` simply because it exists?** No. The key must belong to the verified issuer trust set and match permitted algorithms and usage.

**16. Why never fetch `jku` from an unverified JWT header?** Attackers can swap in their own public keys or trigger SSRF.

**17. Can a validly signed JWT be rejected for wrong `aud`?** Yes. The signature may match while the token targets a different resource server.

**18. Can an ID token act as a Bearer access token for an API?** No under standard OAuth/OIDC profiles; purpose and audience differ.

**19. If an RS holding only public JWKS is compromised, can the attacker mint AS JWTs?** Not solely from public keys; however, the compromised RS can still leak tokens/trust configs or abuse its own data access.

**20. Do KMS/HSMs enforce scopes, tenants, and resource ownership?** No. Key operations and application authorization policies operate at distinct layers.

**21. Does revoking a JWT access token automatically invalidate its mathematical signature?** No. RSs need revocation-aware checks or must rely on short lifetimes per architecture.

**22. Is a validly signed DPoP proof sufficient on its own?** No. Verify HTTP request binding, token/key thumbprints, anti-replay `jti`, `iat`, and server nonces when required.

**23. Can signed HTTP requests still need request idempotency?** Often yes for business safety; signatures do not ensure a transaction executes only once.

**24. Does OAuth Client Credentials involve interactive end-user consent/login by default?** No. It is a grant for confidential client/service principals per AS policy.

**25. What should happen when a crypto library reports an unsupported algorithm?** Fail closed or update profiles/providers via change control—never degrade silently to `none` or weak `HS256`.

**26. When using Spring Security, do you still need to check audience and scopes?** Yes. The framework provides the plumbing, while your application configures exact validators and authorization rules.

**27. Why are `Thread.sleep` and a few happy-path tests inadequate to validate a protocol?** Critical bugs lurk in replay, concurrency, session binding, caches, and outages, requiring adversarial tests and deterministic assertions.

**28. Are you allowed to design custom business workflows?** Yes. The rule forbids inventing security protocols or cryptographic constructions when standards exist.

**29. When might engineering a new protocol be considered?** Only with demonstrated unique requirements unaddressed by standards, a full threat model, crypto specialists, independent review, interop/test vectors, formal analysis, and explicit governance.

**30. When homemade tokens turn out to be forgeable, what takes top priority?** Shut down the vulnerable acceptance path, rotate/revoke affected keys and grants, assess impact, and migrate to a standardized protocol with fail-closed tests.

## 31. Standards and reference documentation

- **RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3:** handshake, cipher suites, authentication, transcript binding, and channel security.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** roles, authorization grants, authorization/token endpoints, and scopes.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** PKCE, redirect/issuer mix-up defenses, token theft, refresh rotation, and OAuth threat models.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** code verifier/challenge and `S256`.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** issuer binding on authorization responses.
- **RFC 8252 — OAuth 2.0 for Native Apps:** external user-agents and redirect bindings.
- **OpenID Connect Core 1.0:** authentication results, ID tokens, `nonce`, subjects, UserInfo, `auth_time`/`acr`/`amr`.
- **OpenID Connect Discovery 1.0:** trusted issuer metadata, endpoints, and JWKS URIs.
- **RFC 7515 — JSON Web Signature (JWS):** protected headers, signing inputs, and signature serialization.
- **RFC 7516 — JSON Web Encryption (JWE):** encryption serialization, algorithms, IV/tag, and nested JWT contexts.
- **RFC 7517 — JSON Web Key (JWK):** JWKS, `kid`, key types, and usage.
- **RFC 7518 — JSON Web Algorithms (JWA):** HS/RS/PS/ES, encryption algorithms, and key requirements.
- **RFC 7519 — JSON Web Token (JWT):** compact JWT format and registered claims.
- **RFC 8725 — JSON Web Token Best Current Practices:** algorithm confusion, key trust, cross-JWT confusion, and explicit typing.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** `at+jwt`, audience, and resource-server claim validation.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens/grants per policy and request handling.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, introspection caller protection, and response semantics.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS client identity and sender constraining.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof JWTs, asymmetric keys, `htu`/`htm`/`jti`/`ath`, and replay handling.
- **RFC 9421 — HTTP Message Signatures:** structured HTTP signature inputs, signature parameters, and profiled canonicalization.
- **RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function (HKDF):** key derivation with extract/expand and context separation.
- **RFC 9180 — Hybrid Public Key Encryption (HPKE):** an example standardized encryption construction/protocol when fitting; does not substitute for OAuth/JOSE.
- **NIST SP 800-57 Part 1 — Recommendation for Key Management:** key lifecycles, strengths, and key separation guidance.
- **NIST SP 800-38D — Galois/Counter Mode (GCM):** authenticated encryption, IV/nonce, and tag requirements.
- **OWASP Cryptographic Storage Cheat Sheet:** authenticated encryption, key management, and secure algorithms.
- **OWASP OAuth 2.0 / JSON Web Token Cheat Sheets:** hardening authorization flows, JWT validation, token storage, and preventing sidejacking.
- **Spring Security OAuth2 Client, OAuth2 Login, and Resource Server documentation:** using standard frameworks for RP/RS and issuer/audience/token validation.
- **Nimbus JOSE + JWT documentation:** JOSE implementations, JWK/JWKS, JWT processing, and algorithm/key selection.

**Conclusion:** **Never roll your own crypto protocol** is an essential architectural principle because security never lives solely inside a single AES, RSA, SHA, or HMAC operation. It depends on **how identities are authenticated, keys are agreed/selected, messages are bound to transactions/issuers/audiences, replays and downgrades are blocked, state is managed, errors fail closed, and privileges are revoked**. For login and API security, build on **TLS + OAuth 2.0/OIDC + JOSE/introspection + maintained libraries**, configuring strict algorithm allowlists, PKCE/`state`/`nonce`, key trust, scopes/audiences, resource policies, and revocation accurately. For application encryption, use **AEAD/JWE/managed encryption SDKs** per protocol rather than piecing ciphers together yourself. Invest engineering effort in **threat modeling, accurate configuration, negative-path testing, operations, and incident response**—never inventing a bespoke cryptographic protocol just for shorter code. Standardized protocols backed by sound implementations and end-to-end verification form a resilient foundation against token forgery, theft, and replay.
