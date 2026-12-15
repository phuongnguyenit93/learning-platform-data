# Signed tokens and encrypted tokens

## Learning objectives

In the **Token types** chapter of the token security module, two capabilities often confused with each other are **token signing** and **token encryption**. They answer different security questions:

- **Signature:** have the contents been altered and were they created by a party holding a trusted signing key?
- **Encryption:** can parties without decryption rights read sensitive contents?

After this lesson, you will be able to:

1. Distinguish **JWS (JSON Web Signature)**, **JWE (JSON Web Encryption)**, and **JWT (JSON Web Token)**; recognize the Compact Serialization structure of each.
2. Clearly explain **integrity**, **origin authentication**, **confidentiality**, and **anti-replay limitations** of signed or encrypted tokens.
3. Describe algorithms, keys, and important header fields such as `alg`, `enc`, `kid`, `typ`, `cty`, as well as key-selection mistakes.
4. Understand the **sign-then-encrypt (nested JWT)** pattern when a system needs both issuer authentication and claim confidentiality.
5. Enforce issuer, audience, lifetime, token type, scope, status, and resource-level authorization checks after cryptographic verification.
6. Select appropriate protections for access tokens, refresh tokens, and ID tokens in OAuth 2.0/OIDC, including against token theft or replay.

## 1. Asking the right security questions

Suppose the Authorization Server issues an access token for a shopping app. The token might contain `sub=user-123`, `aud=orders-api`, and `scope=orders:read`. Consider four distinct risks:

| Risk | Does signing help? | Does encryption help? |
|---|---|---|
| Attacker **modifies** scope to `orders:write` | Yes, if the Resource Server verifies the signature properly. | Authenticated encryption (such as JWE with AEAD) detects tampered ciphertext. |
| Someone seeing the token wants to **read** claims | No. Standard JWS payloads can be decoded and read. | Yes, when contents are encrypted for the recipient and decryption keys are secure. |
| Token signed by an **issuer not trusted by the API** | Matching an unknown key is **insufficient**; must bind to a trusted issuer. | Encrypting for the API does not by itself prove who issued the token. |
| Attacker **copies the exact valid token** and resends it | Does not inherently prevent replay. | Does not inherently prevent replay: ciphertext can still be presented as a bearer token. |

Bottom line: a well-formatted token with a valid signature or successful decryption **is not yet an access decision**. The API must understand token origin, where it may be used, token purpose, and permissions for the requested action.

### Distinguishing three axes

| Axis | Forms | Meaning |
|---|---|---|
| **Purpose** | Access token, refresh token, ID token | Whether the token calls APIs, fetches new tokens, or conveys OIDC authentication results. |
| **Representation and content protection** | Opaque token, signed JWT (JWS), encrypted JWT (JWE), nested JWT | How the token is structured, and whether it is signed or encrypted. |
| **Usage mechanism** | Bearer, sender-constrained | Whether holding the token suffices or proof of key/certificate possession is also needed. |

The axes are independent. **JWT does not mean "signed only"**: a JWT can be represented using JWS, JWE, or both combined. An **opaque token** is a string whose structure recipients do not infer; opaque token **is not synonymous** with JWE or an encrypted token.

## 2. How do JWS, JWE, and JWT relate?

### JWS: protecting integrity of signed data

**JWS** is a format protecting a payload with a digital signature or MAC (Message Authentication Code). The common **JWS Compact Serialization** has **three parts**:

~~~text
BASE64URL(Protected Header).BASE64URL(Payload).BASE64URL(Signature)
~~~

Illustrative **structure** example, not a usable token:

~~~text
eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiJ1c2VyLTEyMyJ9.<SIGNATURE_PLACEHOLDER>
       HEADER              PAYLOAD               SIGNATURE
~~~

Payloads in standard Compact JWS **are not confidentially encrypted**; Base64URL merely represents bytes using transport-safe characters. Anyone holding the token string can decode the payload to inspect its contents. When confidentiality is required, signing alone is insufficient.

### JWE: protecting confidentiality and integrity of encrypted content

**JWE** carries encrypted data; the common **JWE Compact Serialization** has **five parts**:

~~~text
BASE64URL(Protected Header)
.
BASE64URL(Encrypted Key)
.
BASE64URL(Initialization Vector)
.
BASE64URL(Ciphertext)
.
BASE64URL(Authentication Tag)
~~~

Written on one line, it looks like:

~~~text
<PROTECTED_HEADER>.<ENCRYPTED_KEY>.<IV>.<CIPHERTEXT>.<TAG>
~~~

In some key-management algorithms such as `alg=dir`, the **Encrypted Key part may be empty**, while still preserving its slot in the Compact string. The Protected Header can be observed before decryption, so JWE **does not conceal all metadata**. Token size and shape can also leak side-channel info.

JWE uses authenticated encryption to detect modifications to encrypted content or protected headers. However, **successful decryption does not automatically prove the issuer is a trusted Authorization Server**. Anyone able to encrypt using the recipient's public key can construct ciphertext and send it to the recipient. A trustworthy issuer-authentication mechanism is required if security decisions depend on that source.

> **Limits of dot counting:** "three parts" and "five parts" above describe only the common **Compact Serialization**. JWS/JWE also have JSON Serialization, special payload cases, and custom profiles. Never treat part counting as a way to validate a token.

### JWT is a set of claims, not an algorithm name

**JWT** describes how to represent **claims** (such as `iss`, `sub`, `aud`, `exp`) inside a JOSE-protected JSON structure:

- **Signed JWT:** claims carried inside a JWS.
- **Encrypted JWT:** claims carried inside a JWE.
- **Nested JWT:** e.g., a JWS placed inside a JWE to provide both signing and encryption.

JWS/JWE are general-purpose data protection structures; **not every JWS or JWE is a JWT**. In the OAuth 2.0/OIDC ecosystem, which form is accepted must follow an explicit token contract/profile, never guessed from appearance.

## 3. Signed tokens: what does a signature prove?

### Signatures protect messages from unauthorized modification

Suppose the Authorization Server creates a signed JWT access token:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1893456000,
  "exp": 1893456900
}
~~~

Timestamps are illustrative only. To grant permissions, the API **cannot** read the payload and immediately trust `scope`. The API must verify the JWS using trusted keys and algorithms before using claims.

If an attacker alters `orders:read` to `orders:write` in the signed payload, the existing signature/MAC will no longer match. With proper verification, the API rejects the tampered token.

### Symmetric and asymmetric signatures

| Mechanism | Example JWS algorithms | Who can create the signature/MAC? | Who can verify? | Key considerations |
|---|---|---|---|---|
| **Symmetric MAC** | `HS256` | Any party holding the **shared secret**. | Any party holding that exact secret. | Everyone with the secret can forge valid MACs; wide secret distribution weakens issuer boundaries. |
| **Asymmetric signature** | `RS256`, `ES256` | The party holding the **private signing key**. | Any party with the matching **public verification key**. | Public keys can be distributed to many APIs without letting them sign new tokens. |

With `RS256` or `ES256`, the Resource Server only needs a **trusted public key** to verify, without knowing the private key. This is advantageous when multiple APIs must validate access tokens from the same Authorization Server.

With `HS256`, the signing and verification secret are the same secret: an API holding the secret to verify can also technically **create valid MACs**. Hence key-distribution scope and trust boundaries must be weighed carefully.

Do not treat signatures/MACs as absolute **non-repudiation**: outcomes also depend on key type, key governance, usage permissions, logging, and key-compromise possibilities.

### Header of a signed JWT

~~~json
{
  "alg": "RS256",
  "kid": "as-signing-key-01",
  "typ": "at+jwt"
}
~~~

- `alg` declares the **claimed** algorithm used to create the signature/MAC. The API must enforce an **allowlist** matching the profile and issuer, never letting the token header dictate policy.
- `kid` hints which key to pick within the **trusted key set**; it is not permission to fetch keys from an arbitrary URL or file.
- `typ` can help distinguish token types. `at+jwt` is meaningful in the OAuth 2.0 JWT access token profile (RFC 9068); other profiles may use different conventions.

**Headers are also untrusted input** until the JWS is verified. The system can read certain fields to locate a matching key, but strictly within **configured issuer, JWKS, and algorithm boundaries**.

### What signatures do not guarantee

1. **Confidentiality:** payload contents are readable in standard JWS. Never put passwords, private keys, or other secrets in payloads.
2. **Trusted issuer:** a JWS with a valid signature under an **attacker's key** must still be rejected if the API does not trust that issuer/key.
3. **Right API:** an access token with `aud=orders-api` must not be accepted at `billing-api` just because the same AS signed it.
4. **Unexpired/authorized:** a valid signature does not replace `exp`, `nbf`, scope, tenant, or per-object permissions.
5. **Anti-replay:** a validly signed bearer token can still be copied and re-presented.

## 4. Encrypted tokens: how are contents kept confidential?

### Two algorithm groups in JWE

JWE typically pairs **key management** to deliver the content encryption key to the recipient with **authenticated content encryption**:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "orders-api-decryption-key-01",
  "typ": "JWT"
}
~~~

| Component | Role | Examples |
|---|---|---|
| `alg` | Key management/agreement or key wrapping algorithm for the content encryption key. | `RSA-OAEP-256`; or `dir` when using a symmetric key directly. |
| `enc` | Authenticated content encryption algorithm. | `A256GCM` (AES-GCM with 256-bit key). |
| `kid` | Hint for selecting the **recipient's** matching key in a trusted keystore. | `orders-api-decryption-key-01`. |
| `iv`, ciphertext, tag | Initialization vector, encrypted payload, and content authentication tag. | Corresponding sections in JWE Compact. |

With `RSA-OAEP-256`, the issuer can encrypt the Content Encryption Key (CEK) using the **Resource Server's public key**. The Resource Server uses its **private decryption key** to unwrap the CEK, then decrypts the ciphertext with the `enc` algorithm. With `alg=dir`, both parties use a pre-shared symmetric key per policy.

Allow only algorithms approved by the JOSE library and system security policy; **never** accept arbitrary `alg`/`enc` from token inputs. Use vetted libraries to handle IVs, tags, AAD, padding, and operation ordering. Rolling your own cryptographic primitives easily introduces vulnerabilities.

### What does JWE protect and not protect?

JWE with authenticated encryption provides:

- **Plaintext confidentiality:** parties lacking the decryption key cannot practically read claims.
- **Encrypted data integrity:** tampering with ciphertext or protected headers fails the authentication check.
- **Recipient targeting:** with proper key management, only the recipient holding the decryption key can unwrap the contents.

However, JWE **does not inherently prove the issuer** in all setups. For instance, an API's public key is published so the AS can encrypt tokens; an attacker can also encrypt self-crafted JSON with that same public key. Successful decryption by the Resource Server **is not enough** to trust `sub=admin` or `scope=payments:refund`.

In systems with strictly trusted senders/receivers using dedicated symmetric keys, authenticity from key management may participate in the trust model. Yet whenever explicit **issuer signature verification** is required, design an independent signing step or use a **nested JWT** per contract, avoiding the blanket assumption that "decryptable means issued by the AS."

### Why might JWE still be needed when HTTPS is already used?

**TLS** protects the channel between TLS endpoints, generally preventing external parties from reading tokens on the wire. **JWE** protects the token's plaintext at the **object level** against parties lacking the decryption key, even when tokens traverse multiple hops or intermediate systems that can see the token string.

For example, a gateway forwarding tokens to `orders-api`: if the token is a JWE encrypted for `orders-api`, the gateway can forward it without reading its claims. Conversely, the gateway cannot make decisions from inner claims without a separate verification mechanism; the architecture must explicitly define who decrypts and who enforces permissions.

Token encryption **does not replace TLS**. JWE metadata and token sizes remain visible; tokens can still be stolen from logs, browsers, or memory and **replayed verbatim as ciphertext** if still bearer tokens.

## 5. Signed, encrypted, and nested JWTs: quick comparison

| Criterion | **Signed JWT (JWS)** | **Encrypted JWT (JWE)** | **Sign-then-encrypt (nested JWT)** |
|---|---|---|---|
| Readable claims directly from token string? | Usually yes, after Base64URL decode. | No, decryption key required. | No, outer layer must be decrypted first. |
| Detects unauthorized modification? | Yes, if signature/MAC verified. | Yes, if authenticated decryption succeeds. | Yes, at both outer layer and inner signature. |
| Proves issuer signed the claims? | Conditional: signature must verify against a trusted issuer key. | Not inherently, from ciphertext alone. | Yes, when verifying inner JWS with a trusted key. |
| Parts in Compact Serialization | 3 | 5 | Outer 5 parts; plaintext is a 3-part JWS. |
| Claim visibility at Resource Server | Anyone holding the token can usually read it. | Party holding matching decryption key. | Party able to decrypt outer layer. |
| Inherently prevents theft/replay? | No. | No. | No. |

Practical takeaway: **signing** lets the API verify issuer-originated integrity; **encryption** keeps claims confidential from parties lacking the key; **combining both** satisfies both needs. Still, all three must pass **token verification and authorization** before the API serves data.

## 6. Nested JWT: when both origin verification and content confidentiality are required

To protect claim confidentiality while proving issuer signature, a common design is **sign-then-encrypt**:

~~~mermaid
sequenceDiagram
    participant AS as Authorization Server
    participant Client as Client
    participant API as Resource Server
    AS->>AS: Build claims + enforce issuance policy
    AS->>AS: Sign claims into JWS with private signing key
    AS->>AS: Encrypt entire JWS into JWE for API
    AS-->>Client: JWE access token
    Client->>API: Send access token over HTTPS
    API->>API: Authenticate & decrypt JWE with recipient key
    API->>API: Verify inner JWS with issuer key
    API->>API: Check iss, aud, exp, scope, status, and permissions
    API-->>Client: Return only permitted data
~~~

Illustrative pseudocode showing the **workflow**, not a specific library API:

~~~text
# Authorization Server
claims = issueAuthorizedClaims(subject, client, audience, scopes, ttl)
signedJwt = JWS.sign(claims, asSigningPrivateKey, approvedSigningAlg)
encryptedJwt = JWE.encrypt(
    signedJwt,
    resourceServerEncryptionPublicKey,
    approvedKeyManagementAlg,
    approvedContentEncryptionAlg
)
return encryptedJwt

# Resource Server
outer = parseAndValidateJweEnvelope(receivedToken, localJwePolicy)
signedJwt = JWE.decryptAndAuthenticate(outer, rsDecryptionPrivateKey)
claims = JWS.verify(signedJwt, trustedIssuerSigningKeys, allowedSigningAlgs)
requireValidIssuerAudienceTypeLifetimeAndStatus(claims, rsPolicy)
requireGrantedScopeAndResourceAuthorization(claims, requestedAction, resource)
~~~

With nested JWTs, the outer protected header typically has `cty: "JWT"` indicating the payload is another JWT; exact `typ`/`cty` fields and values depend on profile. Example **JWE protected header**:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "orders-api-decryption-key-01",
  "cty": "JWT"
}
~~~

Both **the outer and inner layers** must be verified. After decrypting JWE, never assume the inner JSON is trustworthy; verify the JWS and claims per the expected profile. If the application requires both signing and encryption, a JWS-only or JWE-only token **must never be auto-accepted as a fallback**.

Some designs may **encrypt-then-sign**, though the semantics of who sees the signature, which components can verify, and processing order change. Choose ordering and structure per supported protocols/profiles; never invent ad-hoc combinations and assume equivalence.

## 7. Signing keys, decryption keys, and trust boundaries

A multi-service system can maintain **two distinct asymmetric key pairs**:

~~~text
Authorization Server
  signing private key  ---> Creates JWS
  signing public key   ---> Resource Servers verify JWS (e.g., via JWKS)

Orders API
  encryption public key ---> Authorization Server uses to encrypt JWE
  decryption private key ---> Orders API uses to decrypt JWE
~~~

**Private signing keys** and **private decryption keys** serve different roles and should not be swapped. With HMAC or symmetric encryption, key sharing requires a separate trust model because multiple parties hold the same secret.

Key governance principles:

1. **Trusted key sources:** issuer/JWKS URLs and decryption keys must come from trusted configuration; never accept key URLs from `jku` or `x5u` in unverified tokens.
2. **Algorithm constraints:** allowlist permitted `alg`/`enc`, enforcing appropriate key types and sizes. Reject `alg: none` when policy requires signatures; prevent symmetric/asymmetric algorithm confusion.
3. **`kid` is a lookup hint, not an arbitrary path:** look up keys only within registered sets for the right issuer or recipient; rate-limit JWKS reloads to prevent abuse.
4. **Least privilege:** only the AS accesses the private signing key; only the intended receiving service holds the private decryption key. Consider KMS/HSM per requirements.
5. **Key rotation:** maintain an appropriate overlap window while old tokens remain valid; have a key revocation and compromise response plan.
6. **No sensitive data exposure:** never log private keys, shared secrets, real tokens, or JWE plaintexts into logs/traces/support tickets.

JWKS publishes **public keys** for verifying JWS; never put private keys into public JWKS. Being able to download a public key from the Internet **does not mean** the API should trust an issuer using that key.

### Does key rotation immediately invalidate old tokens?

Not by default. With JWS, APIs can still verify old tokens while the old verification key remains in the trusted key set. With JWE, tokens encrypted under the old public key need the corresponding private key to decrypt, unless the system actively invalidates them. Deleting keys immediately can break valid unexpired tokens; keeping keys too long extends exposure. Coordinate **TTL, revocation status, key rotation windows, and key incidents** per system requirements.

## 8. Validating signed/encrypted access tokens at the API

Whether signed, encrypted, or nested, the Resource Server still performs multiple checks before granting access.

~~~mermaid
flowchart TD
    A["Receive access token"] --> B{"Matches expected token format/type per profile?"}
    B -- No --> X["401 / reject"]
    B -- Yes --> C{"Encrypted? Needs decryption?"}
    C -- Yes --> D["Authenticate & decrypt JWE with allowed key"]
    D --> E{"Inner JWS expected per policy?"}
    E -- Yes --> F["Verify JWS with trusted issuer signing key"]
    E -- No --> G["Check profile-defined source authentication"]
    C -- No --> F
    F --> H{"iss / aud / exp / nbf / purpose / status valid?"}
    G --> H
    H -- No --> X
    H -- Yes --> I{"Sufficient scope and resource permissions?"}
    I -- No --> Y["403 / reject"]
    I -- Yes --> Z["Allow valid operation"]
~~~

*The diagram depicts possible branches; each Resource Server must predefine which token forms are accepted. When policy requires a nested JWT, never allow skipping inner JWS verification or falling back to a weaker branch.*

### Claims become authorization inputs only after verification

Common checks:

| Property | Check at Resource Server |
|---|---|
| **Issuer / `iss`** | Does it match the trusted issuer configured for this token type? |
| **Audience / `aud`** | Is the current API within the granted audience? |
| **Purpose / token type** | Is this genuinely an **access token** for this API, not an ID/refresh token? |
| **Lifetime / `exp`, `nbf`** | Is it within its validity window and do session/revocation statuses satisfy policy? |
| **`scope` / permission** | Was the token granted the corresponding operation boundary? |
| **`sub`, client, tenant, resource** | Is the principal authorized to perform this action on this record? |
| **Sender-binding proof, if required** | Does the DPoP/mTLS proof match the request and token per configuration? |

For instance, a flawlessly signed and encrypted token with `aud=billing-api` must still be **rejected** by `orders-api`. A token with `scope=orders:read` also does not permit reading orders of another tenant. **Cryptography proves data and origin per the chosen model; authorization decides permitted operations.**

Pseudocode:

~~~text
handle(GET /orders/{id}, request):
    token = parseBearerHeader(request)
    if token absent or malformed:
        return 401

    claims = verifyTokenAccordingToTrustedPolicy(token)
        # If signed JWT only: verify JWS
        # If nested JWT only: decrypt JWE and verify inner JWS
        # For opaque tokens: introspection/lookup per separate contract
    if claims invalid, expired, wrong issuer, audience or token type:
        return 401

    if senderProofRequired and not verifySenderProof(request, token):
        return 401
    if "orders:read" not in claims.scopes:
        return 403

    order = loadOrder(id)
    if order missing:
        return 404
    if not canReadOrder(claims.subject, claims.tenant, order):
        return 403  # or 404 per resource-hiding policy

    return 200 with authorized fields
~~~

For **401 Unauthorized**, the API can return `WWW-Authenticate: Bearer` with appropriate info when tokens are missing or invalid. For valid tokens lacking scope, **403 Forbidden** is typically appropriate, optionally with `insufficient_scope` per bearer token rules. Never return plaintext tokens or key details in responses.

## 9. Mistakes to avoid

| Mistake | Why is it dangerous? | Proper practice |
|---|---|---|
| "Signed JWS means payload is secret." | Base64URL provides no confidentiality. | Omit unnecessary sensitive data; consider JWE if claims must stay confidential. |
| "Decryptable JWE means trustworthy token." | Anyone can encrypt to the recipient's public key. | Authenticate the issuer via a designed mechanism, e.g., inner JWS. |
| "With JWE/JWS we don't need HTTPS." | Plain HTTP risks metadata eavesdropping, token capture, on-path attacks. | Always use TLS alongside object-level token protection when needed. |
| "`alg=none` signature is still a normal JWT." | Accepting unprotected tokens when policy expects signatures enables forgery. | Accept only explicitly configured algorithms/profiles. |
| "`kid` can select any file or URL." | Leads to attacker keys or resource access bugs. | Look up only inside trusted key sets, controlling sources and permissions. |
| "JWE encrypted for API A works for API B too." | Wrong recipient and widens permission boundaries. | Bind audience and recipient keys to target API; check `aud` post-verification. |
| "If nested JWT verification fails, fall back to JWE." | Creates a **downgrade** to a weaker configuration. | Reject whenever a mandatory protection layer fails. |
| "Signed or encrypted JWTs inherently stop replay." | Bearer tokens remain reusable verbatim. | Protect tokens, tighten TTL/scope, revoke, and use DPoP/mTLS when needed. |
| "One access token can be forwarded to every microservice." | Breaks audience boundaries, risks token substitution. | Issue per-service tokens or use controlled token exchange. |
| "Seeing `scope=admin` allows all data." | Scope does not replace resource authorization checks. | Check owner, tenant, permissions, and business rules at the API. |

### Replay attacks against JWE

An encrypted **bearer** access token may be unreadable and unmodifiable, yet a thief **does not need to decrypt it** to present it:

~~~text
Legitimate client --(unexpired JWE access token)--> Orders API
        |
        +-- token copied from logs or device
                       |
Attacker ----------(same JWE ciphertext)----------> Orders API
~~~

If the API only checks that the token is valid and unrevoked, the attacker's request can still succeed within the token's permissions. To reduce reuse of a **copied token**, consider sender-constraining mechanisms such as **DPoP (RFC 9449)** or **mTLS certificate-bound access tokens (RFC 8705)**, along with protecting the corresponding keys. `jti`, if present, also does not detect replay without appropriate tracking.

## 10. Design choices in OAuth 2.0/OIDC

Start from the **threat model** and agreement between Authorization Server and Resource Server, rather than picking JWE purely from a hunch that "encryption must be safer."

### Case A — Signed JWT access tokens for multiple Resource Servers

If APIs need local verification, have trusted issuer connectivity, and tokens carry no confidential claims, **asymmetric JWS** can fit well. The AS holds the private signing key; Resource Servers verify via trusted public keys. Each API still checks audience, scope, expiration, status, and resource permissions.

### Case B — Claims must stay confidential from intermediaries

If security requires hiding claims from clients or forwarding gateways, use **JWE encrypted for the target API**. If the API must be certain the issuer signed the claims, use a **sign-then-encrypt nested JWT**. Trade-offs include decryption key management, processing overhead, token length, harder manual debugging, and greater operational complexity.

### Case C — APIs want centralized token state management

**Opaque access tokens** and introspection fit when revocation status must be queried at the issuer. Opaque tokens do not have to be encrypted JWTs; APIs receiving strings verify via a trusted mechanism. Even so, introspection caches still introduce revocation lag, and lookups must still check audience and scope.

### Case D — OIDC ID tokens

**ID tokens** are JWTs conveying user authentication results **to the client**, normally signed and optionally encrypted per OIDC configuration/profile. Signing/encrypting them does not make them access tokens; Resource Servers must not accept ID tokens instead of access tokens merely because both are JWTs.

### Case E — Refresh tokens

**Refresh tokens** are used by clients at the **token endpoint** to request new access tokens, not to call business APIs. Issuers may use opaque strings or internal representations. Protect lifetime, storage, rotation/sender-constraining, and revocation, without assuming refresh tokens must be JWS or JWE.

## 11. Self-check scenarios

**Scenario 1.** A JWS has payload `{"role":"admin"}`, yet the API skips verifying the signature before reading the role. Is the token safe?

**Explanation:** No. An attacker can encode any arbitrary payload. The API must verify signature, issuer, audience, and other checks before trusting claims.

**Scenario 2.** A JWE was encrypted with `orders-api`'s public key; the API successfully decrypts JSON `{"scope":"orders:write"}` but lacks trusted issuer proof. Should write access be granted?

**Explanation:** No. Decryption does not prove who created the token. If the contract requires AS signing, verify the inner JWS or issuer via a sufficiently trusted mechanism before authorizing.

**Scenario 3.** A nested JWT decrypts cleanly and the inner JWS has a valid signature, yet `aud=billing-api`. May `orders-api` accept it?

**Explanation:** No. The token was not issued for this API; signatures and encryption do not substitute for audience.

**Scenario 4.** A JWS carries `sub=user-123` and `scope=orders:read`. The requested order belongs to `tenant-b`, while the principal belongs to `tenant-a`. Should the API return the data?

**Explanation:** No, unless a valid, explicitly checked cross-tenant delegation mechanism exists. Scope is one layer and does not replace object-level authorization.

**Scenario 5.** A JWE bearer token is copied verbatim as ciphertext while still unexpired. Can an attacker replay it?

**Explanation:** Possibly. Encryption makes contents hard to read, not impossible to re-present intact. Token protection, revocation, suitable TTLs, and sender-constrained mechanisms are needed when risk requires.

**Scenario 6.** Due to key rotation, the API cannot find `kid` in its configured JWKS. Should the API fetch keys from an unfamiliar URL provided inside the JWS header to continue verifying?

**Explanation:** No. Refresh JWKS only from the **configured trusted endpoint** within allowed limits; if verification still fails, reject. Never expand the key source set from untrusted hints.

## Pre-production checklist

1. **Define requirements:** do you need issuer proof, claim confidentiality, or both? Does the access token genuinely need to carry sensitive data?
2. **Choose specific profiles:** mandate signed JWS, encrypted JWE, nested JWT, or opaque tokens per API; never accept wrong token types or downgrade when a protection layer fails.
3. **Restrict JOSE:** allowlist `alg`/`enc`, validate input structure/length, `kid`/trusted key sources, safe error handling, and decryption resource limits; restrict decompression if the profile allows `zip`.
4. **Separate keys:** private signing keys belong to the issuer; private decryption keys belong strictly to the intended recipient; publish only allowed public keys and manage rotation/compromise.
5. **Verify claims:** after cryptography, enforce issuer, audience, lifetime, token purpose, scope, principal, and tenant per contract.
6. **Authorize at the Resource Server:** check action, object ownership, roles/permissions, and resource state on every request; never trust the frontend.
7. **Protect lifecycle:** HTTPS, no tokens in URLs/logs, appropriate storage, TTL, refresh rotation, revocation, and permission-change checks.
8. **Prevent reuse:** remember signed/encrypted JWTs do not stop replay; evaluate DPoP/mTLS and key protection if sender binding is required.
9. **Test rejection cases:** bad signatures, bad JWE tags, untrusted issuers, disallowed algorithms, wrong audiences, expired tokens, missing scopes, wrong tenants, wrong token types, and replayed requests.

## Key takeaways

**Signed tokens** (typically JWS) protect **integrity** and can help authenticate the **issuer** when verified with trusted keys; **encrypted tokens** (typically JWE) protect **confidentiality** and integrity of encrypted plaintexts. When both properties with explicit issuer proof are required, **sign-then-encrypt nested JWTs** can be used. Neither signatures nor encryption **automatically verify audience, scope, resource permissions, or stop bearer token replay**. Final decisions rest with the Resource Server and token lifecycle policies.

### References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JSON Web Token Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
