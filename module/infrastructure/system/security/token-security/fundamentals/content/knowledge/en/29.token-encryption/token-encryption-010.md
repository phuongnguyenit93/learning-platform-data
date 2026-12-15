# Handling undecryptable tokens

A service receives a token protected by encryption, yet **cannot decrypt it**. This may be a modified token, a token sent to the wrong recipient, an out-of-sync decryption key, an algorithm mismatch, or a KMS/HSM outage. Regardless of cause, the invariant rule is: **if the security contents cannot be verified per contract, no authenticated identity may be established and no permissions may be granted from that token**. However, **failing securely** does not mean treating every failure as a “forged token”: engineers must distinguish token/cryptographic errors from infrastructure faults for proper handling, monitoring, and recovery.

For example, an authorization server (AS) issues a **JWE encrypted access token** for `orders-api`. The resource server (RS) holds the private decryption key in a KMS/HSM or protected key store. The client sends:

```http
GET /v1/orders/fixture-42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer ENCRYPTED_ACCESS_TOKEN_TEST_ONLY
Accept: application/json
```

If the RS cannot find the decryption key or the AES-GCM authentication tag is invalid, the RS **must not skip decryption**, read Base64 claims directly, pass the request into a controller with `sub` guessed from a header, or default to a “trusted client”. The typical result is **failing authentication** and returning `401 invalid_token` per the Bearer API contract. If **KMS is unavailable**, leaving the RS unable to verify a potentially valid token, the RS still **must not grant access**, though it may return a dependency error such as `503` per contract while raising an actionable alert.

```text
Incoming Bearer credential
          |
          v
Is this an expected JWE token for this endpoint/profile?
          |
         YES
          |
          v
Validate JWE structure + approved alg/enc + trusted recipient key ID
          |
          v
Obtain authorized decryption key or call KMS/HSM
          |
          +-- wrong/unknown key, malformed ciphertext, invalid tag
          |       -> token rejected; no principal
          |
          +-- key service unavailable / permission misconfiguration
          |       -> fail closed; classify infrastructure/security fault
          |
          v
Authenticated decryption completes successfully
          |
          v
Validate inner signature if required by profile
          |
          v
Validate issuer, audience, type, expiry, scope, sender and resource policy
          |
          +-- any check fails -> deny
          |
          v
Authorized API action (if all checks pass)
```

**Not every token is decrypted at the RS:** a **JWS** JWT is a signed token whose payload is usually readable but requires **signature verification**; an **opaque token** is a reference credential verified via introspection or a token store, not a JWE for the RS to try decrypting. A `JWE decryption` failure differs from a `JWS signature validation` failure, an `introspection` failure, and an `authorization` failure; separating these is foundational to accurate HTTP responses, monitoring, and incident response.

This lesson belongs to the **Token encryption** chapter of module **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**. The module explores trust models and lifecycles of JWT/opaque tokens and access/refresh tokens across authentication, authorization, and OAuth 2.0/OIDC; issuance, claim validation, scope, audience, storage, revocation, and preventing token theft or replay. The immediate topic here is **“Handling undecryptable tokens”**, focusing on rejection decisions, root-cause classification, authenticated encryption, key management, resilience, and end-to-end testing.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **JWE encrypted JWT**, **JWS signed JWT**, **nested JWT**, and **opaque token**, knowing when the RS/RP actually needs to decrypt.
2. Describe five-part **JWE Compact Serialization** and the roles of `alg`, `enc`, `kid`, protected header, IV/nonce, ciphertext, and authentication tag.
3. Explain why **successful encryption/decryption alone does not prove the issuer**, and why **an undecryptable token cannot supply claims to authorize access**.
4. Classify errors: malformed token, unsupported algorithm, unknown key, wrong recipient, corrupted ciphertext, invalid AEAD tag, key rotation gap, KMS outage, and key policy denied.
5. Design **fail-closed behavior** and proper responses: API 401 `invalid_token`, 403 authorization denial, 503 dependency outage when specified; RP login creates no session.
6. Avoid **decryption oracles**, timing/error leakage, unbounded retries, weak fallbacks, fetching keys from untrusted JWT headers, and logging raw tokens.
7. Design **recipient key management, trusted JWK/JWKS, KMS/HSM**, prepublishing, and rotation with an overlapping decrypt window.
8. Implement validation and clear exception mapping using **Java/Nimbus JOSE + JWT** and Spring Security.
9. Test states **before/after key rotation**, tampered tags, mixed token types, invalid claims, and outages using positive/negative control fixtures.
10. Write a production runbook to investigate spikes in “cannot decrypt token” without leaking credentials or bypassing security policy.

## 2. First: which tokens require decryption?

| Credential type | Primary purpose | Proper verification | When does “cannot decrypt” occur? |
| --- | --- | --- | --- |
| **JWS JWT access token** | AS signs, RS verifies | JWS signature + issuer/audience/type/time/scope | Usually **never decrypted**; errors are signature/parser/claims |
| **JWE encrypted access token** | Claims encrypted for a recipient | JWE decrypt/authenticate + token profile validation; inner JWS if required | Wrong key/alg/enc/tag, corrupted JWE, unavailable decrypt |
| **Nested JWT (JWS then JWE)** | Issuer authentication + confidentiality | Decrypt outer JWE, verify inner JWS, validate claims | Outer decrypt failure or inner signature/claims failure |
| **Opaque access token** | Reference credential without public self-contained claims | AS RFC 7662 introspection or trusted lookup | Should not attempt decryption unless contractually defined |
| **Refresh token** | Exchanged by client at AS token endpoint | AS validates client/grant/family, storage/rotation | May be opaque or encrypted per provider; **RS APIs must not accept** |
| **OIDC ID token (JWS)** | RP verifies authentication result | Verify OP signature and OIDC claims/nonce | No decryption if JWS-only |
| **OIDC encrypted ID token** | OP sends confidential ID token to RP | RP decrypts with registered key, then validates signature/claims per profile | RP decryption failure → login does not complete |
| **DPoP proof JWT** | Proves sender key for a specific request | Verify asymmetric JWS + method/URL/ath/jti/nonce | Not an encrypted access token |

**Do not try every validator sequentially** along the lines of “if JWE decryption fails, try parsing JWS, then fall back to opaque introspection”. That can create **token confusion/downgrade**: a token invalid under profile A gets accepted under profile B. If an API genuinely supports multiple token formats, selecting the validation path must rely on a **trusted endpoint/issuer/resource contract and routing policy**, never arbitrarily driven by the `alg` header or failure of an earlier path.

### 2.1. JWS does not encrypt the payload

Compact JWS has **three parts**:

```text
BASE64URL(protected_header).BASE64URL(payload).BASE64URL(signature)
```

The payload is typically readable via Base64url decoding. **Readable does not mean trustworthy.** An API must never parse `sub`/`role` and establish a principal before verifying the trusted issuer signature and policy.

### 2.2. JWE contains authenticated encrypted data

Compact JWE has **five parts**:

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

For some key-management modes such as `dir` or direct `ECDH-ES`, the `encrypted_key` part can be **empty** per the standard; that **does not automatically mean the token was truncated**. Let the JOSE library parse according to the algorithm/profile instead of manually asserting “every segment must be non-empty”.

### 2.3. An opaque token does not have a “hidden JWE structure”

An opaque token may be a random string, a proprietary handle, or a format understood solely by the AS. Resource servers use an **introspection/lookup contract**; never blindly attempt “AES decryption” with various keys without knowing whether the token was actually encrypted. Protect the token in transit/storage and avoid logging raw bearer credentials.

## 3. Sender, decrypter, and verifier model

Suppose an OP/AS encrypts a token for an RS:

```mermaid
sequenceDiagram
    participant AS as Authorization Server
    participant KEYS as Recipient Key Registry
    participant C as OAuth Client
    participant RS as Resource Server
    participant KMS as KMS/HSM (recipient private key)
    AS->>KEYS: Fetch registered RS encryption public key
    KEYS-->>AS: Approved public JWK K1 + alg/enc policy
    AS->>AS: Build claims, sign inner JWT if profile requires
    AS->>AS: Encrypt JWE to RS public K1
    AS-->>C: Encrypted access token
    C->>RS: Authorization: Bearer JWE
    RS->>RS: Validate expected JWE profile and kid
    RS->>KMS: Authorized decrypt/unwrap operation
    KMS-->>RS: Decryption result or failure
    RS->>RS: Verify inner issuer signature if required
    RS->>RS: Validate iss, aud, exp, scope, tenant, revocation
    RS-->>C: 200 if authorized; otherwise deny
```

**Separate the two key sets when using nested JWTs:**

- The **RS/RP recipient's encryption public key** is used by the AS/OP to encrypt; the **recipient's private decryption key** must be kept secure.
- The **AS/OP issuer's signing private key** is used to create the inner JWS; the **issuer's signing public JWKS** is used by the RS/RP to verify issuer authenticity.

Never mix **issuer signing JWKS** with **recipient encryption JWKS**, and never let an untrusted token pick the key source. Anyone can construct a JWE using the RS's public encryption key, so that alone does not prove **the AS authorized issuing the token**.

### 3.1. Critical trust boundaries

1. **AS → recipient key registry:** The AS trusts only encryption public keys registered for the intended recipient/client/RS.
2. **Client → RS:** The client transports the bearer token; the client has no authority to dictate which key or algorithm the RS trusts.
3. **RS → KMS/HSM:** Workload identity is permitted to decrypt only for the right key/tenant/profile, with auditing and rate limits.
4. **RS → issuer trust:** After decryption, the RS checks the inner JWS or authentication mechanism specified by the token profile.
5. **RS → data:** `aud`/`scope`/resource ownership checks are still mandatory; decryption never grants access automatically.
6. **RS → logs/telemetry:** Never leak token ciphertexts, plaintexts, secrets, or failure details that could serve as an oracle.

## 4. JWE protected header: handling before decryption

A hypothetical JWE header:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "orders-encryption-2026-a",
  "cty": "JWT"
}
```

| Field | Role | Required checks |
| --- | --- | --- |
| **`alg`** | Key management/key agreement, e.g., `RSA-OAEP-256` | Must be in the allowlist for the recipient/token profile |
| **`enc`** | Content encryption/AEAD, e.g., `A256GCM` | Must match approved method, CEK size, and IV/tag profile |
| **`kid`** | Key ID in the recipient key registry | Selector only, never a trust anchor |
| **`cty`** | Content type, typically `JWT` for nested JWT | Validate inner representation/profile when applicable |
| **`typ`** | Media/type hint for token per profile | Does not replace issuer/audience/signature validation |
| **`crit`** | Critical header parameters | Reject if unrecognized or unsupported by the profile |
| **`zip`** | Compression parameter when permitted by profile | Never enable arbitrarily due to resource amplification/leakage risk |

**JWE `alg` is not JWS `alg`.** `RSA-OAEP-256` is a key management algorithm for the content encryption key (CEK), not a `PS256` signature. **`enc=A256GCM`** uses a 256-bit CEK and AES-GCM authenticated encryption, not “RSA sign + AES”.

### 4.1. Do not trust the header prior to verification

Because the header is read before decryption, an attacker can alter `alg`, `enc`, `kid`, `zip`, or `cty`. You may parse these fields to **check whether they match a fixed policy**, never using a self-asserted header to **grant permissions or expand trust**:

```text
GOOD:
  profile = trustedOrdersJweProfile()
  require header.alg == RSA-OAEP-256
  require header.enc == A256GCM
  key = trustedRecipientKeyRegistry.require(header.kid)
  require key belongs to orders-api, suitable for decrypt

BAD:
  key = download(header.jku)
  algorithm = chooseWhateverHeaderSays(header.alg)
  disableTagCheckIfDecryptionFails()
```

**Never arbitrarily fetch `jku`/`x5u`** from an unverified header. For recipient keys, `kid` must map within the recipient's own trusted keystore. If the key ID does not exist, do not scan every private key across all tenants.

### 4.2. Limit token length and parser complexity

Before invoking asymmetric decryption (expensive on CPU/HSM quota), enforce:

- Maximum HTTP header/token size per the API contract.
- Maximum JWE nesting/decompression depth and payload size.
- Strict compact serialization/JSON parser rejecting duplicate parameters or unsupported critical headers.
- Fixed allowed algorithms, key IDs, and tenant context.
- Rate limits and malicious-input controls to prevent `kid`/decryption floods.

Never perform unbounded `zip` decompression or log full ciphertexts when debugging parser failures.

## 5. Classifying “cannot decrypt”: six root-cause categories

### 5.1. Category A — Malformed token / not a JWE

Examples: three-part JWS string, garbage JSON, malformed Base64url, duplicate JWE header parameters, invalid IV/tag length.

**Interpretation:** Not a valid JWE under the profile. **Behavior:** Reject early, avoid hitting KMS if parsing already determines invalid input, and never decode the payload into a principal.

### 5.2. Category B — Wrong recipient or missing decryption key

A JWE encrypted for `payments-api` is sent to `orders-api`, `kid` does not belong to trusted keys, or the recipient rotated keys while one RS node has not yet received K2.

**Interpretation:** Could be a misrouted token, key distribution lag, or a key substitution attack. **Behavior:** Never use keys from another tenant/issuer, allow only bounded key refresh from the trusted registry, and never fall back to plaintext tokens.

### 5.3. Category C — Disallowed algorithm or mismatched key parameters

Header specifies `alg=RSA1_5` while policy permits only `RSA-OAEP-256`; unsupported `enc`; EC key on the wrong curve; KMS key with `sign` usage applied to `decrypt`.

**Interpretation:** Configuration mismatch or downgrade attempt. **Behavior:** Reject prior to decryption wherever possible; never “try other algorithms until plaintext emerges”.

### 5.4. Category D — Corrupted ciphertext, IV, or tag

A flipped ciphertext/tag byte, wrong IV, or mismatched key causes AEAD authentication to fail. With AES-GCM, **never expose plaintext to the application before the authentication tag verifies**.

**Interpretation:** Cannot reliably determine externally whether caused by network truncation, cache corruption, tampering, key mismatch, or serialization bug. **Behavior:** Reject with a normalized error class; avoid revealing hints that distinguish padding/tag/key failures.

### 5.5. Category E — Key service unavailable

KMS timeout, exhausted HSM sessions, 429 throttling, 5xx errors, missing workload identity/permissions, disabled key, or regional outage.

**Interpretation:** Never infer a token is forged merely because KMS is unavailable. **Behavior:** **Fail closed** (create no principal), classify as an infrastructure fault, use bounded retry/backoff or failover **solely to an approved key-service path**, and return `503` if defined by the API contract.

### 5.6. Category F — Decryption succeeded, yet token is still invalid

Outer JWE decrypts cleanly, yet inner JWS signature is invalid, `iss`/`aud` mismatches, token is expired, scope is missing, account is locked, grant is revoked, or DPoP/mTLS proof fails.

**Interpretation:** **Not a decryption failure.** Separate the cryptographic layer from issuer verification and authorization layers; return HTTP 401/403 per reason and endpoint contract.

### 5.7. Quick error matrix

| Symptom | Layer of origin | Safe outcome |
| --- | --- | --- |
| `JWEObject.parse` error | Parse/profile | Invalid token, no decryption |
| Unknown `kid` | Recipient key selection | Reject arbitrary keys, bounded refresh only |
| Disallowed `alg`/`enc` | Algorithm policy | Reject prior to decryption |
| Invalid AEAD tag | Cryptographic authentication | Reject, discard plaintext |
| Wrong recipient private key | Key management | Reject; inspect key registry/rotation |
| KMS IAM denied | Dependency/authz | Fail closed, security alert, never try local keys |
| KMS timeout/5xx | Infrastructure | Fail closed, 503/deny per contract, bounded retry |
| Invalid inner JWS | Issuer authentication | Reject even though decryption succeeded |
| Valid inner JWS, expired `exp` | Claims validation | Invalid token |
| Valid token, missing scope | API authorization | 403/deny, do not misclassify as decryption error |

## 6. HTTP responses: rejecting properly without creating an oracle

Bearer-authenticated APIs typically follow **RFC 6750**:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

This is **one valid representation**, not the sole body/status across every framework. For malformed or unverifiable encrypted tokens, 401 is typically appropriate. For verified tokens lacking `scope`, APIs typically return **403 `insufficient_scope`**. When a KMS/AS dependency outage prevents verification, returning **503 Service Unavailable** may fit the operational contract, while **never granting access**.

| Scenario | Invariant requirement | Typical response |
| --- | --- | --- |
| Malformed/tampered JWE or bad tag | Never establish authenticated principal | 401 Bearer `invalid_token` |
| Encryption key does not belong to recipient | Never use cross-tenant key | 401/invalid token |
| Invalid inner signature/issuer/audience | Never trust claims | 401/invalid token |
| Valid token lacking resource permission | Deny action | 403/`insufficient_scope` or resource policy 403 |
| KMS/RS decryption service timeout | Fail closed; never “allow” | 503 or 401 per API contract, raise alert |
| RP OIDC encrypted ID token fails decryption | Do not create login session | Login error/callback failure; never redirect user into authenticated area |
| OAuth token endpoint receives invalid refresh token | Do not issue access token | OAuth `invalid_grant` per context |

**Be careful with response details:** Never expose “right `kid` but wrong private key”, “authentication tag byte 10 failed”, “user Alice's token exists”, or “try key K2”. External responses should be uniform within the same security-invalidity class; internally, log **safe reason codes** for troubleshooting.

### 6.1. Do not conflate 401 and 403

`401` indicates **authentication/token is invalid or unacceptable**. `403` typically indicates **the principal may be valid, yet lacks permission for the action**. When a JWE fails to decrypt, no principal has been established, so **do not return 403 merely assuming a user exists**.

### 6.2. When is 503 appropriate?

If a request might carry a valid token yet KMS does not respond, the RS has no evidence the token is invalid; under a defined API contract, **503** signals “service temporarily unable to verify” without leaking key state. Do not assume every framework returns 503 automatically; map statuses consistently with security policy and observability. **Never use 503 as an excuse to let the request reach the controller.**

### 6.3. Client retries do not fix invalid tokens

For 401 `invalid_token` caused by a bad tag, the client must **not keep resending the same token**. Depending on the OAuth client, it may refresh or reauthenticate via a valid grant, but **never blindly retry forever or submit a refresh token to the RS**. For 503, the client may perform bounded retries with jitter/backoff without retrying non-idempotent mutations carelessly.

## 7. AEAD: the authentication tag is a mandatory boundary

AES-GCM and AEAD constructions provide **confidentiality and integrity/authenticity for data under the key/context**. A JWE with `enc=A256GCM` typically uses:

- **CEK:** 256-bit content-encryption key (32 bytes).
- **IV/nonce:** Value per JOSE profile (typically 96 bits for AES-GCM).
- **AAD:** Protected header bytes per the JWE specification.
- **Ciphertext:** Encrypted payload.
- **Authentication tag:** Data used to detect modification/tampering (typically 128 bits for JWE AES-GCM).

### 7.1. Decryption must never “emit temporary plaintext” before the tag check

```text
RECEIVE JWE
  -> check allowed alg/enc and length limits
  -> obtain correct CEK/key
  -> AEAD decrypt + authentication tag verification
       |
       +-- fail -> discard all intermediate data; reject
       |
       +-- pass -> plaintext may be parsed under token profile
  -> validate issuer/JWS/claims before authorization
```

Never trigger business actions or read `sub` to create a session from unauthenticated plaintext. With streaming cryptography, understand when the provider guarantees tag verification has completed; prefer standard JOSE SDKs over manual crypto assembly.

### 7.2. Never reuse a key–nonce pair with AES-GCM

**Reusing a nonce/IV with the same CEK/key** can severely compromise confidentiality and integrity. Token decryption failures can stem from buggy encryption code handling nonce/IV/CEK incorrectly. **Never “fix” errors by skipping the tag** or hardcoding a fixed IV so nodes stay “in sync”.

### 7.3. Is the header protected?

The JWE protected header serves as **authenticated additional data (AAD)** within JWE; altering `alg`/`enc`/`kid` in ways breaking structure or AAD normally causes tag verification/decryption to fail, yet **the header remains untrusted input prior to verification**. Therefore check allowlists and key mappings before paying decryption costs, and trust the token only after cryptographic validation completes.

### 7.4. Successful JWE decryption does not automatically authenticate the issuer

Anyone holding the RS's public encryption key can **encrypt** content to the RS. Consequently, for encrypted access/ID tokens requiring issuer authentication, architectures commonly use **signed-then-encrypted JWTs (nested)** or another profile with explicit issuer authentication. **Never treat successful decryption as proof that the OP/AS issued the token**, even when the decryption key lives in KMS.

## 8. Rotation: undecryptable tokens from out-of-sync old/new keys

A frequent production cause is uncoordinated **recipient encryption key rotation**:

```text
T0: RS holds private K1; AS encrypts to public K1.
T1: RS generates private K2; publishes public K2 to trusted AS registry.
T2: AS starts encrypting new tokens to K2.
T3: RS decrypts new K2 tokens; still decrypts eligible unexpired K1 tokens.
T4: After maximum old-token lifetime + in-flight/cache/skew window,
    RS stops accepting K1 per planned retirement policy.
```

**For encryption key rotation, key-holder timing differs from signing key rotation:**

- **AS/OP** needs **recipient encryption public key K2** before encrypting new tokens.
- **RS/RP** needs **private decryption key K2** before receiving K2-encrypted JWEs.
- **RS/RP** typically retains **private K1 to decrypt older tokens** during a bounded overlap window in planned rotations.
- Issuer **signing** keys for inner JWS have a separate lifecycle.

### 8.1. Key-state timeline

| Phase | AS encrypts new tokens | RS can decrypt | Policy |
| --- | --- | --- | --- |
| K1 active | Public K1 | Private K1 | Normal operation |
| K2 prepared | Still public K1 | Private K1 + K2 provisioned | Prepublish K2 |
| K2 cutover | Public K2 | Private K1 + K2 | Bounded overlap |
| K1 retired | Public K2 only | Private K2 | K1 no longer accepted |
| K1 compromised | Stop affected K1 usage immediately | Emergency policy | Do not wait for normal overlap |

### 8.2. Do not delete K1 prematurely

If the AS just switched encryption to K2 while clients still hold unexpired K1 JWEs, deleting K1 at the RS immediately can trigger **widespread 401s**. That is an *availability/correctness* failure, not proof that every token was forged. Plan rotation windows using **max token TTL, issuance cutoff, clock skew, cache/in-flight request duration, and distribution lag**.

### 8.3. Do not retain K1 indefinitely

Keeping old private keys around forever widens the attack surface and confidentiality exposure if a key leaks. Enforce a **clear retirement deadline**, monitor traffic still using old `kid` values, reject after the deadline, and clean up KMS/HSM key states and backups per retention policy.

### 8.4. Compromise differs from planned retirement

If **recipient private key K1 is compromised**, an attacker can decrypt captured JWE ciphertexts if they obtain both the tokens and the key. **Removing K1 from the public key registry does not restore confidentiality to past ciphertexts.** Execute security incident response: assess exposed data/tokens, stop new encryptions to K1, revoke/reissue tokens, and inspect logs/backups/captured traffic. This risk differs from an **issuer private signing key leak**, where an attacker can forge JWSs.

### 8.5. Key version / kid mismatch

Never let a JWE header declare `kid=K1` while the AS actually encrypts to **public K2** because an alias flipped mid-request. Tokens become undecryptable when the RS selects K1 from the header. Enforce **atomic mapping** of recipient key ID ↔ public key ↔ encryption operation and test concurrent rotations across nodes.

## 9. KMS/HSM in the decryption path

An RS may use:

1. **A private key handle via JCA/PKCS#11**, where the JOSE library invokes decryption without the private key ever leaving the HSM.
2. **A remote KMS Decrypt/Unwrap API**, where an adapter obtains the CEK or plaintext per the algorithm/provider contract.
3. **A managed JWE/decryption service** enforcing recipient/token-use policies and auditing.

**Never assume every KMS provides RSA-OAEP-256 decryption or supports all JOSE key-management algorithms.** Verify the **exact key type, operation, padding/hash/label/format, region, IAM permissions, and quotas**. Some KMS offerings support only envelope encryption or proprietary key wrapping rather than direct RSA-OAEP Compact JWE unwrapping.

### 9.1. Non-exportable decryption keys and the CEK

Under RSA-OAEP key management, KMS/HSM may unwrap/decrypt the **encrypted key** into the **CEK**, leaving the application to perform AES-GCM decryption. Depending on the architecture, **the CEK can still reside in RS RAM**, even though the RSA private key is non-exportable. Never claim “plaintext tokens never leave the HSM” unless the actual design guarantees that. Protect RAM/logs/dumps and avoid retaining CEKs or plaintext tokens longer than necessary.

### 9.2. Misconfigured IAM does not mean the token is invalid

KMS returns **AccessDenied** when an RS workload lacks `Decrypt` permission; that is an **integration/security configuration error**. Never allow the request through, yet also do not lump it together with tag tampering. Alert and audit caller identity/key state rather than granting `kms:*` across every service as a quick fix.

### 9.3. KMS unavailability can never mean “bypass authentication”

```java
// ANTI-PATTERN: strictly forbidden.
try {
    return decryptAndValidate(jwe);
} catch (Exception ignored) {
    return AuthenticatedPrincipal.trustedFallback();
}
```

This is a critical **fail-open** flaw. Infrastructure failures must be handled with circuit breakers, deadlines, bounded retries, and safe error responses; **never create an authenticated principal** without valid proof.

### 9.4. Key separation

| Key | Managing party | Used for |
| --- | --- | --- |
| AS/OP **private signing key** | Issuer | Signing JWS tokens |
| RS/RP **private decryption key** | Token recipient | Decrypting JWEs |
| RS/RP **public encryption key** | Recipient via controlled publication | AS/OP encrypting tokens |
| AS/OP **public signing key** | Issuer published via JWKS | RS/RP verifying inner JWS |
| KMS storage **KEK** | Storage owner | Wrapping/encrypting DEKs |
| Application **DEK** | Per encryption architecture | AEAD encrypting/decrypting data at rest |
| HMAC token digest key | AS/token store | Protected opaque token lookup |

Never reuse a single RSA key for both signing and decryption merely because both use RSA, unless a specialized profile/hardware workflow has passed dedicated security review. **Key purpose separation** reduces cross-protocol confusion and blast radius.

## 10. Designing an internal error classifier

A decryption component should return a **classified outcome** to the authentication boundary rather than returning “`null`” and leaving callers guessing whether the token was invalid or KMS failed. Example **conceptual** domain model:

```java
enum TokenProcessingFailure {
    MALFORMED_JWE,
    UNSUPPORTED_ALGORITHM,
    UNTRUSTED_RECIPIENT_KEY,
    DECRYPT_AUTHENTICATION_FAILED,
    DECRYPTION_SERVICE_UNAVAILABLE,
    DECRYPTION_PERMISSION_DENIED,
    INVALID_INNER_SIGNATURE,
    INVALID_TOKEN_CLAIMS,
    REVOKED_TOKEN,
    INSUFFICIENT_SCOPE
}
```

This enum contains **internal classification codes, not standardized OAuth error codes**, and must never be returned verbatim to clients. It drives internal logging/metrics, incident triage, and test assertions.

### 10.1. Decision logic

```mermaid
flowchart TD
    A[Incoming protected endpoint credential] --> B{Expected token format/profile?}
    B -->|No| X[Reject: invalid_token]
    B -->|Yes JWE| C{Parse and policy check OK?}
    C -->|No| X
    C -->|Yes| D{Trusted recipient key available?}
    D -->|Unknown or untrusted kid| X
    D -->|KMS outage or IAM failure| Y[Fail closed: dependency fault]
    D -->|Yes| E{Authenticated decryption succeeds?}
    E -->|No: invalid tag or key| X
    E -->|Yes| F{Inner signature and token claims valid?}
    F -->|No| X
    F -->|Yes| G{Scope, tenant, resource policy allow?}
    G -->|No| Z[403 or policy denial]
    G -->|Yes| H[Authorize API action]
```

### 10.2. Never turn exceptions into trust signals

Wrong:

```java
// WRONG: broad catch creates a principal with zero valid proof.
try {
    return decrypt(token);
} catch (RuntimeException err) {
    return parseUnverifiedJwtPayload(token).getSubject();
}
```

Right in principle:

```text
try:
  verifiedClaims = decrypt_then_verify_then_validate(token)
  principal = createPrincipal(verifiedClaims)
  return AUTHENTICATED
catch InvalidToken:
  return DENIED_INVALID_CREDENTIAL
catch TrustedDependencyUnavailable:
  return DENIED_UNVERIFIABLE_DEPENDENCY
catch other unexpected failure:
  return DENIED + SECURITY_ALERT
```

There must be no branch that says “retry with `alg=none`”, “use plaintext claims”, “skip tag verification”, or “treat as internal request and allow”.

### 10.3. Internal reason codes vs. external behavior

| Internal reason | Client-visible behavior | Operational action |
| --- | --- | --- |
| `MALFORMED_JWE` | Invalid credential | Inspect parser/client input; tighten rate limit if flooded |
| `UNSUPPORTED_ALGORITHM` | Invalid credential | Check policy downgrade attempts or issuer mismatch |
| `UNTRUSTED_RECIPIENT_KEY` | Invalid credential | Bounded trusted key refresh; investigate rotation/tenant |
| `DECRYPT_AUTHENTICATION_FAILED` | Invalid credential | Never leak tag/IV/key details; check mismatch/tampering |
| `DECRYPTION_SERVICE_UNAVAILABLE` | No authorization, possibly 503 | KMS/network/quota alert; bounded retry/failover |
| `DECRYPTION_PERMISSION_DENIED` | No authorization, possibly 503 | IAM/key policy security alert; grant no new access |
| `INVALID_INNER_SIGNATURE` | Invalid credential | Verify issuer signing JWKS and inner token format |
| `INVALID_TOKEN_CLAIMS` | Invalid credential | Verify issuer/aud/type/exp/nbf/nonce |
| `REVOKED_TOKEN` | Invalid credential | Check AS grant/revocation consistency |
| `INSUFFICIENT_SCOPE` | 403/deny | Verify scope/resource policy; do not blame decryption |

**Never return internal reasons** such as `DECRYPT_AUTHENTICATION_FAILED` or `UNKNOWN_KID_K2` in public JSON payloads; attackers can probe keys and recipients. Internal traces must also strip raw JWTs, CEKs, and plaintext claims.

## 11. Java/Nimbus JOSE: validate profile before decrypting

**Nimbus JOSE + JWT** is a widely used JOSE implementation in Java/Spring. This example uses an **outer JWE with RSA-OAEP-256 + A256GCM** wrapping an **inner JWS with PS256**. This is an **illustrative pinned profile**, not a universal algorithm choice for all tokens.

### 11.1. Component architecture

```text
StrictEncryptedAccessTokenProcessor
  |
  +-- trusted expected token profile: JWE RSA-OAEP-256/A256GCM
  +-- recipientPrivateKeyRegistry: registered K1/K2 only
  +-- Nimbus JWEObject.parse + RSADecrypter
  +-- trusted issuer verifier: nested SignedJWT PS256
  +-- claims validation: iss/aud/typ/exp/scope
  +-- optional revocation/sender binding authorization layer
```

The code below shows **application-defined domain interfaces**, not a complete Spring Boot application or out-of-the-box registry class. It deliberately prevents unverified plaintext from ever becoming an authenticated principal.

### 11.2. JWE decryption and inner JWT dispatch

```java
import com.nimbusds.jose.EncryptionMethod;
import com.nimbusds.jose.JOSEException;
import com.nimbusds.jose.JWEAlgorithm;
import com.nimbusds.jose.JWEObject;
import com.nimbusds.jose.crypto.RSADecrypter;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;
import java.security.interfaces.RSAPrivateKey;
import java.text.ParseException;

interface TrustedRecipientKeys {
    // Look up strictly within orders-api's registry, never via token jku/x5u.
    RSAPrivateKey requireOrdersDecryptionKey(String kid);
}

interface TrustedIssuerJwtVerifier {
    // Must verify inner signature, iss, aud, typ, exp, nbf, etc.
    JWTClaimsSet verifyAndValidate(SignedJWT signedJwt);
}

public final class StrictNestedAccessJweProcessor {
    private final TrustedRecipientKeys recipientKeys;
    private final TrustedIssuerJwtVerifier issuerVerifier;

    public StrictNestedAccessJweProcessor(
        TrustedRecipientKeys recipientKeys,
        TrustedIssuerJwtVerifier issuerVerifier
    ) {
        this.recipientKeys = recipientKeys;
        this.issuerVerifier = issuerVerifier;
    }

    public JWTClaimsSet process(String compactJwe) {
        try {
            JWEObject jwe = JWEObject.parse(compactJwe);
            var header = jwe.getHeader();

            if (!JWEAlgorithm.RSA_OAEP_256.equals(header.getAlgorithm())
                || !EncryptionMethod.A256GCM.equals(header.getEncryptionMethod())
                || header.getKeyID() == null
                || header.getKeyID().isBlank()) {
                throw new InvalidProtectedTokenException();
            }
            if (header.getContentType() == null
                || !"JWT".equals(header.getContentType().toString())) {
                throw new InvalidProtectedTokenException();
            }
            if (header.getCriticalParams() != null
                && !header.getCriticalParams().isEmpty()) {
                throw new InvalidProtectedTokenException();
            }

            // Trusted registry must check key purpose, recipient, and environment.
            RSAPrivateKey key = recipientKeys
                .requireOrdersDecryptionKey(header.getKeyID());

            // Authenticated decrypt: wrong key/tag/ciphertext throws an exception.
            jwe.decrypt(new RSADecrypter(key));

            // Do not treat plaintext directly as claims; profile requires nested JWS.
            SignedJWT inner = SignedJWT.parse(
                jwe.getPayload().toString()
            );
            return issuerVerifier.verifyAndValidate(inner);
        } catch (ParseException | JOSEException ex) {
            // Do not log ex message or raw compactJwe to avoid leaking metadata.
            throw new InvalidProtectedTokenException();
        }
    }
}

final class InvalidProtectedTokenException extends RuntimeException {
    InvalidProtectedTokenException() {
        super("Invalid protected token");
    }
}
```

**Intentional limitations of this example:**

- `TrustedRecipientKeys` is an abstraction that must distinguish **unknown/mismatched `kid`** from **KMS outage/IAM denied**. The simplified snippet shows the happy path and `ParseException/JOSEException`; production code must catch and map **registry/KMS domain exceptions** before generating a response.
- Provider-backed private key handles may not work directly with Nimbus `RSADecrypter`. With **remote KMS unwrapping**, use a JOSE adapter aligned with your provider API/algorithm and protect the CEK in RAM; never assume an `RSAPrivateKey` is exportable or that a KMS ID can pass as a raw private key.
- Enforce input length limits, total nesting, decompression rules, key/key-type policy, ciphertext size limits, strict parsing, and rate limits **before** expensive decryption.
- If `cty=JWT` is mandated in this profile, the AS must actually produce nested JWTs; never assume every valid JWE must carry `cty=JWT`.
- `verifyAndValidate` must verify the inner trusted issuer signing key, alg, `typ`, and claims—**never parse alone**.
- Do not hand `JWTClaimsSet` straight to a controller and skip authorization. Callers still enforce scope, tenant, sender proof, and grant/revocation checks per service contract.

### 11.3. Inner JWS: separating issuer signing set and recipient decryption keys

```java
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.crypto.RSASSAVerifier;
import com.nimbusds.jose.jwk.JWK;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;
import java.time.Instant;
import java.security.interfaces.RSAPublicKey;

public final class Ps256IssuerTokenVerifier
    implements TrustedIssuerJwtVerifier {

    private final JWKSet issuerPublicKeys; // Loaded from PINNED issuer JWKS

    public Ps256IssuerTokenVerifier(JWKSet issuerPublicKeys) {
        this.issuerPublicKeys = issuerPublicKeys;
    }

    @Override
    public JWTClaimsSet verifyAndValidate(SignedJWT inner) {
        try {
            if (!JWSAlgorithm.PS256.equals(inner.getHeader().getAlgorithm())
                || inner.getHeader().getKeyID() == null) {
                throw new InvalidProtectedTokenException();
            }

            JWK jwk = issuerPublicKeys
                .getKeyByKeyId(inner.getHeader().getKeyID());
            if (!(jwk instanceof RSAKey rsaJwk)) {
                throw new InvalidProtectedTokenException();
            }
            RSAPublicKey publicKey = rsaJwk.toRSAPublicKey();
            if (publicKey.getModulus().bitLength() < 3072
                || !inner.verify(new RSASSAVerifier(publicKey))) {
                throw new InvalidProtectedTokenException();
            }

            JWTClaimsSet claims = inner.getJWTClaimsSet();
            Instant now = Instant.now();
            if (!"https://id.example.test".equals(claims.getIssuer())
                || !claims.getAudience().contains("orders-api")
                || claims.getExpirationTime() == null
                || !claims.getExpirationTime().toInstant().isAfter(now)
                || (claims.getNotBeforeTime() != null
                    && claims.getNotBeforeTime().toInstant().isAfter(now))) {
                throw new InvalidProtectedTokenException();
            }
            // Profile-specific checks still required:
            // header typ=at+jwt, client/subject, expected claims and scope,
            // sender binding and resource-level authorization/revocation.
            return claims;
        } catch (Exception ex) {
            throw new InvalidProtectedTokenException();
        }
    }
}
```

**This is an illustrative verifier layer, not a production-ready RS.** Production requires trusted issuer/key namespacing, JWK key usage/alg consistency, critical header handling, `at+jwt` token typing, max lifetime/skew checks, scope/tenant/resource authorization, and detailed safe auditing. Do not apply `catch (Exception)` at the *issuer verification boundary* to mask **KMS dependency outages** in decryption; those faults must be classified separately rather than disguised as “wrong `kid`”. Requiring RSA-3072 is an **organizational policy example**; the JWA minimum for RSA JWS is 2048 bits.

### 11.4. Avoid code that tries multiple keys blindly

```java
// ANTI-PATTERN: never use for attacker-controlled tokens.
for (PrivateKey key : allTenantsAndAllOldKeys) {
    try {
        return decryptJweWith(key, compactJwe);
    } catch (Exception ignored) {
        // Keep trying.
    }
}
return allowAsLegacyOpaqueToken(compactJwe);
```

This creates **cross-tenant key confusion** alongside a **timing/key-existence oracle, CPU/KMS DoS, and downgrade**. Instead, use `kid` as a *selector inside a trusted recipient namespace*, pin the token profile, and reject when no matching key exists. If a legacy profile lacks `kid`, define a reviewed migration plan with a **bounded key set**, never scanning all production keys.

## 12. Spring Security: JWE does not automatically become a JWT Resource Server

Spring Security `oauth2ResourceServer().jwt()` normally processes **signed JWTs/JWS** via its configured `JwtDecoder`; **never assume by default** that it automatically decrypts all compact JWEs or verifies nested JWSs. Exact behavior depends on framework version, decoder/JOSE integration, and customization.

### 12.1. Architecture with a custom trusted decoder

```text
BearerTokenAuthenticationFilter
       |
       v
StrictEncryptedJwtDecoder (custom adapter)
       |
       +-- enforce compact JWE profile + size limits
       +-- trusted recipient key + KMS/HSM decrypt
       +-- verify inner JWS against issuer JWKS
       +-- validate iss/aud/typ/exp/nbf
       |
       v
Verified Jwt / Authentication token
       |
       v
Spring Security authorization rules + service-layer tenant policy
```

**Do not** construct a Spring `Jwt` via `Jwt.withTokenValue(encryptedToken).claims(parsedUntrustedClaims)` prior to verification/decryption. When the adapter returns a `Jwt`, **every claim must already have passed trust, cryptographic, and token validation** before the framework accepts it.

### 12.2. Spring Security configuration fragment

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersJweResourceServerSecurity {
    @Bean
    SecurityFilterChain resourceApi(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/v1/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/v1/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth.jwt(
                Customizer.withDefaults()));
        return http.build();
    }
}
```

**This fragment shows only the resource-server authorization filter.** It **does not turn on JWE decryption automatically**. You must supply a **custom `JwtDecoder` or authentication provider** that decrypts the outer JWE, verifies the inner JWS, and validates claims per profile; Spring's `jwt()` does not substitute for that logic. Check framework versions, error mapping, CSRF/session model, and resource-layer audience/tenant validation.

### 12.3. `JwtDecoder` domain contract (pseudocode)

```java
// PSEUDOCODE - implement framework adapter according to your Spring version.
final class StrictEncryptedJwtDecoder /* implements JwtDecoder */ {
    VerifiedJwt decode(String bearerValue) {
        requireSizeAndExpectedFormat(bearerValue);
        var jwe = trustedJweProcessor.decryptAndVerifyInnerJwt(bearerValue);
        requireIssuerAudienceTypeAndLifetime(jwe);
        return createVerifiedFrameworkJwt(jwe);
    }
}
```

In an actual implementation, `JwtDecoder.decode` returns a `Jwt` or throws a `JwtException` per Spring's contract. **Infrastructure failures like KMS unavailable must be represented and caught separately so the auth boundary fails closed**, optionally mapping through a custom `AuthenticationEntryPoint` or security exception handler to return 503 per the API contract. Spring Security filter exceptions are **not necessarily** handled by MVC `@ControllerAdvice`; test actual filter-chain responses.

### 12.4. Spring Opaque Token is a separate path

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://id.example.test/oauth2/introspect
          client-id: orders-api-introspector
          client-secret: TEST_ONLY_PLACEHOLDER
```

With opaque bearer tokens, the RS uses an `OpaqueTokenIntrospector` per the AS contract rather than trying to decrypt them as JWEs. Introspection returning `active=false` yields no authenticated principal; `active=true` still requires audience/type/scope/policy checks. **Never configure JWT and opaque side-by-side with arbitrary fallback** unless the security profile defines safe token routing.

### 12.5. AuthenticationEntryPoint and public error responses

For invalid JWEs, the Spring Bearer authentication layer can produce:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
```

For KMS outages, custom exception translation may return `503` (per service contract), provided you verify **no authenticated `SecurityContext` exists**, the controller **runs no business operations**, and logs/responses leak neither raw tokens nor key details.

## 13. OIDC: encrypted ID token fails decryption → no login

In OIDC, an RP can register to ask the OP to encrypt ID tokens to the **client/RP's public encryption key** per negotiated `id_token_encrypted_response_alg` and `id_token_encrypted_response_enc`. When the RP receives a JWE that **cannot be decrypted**:

1. Never parse `sub`/`email` claims from ciphertext or an unverified payload.
2. Never create an authenticated local session or link an account.
3. Verify expected issuer/client registration and the **matching private decryption key/version**.
4. If outer decryption succeeds, verify ID token signature/claims/nonce per the OIDC profile before login.
5. Return a user-friendly login failure without displaying `kid`/KMS errors or the raw ID token.
6. If caused by key rotation/configuration, restore registration/key distribution per runbook; **never disable ID token encryption arbitrarily** for a client requiring encrypted responses.

### 13.1. Example: RP rotates keys out of order

```text
RP generated new K2 and deleted K1 private.
OP still encrypts ID tokens to public K1 from registered client JWKS.
RP callback receives JWE kid=K1.
Decrypt fails -> login failure.
```

The fix is never to bypass decryption. The RP must **publish/register K2 properly, coordinate OP cutover, and keep K1 in bounded overlap** during planned rotations if policy permits. If K1 is compromised, follow incident policy rather than keeping a dangerous key for login UX.

### 13.2. OIDC nonce and account binding

If decryption succeeds yet `nonce` is wrong, `aud` differs from client ID, `iss` is unrecognized, or `exp` has passed, **do not log the user in**. Secure local account linking on (`iss`, `sub`) or a trusted account-linking procedure, not email alone. Decryption does not replace those checks.

### 13.3. Never confuse encrypted UserInfo with an ID token

OIDC can also use encrypted/signed UserInfo responses under separate registration and profile rules. **Never treat every JWE arriving at the RP as an ID token.** Enforce endpoint/content-type/profile-aware validation to prevent cross-JWT confusion.

## 14. Access token encryption: the RS must verify recipient and issuer

An AS can issue an encrypted access token specifically for `orders-api`. A JWE may be:

- **Encrypted JSON claims** defined by an application/authorization profile with another issuer authentication mechanism.
- **A nested signed-then-encrypted JWT**, where outer JWE provides confidentiality and inner JWS provides issuer authenticity.

Without an explicit trust contract, **never treat a “valid AES tag” as OAuth authorization evidence**. With public-key encryption, anyone knowing the public key can encrypt data for the RS; inner signature/issuer authentication must be settled in the token profile.

### 14.1. Do not encrypt for the wrong audience

For example, a JWE is encrypted for `orders-api`, yet its inner JWT carries `aud=payments-api`. Even if the RS decrypts it due to a shared decryption key or key store, it **must still deny** for audience mismatch. Encryption for the right recipient and an exact audience claim are **two complementary boundaries**, not substitutes.

### 14.2. Encryption does not automatically restrict scope

A JWE carrying `scope=orders:read` must not be allowed to call `POST /orders` just because decryption/tag passed. The API still requires scope, role, tenant/object ownership, and consent/grant state checks. Typically return **401** for invalid tokens and **403** when a valid token lacks permission under the API contract.

### 14.3. Token revocation remains necessary

A JWE token can still decrypt and authenticate cleanly after the AS **revokes the authorization grant**. Cryptographic decryption does not know AS state. Where revocation-aware enforcement is required at the RS, use introspection, denylists, grant versions, or another designed mechanism with clear propagation latency and caching rules.

### 14.4. Sender constraints

JWE confidentiality **does not make a bearer token copy-proof**. If an attacker captures a valid JWE access token, they can replay the ciphertext verbatim to the RS without decrypting it. When required by the threat model, use mTLS-bound or DPoP-bound tokens with profile-compliant **proof/key binding**; the RS must validate the proof/certificate, not merely decrypt the outer JWE.

## 15. Do not turn decryption failures into a token-existence oracle

### 15.1. Why this matters

If an API returns distinct error responses:

```text
"unknown kid"              -> 404
"right key but bad tag"     -> 401 with detail "wrong authentication tag"
"private key K1 disabled"   -> 422
"token for tenant A"       -> 403 naming tenant A
```

an attacker can probe the key registry, recipient/tenant topology, or token structure. Timing differences from trying multiple keys during decryption can also act as a **side channel**. External responses must be normalized and **must never leak internals of the cryptographic boundary**.

### 15.2. Malformed input vs. outage errors

Distinguishing **invalid credential (401)** from **service unavailable (503)** is valid because their operational semantics differ; within the invalid-credential class, however, never return fine-grained key/tag diagnostics. KMS IAM denied typically warrants an incident ticket and urgent alert without revealing principal or key references to the client.

### 15.3. Rate limiting and anti-DoS

Asymmetric decryption and KMS calls are expensive. An attacker can send thousands of bogus tokens to:

- Force the RS to parse oversized JWEs.
- Trigger `kid` refresh storms.
- Exhaust KMS/HSM decryption quotas.
- Flood logs and audit queues.

Validate size, algorithm, and `kid` format early, enforce a **trusted bounded cache**, rate limits, circuit breakers, and per-workload quotas. **Never drop cryptographic checks to boost throughput.**

### 15.4. Never log ciphertext assuming it is harmless

An encrypted access token is still a **bearer credential**. Even if support staff cannot read the claims, a copied raw JWE can be used to call APIs while still valid. **Never log raw JWEs, ID tokens, refresh tokens, Authorization headers, or URLs containing tokens.** Logs should keep safe request correlation IDs, normalized error classes, and approved internal key alias refs.

## 16. Caching, retries, and recovery limits

### 16.1. “Unknown `kid`” vs. “KMS returned 503”

If a JWE arrives with `kid=K2` not yet in the **trusted recipient key registry**, a bounded refresh/reload may be appropriate when prepublished K2 was just rolled out. If KMS returns 503 for an already-known key reference, that is a **dependency outage**, never a reason to download arbitrary JWKs from `jku`.

### 16.2. Never iterate over all keys

Trying K1, K2, K3... on every attacker-supplied JWE:

- Amplifies KMS/hardware cost.
- Lengthens response timing depending on key position.
- Risks crossing tenant/issuer boundaries.
- Masks key registration bugs and downgrades.

Map `kid` to a **bounded key set scoped by recipient/tenant/profile**. If a legacy profile lacks `kid`, define an explicit migration exception with a small key count, short TTL, and sunset date; never scan the entire keystore by default.

### 16.3. Retry policy for KMS

```text
KMS response class:
  AccessDenied -> no retry without configuration/security review
  KeyDisabled  -> no retry until managed key state changes
  429 / 503    -> bounded exponential backoff + jitter
  Timeout      -> retry only within request deadline

All cases:
  no principal until authenticated decrypt succeeds
  no logging raw token
  no local insecure fallback
```

Never retry indefinitely; synchronized retries worsen outages and 429 storms. Enforce per-service budgets, capacity planning, and adaptive throttling.

### 16.4. Never cache plaintext/claims indefinitely

If an RS caches decrypted tokens or verified principals to reduce KMS cost, the cache must be:

- Keyed by a safe cryptographic token reference rather than logging raw bearer strings.
- Bounded by a TTL **never exceeding `exp`** or authentication/authorization/revocation limits.
- Scoped by issuer, audience, recipient key, token type, and tenant context.
- Invalidated on key compromise, grant revocation, or policy changes.
- Prohibited from writing plaintext JWE claims or CEKs into unprotected distributed caches.

**Caching a verified principal never makes a revoked grant valid.** When revocation policy demands near-immediate denial, implement matching cache invalidation or state checks.

## 17. Multi-region: the same token may decrypt in A yet fail in B

```text
AS encrypts token to public K2, kid=K2

RS Region A:
  private K2 available + policy updated -> decrypt PASS

RS Region B:
  key registry still K1-only -> unknown kid / decrypt FAIL

RS Region C:
  key K2 exists, KMS IAM role denied -> dependency fault
```

These three failures have **different root causes**, even though users only see login or API errors. Deployments need:

1. K2 private keys and permissions available in every authorized region before issuer cutover.
2. AS/OP begins encrypting to K2 only after client/RS key registries are updated.
3. K1 decryption retained for a bounded planned window.
4. Monitoring segmented by region, key ID, and service identity—never raw tokens.
5. Drills for failover, key restoration, KMS outages, alias mismatches, and rollbacks.

### 17.1. Disaster recovery is not just restoring encryption keys

If private K1 is restored while the grant/revocation store is lost, the RS may decrypt old tokens and accept grants the AS already revoked. DR must encompass **issuer trust, token policy, revocation state, client registration, KMS key state, JWKS mappings, and auditing**.

### 17.2. Region-specific key restrictions

Some KMS/HSM deployments enforce key residency, region, or tenant policies. Never copy private K1 across regions just to “fix decryption errors” if compliance or policy forbids it. Instead use **per-region key registration**, token routing, multi-recipient JOSE profiles, or another security-reviewed architecture.

### 17.3. Concurrency during key rotation

An AS might read `kid=K1` just before a configuration refresh flips the encryption public key to K2. Without pinning an immutable snapshot of key material + `kid` within the same request, tokens become mismatched and undecryptable. Test for this race:

```text
Thread A reads kid=K1
Thread B updates current encryption key -> K2
Thread A encrypts using currentKey() = K2
JWE header still kid=K1
=> unintended undecryptable token
```

Fix: use an **atomic immutable key-version snapshot** pairing the header with the public encryption operation and canary/issuer rollouts, never resolving a mutable global alias twice in one issuance call.

## 18. Safe auditing and telemetry

### 18.1. Two observability dimensions

- **Token issuer:** Safely record recipient public-key ID, `alg`/`enc`, token profile, and issuance approval—never the raw JWE.
- **RS/RP:** Record safe request ID, trusted recipient profile, normalized failure class, region/key-registry state, and latency.
- **KMS/HSM:** Record workload identity, key reference/version, API operation, IAM decision, error category, and request correlation.

### 18.2. Example event without raw tokens

```json
{
  "event": "token_processing_denied",
  "trusted_resource_ref": "orders-api",
  "token_profile": "nested-jwe-access",
  "algorithm_expected": "RSA-OAEP-256",
  "encryption_expected": "A256GCM",
  "recipient_key_ref": "orders-key-2026-b",
  "error_category": "DECRYPT_AUTHENTICATION_FAILED",
  "auth_result": "DENIED",
  "region": "test-region-A",
  "correlation_id": "req-2026-test-42"
}
```

`recipient_key_ref` in audit logs must be an approved/normalized internal reference, **never an arbitrary attacker-supplied `kid`**. Never log full JWT headers (which may carry malicious strings), claims, signatures, CEKs, ciphertexts, KMS plaintexts, or exception traces containing raw tokens.

### 18.3. Metrics

```text
jwe_process_total{resource="orders-api",result="ok|invalid|dependency"}
jwe_decrypt_duration_seconds{resource="orders-api",profile="rsa-oaep-256-a256gcm"}
jwe_invalid_token_total{reason="malformed|alg|kid|tag|inner_signature|claims"}
kms_decrypt_errors_total{service="orders-api",class="timeout|denied|throttled"}
recipient_key_rotation_phase{resource="orders-api",phase="prepared|active|retired"}
jwe_processing_denial_total{region="A|B",class="policy|crypto|dependency"}
```

**Never use raw tokens, user IDs, arbitrary `kid` strings, or untrusted issuer URLs as metric labels.** Base alerts on baselines/thresholds correlated with deployments and rotations rather than assuming every invalid tag proves an attack.

### 18.4. Auditing must not become a decryption oracle

Detailed logs are restricted to authorized operators with proper retention and access controls. External errors remain uniform without leaking key, version, or tenant existence. Even internally, **never store exact ciphertexts** to “debug tomorrow”—they remain replayable credentials.

## 19. Test matrix for “undecryptable tokens”

To ensure the system **rejects properly**, do not only verify that one valid JWE returns HTTP 200. Test **negative cases**, error mappings, key lifecycles, sender/issuer/claim policies, and failure paths that must never materialize an authenticated principal.

| # | Scenario | Required outcome / verification |
| --- | --- | --- |
| 1 | Valid nested JWE, matching key/alg/enc/JWS/claims/scope | API permits per resource policy |
| 2 | Missing bearer token on protected endpoint | 401/deny |
| 3 | Garbage string instead of JWE | Parser rejects, no KMS call |
| 4 | Three-part JWS sent to JWE-only endpoint | Reject without falling back to plain JWT |
| 5 | Opaque token sent to JWE-only endpoint | Reject per profile, no arbitrary “try decrypt” |
| 6 | Four-part or six-part JWE | Parser rejects |
| 7 | Empty `encrypted_key` with out-of-allowlist `alg=dir` | Reject on alg policy, not solely on emptiness |
| 8 | Empty `encrypted_key` with RSA-OAEP-256 | Reject as malformed per key management profile |
| 9 | Invalid Base64url in protected header | Reject |
| 10 | Malformed JSON or duplicate params in protected header | Strict parser/profile rejects |
| 11 | Oversized JWE token | Reject before expensive decryption |
| 12 | Out-of-allowlist `alg=RSA1_5` | Reject; no legacy fallback |
| 13 | `alg=none` in JWE profile | Reject unsupported alg |
| 14 | `alg=RSA-OAEP` when RSA-OAEP-256 is expected | Reject when profile pins OAEP-256 |
| 15 | `enc=A128GCM` when A256GCM is expected | Reject |
| 16 | Out-of-policy `enc` | Reject without auto-selecting a decoder |
| 17 | Missing `kid` when required by profile | Reject |
| 18 | Unknown `kid` | Reject or bounded trusted-registry refresh, then reject |
| 19 | Identical `kid` across two tenants | Never select the other tenant's key |
| 20 | `kid` containing path traversal/URL | Never use as file path or URL |
| 21 | Header `jku` pointing to attacker URL | Never fetch/trust arbitrary public keys |
| 22 | Header `x5u` pointing to metadata service | Block SSRF and key substitution |
| 23 | Unsupported `crit` header | Reject |
| 24 | Out-of-profile `zip` header | Reject; no arbitrary decompression |
| 25 | Compressed JWE expanding excessively | Bounded decompression and size enforcement |
| 26 | Wrong RS decryption key | Decryption fails, no principal |
| 27 | Wrong KMS key version for `kid` | Reject and alert on mapping/rotation |
| 28 | Wrong RSA key size/purpose | Reject per key policy |
| 29 | KMS decrypt key in `Disabled` state | Fail closed, classify dependency/key state |
| 30 | Recipient key mistakenly placed in issuer signing JWKS | No cross-use between signing and encryption keys |
| 31 | Single-byte alteration in AES-GCM ciphertext | Authentication tag check fails, reject |
| 32 | Altered AES-GCM authentication tag | Reject without consuming partial plaintext |
| 33 | Altered IV | Reject without bypassing tag |
| 34 | Altered JWE AAD/protected header | Reject on integrity/protocol validation failure |
| 35 | Wrong CEK | Decryption/authentication fails, reject |
| 36 | Wrong CEK length for A256GCM | Reject cryptographic parameters |
| 37 | Encryption reuses IV with same key | Security test catches sender bug |
| 38 | Tag verification exception | Never print tag/CEK/plaintext; reject |
| 39 | Outer decryption succeeds, yet plaintext is not a JWS | Reject per nested profile |
| 40 | Outer decryption succeeds, inner JWS signature invalid | Reject issuer authenticity |
| 41 | Outer decryption succeeds, inner `alg=none` | Reject |
| 42 | Outer decryption succeeds, unknown inner JWS `kid` | Reject via trusted issuer key selection |
| 43 | Outer decryption succeeds, wrong inner `iss` | Reject |
| 44 | Outer decryption succeeds, wrong inner `aud` | Reject |
| 45 | Outer decryption succeeds, wrong inner `typ` | Reject per profile |
| 46 | Expired inner JWT | Reject; do not blame decryption |
| 47 | Inner JWT with future `nbf` | Reject |
| 48 | Inner JWT missing required claim | Reject |
| 49 | Active inner JWT lacking `orders:write` | 403/deny write |
| 50 | Valid inner JWT for wrong tenant | 403/resource policy denial |
| 51 | Encrypted ID token at RP with wrong `nonce` | Do not create login session |
| 52 | Encrypted ID token with `aud` of another client | RP rejects |
| 53 | Encrypted access token submitted as ID token | RP rejects token purpose |
| 54 | Refresh token sent to RS as JWE access token | Reject token type/use |
| 55 | DPoP proof mismatching `ath`/`htu`/`htm` | RS denies even though JWE decrypts |
| 56 | mTLS-bound token with wrong peer certificate | RS denies |
| 57 | JWE ciphertext copied and replayed as bearer | Token theft defenses and revocation tests |
| 58 | Grant revoked, yet JWE still decrypts | RS revocation-aware policy denies |
| 59 | KMS AccessDenied | Fail closed, alert IAM, no insecure fallback |
| 60 | KMS 429 throttling | Bounded backoff, no principal |
| 61 | KMS 503/network outage | Fail closed, safe service error |
| 62 | KMS timeout | No unbounded retries or silent allow |
| 63 | HSM sessions exhausted | No legacy plaintext fallback |
| 64 | KMS key disabled during decryption | Deny and classify operationally |
| 65 | RSA-OAEP-256 unsupported by provider | Reject with no downgrade to RSA1_5 |
| 66 | AS public K2 published before RS receives private K2 | Detect rollout/recipient registration gap |
| 67 | RS private K2 ready while AS still encrypts K1 | K1 overlap valid within planned window |
| 68 | RS deletes K1 before old JWEs expire | Detect availability regression |
| 69 | Old K1 token after retirement deadline | Reject per policy |
| 70 | K1 compromised, AS stops encrypting while RS still trusts/decrypts | Incident propagation test |
| 71 | KMS alias K2 while JWE header says `kid=K1` | Reject; canary mapping catches error |
| 72 | Multi-region A decrypts, B reports unknown `kid` | Rotation readiness/region tests |
| 73 | Multi-region key residency policy violated | Security/compliance gate fails |
| 74 | AS/RS restores stale recipient keys or grant state | No unauthorized resurrection |
| 75 | Unknown `kid` flood | Rate-limited trusted refresh, no KMS DoS |
| 76 | Error response names actual private key | Error-oracle/privacy test fails |
| 77 | Raw JWE/ID/access token in logs/CI/APM | Redaction/security gate fails |
| 78 | Plaintext JWT claims/CEK in metrics | Security gate fails |
| 79 | Invalid token cached indefinitely as “key service outage” | Error/cache separation test fails |
| 80 | Invalid JWE yields authenticated `Jwt` from custom Spring decoder | Security test fails; no principal |

### 19.1. Which test layer answers which question?

- **Unit:** Parser/allowlist/`kid` routing, error classification, tag failure handling, claims/scope checks.
- **Component:** Nimbus JWE decryption, trusted registry, inner JWS verification, Spring `JwtDecoder`/authentication entry point.
- **Integration:** Real AS issuing test JWEs for RS/RP using sandbox K1/K2 keys, right `alg`/`enc`, and KMS/HSM adapters.
- **End-to-end:** OAuth grant → token issuance → encryption → client API → decrypt → issuer verify → authorization/revocation.
- **Resilience:** KMS quotas/outages, HSM sessions, JWKS/key rollover, multi-region, failover, cached verified tokens.
- **Security:** Wrong recipient, key substitution, malformed critical headers, decompression bombs, invalid tags, data leakage, downgrades, and replay.

### 19.2. Never induce production outages to test

Destructive cases (disabling a recipient key, live revocation, KMS outages, private key compromise drills) run in **isolated sandboxes** or change-approved environments. Never send test ciphertexts containing real credentials to arbitrary providers, and never capture raw production tokens to “build fixtures”.

## 20. Integration scenario: the same token before and after rotation

### 20.1. Pre-rotation baseline

1. Provision recipient private key **K1** at test RS and register public K1 with test AS.
2. AS issues a **nested JWE** with `alg=RSA-OAEP-256`, `enc=A256GCM`, `kid=K1`, and inner PS256 JWS containing `iss`/`aud=orders-api`, `scope=orders:read`.
3. RS call `GET /v1/orders/fixture-42` with K1 JWE → **200**.
4. No-token / wrong-scope controls → **401/403** per contract.
5. If K1 JWE fails prior to rotation, test status is **SETUP_FAILED**—do not report post-rotation failure as PASS.

### 20.2. Prepublish K2

6. Generate recipient private **K2** and register public K2 in AS's trusted registry.
7. Verify all RS nodes/regions hold K2 decryption rights and approved `alg`/`enc` policy.
8. AS switches encryption of new JWEs to K2 with header `kid=K2`; verify new JWE → 200.
9. During planned overlap, existing unexpired K1 JWEs remain valid when K1 is permitted to decrypt → 200 per TTL/grant/security policy.
10. After the deprecation window closes, K1 JWEs must be rejected **per key retirement policy**, even if earlier tokens may already have expired.

### 20.3. Key rotation vs. invalid claims

Also test an inner PS256 JWS with wrong `aud`, expired `exp`, or revoked status. If the RS decrypts successfully yet returns 401, **do not log “K2 decrypt failed”**. Classify accurately as **invalid inner JWT/authorization state**.

### 20.4. One test is not enough

A K2 JWE succeeding in **region A** does not prove region B already has the decryption key. Test all supported routing paths or run equivalent synthetic probes, tracking **key readiness** before issuer cutover.

## 21. Java/JUnit: negative-path tests aligned to security invariants

The snippets below use **test abstractions** such as `jweFixtures`, `ordersApi`, and `kmsSandbox`—not built-in JUnit or Nimbus APIs. The goal is defining test oracles, not implementing cryptographic primitives.

### 21.1. Valid nested JWE grants only intended permissions

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class EncryptedAccessTokenIT {
    @Test
    void validNestedJweAuthorizesOnlyExpectedEndpoint() {
        var jwe = jweFixtures.issueOrdersReadTokenEncryptedTo("K1");

        assertEquals(200, ordersApi.getOrder(jwe, "fixture-42").status());
        assertEquals(403, ordersApi.deleteOrder(jwe, "fixture-42").status());
    }
}
```

**Condition:** The `GET` fixture owns data belonging to the authorized user/tenant; `DELETE` requires write/delete permissions distinct from `orders:read`. If the endpoint is public or business policy permits deletion too, this is not a valid oracle.

### 21.2. Tampered tag establishes no principal

```java
@Test
void tamperedAuthenticationTagCannotCreatePrincipal() {
    var valid = jweFixtures.issueOrdersReadTokenEncryptedTo("K1");
    var tampered = jweFixtures.flipOneTagByte(valid);

    var result = ordersApi.getOrder(tampered, "fixture-42");

    assertEquals(401, result.status());
    assertEquals(0, businessAudit.unauthorizedReads());
    assertFalse(authenticationEvents.wasPrincipalCreatedFor(result.requestId()));
}
```

Never assert verbatim strings like “bad tag at byte N” or print ciphertexts/tampered tokens into CI output. Only verify **authentication failed + no business side effects**.

### 21.3. Unknown key must not trigger arbitrary URL fetches

```java
@Test
void forgedRecipientKidCannotCauseKeySubstitution() {
    var token = jweFixtures.headerWithUnknownKidAndUntrustedJku();

    var result = ordersApi.getOrder(token, "fixture-42");

    assertEquals(401, result.status());
    assertEquals(0, outboundNetworkCalls.toUnknownJwksHosts());
}
```

This tests SSRF/key-substitution prevention. If the profile supports trusted refreshes, it may contact only pinned registry endpoints under rate limits.

### 21.4. KMS outage must not let requests pass

```java
@Test
void kmsTimeoutFailsClosed() {
    kmsSandbox.simulateDecryptTimeout();
    var encrypted = jweFixtures.issueOrdersReadTokenEncryptedTo("K1");

    var response = ordersApi.getOrder(encrypted, "fixture-42");

    assertNotEquals(200, response.status());
    assertEquals(0, ordersRepository.unauthorizedReadCount());
    assertEquals(0, insecureFallbackDecryptor.invocationCount());
}
```

HTTP status may be 503 or 401 per contract; the invariant is **no authenticated principal**. In real tests, generate token fixtures **before simulating the outage**, lest AS issuance itself fail to mint a token.

### 21.5. Inner JWT wrong audience even when decryption succeeds

```java
@Test
void successfulDecryptDoesNotBypassAudienceCheck() {
    var token = jweFixtures.encryptSignedToken(
        "K1", "profile-api", "profile:read");

    var response = ordersApi.getOrder(token, "fixture-42");

    assertEquals(401, response.status());
}
```

“Decrypt OK” only yields plaintext trusted *in terms of AEAD*; it **does not prove the token is meant for the orders API**.

### 21.6. RP creates no OIDC session if ID token fails decryption

```java
@Test
void encryptedIdTokenFailureDoesNotCreateLoginSession() {
    var callback = oidcFixtures.responseWithWrongRecipientKey();

    var response = oidcRp.handleCallback(callback);

    assertFalse(response.createdAuthenticatedSession());
    assertFalse(response.exposedEncryptedIdTokenInBody());
}
```

Also test `state`, `nonce`, `iss`, `aud`, and profile-specific signature validation. Never replace encrypted ID token validation with reading `email` from UserInfo outside an authenticated transaction.

### 21.7. Planned overlap is not a downgrade

```java
@Test
void oldKeyAcceptedOnlyWithinApprovedRotationWindow() {
    var oldJwe = jweFixtures.issueOrdersReadTokenEncryptedTo("K1");
    assertEquals(200, ordersApi.getOrder(oldJwe, "fixture-42").status());

    recipientKeyLifecycle.prepublishK2();
    recipientKeyLifecycle.activateK2();
    var newJwe = jweFixtures.issueOrdersReadTokenEncryptedTo("K2");
    assertEquals(200, ordersApi.getOrder(newJwe, "fixture-42").status());

    recipientKeyLifecycle.retireK1AfterWindow();
    assertEquals(401, ordersApi.getOrder(oldJwe, "fixture-42").status());
}
```

This is pseudocode; real tests should use a **fake clock/lifecycle hooks**, never sleeping for real hours or relying on an already-expired token to “prove” K1 retirement.

### 21.8. Spring authentication entry point must sit ahead of the controller

```text
Given: one malformed JWE on protected GET /orders
When: Spring Security Filter Chain authenticates request
Then:
  JwtDecoder throws invalid-credential exception
  AuthenticationEntryPoint sends 401
  SecurityContext has no authenticated principal
  Orders controller not invoked
  No secret/token raw bytes in logs
```

Do not merely unit-test a `@ControllerAdvice`, because authentication failures generally occur **before MVC controllers** inside Spring filters.

## 22. Production diagnostics: reading symptoms by layer

| Observation | Likely cause | Safe investigation step |
| --- | --- | --- |
| 401 spike right after AS release | New `alg`/`enc`/`kid` not yet supported by RS | Diff signer config vs. recipient registry; check K2 canary |
| Only one region fails decryption | Private K2/permissions/registry out of sync | Check region readiness/KMS IAM/rotation timeline |
| Only nested JWTs fail post-decryption | Inner signing key/JWKS/claims changed | Check inner `alg`/issuer/aud/type using a safe fixture |
| KMS returns 403 | Misconfigured workload role/key policy or disabled key | Review authorized principal and KMS audit |
| KMS 429/503 spike | Quota, network, capacity, or outage | Inspect throttle/retry budgets, provider status, p95 latency |
| JWE tag errors rise after middleware change | Token bytes truncated, altered, or normalized | Check transport length, proxy header limits, encoding |
| Only one RP's ID tokens fail | RP private key / client registration mismatch | Check RP K1/K2 and OP encryption public key |
| K1 stops decrypting post-rotation | Private K1 deleted prematurely | Check planned overlap/TTL/security policy |
| JWT `exp` expired while decryption succeeds | Token lifetime issue | Claims validation; do not call it a decryption failure |
| 403 after successful decryption | Scope/resource/tenant denial | Authorization policy; do not blame crypto |
| KMS succeeds yet API still returns 401 | Invalid inner JWS or wrong claims/token type | Verify issuer signing trust and token profile |
| 200 while KMS is down | **Fail-open bug** or stale cache past expiry | Stop unauthorized allows and launch incident review |
| Public response leaks `kid` and key state | Decryption oracle | Error normalization and security review |
| JWE works in test, fails in production | Differing key registries, algorithms, IAM, or JOSE versions | Diff safe metadata configs without secrets |

### 22.1. Three questions to isolate quickly

1. **Is this even a token that should be decrypted on this endpoint?** If it is opaque/JWS, routing/validation is wrong.
2. **Were the right recipient key and cryptographic operation chosen?** Check profile, `kid` mapping, KMS availability, and alg/enc/format.
3. **Did decryption succeed only for the token to be rejected by issuer/claims/authorization?** Check inner signature and downstream policy separately.

### 22.2. Never “fix” by disabling security

The following actions are **unacceptable**:

- Skipping AEAD authentication tag verification.
- Trying every key until plaintext appears across tenant boundaries.
- Accepting `alg=none` or `RSA1_5` under unreviewed “legacy support”.
- Replacing JWE with unencrypted JWTs when client/AS contracts mandate encryption.
- Skipping inner signature checks because “JWE already decrypted”.
- Turning `KMS AccessDenied` into allow.
- Logging raw tokens or exporting private keys to debug.
- Bypassing issuer/audience/scope validation so the RS returns 200.

### 22.3. Scope carefully before rolling back

If a release fails due to recipient key K2, rolling back the signer/AS encryption to K1 is viable **only if K1 remains trusted, uncompromised, policy-compliant**, and still present on every RS. Never roll back a cryptographic security fix to a weak cipher or a suspected-compromised key.

## 23. Incident runbook for “cannot decrypt token”

### Step 1 — Stop unauthorized access immediately

Verify every RS/RP **fails closed**: on decryption failure, establish no principal/session, execute no business action, and consume no unverified claims. If any fail-open path exists, **isolate it first** per incident severity.

### Step 2 — Categorize the signal

```text
INVALID_TOKEN_INPUT:
  malformed, wrong alg/enc, untrusted kid, tag fail

INTEGRATION_OR_DEPENDENCY:
  key missing in region, disabled key, KMS IAM, throttling, outage

POST_DECRYPT_VALIDATION:
  inner signature, issuer, audience, typ, exp, scope, revoked grant
```

Record safe request IDs, region, configured profile/key alias, deploy version, and error category. **Never paste raw JWEs, CEKs, private keys, or claims into incident channels.**

### Step 3 — Check trusted configuration

Verify:

- Which recipient owns the encryption public key registered at the AS/OP?
- Are RS/RP private keys K1/K2 present with the right algorithm, usage, and key residency?
- Is the `kid` ↔ actual public key ↔ private key mapping consistent?
- Is the issuer signing JWKS for inner JWS trusted?
- Do all nodes and caches share the same policy version and rotation phase?
- Is an HTTP proxy truncating or rewriting Authorization headers due to size limits?

### Step 4 — Check KMS/HSM

Inspect via safe correlation:

- Workload identity and IAM `Decrypt` permissions.
- Key state, version, aliases, and algorithm support.
- Provider error classes, quotas, and network/session health.
- Regions authorized to use the key and backup/failover states.
- Whether service logs inadvertently print ciphertexts or plaintexts.

### Step 5 — Remediate the actual cause

- **Deployment gap:** Restore key readiness, prepublishing, and staged rollout.
- **KMS outage:** Bounded retry/circuit breaker and approved alternate decryption path if one exists—never bypass.
- **Tamper/malformed flood:** Reject, rate-limit, and investigate abuse or transport corruption.
- **Invalid inner JWT:** Fix the issuer signing/claims pipeline without weakening decryption policy.
- **Compromised key:** Stop new encryption, assess confidentiality of issued/captured tokens, rotate, and revoke/reissue based on risk.

### Step 6 — Regression checks and incident closure

1. Test issuer mints K1/K2 JWEs per profile; RS/RP decrypts and validates cleanly.
2. Tampered tag/malformed/unknown kid still return 401 with no principal.
3. KMS outage still fails closed with 503/contract response.
4. Valid tokens with wrong audience/scope/expired/revoked are denied at the right layer.
5. Regions and verifiers converge on consistent state meeting security/availability objectives.
6. Logs, metrics, and CI contain no raw tokens, plaintext PII, CEKs, or private keys.
7. Document root cause, preventive actions, owner, timeline, and regression tests.

### 23.1. When a private decryption key is compromised

**Confidentiality incident:** Attackers may read any ciphertexts they have captured or can capture. Depending on threat model and lifetime:

- Stop issuing new JWEs under the compromised public key.
- Register and activate new recipient encryption key K2 via a trusted channel.
- Assess already-issued JWEs, captured tokens/logs, and sensitive PII/claim exposure.
- Revoke/reissue affected tokens and grants if bearer theft/replay risk applies.
- Restrict or delete the old key per incident policy while weighing availability of older tokens.
- Investigate how key material leaked (RAM dumps, backups, logs, IAM, device).

**You cannot “restore past secrecy” merely by deleting K1 from JWKS**; the encryption key may have been copied and old ciphertexts may remain captured outside.

### 23.2. When an issuer signing key is compromised

A distinct **authenticity incident**: attackers can **forge inner JWSs**. You must issue an emergency distrust of the compromised signing public key across verifiers, not merely rotate the recipient encryption key. **Rotating the encryption key does not stop forged JWSs if the RS still trusts the compromised issuer signing key.**

## 24. Choosing encrypted JWT, signed JWT, or opaque token

**A system experiencing “cannot decrypt JWE” errors might never have needed JWE in the first place.** Choose the format based on security requirements and interoperability:

| Question | If the answer is… | Design guidance |
| --- | --- | --- |
| Must RS read claims without calling AS? | Yes | JWS JWT access token with issuer/aud/scope validation, mindful of revocation window |
| Must payload claims remain hidden from the token holder? | Yes | JWE/nested JWS+JWE per profile; avoid packing unnecessary data into tokens |
| Do you need centralized AS active/revoke state control? | Yes | Opaque token + introspection or a revocation-aware JWT mechanism |
| Should clients be prevented from inspecting claims? | Yes | Opaque may be simpler, or encrypted tokens if offline RS verification is essential |
| Can RS manage decryption keys and KMS availability? | No | Consider opaque/introspection or JWS with minimal claims |
| Is sender proof needed against copied bearer tokens? | Yes | DPoP/mTLS-bound tokens; JWE **does not replace** sender constraints |
| Are there multiple RSs with distinct access permissions? | Yes | Audience/resource indicators, token separation, and key/profile namespacing |
| Does OP/RP registration require an encrypted ID token? | Yes | Proper JOSE `alg`/`enc`/recipient key lifecycle, plus post-decrypt OIDC checks |

### 24.1. JWE is not “stronger than JWS for everything”

- **JWS** protects claim origin and integrity via signature. Claims are readable, yet the RS needs only a public key and performs no per-request decryption.
- **JWE** protects claim confidentiality for a recipient, requiring decryption key custody and key-service availability; a JWE encrypted under a recipient's public key does not prove the issuer.
- **Nested JWT** combines both guarantees per profile, while adding failure layers and key rotation/management overhead.
- **Opaque token** avoids exposing claims to clients and gives AS centralized state control via introspection, trading off dependency/latency and cache/revocation design.

**Principle:** Pick the simplest token format satisfying the threat model. Do not turn on encryption just to look “unreadable” when the payload has no sensitive claims and KMS/rotation complexity outweighs the benefit; conversely, never omit confidentiality when registration or privacy rules mandate JWE.

### 24.2. When is an encrypted token the right choice?

For example:

```text
Issuer AS:
  signs claims per approved profile
  encrypts token to recipient RS registered key

Recipient RS:
  must process claims offline
  must keep claims hidden from token holder/intermediaries
  has approved HSM/KMS decrypt/rotation architecture
  verifies inner issuer signature and permissions
```

Here, JWE can fit well once reviewed for security and interoperability. **Never build a custom “Base64(AES(JSON))”** as a JWE substitute—it lacks JOSE serialization/key policies and invites tag/nonce/identity/replay flaws.

## 25. Real-world scenarios: diagnosing undecryptable failures

### Scenario A — Sending JWS to a JWE-only RS

The AS sends a three-part `header.payload.signature` token. Orders API receives it, calls `JWEObject.parse`, and reports malformed input.

**Analysis:** The client likely received the wrong access-token format or an AS profile rollout is out of sync. There is **no “undecryptable because wrong key”** here; the RS expected JWE and received JWS. Fix the contract/routing rather than falling back to unsigned claims or feeding every token format through one decoder.

### Scenario B — Mistaking an opaque token for an encrypted JWT

A Client Credentials flow returns a random opaque string. The RS invokes a JWE decoder merely because the header is named `Authorization: Bearer`.

**Analysis:** A Bearer token header **does not imply JWE format**. Configure OAuth introspection or the proper token profile on the RS. Calling decrypt on an opaque string violates the contract.

### Scenario C — Protected header `kid` points to K2 while RS only holds K1

The issuer activates K2 too early; region A has K2 while region B has not yet received it.

**Analysis:** Rotation readiness gap. Fix via prepublishing/recipient key provisioning, canaries, and deployment gates. Never let region B temporarily accept unverified plaintexts or fetch an attacker-supplied `jku`.

### Scenario D — AES-GCM tag invalid after a proxy change

Before a gateway release, JWE decryption worked. Afterward, a proxy trims or re-encodes long headers, mutating token bytes.

**Analysis:** Check HTTP header length, normalization, limits, and WAF/caching without dumping raw bearer tokens. **Never skip the tag**; fix proxy transport handling so credential bytes arrive intact.

### Scenario E — KMS AccessDenied for an AS/RS workload

A workload IAM role change prevents the RS from calling `Decrypt` on K2. Every K2 JWE fails, even though the issuer minted valid tokens.

**Analysis:** Infrastructure/security configuration fault. Fail closed, alert, review key policies/principals, and fix deployment—never label tokens as “forged” solely because KMS access failed.

### Scenario F — JWE decrypts cleanly, yet inner JWS is invalid

The AS encrypts a JWT whose inner signing private key, algorithm, or `kid` does not match the trusted issuer JWKS; outer AES-GCM still passes.

**Analysis:** **Issuer signature verification failure**, not a recipient key bug. The RS must reject and never create a principal from plaintext claims.

### Scenario G — ID token encrypted to RP's old public key

The RP rotated private K1→K2 while OP client registration still holds public K1. RP callbacks fail to decrypt K1 JWEs.

**Analysis:** Client registration/rotation mismatch. Establish no login session and never disable encryption to let users in; coordinate OP/RP key rollover per policy with bounded overlap when planned.

### Scenario H — RSA-OAEP-256 unsupported by KMS

The AS issues a `alg=RSA-OAEP-256` JWE profile, while the RS selects a KMS API supporting only a different algorithm or operation.

**Analysis:** Provider capability/adapter mismatch. Never downgrade to `RSA1_5` or unpadded raw RSA for convenience. Move to a reviewed provider/tier/profile or an appropriate JCA/PKCS#11 path.

### Scenario I — Valid JWE still gets 403

Orders API decrypts, verifies inner JWS, and checks valid `aud=orders-api` and `exp`. The token carries only `scope=orders:read`, yet the client calls `POST /orders`.

**Analysis:** Valid authentication, denied authorization. Returning **403** matches policy; do not log “JWE decrypt failed” or switch keys.

### Scenario J — Grant revoked while ciphertext still decrypts

The AS revokes a refresh family or access token state. The JWE still has valid key/tag, so an RS performing crypto-only checks could accept it until `exp`.

**Analysis:** Revocation-state enforcement, not decryption. Choose introspection, denylists, grant versions, or short TTLs matching security objectives.

### Scenario K — Bearer JWE harvested from logs

Logging middleware writes full `Authorization` headers because the token is “encrypted” and assumed unreadable to attackers.

**Analysis:** JWE ciphertext is still a **replayable credential**, even when claims stay opaque. Enforce redaction, revoke/reissue leaked tokens, audit access logs, and add sender constraints if risk warrants.

### Scenario L — Two tenants share the same `kid`

Tenant B's token carries `kid=main`, identical to tenant A; the RS looks up keys globally by `kid` and tries tenant B's key after tenant A fails.

**Analysis:** Key namespace / trust boundary flaw. The registry must scope strictly by recipient, tenant, and token profile rather than scanning a global key map.

### Scenario M — KMS fails and code falls back to a hardcoded key

A developer adds:

```java
// WRONG: fallback bypasses trust/key policy.
try {
    return decryptWithKms(token);
} catch (Exception e) {
    return decryptWithLocalHardcodedKey(token);
}
```

**Analysis:** Risks leaking private keys and enabling downgrades/trust mismatches. Never write this. Fail over solely through an **approved key-service path maintaining equivalent key, recipient, and security guarantees**, or fail closed.

### Scenario N — RS tries Base64-parsing claims after decryption fails

Tampering invalidates the tag, yet fallback code runs `decodeBase64(payload)` and extracts `sub`.

**Analysis:** Authentication bypass. No authenticated plaintext means no trusted claims; the request must be denied.

### Scenario O — `zip` creates a decompression bomb

A JWE profile enables compression without limits; an attacker sends a small token expanding massively after decryption/decompression.

**Analysis:** Resource exhaustion. If compression is unnecessary, **forbid `zip`**; if required, enforce bounds on decompressed size, nesting depth, work budget, and request rate. Never “decrypt OK” and allocate unbounded buffers.

### Scenario P — Confusing encryption key compromise with signing key compromise

Private decryption key K1 leaks, and operators rotate only the inner issuer signing key. Attackers continue decrypting captured K1 JWEs.

**Analysis:** Two separate assets. A **recipient decryption key leak** threatens confidentiality; an **issuer signing key leak** threatens authenticity/forgery. Incident scoping and rotation must target the affected key plus related tokens/grants.

## 26. Practice exercises

### Exercise A — Distinguish token types

Classify three inputs:

```text
TOKEN_1 = header.payload.signature
TOKEN_2 = header.encryptedKey.iv.ciphertext.tag
TOKEN_3 = opaque random reference without JOSE structure
```

Choose the right verification path for the RS and explain why **`Authorization: Bearer` does not itself specify the token format**.

### Exercise B — JWE structure

Diagram the 5 segments of Compact JWE. State which segment can be empty in certain `alg` profiles. Distinguish `alg` from `enc`, and explain CEK, protected header, IV, and authentication tag.

### Exercise C — Is successful decryption enough?

Recipient RS has a public encryption key anyone can retrieve. An attacker crafts a ciphertext with `sub=admin` encrypted under that exact public key.

Explain why **decryption/tag pass** does not prove the AS issued those claims. Design a nested signed-then-encrypted JWT and check issuer signature and claims.

### Exercise D — Fix the Java catch-all

```java
// WRONG
try {
    return decryptJwe(token);
} catch (RuntimeException e) {
    return makePrincipal("guest", "orders:write");
}
```

Write a fail-closed solution: separate invalid tokens from KMS dependency outages, avoid principals/side effects, map through `AuthenticationEntryPoint`/API contract, and log safe reason codes.

### Exercise E — Checking the AES-GCM tag

One byte of a JWE ciphertext or tag is modified. State the expected decryption result and why plaintext must never be used when the tag is invalid. Contrast with an invalid JWS signature.

### Exercise F — K1 → K2 rotation

Access JWE max TTL is 15 minutes, the RS spans three regions, and the AS starts encrypting to K2 at 10:00. Region B lacks private K2 until 10:04.

Plan prepublishing, K2 readiness gates, canaries, K1 overlap, and verification timeline. Why is seeing region A green insufficient?

### Exercise G — Wrong `kid` matching another available key

The header states `kid=K1`, yet the ciphertext was encrypted to K2. The RS tries K1 and fails. Should it iterate through every key to find K2? Explain the risks of timing/KMS DoS/cross-tenant confusion and design immutable mapping.

### Exercise H — OIDC encrypted ID token

An RP registered for `RSA-OAEP-256/A256GCM` encrypted ID tokens. The OP encrypts to public K1, yet the RP just deleted private K1.

Describe the expected login failure and key rollover coordination. Should `id_token_encrypted_response_alg` be removed from client registration temporarily so users can log in?

### Exercise I — OAuth 401/403/503

Given three cases:

1. Invalid JWE authentication tag.
2. Decrypt + verify succeed, token lacks `orders:write`.
3. KMS timeout leaves validity undetermined.

Choose **fail-closed behavior** and proper HTTP status mappings per the API contract, explaining why statuses differ while **never failing open**.

### Exercise J — Spring Security encrypted JwtDecoder

Build a component test with `MockMvc` and a custom JWE-verifying decoder:

- Valid nested access token → 200 on valid resource GET.
- Invalid tag → 401, controller never invoked.
- Wrong inner `aud` → 401.
- Valid token with insufficient scope → 403.
- KMS unavailable → no principal, 503/deny per configured entry point.

Explain why `.oauth2ResourceServer(oauth -> oauth.jwt())` with the default JWS decoder **does not guarantee JWE decryption**.

### Exercise K — Nimbus profile checks

Harden `StrictNestedAccessJweProcessor` for production:

1. Check max size before `JWEObject.parse`.
2. Pin `alg=RSA-OAEP-256` and `enc=A256GCM`.
3. Enforce recipient namespace, KMS key purpose, and retired-key policy.
4. Separate unknown-key vs. dependency errors.
5. Verify inner PS256 signature, `iss`/`aud`/`typ`/`exp`/`nbf`, and scope.
6. Never log raw `compactJwe`, claims, or CEKs.

### Exercise L — Key-service outage

KMS returns 429 after a deployment while the RS faces a 50,000-request burst. Design bounded backoff, rate limits, circuit breakers, quota monitoring, and approved failover paths. Why is “skipping tag verification to keep serving” wrong?

### Exercise M — Token theft

A raw JWE access token appears in proxy logs. The token uses RSA-OAEP-256/A256GCM with an unexpired inner PS256 JWS. Is it safe because attackers cannot decrypt it? Propose revocation/reissuance, log remediation, scope/TTL tightening, and mTLS/DPoP sender constraints.

### Exercise N — Private decryption key leak

Key K1 is exported unauthorizedly from backups. Some K1 ciphertexts appear in network traces. Draft a runbook distinguishing a confidentiality breach from an issuer signing key compromise; cover backward exposure evaluation, halting new encryptions, key rotation, and token revocation.

### Exercise O — Opaque tokens are not decrypted

The RS receives an opaque token from the AS, yet a developer tries calling `JWEObject.parse` and gets 401. Redesign the RFC 7662 introspection path checking `active`, `aud`/scope/token type, and handling introspection unavailability.

### Exercise P — Error oracle

An API returns three JSON errors: `{"error":"kid K2 missing"}`, `{"error":"GCM tag incorrect"}`, and `{"error":"private key disabled"}`. Explain information leakage risks and design a generic invalid-token response, a policy-compliant service-unavailable response, and internal correlation IDs.

### Exercise Q — Multi-region and tenants

The issuer encrypts a token for recipient tenant A. Region B holds a KMS key for tenant B also named `kid=main`. Why must key B never be tried? Sketch a trusted key registry namespaced by `recipient + environment + key ID + algorithm`.

### Exercise R — Non-leaking CI report

Build a test report including:

```text
case_id
token_fixture_label (not bearer bytes)
trusted_recipient_ref
expected_alg/enc
expected_key_state
decryption_outcome
inner_signature_outcome
claims_validation_outcome
http_status
principal_created (boolean)
business_side_effects (count)
error_class
region
result PASS/FAIL
```

Exclude raw tokens, CEKs, signing inputs, plaintext ID tokens, KMS credentials, and private keys. Add a test proving logs contain no canary sentinel.

### Exercise S — Distinguishing causes of 401

An API returns 401 for all of:

- Token with tampered tag.
- Token decrypts cleanly, yet is expired.
- Token decrypts cleanly, inner issuer signature is invalid.
- Cryptographically valid token with wrong audience.

Build a table of **internal reason categories** to distinguish them and guide investigation; explain why clients should not receive tag/key details.

### Exercise T — Selecting token format

One system of 20 microservices needs minimal claims, allows RSs to verify via trusted public signing keys, and avoids managing decryption keys in every region. Another needs claims kept confidential from browser clients and an RP requiring encrypted ID tokens. Choose among JWS, JWE/nested, or opaque/introspection for each system, noting latency, rotation, and revocation trade-offs.

## 27. Pre-production deployment checklist

### 27.1. Token profile and trust

- [ ] Distinguish JWS/JWE/nested/opaque/refresh/ID tokens; explicitly specify which endpoints require decryption.
- [ ] Prohibit fallback “JWE decrypt fail → JWS/opaque/unverified claims” outside security-approved routing policies.
- [ ] Select `alg`/`enc` from an allowlist tied to trusted recipient registration, never from arbitrary JWT headers.
- [ ] Compact JWE parser enforces five-part structure and algorithm-specific empty encrypted-key semantics.
- [ ] Block oversized tokens, malformed Base64url, duplicate/critical header parameters, and uncontrolled compression.
- [ ] Map `kid` within the trusted recipient key namespace; never scan global keys cross-tenant.
- [ ] Never fetch arbitrary `jku`/`x5u` or trust token-supplied public keys.
- [ ] Separate recipient decryption keys from issuer signing JWKS and other key material.
- [ ] Client/RP/RS use matching key profiles with key-origin/non-exportability evidence where policy requires.

### 27.2. Decryption and validation

- [ ] Authenticated encryption tags are always verified completely; never consume tentative plaintext.
- [ ] AES-GCM CEK/IV/tag lengths match the JOSE profile, with zero key+nonce reuse.
- [ ] RSA-OAEP-256/ECDH-ES/key agreement uses a vetted JOSE library/provider; never roll your own crypto.
- [ ] KMS/JCA RAW-vs-DIGEST modes, key-unwrap output semantics, and provider support are verified per algorithm.
- [ ] Successful decryption **does not prove issuer origin**; inner JWS is verified when mandated by the token profile.
- [ ] Inner JWT enforces `iss`, `aud`, `typ`, `exp`, `nbf`, and profile claims validation.
- [ ] RS enforces scope, tenant, ownership, and sender-constraining where required.
- [ ] OIDC RP checks `nonce`, `aud=client_id`, issuer, and `azp`/`auth_time` as applicable, creating no session on failure.
- [ ] Revoked access tokens or refresh families are never resurrected simply because JWE still decrypts.
- [ ] Opaque tokens route through introspection rather than being forced through an encrypted-JWT decoder.

### 27.3. Error handling and privacy

- [ ] Crypto, parsing, or key-lookup failures **establish no authenticated principal** and run no business actions.
- [ ] Invalid-token 401 vs. authorization 403 vs. KMS outage 503 map cleanly per an explicit contract.
- [ ] KMS AccessDenied/Disabled/Timeout/429/5xx map to normalized internal reason codes.
- [ ] No tag/key/tenant existence leaks in HTTP errors; mitigate padding/decryption oracles and timing side channels.
- [ ] Never retry indefinitely, scan all keys, or downgrade alg/enc to extract plaintext.
- [ ] No service-path fallback converts unverified tokens into trusted tokens.
- [ ] Never log raw JWEs, Authorization headers, ID/refresh tokens, plaintexts, CEKs, or private keys; keep trace IDs safe.
- [ ] Negative caches and verified-principal caches enforce bounded TTLs, issuer/audience/scope isolation, and invalidation.
- [ ] JWKS/recipient key refreshes are bounded, rate-limited, and protected against SSRF.

### 27.4. Operations and testing

- [ ] AS and RS/RP maintain key rotation runbooks covering K2 prepublishing, readiness, cutover, and K1 overlap/retirement.
- [ ] Emergency compromise runbooks distinguish recipient private decryption keys from issuer signing keys.
- [ ] Multi-region private key residency, IAM `Decrypt`, HSM sessions, and KMS quota/HA/DR are tested.
- [ ] Token expiration, grant/revocation stores, and KMS/JWKS state cannot roll back insecurely during DR.
- [ ] CI tests cover good JWE, bad tag, wrong recipient, unknown `kid`, wrong alg/enc, invalid inner signature, wrong audience/scope, and KMS outage.
- [ ] Spring Security tests verify invalid JWEs are blocked in the filter chain without invoking controllers.
- [ ] KMS failures have metrics, alerts, and safe correlation IDs free of token material.
- [ ] Key sizes, algorithms, and JOSE library versions are tracked for advisories alongside scheduled negative regression tests.
- [ ] Clear ownership assigned for token profiles, encryption keys, KMS/HSM, RP client registration, RS authorization, and incident response.

## 28. Self-check questions

**1. How do JWE and JWS tokens differ?** JWE protects confidentiality via encryption; JWS protects integrity/authenticity via signature. Nested JWTs can combine both per profile.

**2. How many parts does Compact JWE have?** Five parts: protected header, encrypted key, IV, ciphertext, and authentication tag.

**3. Must the encrypted key always be non-empty in every JWE?** No. Certain `alg` modes like `dir` or direct ECDH-ES specify an empty encrypted key.

**4. How do `alg` and `enc` differ in JWE?** `alg` manages or derives the content encryption key; `enc` specifies the content encryption algorithm such as A256GCM.

**5. How many bits does A256GCM require for the CEK?** 256 bits, i.e., 32 bytes.

**6. Can you skip checking the authentication tag if KMS decryption throws an error?** No. That destroys authenticated encryption.

**7. Does successful JWE decryption prove the AS is the issuer?** Not under public-key encryption; issuer signature/trust/profile verification is required.

**8. Why can't an undecryptable token establish a user session?** There are no verified authentication claims; doing so would fail open.

**9. Does a JWS JWT need decryption?** Not when it is purely signed JWS; verify signature and claims instead.

**10. How does an RS verify an opaque access token?** Via trusted introspection or lookup per the AS contract, not decryption.

**11. What does an API typically return when a JWE tag is invalid?** Deny access; Bearer invalid credentials typically return 401 per RFC 6750.

**12. What is typically returned when decryption succeeds but scope is missing?** 403 / insufficient scope or denial per authorization contract.

**13. Does a KMS timeout mean the token is forged?** No. It is dependency uncertainty; still fail closed, optionally returning 503.

**14. Why classify KMS AccessDenied separately?** It signals an IAM/key policy/security integration issue rather than proving ciphertext invalidity.

**15. Why shouldn't every key be tried?** Risk of timing/key oracles, cross-tenant confusion, KMS/CPU DoS, and hiding key registry bugs.

**16. Is `kid` a trust anchor?** No. It is strictly a key selector within a trusted recipient registry.

**17. Can a self-declared `jku` be downloaded from an unverified JWT?** Not arbitrarily; doing so risks SSRF and key substitution.

**18. Why must K2 be provisioned before issuer cutover?** The RS/RP needs private K2 to decrypt new JWEs; lacking it causes widespread failures.

**19. Why keep K1 during a planned overlap?** To continue decrypting unexpired K1 tokens still permitted under policy.

**20. Should K1 be kept forever?** No. Enforce retention/retirement deadlines plus emergency compromise procedures.

**21. How does a recipient encryption public key differ from an issuer signing public key?** One lets the AS encrypt for the recipient; the other lets the recipient verify the inner issuer signature.

**22. What risk arises if a private decryption key leaks?** Attackers can decrypt captured ciphertexts/tokens; confidentiality of historical data can be lost.

**23. What risk arises if an issuer signing private key leaks?** Attackers can forge JWSs trusted by verifiers until emergency distrust completes.

**24. Does JWE make a bearer token impossible to replay?** No. Anyone copying the raw JWE token can replay it without decrypting claims.

**25. How do mTLS/DPoP help?** Sender-constraining binds the access token to a proof/certificate and request, curbing replay of copied tokens.

**26. Does successful decryption skip the audience check?** No. Audience and resource permissions must be checked independently.

**27. How do expiry and revocation differ from decryption?** Signatures and tags can remain valid after expiry or revocation; the RS must validate claims and state.

**28. Does a default Spring Resource Server JWT decoder always decrypt JWE?** Never assume so; use a tested custom JOSE decoder/profile.

**29. Why is `@ControllerAdvice` insufficient for filter authentication errors?** Authentication failures often happen inside Spring Security filters ahead of MVC controllers; configure entry points/exception translation properly.

**30. Can you create a `Jwt` principal from unverified claims and verify afterward?** No. Establish authentication only after verification/validation completes.

**31. Why must AES-GCM nonces never be reused with the same key?** Reuse can break both confidentiality and integrity.

**32. Should you retry endlessly when KMS returns 429?** No. Use bounded backoff, jitter, rate limits, and fail closed.

**33. Why avoid logging encrypted access tokens?** They remain replayable bearer credentials.

**34. Why avoid raw `kid` as a metric label?** It can leak metadata and cause high-cardinality DoS from attacker-controlled input.

**35. Does a K2 JWE working in region A prove all regions are safe?** No. Key readiness and policy must be verified in every region.

**36. If tokens fail decryption after rotation, should you downgrade to `RSA1_5`?** Not outside approved policy; that is a downgrade carrying well-known historical risks.

**37. What must happen on an OIDC encrypted ID token failure during login?** Create no session, classify the failure, and restore the registration/key path safely.

**38. Do a decryption failure and an inner JWT signature failure share the same root cause?** No. Outer decryption and inner issuer authenticity cross two distinct layers and trust boundaries.

**39. Does a non-exportable KMS key guarantee the CEK never enters RS RAM?** No. Depending on the key-management/unwrap API, the CEK may reside in application memory even though the RSA private key never exports.

**40. How is success in handling undecryptable tokens defined?** Zero unauthorized principals or business actions, accurate error classification, zero token/key leakage, controlled recovery, and valid tokens never rejected outside the security/availability contract.

## 29. Standards and references

The sources below define cryptographic primitives, token profiles, error semantics, and security guidelines. Always cross-check against your actual **library/provider versions and token registrations** prior to implementation.

- **RFC 7516 — JSON Web Encryption (JWE):** Five-part compact serialization, protected header/AAD, key management, ciphertext, and tag validation.
- **RFC 7518 — JSON Web Algorithms (JWA):** `RSA-OAEP-256`, `A256GCM`, `ECDH-ES`, JWE/JWS algorithm parameters, and key/IV/tag requirements.
- **RFC 7515 — JSON Web Signature (JWS):** Signing input, protected header, signature verification, and critical parameters.
- **RFC 7517 — JSON Web Key (JWK):** `kty`, `kid`, `use`/`key_ops`, public/private JWKs, and JWKS.
- **RFC 7519 — JSON Web Token (JWT):** Registered claims, JWE/JWS JWT representations, and nested JWTs.
- **RFC 8725 — JSON Web Token Best Current Practices:** Token typing, algorithm confusion, trusted key selection, issuer/audience validation, and cross-JWT confusion.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** Token `typ=at+jwt` and issuer/audience/claims validation for RSs.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** Token endpoint, grants, client authentication, and token lifecycles.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** `invalid_token`, `insufficient_scope`, `WWW-Authenticate`, and bearer credential security.
- **RFC 7662 — OAuth 2.0 Token Introspection:** Opaque/access token status, `active` response, and introspection caller protections.
- **RFC 7009 — OAuth 2.0 Token Revocation:** Revoking access/refresh tokens and token/grant state.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** Token theft/replay, sender constraints, refresh rotation, and OAuth security guidance.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** Sender-bound access tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** Per-request proof JWTs, key binding, and replay protection.
- **OpenID Connect Core 1.0:** Encrypted ID tokens/UserInfo response registration, signature/issuer/audience/nonce verification, and RP session handling.
- **OpenID Connect Discovery/Dynamic Client Registration:** Issuer/client metadata and profile-based encryption key/algorithm registration.
- **NIST SP 800-38D — Recommendation for Galois/Counter Mode (GCM):** AEAD, IV uniqueness, authentication tags, and security requirements.
- **NIST SP 800-57 Part 1 — Recommendation for Key Management:** Key lifecycle, rotation, separation, and compromise handling.
- **OWASP JSON Web Token Cheat Sheet:** JOSE/alg/key trust, token sidejacking, storage, and rejection rules.
- **OWASP Cryptographic Storage Cheat Sheet:** Authenticated encryption, key custody, GCM nonces, and secure libraries.
- **OWASP Error Handling Cheat Sheet:** Generic external error responses and preventing information leakage.
- **Nimbus JOSE + JWT documentation:** `JWEObject`, `RSADecrypter`, `SignedJWT`/JWK/JWKS, JOSE providers, and nested JWT processing.
- **Spring Security OAuth2 Resource Server documentation:** `JwtDecoder`/opaque introspection, Bearer authentication entry points, token validation, and authorization.
- **Spring Authorization Server documentation:** Token generation, issuer key management, grants, and token endpoint/security integration.

**Conclusion:** **“An undecryptable token” is never a reason to relax authentication.** First determine whether the endpoint expects a **JWE, JWS, nested JWT, or opaque token**; if JWE, validate the **five-part structure and `alg`/`enc`/`kid` per policy**, pick the right **recipient decryption key**, and trust plaintext only after **AEAD authentication succeeds**. Next, **verify the issuer via inner JWS or an appropriate profile**, checking `iss`, `aud`, `typ`, `exp`, scope, sender proofs, and grant/revocation/tenant authorization. On failure, **establish no principal, never fall back to plaintext, never skip tags, and never log bearer tokens**; separate invalid credentials from KMS/HSM outages to return accurate responses and investigate properly. For key rotation, **provision K2 prior to cutover, retain K1 in bounded overlap when valid, and maintain an emergency path when a private key leaks**. A trustworthy system is not one that somehow decrypts every token, but one that **authorizes only fully verified tokens, rejects safely, and recovers cleanly when cryptographic or key infrastructure fails**.
