# Signing Key Rotation

In an OAuth 2.0 system, a **signing key** can be used by the Authorization Server to sign **JWT access tokens**, **OpenID Connect ID tokens**, or **JWT-formatted introspection responses** if the corresponding profile is deployed. A signing key can also be held by an **OAuth client** to sign a **client assertion** when authenticating with `private_key_jwt`. This key must be replaced according to a security lifecycle without causing verifiers to suddenly reject still-valid tokens.

The process of replacing a signing key is called **signing-key rotation** or **key rollover**. It includes generating a new key, distributing the public key, selecting the new signing key, maintaining the ability to verify old signatures within a controlled window, and then stopping trusting the old key. When key compromise is suspected, the process changes: **priority is given to blocking an attacker from continuing to sign forged tokens**, even if it means accepting disruption and invalidating tokens signed with that key.

The lesson **“Signing Key Rotation”**, in the **Rotation** chapter, frames the problem in the context of **opaque access tokens**: Resource Servers typically **do not verify signatures from the opaque token string** but instead ask the Authorization Server via **Token Introspection (RFC 7662)**. Therefore, it is necessary to accurately distinguish **when key rotation affects an opaque token**, when it only affects JWTs/client keys, and when it must be combined with **token revocation, scope, audience, caching, and fail closed**.

> **Key takeaway:** Changing a signing key **does not mean** changing access tokens, refresh tokens, or the `active` status. For ordinary opaque reference tokens, JWKS key rotation does not even **directly change** how the Resource Server verifies access tokens. Only components that **actually create or verify the relevant signatures** are directly affected.

## 1. What Is a Signing Key Used For?

In asymmetric cryptography, the issuer holds the **private key** to sign; the verifier uses a trusted **public key** to check the signature.

```mermaid
flowchart LR
    AS["Authorization Server<br/>Private signing key"] -->|"Ký JWT"| T["JWT + signature"]
    T --> RS["Resource Server"]
    JWKS["JWKS tin cậy<br/>Public verification key"] --> RS
    RS --> V{"Chữ ký và claims<br/>đều hợp lệ?"}
    V -->|Có| P["Tiếp tục scope, audience,<br/>quyền tài nguyên"]
    V -->|Không| D["Từ chối token"]
```

With symmetric signing algorithms such as HMAC, the party creating and the party checking the signature use a **shared secret key**, so there is no public key to publish via JWKS in an asymmetric manner. Designs with multiple Resource Servers typically prefer the asymmetric model when using JWT access tokens, because token-signing authority does not have to be distributed to each RS.

Important terms:

| Term | Role |
| --- | --- |
| **Signing private key** | Secret key used to create signatures for JWTs/assertions |
| **Verification public key** | Public key trusted by the recipient and used to verify signatures |
| **`kid`** (*key ID*) | Key hint identifier in a JWT header/JWK that assists in selecting a key |
| **`alg`** | Signing algorithm declared by the JWT; the verifier must apply an independent allowlist |
| **JWK** | JSON Web Key representation per RFC 7517 |
| **JWKS** | JSON Web Key Set — a set of JWKs, typically used to publish verification keys |
| **Issuer `iss`** | The party issuing a token/assertion, bound to a trusted key set |
| **Key rotation/rollover** | Gradually transitioning from key A to B according to policy |
| **Key revocation** | Stopping trusting key A, sometimes having to be done urgently in case of compromise |

### 1.1. A Signing Key Is Not an Encryption Key

- **Digital signing** proves the issuing source and the integrity of the signed data.
- **Encryption** protects the confidentiality of the content, if the system uses it.
- An **opaque token** can simply be a random reference string, **having no JWT signature for the RS to verify**.
- An opaque format implemented by the AS might use HMAC, encryption, or authenticated encryption **internally**. If so, those keys must be managed, but that does not mean they are **JWT signing keys** that the RS fetches from JWKS.

Misidentifying key types will lead to rotating the wrong target or causing unnecessary disruption.

## 2. Which Keys Need Rotation in an OAuth System?

| Artifact/credential | Typical owner | Verifying or using party | Relation to opaque token |
| --- | --- | --- | --- |
| **JWT access token signing key** | Authorization Server | RS verifying JWT or gateway | **Not necessarily present** if the access token is an opaque reference |
| **OIDC ID token signing key** | OpenID Provider | OIDC client/Relying Party | May affect login/SSO, not directly the opaque AT |
| **Introspection JWT response signing key** | AS | RS verifying the response JWT per profile | Yes if signed introspection (RFC 9701) is supported |
| **Client `private_key_jwt` key** | Confidential OAuth client | AS at token/introspection endpoint if profile is used | Affects the client/RS ability to authenticate when requesting/introspecting tokens |
| **mTLS key/cert** | Client or RS | TLS peer/AS and sometimes RS | Affects client authentication or certificate-bound tokens |
| **DPoP key** | Client holds the key | AS and RS verifying DPoP proof | Affects sender-constrained tokens if present |
| **Opaque token internal MAC/encryption key** | AS/token service | AS or storage/token-verification service | **Can directly affect** internal token decryption/lookup |
| **Token cache fingerprint key/HMAC** | RS/gateway | Internal cache layer | Completely different from JWT signing keys; requires separate lifecycle management |
| **Refresh token** | Issued by AS to client | AS at token endpoint | Refresh-token rotation is **replacing a token**, not replacing a signing key |

**There is no standard, universal “opaque token signing key”** that every RS must know. Before planning, it is necessary to identify exactly where **signing** happens, where **verification** happens, and what is cached or stored.

### 2.1. Common Case: Opaque Reference Access Token

A token:

```text
opq_J3n8K...random-reference-value...
```

The RS sends the token to the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <resource-server-credentials>

token=opq_J3n8K...random-reference-value...&token_type_hint=access_token
```

The AS returns:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "sub": "user-42",
  "exp": 1893456000
}
```

In this model:

1. The RS **does not fetch JWKS to verify the opaque access token itself**.
2. The AS determines the `active` status from authoritative data/state.
3. Standard HTTP introspection per RFC 7662 **is protected by TLS and caller authentication/authorization**, and is not a signed JWT response by default.
4. If the AS rotates **its JWT signing key**, an active opaque access token **does not automatically expire** unless the system also depends on that key on another processing path.
5. If the AS rotates the **internal encryption/MAC key** of a self-contained opaque token, it must preserve the ability to verify/decrypt still-valid old tokens or intentionally invalidate them according to policy.

**Do not make the Resource Server parse an opaque token itself to look for `kid` or `alg`.**

## 3. Key Rotation Contexts That Actually Need Handling

### 3.1. Signed JWT Access Tokens

If the AS issues JWT access tokens, the RS must check the token's signature against the **public key of the right issuer** and claims such as `iss`, `aud`, `exp`. When the AS transitions from key A to B, the RS must have key B before tokens signed with B are accepted, while still needing key A during the period when tokens signed with A have not yet expired.

### 3.2. JWT ID Tokens in OpenID Connect

A web application may use an opaque access token to call APIs while still receiving a **JWT-formatted ID token** upon login. If the AS/OP rotates the ID token signing key, **login/callback validation** can fail if the client has not updated its JWKS, even though introspection of the opaque access token still works.

**An ID token is not an access token**. Do not use an ID token to call an RS just because it has a valid signature.

### 3.3. Signed Introspection Responses

**RFC 9701 — OAuth 2.0 Token Introspection with JWT Response** allows a profile to return introspection results as a suitably protected JWT. In that case, the RS must verify the response JWT according to the profile and trust policy. **AS signing-key rotation will directly affect the verifier of the signed introspection response**.

This is **different** from the traditional RFC 7662 JSON response over TLS. Do not describe every introspection response as a signed JWT.

### 3.4. Client Assertions and `private_key_jwt`

A confidential client can sign a JWT assertion using the **client's own private key** to authenticate to the AS, per RFC 7523 and the profile supported by the AS. When the client rotates its key, the AS needs to accept the **newly registered public key**.

This is **key rotation in the client → AS direction**, whereas the JWT access token signing key is **AS → RS**. Runbooks, keys, or access permissions must not be shared arbitrarily.

### 3.5. DPoP and mTLS-Bound Tokens

A DPoP key or mTLS certificate can bind an access token to the presenter. Changing a DPoP key or mTLS cert may require a **new access token bound to the new key/certificate**. This is **sender key/certificate rotation**, not AS signing-key rollover, and cannot be solved simply by changing `kid` in the AS's JWKS.

## 4. How Do JWT Headers, `kid`, and JWKS Work?

Example of a JWT protected header:

```json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "as-signing-key-2026-b"
}
```

Example of a JWT access token payload per the appropriate profile:

```json
{
  "iss": "https://auth.example",
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "client_id": "sales-dashboard",
  "scope": "orders.read",
  "iat": 1893455700,
  "exp": 1893456000
}
```

`typ: "at+jwt"` is an example of a JWT access token profile; the verifier must adhere to the token type actually deployed. Not every JWT in OAuth is an access token.

The AS can publish a JWKS containing two public keys:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "as-signing-key-2026-a",
      "use": "sig",
      "alg": "RS256",
      "n": "BASE64URL_MODULUS_A",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "kid": "as-signing-key-2026-b",
      "use": "sig",
      "alg": "RS256",
      "n": "BASE64URL_MODULUS_B",
      "e": "AQAB"
    }
  ]
}
```

The `n` data above is a **placeholder, not a valid RSA key**. In a real deployment, public keys must be generated using a trusted cryptographic library/device; do not manually craft a keypair from a JSON sample.

### 4.1. `kid` Is Not Proof of Authentication

`kid` helps identify a **key candidate** in the JWKS but does not by itself prove the token is trustworthy:

```text
JWT header kid = "as-signing-key-2026-b"
        |
        v
Chọn key B từ tập khóa đã tin cậy của issuer
        |
        v
Verify chữ ký bằng thuật toán được allowlist
        |
        v
Verify iss, aud, exp, profile, token type, scope và quyền
```

An attacker can also craft a JWT header containing `kid=B`. If the signature is invalid, the token must be rejected, regardless of whether `kid` matches.

**Do not** fetch a public key from a `jku` or `x5u` pointed to by an untrusted JWT, unless there is a special policy tightly locked down by trust registration. Avoid SSRF and key substitution. The JWKS URL must be **bound to a trusted issuer** in configuration or verified metadata, not taken freely from a token.

### 4.2. A Valid Signature Does Not Mean Authorization Is Granted

A JWT properly signed by the AS can still:

- Be expired (`exp` has passed).
- Have the wrong issuer.
- Have an audience intended for Billing, not Orders.
- Be missing `orders.read`.
- Be an ID token, not an access token.
- Have a subject not permitted to view a specific record.
- Have been revoked if the system has an additional state mechanism.

**Signature validation is one step**, not an ALLOW conclusion for the entire request.

## 5. Lifecycle of a Signing Key

A useful model is:

```mermaid
stateDiagram-v2
    [*] --> Generated: Tạo khóa B
    Generated --> Registered: Đăng ký & bảo vệ private key
    Registered --> Published: Public key B có trong JWKS/trust
    Published --> Signing: AS bắt đầu ký bằng B
    Signing --> VerifyOnly: Ngừng ký mới, giữ verify token cũ
    VerifyOnly --> Retired: Token/assertion cũ hết hạn và cache an toàn
    Retired --> [*]
    Generated --> Destroyed: Hủy khóa chưa dùng
    Retired --> Destroyed: Hủy theo retention policy
```

This is an **operational state machine**, not a mandatory OAuth/JWK state set. During a rollover, key A and B can be in two different states:

```text
Key A: VERIFY_ONLY / RETIRING
Key B: SIGNING / ACTIVE
```

The critical points are **when public key B is published** and **when trusting public key A stops**.

### 5.1. Why Must B Be Published Before Signing with B?

If the AS starts signing tokens with key B while the RS only has key A, the RS sees `kid=B` and **cannot verify the signature**. Requests may fail with 401 immediately even though the AS issued valid tokens.

Safe sequence:

1. Generate keypair B.
2. Put **public key B** into the trust set/JWKS.
3. Wait for or verify that verifiers at the RSs have loaded B.
4. Run a canary issuing tokens/assertions signed with B.
5. Only then switch all AS signers to B.

Do not publish private key B to JWKS. JWKS contains **public verification material**, not a place to store secrets.

### 5.2. Why Not Remove A Immediately When Starting to Use B?

JWTs signed with A may still be valid:

```text
10:00:00  AS ký token T bằng A, TTL 10 phút
10:02:00  AS bắt đầu ký bằng B
10:03:00  RS nhận token T (kid=A) vẫn chưa hết hạn
10:10:00  Token T đạt exp
```

If public key A is removed from JWKS at **10:02**, RSs that have not cached A or have refreshed JWKS may **fail to verify token T** even though the token has not expired. This can be an expected disruption or an implementation error, depending on the security decision.

If there is no key compromise incident, key A should be kept in **verify-only** mode until no valid tokens/assertions still need A, plus cache margin and clock skew per policy.

### 5.3. Two Windows to Distinguish

- **Publish overlap**: the phase where both A and B appear in JWKS/trust so verifiers recognize both.
- **Signing transition**: the phase where signers start using B; multiple signers should not randomly choose A/B outside the defined policy.

After stopping signing with A, **verification overlap** typically continues while JWTs signed with A remain valid. Do not keep A forever because “some client might not have updated yet”: there must be metrics, a deadline, and a mechanism to handle legacy dependencies.

## 6. Runbook for Periodic Signing-Key Rotation

Below is a reference runbook for an **AS signing JWT access tokens** or **signed introspection JWTs** asymmetrically and publishing JWKS.

### Step 1 — Inventory the Actual Impact

Identify:

- Which AS is signing and the **exact `iss` issuer**.
- Which key is currently used by the signer, its algorithm, and current `kid`.
- Which types of JWTs are signed: access tokens, ID tokens, signed introspection responses, logout tokens, internal assertions if any.
- The verifiers: API gateways, RSs, BFFs, OIDC clients, job workers, and standby regions.
- **Max token lifetime**, maximum assertion lifetime, clock skew, JWKS cache duration, and lifetimes of related sessions/profiles.
- Applications that **only use opaque tokens**: do they actually verify any signatures from the AS, or do they only call introspection?
- Whether the system has any revocation/denylist mechanism that needs coordination.

Do not touch unrelated tokens/grants just because a signing key is being replaced. Conversely, do not overlook a rarely used JWT type that has a long TTL.

### Step 2 — Generate Keypair B Using a Trusted Tool

Generate the key with an organization-approved algorithm, size, policy, and cryptographic provider. Prefer storing the private key in a **KMS/HSM** or protected keystore, with least-privilege ACLs and auditing.

Do not:

- Create a private key using a homemade random string or timestamp.
- Commit a private key to Git or a Docker image.
- Send a private key in chat, an incident ticket, or telemetry.
- Share a private signing key between production and staging.
- Reuse key A's `kid` for key B's key material.

A conceptual configuration record:

```yaml
issuer: https://auth.example
signing:
  current_kid: as-signing-key-2026-a
  next_kid: as-signing-key-2026-b
  algorithm: RS256
  private_key_ref: kms://prod/oauth/signing/as-signing-key-2026-b
  jwks_publication: https://auth.example/.well-known/jwks.json
```

This is an **illustrative configuration**, not the schema of a specific Authorization Server.

### Step 3 — Publish Public Key B

Register/publish **JWK B** at the trusted location and keep JWK A. Verify:

- JWKS returns validly structured JSON containing **only public fields**.
- The `kid` values of A and B are different, with no key collision.
- `kty`, `use`, `alg`, and the trust path are compatible with verifiers.
- The DNS/TLS/metadata records serving JWKS match the origin/issuer.
- AS nodes and CDN/cache return the same appropriate key-set version.
- Do not withdraw A before the approved deadline.

If the verifier uses **metadata discovery** (e.g., RFC 8414/OIDC discovery), the JWKS URL is retrieved from the metadata of the **trusted configured issuer**. Do not rely on an arbitrary link supplied by an untrusted token.

### Step 4 — Wait for / Verify Propagation

Because an RS can cache JWKS for several minutes, publishing B **does not mean** all verifiers know B immediately. Use one of the following approaches:

- Wait at least the actual cache duration per policy.
- Send a trusted cache-refresh event to RSs/gateways.
- Check canary verifiers in each region/instance.
- Allow verifiers to perform a bounded JWKS refresh upon encountering a new `kid`, **without issuing unbounded queries**.

The goal is to prove verifiers can find and trust B **before increasing the proportion of tokens signed with B**.

### Step 5 — Canary Signing with B

Issue a small volume of tokens/assertions with B in a controlled environment/canary path. Check:

- The JWT has protected header `kid=B` and `alg` within the allowlist.
- Signature verification PASSES at target verifiers.
- Issuer, audience, token type, and expiration match the contract.
- Scope and object-level authorization still work.
- There are no unusual `unknown kid` or `invalid signature` errors.
- The JWKS cache responds properly upon seeing B.

The canary must test **verifier behavior**, not just whether the AS can self-sign and verify a token it just created.

### Step 6 — Switch the AS Signer to B

Update the signer configuration so new tokens use B. With multiple AS replicas, control the rollout, configuration version, and metrics for the A/B signing ratio. If a rolling overlap exists where both A and B are signing, RSs must have **both verification keys**.

Once B is stable, transition A to **verify-only**: do not sign new tokens with A, but still allow verification of old unexpired tokens per policy.

### Step 7 — Retire Public Key A at the Right Time

Only remove A when:

1. No signer is still signing with A.
2. The time since the **last token signed with A** has exceeded the **maximum relevant lifetime**.
3. Clock skew, transit/queue time, and differing verifier caches have been accounted for.
4. Rarely used systems and standby regions have been checked.
5. There is no requirement to preserve verification capability for historical artifacts/JWTs under product policy; if needed, an archival verification mechanism must be designed separately, without necessarily keeping the key online indefinitely.
6. An approved rollback plan is in place.

Finish with a **negative test**: new tokens forged or signed by A after the retirement date must not be considered valid by the AS just because `kid=A` was once in JWKS. For unexpired JWTs signed with A that are not a compromise, retiring A must follow the calculated deadline to avoid unexpected disruption.

### Step 8 — Revoke Usage Rights for Private Key A

Private key A must be **disabled/deleted/retired** per policy in the KMS/HSM, secrets manager, or keystore. Simply removing JWK A from JWKS while leaving private key A usable for signing by an unnecessary service creates risk.

Store audit metadata: owner, key version, operation ID, publish/switch/retire timestamps, testing, and approver. **Do not store private keys or raw JWT credentials in the audit**.

## 7. Complete Timeline Example

Suppose the AS issues JWTs with a maximum lifetime of **10 minutes**, the RS caches JWKS for a maximum of **2 minutes**, policy allows a clock skew of **30 seconds**, and no other token type signed with A has a longer TTL.

| Time | Action | Key A | Key B |
| --- | --- | --- | --- |
| 09:00 | Initial | Sign + verify | Not yet published |
| 09:05 | Publish public key B | Sign + verify | Verify-ready |
| 09:08 | Verified RS sees B | Sign + verify | Verify-ready |
| 09:10 | AS switches to signing with B | Stop new signing, verify-only | Sign + verify |
| 09:20 | Last JWT signed with A has theoretically reached 10 minutes | Check additional skew/cache | Sign + verify |
| After approved threshold | Retire A per policy | Stop trusting/revoke | Sign + verify |

The numbers above are **for illustration only**, not standard durations. In practice, calculate from the **actual last time a token was signed with A**, not the planned target time, and account for all token types using the same signing key.

### 7.1. Formula for Determining When to Stop Verifying A

A conservative policy can be written as:

```text
lastTokenSignedWithA = recordedLastSigningTime(A)
maxApplicableTokenTtl = maximumTtlAcrossAllTokenTypesUsingA
allowedClockSkew = configuredSmallSkew
deliveryOrQueueAllowance = approvedOperationalAllowance

earliestPlannedRetireA =
    lastTokenSignedWithA
    + maxApplicableTokenTtl
    + allowedClockSkew
    + deliveryOrQueueAllowance
```

This is a deadline-calculation model, **not a mandatory RFC clause**. Verifiers can cache key A separately, but that does not mean the AS should keep key A indefinitely. If token lifetimes are unknown/unbounded, resolve that policy gap before planning retirement.

### 7.2. When Multiple AS Replicas Sign Inconsistently

Suppose one AS node has switched to B, while another node still signs with A after `T_switch`. If the operator calculates `lastTokenSignedWithA` using the config rollout timestamp instead of actual events, key A may be retired too early.

Measure in practice:

- Number of tokens issued by `kid` and instance.
- Last time a token was issued with A.
- Configuration drift across nodes, regions, and failovers.
- Token type/longest TTL still using A.

## 8. JWKS Caching: The Most Common Source of Disruption

Resource Servers typically **cache JWKS** to avoid fetching public keys on every request. This is helpful, but creates these situations:

| Situation | Risk | Desired behavior |
| --- | --- | --- |
| New JWKS has B, verifier still caches only A | Tokens signed with B are rejected | Publish first; bounded cache refresh |
| RS sees unknown `kid` | No key to verify | Attempt throttled JWKS refresh from trusted issuer; if still missing, deny |
| JWKS endpoint temporarily errors | Verifier cannot load new keys | Do not blindly trust unverified tokens; use cached keys still within policy if safe |
| AS removes A before A tokens expire | Unexpired tokens get 401 | Keep verify-only A until deadline |
| Key A is compromised but RS caches A for a long time | Forged tokens signed with A may be accepted | Emergency invalidation/denylist, shorten cache windows |
| Attacker sends countless random `kid` values | RS continuously fetches JWKS, causing DoS | Appropriate single-flight, rate limiting, cooldown/negative caching |
| JWKS of issuer X is used for issuer Y | Cross-issuer trust confusion | Namespace cache by issuer and trust profile |
| `alg` chosen by JWT is outside allowlist | Algorithm confusion/downgrade | Verifier enforces strict policy allowlist |

### 8.1. Do Not Refresh JWKS on Every Unknown Token

An attacker without a valid key can send thousands of JWTs with random `kid` values. If every `kid` triggers a new HTTP fetch, the system suffers a **JWKS refresh storm**.

Required measures:

1. The JWKS URI is configured from a **trusted issuer**.
2. Limit HTTP response timeout and size.
3. Use a cache with a reasonable TTL and refresh policy.
4. Use **single-flight** so multiple concurrent requests share a single fetch.
5. Rate-limit refreshes on unknown `kid`, with a short cooldown when encountering repeated misses.
6. Do not use keys from untrusted hosts or redirects.
7. If the key is still missing or signature verification fails, **reject the token**.

### 8.2. JWKS Cache Differs from Introspection Cache

| Cache | Used for | Contains what? | What must be managed |
| --- | --- | --- | --- |
| **JWKS cache** | Verifying JWT signatures | Public keys per issuer | Publish/switch/retire, `kid`, algorithm allowlist |
| **Introspection cache** | Checking opaque tokens | `active`, `aud`, `scope`, `exp` | TTL, revocation latency, caller context |
| **Token/client cache** | Reusing issued tokens | Access/refresh tokens and expected expiration | Expiration, refresh rotation, owner/context |
| **Object authorization cache** | Permissions on records | User/tenant/resource relationships | Invalidation when permissions change |

**Do not use JWKS TTL as the opaque token TTL**, or assume that updating JWKS makes the AS/RS clear `active: true` in the introspection cache.

## 9. Verifying JWTs Properly During Key Rotation

A minimal pipeline for a **JWT access token**:

```mermaid
flowchart TD
    A["Nhận JWT access token"] --> B{"Issuer/loại token từ cấu hình tin cậy?"}
    B -->|Không| X["Từ chối"]
    B -->|Có| C["Đọc protected header trong phạm vi hạn chế"]
    C --> D{"alg/kid/type có hợp đồng hợp lệ?"}
    D -->|Không| X
    D -->|Có| E["Chọn public key từ JWKS của đúng issuer"]
    E --> F{"Verify chữ ký thành công?"}
    F -->|Không| X
    F -->|Có| G{"iss, aud, exp, nbf, profile hợp lệ?"}
    G -->|Không| X
    G -->|Có| H{"scope và sender constraint hợp lệ?"}
    H -->|Không| X
    H -->|Có| I{"Principal có quyền với tài nguyên?"}
    I -->|Không| X
    I -->|Có| J["ALLOW"]
```

**Do not treat a decoded JSON payload as trusted claims before verifying the signature**. Do not check the issuer merely by inspecting a hostname from the JWT and using it as the JWKS URL.

### 9.1. Verifier Pseudocode

```text
function verifyJwtAccessToken(jwt, resourcePolicy):
    if jwt exceeds configured size:
        return DENY

    protectedHeader = parseHeaderWithLimits(jwt)
    if protectedHeader.alg not in resourcePolicy.allowedAlgorithms:
        return DENY
    if protectedHeader.kid missing or malformed under local profile:
        return DENY

    issuerProfile = trustedIssuerConfiguration(resourcePolicy.issuer)
    if issuerProfile absent:
        return DENY

    publicKey = trustedJwksCache.find(
        issuer = issuerProfile.issuerId,
        kid = protectedHeader.kid,
        alg = protectedHeader.alg
    )

    if publicKey absent:
        trustedJwksCache.refreshOnceWithinRateLimit(issuerProfile)
        publicKey = trustedJwksCache.find(...)

    if publicKey absent:
        return DENY

    claims = libraryVerifySignatureAndDecode(jwt, publicKey)
    if signature invalid:
        return DENY

    if claims.iss != issuerProfile.expectedIssuer:
        return DENY
    if resourcePolicy.expectedAudience not in claims.aud:
        return DENY
    if tokenExpiredOrNotYetValid(claims, trustedClock):
        return DENY
    if wrongTokenTypeOrProfile(claims, protectedHeader):
        return DENY
    if !scopesContainRequiredAction(claims.scope, resourcePolicy):
        return DENY

    return CONTINUE_TO_PRINCIPAL_TENANT_AND_OBJECT_AUTHORIZATION
```

This is **pseudocode**, not a replacement for a battle-tested JWT/JWS library. For tokens with multiple audiences, the parser must support the appropriate `aud` format and match **exact identifiers**, not prefixes. When a profile allows omitting `kid` in special situations, the verifier needs an equivalent trusted key-selection mechanism; do not automatically “try every key until a signature succeeds” as an uncontrolled general policy.

### 9.2. Algorithm Risks That Must Be Blocked

- Do not accept `alg: "none"` for JWTs requiring a signature.
- Do not automatically switch between **HMAC and RSA/EC** just because the header declares a different algorithm.
- Do not use an RSA public key as an HMAC secret due to algorithm confusion.
- Do not blindly trust `jwk`/`jku`/`x5u` provided by a JWT as a trust source.
- Do not use the same key/trust policy for tokens **with different purposes** if the profile requires separation.
- Do not skip issuer/audience/typ checks after verifying the signature.
- Do not accept a retired/compromised key just because the client sent a matching `kid`.

This practice aligns with **RFC 8725 — JSON Web Token Best Current Practices**.

## 10. Rotation When Private Signing Key Compromise Is Suspected

**Periodic rotation** and **emergency rotation** have different objectives.

If **private key A has been compromised**, an attacker can sign new JWTs with a valid signature under key A. Keeping A in verify-only state until the end of issued tokens' lifetimes can allow **forged tokens** to pass signature checks. In this case, **do not keep a normal overlap just to avoid disruption**.

A response plan:

1. **Assess the compromise**: key ID, issuer, environment, affected token types, discovery time.
2. **Stop signing with A immediately**; block all workloads still able to use private key A.
3. **Generate B on independent trusted infrastructure**, protect the private key in KMS/HSM, and publish public key B.
4. **Remove/deny key A** on verifiers as possible, invalidate stale JWKS caches, and push emergency configuration.
5. **Evaluate tokens signed with A**: valid tokens and potentially forged tokens may be indistinguishable by signature alone, so reissuing tokens may be required.
6. **Review revocation/denylist/grant state** and sessions, depending on token type and AS/RS capabilities.
7. **Measure the time until all RSs/RPs stop accepting A**; do not treat changing configuration on a single node as sufficient.
8. **Notify and investigate** according to incident procedures, keeping audit metadata free of keys/credentials.
9. **Do not roll back to the compromised A** when an error occurs, even if switching to B causes disruption.

### 10.1. What If the RS Has Already Cached A?

The AS removing A from JWKS **does not guarantee that verifiers that already cached A immediately discard key A**. Some libraries may use a cached key until its TTL or longer depending on configuration.

Therefore, **trust-revocation capability** is needed at the RS/gateway: pushing a key denylist or config to remove A, invalidating caches, increasing refresh frequency in a controlled manner, and blocking the compromised key until nodes are synchronized.

If there is no infrastructure mechanism to quickly remove a compromised key, that is an **architectural risk that must be identified in advance**, rather than waiting until an incident occurs to deal with it.

### 10.2. A Compromised Signing Key Differs from a Compromised Access Token

| Incident | Compromised asset | Core response measure |
| --- | --- | --- |
| **A Bearer access token is leaked** | That specific token string | Revoke token/grant, shorten cache validity, secure leak source |
| **AS private signing key is compromised** | Ability to forge tokens for the issuer/profile | Rotate/revoke key, block verification of old key, evaluate all tokens signed with A |
| **Client `private_key_jwt` private key is leaked** | Ability to create forged assertions for client authentication | Disable old client verification key at AS, issue new key, investigate tokens that may have been requested |
| **DPoP key is leaked** | Ability to create key-bound proofs | Issue new tokens under new key, revoke old tokens, handle trust |
| **Opaque token MAC/encryption key is leaked** | Ability to forge/read tokens depending on design | Rotate internal key, stop accepting old key, revoke related tokens if needed |

The severity and blast radius of a signing-key compromise can be **much broader** than leaking a single access token.

## 11. When Opaque Tokens Use Internal HMAC/Encryption

A token that is “opaque” to the RS **does not have to be** a purely random reference token. The AS may use an internal format with MAC/AEAD or sign a structure that the RS is not permitted to parse.

Conceptual architecture example:

```text
Opaque token presented to RS
          |
          v
AS internal parser
          |
          +-- key version A -> verify/decrypt legacy token
          |
          +-- key version B -> verify/decrypt new token
          |
          v
Check token state / exp / revocation / grant
          |
          v
Introspection response: active + metadata
```

With that model, key rotation **can directly affect unexpired tokens**, but the mechanism is **internal to the AS**. The RS does not fetch JWKS to look up a key for the opaque string.

### 11.1. Migration with Multiple Key Versions

An internal runbook:

1. Generate key B in KMS/HSM and distribute it to AS nodes.
2. Ensure the AS knows how to **verify/decrypt both A and B tokens** according to the designed format/version.
3. Switch **new token issuance** to key B.
4. Keep the ability to verify/decrypt A tokens for the required window if A is not compromised.
5. Bind the acceptance window for A to the maximum expiration of old tokens.
6. Revoke/retire A and verify that all AS nodes reject tokens using A after the cutoff.
7. If A is compromised, it may be necessary to **invalidate legacy tokens immediately** and require reissuance.

Embedding a key version in an opaque token is an **implementation detail**: do not turn it into a field that the RS is entitled to infer or send back to make decisions. Use **authenticated integrity** and strictly enforce size/parser controls to prevent token-format attacks.

### 11.2. Storing Tokens as HMAC/Hash

A system may store only a **hash/HMAC of the opaque token** in the database to avoid storing raw Bearer credentials.

If the HMAC key used to generate the lookup key is rotated, a legacy lookup path must be designed:

```text
Token T -> HMAC(key A, T) -> record cũ
Token T -> HMAC(key B, T) -> record mới
```

Do not automatically delete key A before unexpired records are migrated or expired, if doing so prevents the AS from **finding valid tokens**. If switching temporarily to multi-key-version lookup, time-bound and monitor it. For an HMAC key leak, evaluate a separate threat model: it is **not the same** as leaking the AS's JWT signing private key.

### 11.3. Do Not Mix Keys

Do not use the same secret for:

- Database token lookup HMAC.
- JWT signing key.
- Token encryption/AEAD.
- Cache fingerprint HMAC.
- Client secret.

Separating by purpose and environment limits incident blast radius, reduces cross-rotation mistakes, and simplifies access permissions.

## 12. Signed Introspection Response: The Intersection Between Rotation and Opaque Tokens

If an RS uses an RFC 7662 JSON response over TLS, it typically verifies **the AS source via TLS, configured endpoint, and caller authentication**, then evaluates `active` and metadata.

If **RFC 9701** is deployed, the AS can return a JWT-formatted introspection response per profile. Then the RS needs additional **signature verification and the claims/protections required by the profile**.

```mermaid
sequenceDiagram
    autonumber
    participant RS as Resource Server
    participant AS as Authorization Server
    participant JWKS as JWKS/Trusted Keys
    RS->>AS: Introspect opaque token
    AS->>AS: Tra cứu trạng thái token và policy
    AS->>AS: Ký response JWT bằng key B
    AS-->>RS: Signed JWT introspection response
    RS->>JWKS: Lấy/cached public key B của AS
    JWKS-->>RS: Key B
    RS->>RS: Verify JWT response + profile/issuer/audience/time
    RS->>RS: Đọc active, scope, aud từ metadata đáng tin
    RS->>RS: Kiểm tra quyền request
```

Here, an **opaque access token remains opaque**, but the **introspection response can be a JWT**. When rotating the AS key, the RS needs the new public key ready to verify the **response**.

### 12.1. Boundaries Not to Confuse

- `active` in the response must not be trusted if the **response JWT has not been verified** per profile when the system chooses signed introspection.
- With traditional JSON responses, do not forcibly add non-existent JWT signature checks.
- The `aud` of the **response JWT** identifies the response recipient per profile, whereas the `aud` of the **introspected access token** identifies the Resource Server the token is intended for. **The two audience layers may differ** and must be verified for their proper purposes.
- Caching a signed introspection response has the **response's expiration/replay/trust policy** and the **access token state TTL**; do not conflate the two boundaries.
- A verified signed response containing `active: false` still requires the RS to **reject the access token**.
- A signed response with `active: true` also does not replace checking access-token scope, audience, and object permissions.

### 12.2. If the AS Publishes Multiple Signing Keys

The verifier of a signed introspection response also needs:

- Public key B ready before the AS signs with B.
- Separation of issuers and appropriate token/response types.
- Proper JWKS cache lifecycle management.
- Checking the JWT signature and response profile before reading metadata.
- Not keeping key A excessively long upon compromise.
- Measuring signature/unknown `kid` errors separately from `active: false` responses.

## 13. OAuth Client Key Rotation with `private_key_jwt`

In client authentication using a JWT assertion, **the client holds the private key**, and the AS verifies it using the public key registered by the client.

Example assertion header:

```json
{
  "alg": "RS256",
  "kid": "reporting-client-key-b",
  "typ": "JWT"
}
```

Illustrative claims example:

```json
{
  "iss": "reporting-service",
  "sub": "reporting-service",
  "aud": "https://auth.example/oauth2/token",
  "iat": 1893455700,
  "exp": 1893455760,
  "jti": "unique-random-assertion-id"
}
```

Checks must follow **RFC 7523/profile and AS policy**; for instance, `aud` must point to the exact AS token endpoint or an identifier permitted by the AS, not the Orders API audience.

Runbook:

1. The client generates private/public keypair B.
2. The client registers **public key B** in the trust registration/JWKS associated by the AS with the client ID.
3. Wait for the AS to pick up B (cache/metadata propagation).
4. The client tests signing assertion B and calling the endpoint via canary.
5. Switch workloads to sign with B; keep verifying A within a limited overlap if AS policy supports it.
6. Prevent the client from signing new assertions with A.
7. After assertions signed with A have expired and workloads have switched, remove A from trust.
8. Test that signing with A after cutoff is rejected, while valid signing with B is accepted.

**Do not use the AS's JWKS to verify a `private_key_jwt` client assertion** unless the specific architecture registers the exact right key source; the party signing the assertion is the client, so the AS must know **that client's key**.

### 13.1. Impact on Opaque Access Tokens

If the client switches to key B and the AS accepts it, the client can **request new opaque access tokens** using client authentication. **Already-issued** opaque access tokens do not automatically become inactive just because client key A stops being used, unless AS/grant policy specifies revocation.

If key A is compromised, an attacker may have already used an assertion to request tokens. Therefore, incident response must review **access/refresh tokens and grants issued using A**, not just remove public key A.

## 14. Do Not Confuse Signing-Key Rotation with Refresh-Token Rotation

Two different processes:

| Aspect | Signing-key rotation | Refresh-token rotation |
| --- | --- | --- |
| What is replaced | Signing/verification key or internal cryptographic key | **Refresh token string** issued by AS |
| Primary goal | Limit key lifetime, replace trust material, respond to compromise | Reduce refresh-token replay/reuse, manage token family |
| Verifying party | RS/RP/AS, depending on signing key owner | AS |
| Overlap | A and B can both verify within a bounded window | Old RT is usually invalidated after use in rotation |
| Related cache | JWKS/trust cache | Token store, session/grant state |
| Result for opaque access tokens | May have no direct impact | May allow client to obtain a new access token |
| Revocation decision | Key trust policy, can affect many tokens | AS token family/grant policy |

Do not apply the “keep RT1 active to overlap RT2” pattern as a default like signing-key rollout; doing so can defeat the reuse-detection goal of refresh-token rotation. Conversely, having both A and B in JWKS for a period is **normal** for periodic key rollover.

## 15. Correctness with Multiple Issuers and Multiple Resource Servers

An organization may have:

```text
AS-A issuer = https://auth-a.example
AS-B issuer = https://auth-b.example

Orders RS audience = https://api.orders.example
Billing RS audience = https://api.billing.example
```

A serious mistake is having a shared key cache keyed only by `kid`:

```text
cache["key-1"] = publicKey
```

If two ASs both use `kid="key-1"`, the verifier could select the **wrong issuer's key**.

A more appropriate cache key:

```text
cacheKey = (
    trustedIssuerId,
    jwksTrustProfile,
    kid,
    permittedAlgorithm
)
```

This is a conceptual representation, not a required actual structure. What matters is that **key trust is namespaced by issuer and token profile**, not just `kid`.

### 15.1. Multi-Audience Still Needs Exact Matching

A token validly signed by AS-A might have:

```json
{
  "aud": [
    "https://api.orders.example",
    "https://api.inventory.example"
  ],
  "scope": "orders.read inventory.read"
}
```

The Orders RS may continue authorization only if the Orders audience matches, the required scope is present, it is unexpired, and record permissions are sufficient. **Signing-key rotation does not permit skipping audience checks**, even while the verifier temporarily accepts both A and B.

### 15.2. Gateway and Backend Must Share the Same Policy

If the gateway verifies the JWT signature, the backend should not trust `X-Verified-User` sent directly by a client. A trust boundary is required: the gateway strips forged headers, and the backend authenticates the gateway source or uses a trusted internal token and blocks bypass paths.

If the backend introspects opaque tokens itself rather than verifying JWTs, JWKS rotation at the gateway **does not mean** the backend can skip token validation on its own.

## 16. Implementation Runbook as Pseudocode

Assume the system supports both public keys A/B in JWKS and all verifiers can refresh.

```text
function rotateAsSigningKey(issuer, keyA):
    assert authorizedChangeOwner()
    assert allVerifierProfilesAndTokenTypesInventoried()

    keyB = kms.generateNewApprovedAsymmetricSigningKey()
    registry.registerPrivateKeyReference(issuer, keyB)
    registry.publishPublicJwk(issuer, keyB, uniqueKid = true)

    assert jwksIsPublicOnlyAndIssuerBound()
    assert verifiersCanDiscoverKeyBAcrossRegions()

    canary = asIssuer.issueTestToken(signer = keyB)
    assert everyRequiredVerifierValidates(canary)
    assert tokenClaimsAndAuthorizationAreCorrect(canary)

    asIssuer.switchSigningTo(keyB)
    metrics.observeSignatureAndKidErrors()

    if abnormalFailure:
        stopRollout()
        if keyA is NOT compromised and policy allows:
            rollbackSigningToAWhileBothKeysTrusted()
        else:
            continueSafeRecoveryWithKeyBOrFreshKeyC()
        return NOT_COMPLETED

    assert noSignerStillSignsWith(keyA)
    lastA = audit.lastObservedSigningTime(keyA)
    deadlineA = computeRetirementDeadline(
        lastA,
        longestRelevantTokenLifetime,
        allowedSmallClockSkew,
        operationalPropagationAllowance
    )

    afterPolicyDeadline(deadlineA):
        registry.unpublishPublicJwk(issuer, keyA)
        verifierFleet.invalidateTrustForKey(issuer, keyA)
        kms.disablePrivateSigningKey(keyA)
        assert keyARejectedAccordingToPolicy()
        audit.recordMetadataOnly()

    return COMPLETED
```

**This is runbook pseudocode**, not how real rotation is run inside a single synchronous function. Production deployments need an operation ID, durable state, protection against concurrent rotations, canarying, rollback policy, and approval steps.

### 16.1. If the Rotation Controller Fails Mid-Way

Possible states:

- B was generated but not yet published to JWKS.
- JWKS already has B, but the signer is still signing with A.
- The signer is already signing with B, but some verifiers still have the old cache.
- A standby AS node is still signing with A after the deadline.
- Key A was already unpublished, but a job processing historical JWTs still needs to verify A.

Automation needs **idempotency**, resumable step state, key-version observability, and appropriate rollback. Do not spawn endless extra keys B/C when retrying after network errors.

### 16.2. When Rollback Is Impossible

With a compromise of A, rolling the signer back to A even if B encounters errors is **unsafe**. It may be necessary to:

- Halt issuance of new tokens within the affected scope.
- Restore trust and signer using a newly generated key C on clean infrastructure.
- Require reauthentication/reauthorization and issue new tokens.
- Block key A at RSs/RPs via an emergency mechanism.
- Accept and communicate controlled disruption rather than permitting forged tokens.

## 17. Combined Scenario: System Using Opaque Tokens, JWT ID Tokens, and Signed Introspection

An application uses:

- **Opaque access tokens** to call the Orders API.
- **JWT ID tokens** to complete OpenID Connect login at the BFF.
- **Signed introspection responses** between the AS and Orders RS per RFC 9701.
- **Private-key JWT client assertions** for the BFF to authenticate when exchanging codes/obtaining tokens.

There are **at least two independent signing-key groups**:

1. **AS signing keys** to sign ID tokens and signed introspection responses if under the same key policy; different keys can be used per profile.
2. **BFF client assertion keys** for the BFF to sign `private_key_jwt`.

When **AS rotates key A → B**:

- The BFF must be able to verify **ID tokens** signed with B.
- The Orders RS must be able to verify **signed introspection responses** signed with B.
- Old opaque access tokens **do not automatically become inactive** just because the AS rotated its JWT signing key.
- If the introspection response is standard RFC 7662 JSON, the RS only needs to trust TLS/caller authentication and metadata per contract; **do not try to verify a non-existent JWT**.
- The BFF and RS JWKS caches may have different TTLs; both must be tested.

When **BFF rotates client assertion key X → Y**:

- The AS must register/trust the BFF's public key Y.
- The BFF signs assertions using private key Y.
- This is not a reason for the Orders RS to change the AS's public key.
- Already-issued tokens must be reviewed if X was compromised, but old opaque tokens are not automatically treated as inactive if the AS has not changed their state.

### 17.1. Example of a Two-Independent-Path Outage

```text
09:00 AS publish key B
09:02 AS bắt đầu ký ID token + introspection JWT bằng B

BFF JWKS cache: đã nhận B  -> login hoạt động.
RS JWKS cache: chỉ có A    -> signed introspection verify fail.

Hệ quả:
  Người dùng đăng nhập thành công,
  nhưng Orders API không thể xác minh phản hồi introspection.
```

The RS must **reject the request when it cannot verify the response JWT**, rather than bypassing the signature to serve the user. The way to prevent this error is to publish B early, check propagation/canary on all verifiers, and only switch once critical paths are ready.

## 18. Signing-Key Rotation Test Matrix

| Test case | Expected result |
| --- | --- |
| Initially AS signs with A, RS trusts A | Valid JWT A with valid claims is accepted |
| Publish public key B while AS still signs with A | JWT A still verifies; B is discoverable |
| AS signs canary JWT with B | Verifier trusts B and checks full claims |
| `kid=B` but invalid signature | Rejected |
| `kid` does not exist in trusted JWKS | Bounded refresh; if still missing, rejected |
| `kid` is set to a URL string to trigger fetching an unknown host | Does not fetch URL supplied by token |
| Token has `alg=none` | Rejected |
| JWT changes RS256 to HS256 violating policy | Rejected for algorithm confusion |
| JWT is validly signed but has wrong issuer | Rejected |
| JWT is validly signed but Billing audience sent to Orders | Rejected |
| JWT is validly signed, valid aud, but missing scope | Action rejected |
| JWT is validly signed, sufficient scope, but wrong tenant/owner | Resource rejected |
| JWT A still unexpired when B starts signing | A still verifies during periodic overlap |
| Token A expires, A is retired per policy | No remaining dependency on A; old tokens rejected |
| One AS replica still signs with A after switch | Metrics detect it; do not retire early |
| JWKS CDN/region missing B | Canary detects propagation failure |
| RS caches JWKS with only A, encounters B | Refreshes per bounded policy, does not fail open |
| 10,000 JWTs with random `kid` | Single-flight/rate limit prevents refresh storm |
| Two issuers both use `kid="key-1"` | Cache namespaced properly by issuer, no cross-key usage |
| Attacker supplies `jku` pointing to unknown host | Does not load key from unregistered URL |
| Public JWKS leaks private key | Security test detects critical error |
| KMS/HSM private key B lacks proper permissions | Signing is blocked; does not fall back to compromised key |
| Key A is compromised while tokens are still unexpired | Emergency key deny/invalidation, no normal overlap kept |
| Verifier caches key A after emergency revocation | Trust invalidation mechanism blocks A within SLO |
| Rotation controller crashes after publishing B | Idempotent retry, does not proliferate keys |
| AS JWT signing key changes, opaque reference token still active | RS still introspects opaque token per contract |
| RS attempts to parse opaque token to get `kid` | Test detects flawed design |
| Opaque token HMAC/AEAD key A changes to B | AS handles legacy tokens per policy, does not use wrong key |
| HMAC lookup key rotates, legacy records not yet migrated | Lookup/revoke/expiry does not lose consistency |
| RFC 7662 unsigned HTTP JSON response | RS verifies TLS/caller and `active`; does not apply bogus JWT verification |
| RFC 9701 signed introspection switches to signing with B | RS verifies response B and only then trusts metadata |
| Signed introspection response has invalid signature | RS fails closed, does not use `active: true` |
| Signed introspection response has `active: false` | RS rejects access token even if response signature is valid |
| Client `private_key_jwt` switches from X to Y | AS trusts public key Y; assertion Y is accepted |
| Client `private_key_jwt` assertion uses X after cutoff | AS rejects per policy |
| Client key X is compromised and attacker already requested opaque tokens | Investigate/revoke related tokens/grants |
| DPoP token bound to key X is presented with key Y | RS rejects on binding mismatch |
| Rotation B makes JWT verify pass, but API policy rejects | Does not turn signature validation into ALLOW |
| Introspection active cache exceeds `exp` | RS rejects and alerts on TTL bug |
| AS outage, RS does not know key B yet | RS does not automatically allow unverified JWT |
| AS outage, opaque token has no trusted state cache | RS fails closed |
| Rollback to uncompromised A during overlap | Only when policy permits and verifiers still trust A |
| Rollback to compromised A | Blocked by procedure |
| Multi-region after retiring A | No instance continues accepting A outside policy |

Testing must cover both the **JWT validation path** and the **opaque introspection path** if the system deploys them in parallel. Checking only that “JWKS has key B” is not enough to prove that the BFF, Resource Server, and gateway actually verify tokens in accordance with policy.

## 19. Observability and Operational Response

Recommended metrics:

- **Count of tokens/assertions signed by `kid` and issuer**, without using raw JWTs as labels.
- **Last issuance timestamp with key A** across all signers/regions.
- **Unknown `kid` and signature verification failure rates** by verifier/issuer.
- **JWKS cache age, hit/miss, refresh count, rate-limit events**.
- **JWKS propagation delay** between publishing and verifiers seeing B.
- **Latency of token endpoint and signed introspection**, separated from inactive access-token errors.
- **JWT rejection rate due to issuer/audience/exp/scope** to distinguish from signature errors.
- **Count of verifiers still accepting key A after cutoff**, alerting immediately in case of compromise.
- **Count of opaque token introspections returning `active: false`** and separate revoke-to-deny latency.
- **KMS signing errors, unauthorized key access, and key version usage**.
- **Mismatch between current signer key and JWKS published keys**.
- **Tokens/clients/profiles with the longest lifetimes** preventing key A from being retired yet.

Audit records **key ID, operation ID, actor, approval, timestamps, and status**; do not log private keys, client secrets, raw access tokens, or refresh tokens.

### 19.1. Classifying Errors to Avoid Misguided Remediation

| Symptom | Likelihood | Remediation direction |
| --- | --- | --- |
| Many JWT 401s right after AS switches to B | Verifiers have not seen public key B yet | Check JWKS/cache/canary, do not disable signature verification |
| Some regions fail, others OK | JWKS propagation or config drift | Compare versions and cache TTLs per region |
| Old JWT A rejected before `exp` | Key A retired early or token has another error | Check policy/last-signing deadline |
| Token signed with wrong `alg` | Signer/verifier profile mismatch | Check allowlist and rollout; do not relax algorithms arbitrarily |
| Opaque token introspection still `active: true` | JWKS rotation does not automatically revoke tokens | Verify state/grant if revocation is needed |
| RFC 9701 response verification fails | Signed introspection uses new key/wrong claims | Check JWT response verifier and trust |
| RFC 7662 JSON introspection HTTP 401 | Wrong RS caller credentials | Fix client authentication, do not conclude token is inactive |
| Thousands of unknown `kid`s | Forged tokens or DoS | Rate-limit refreshes, bounded cache misses |
| Private key A suspected compromised | Key compromise | Emergency revoke trust, evaluate tokens signed with A |
| KMS fails to sign with B | Wrong key permissions/environment | Recover clean infrastructure, do not roll back to compromised key |

## 20. Signing-Key Rotation Implementation Checklist

1. **Identify which key is actually used:** JWT access token, ID token, signed introspection, client assertion, or opaque internal MAC/encryption?
2. **Identify key owner and verifier:** AS→RS, AS→OIDC client, or client→AS; do not misuse JWKS.
3. **Inventory all issuers, token types, and TTLs:** calculate deadline from the last signing time with A and the longest lifetime.
4. **Generate key B securely:** approved algorithm, KMS/HSM, least-privilege ACLs, private key never enters JWKS.
5. **Use a distinct `kid` and namespace by issuer:** do not rely on `kid` as proof of authentication.
6. **Publish public key B before signing with B:** verify JWKS and cache propagation at all verifiers.
7. **End-to-end canary:** verify signature **and** issuer/audience/exp/scope/data permissions.
8. **Switch signers in a controlled manner:** monitor nodes still using A, do not base retirement on a planned schedule.
9. **Keep verify-only A bounded during periodic rotation:** neither delete early nor extend indefinitely.
10. **Compromise is an exception:** block A urgently, invalidate verifier caches, and evaluate signed tokens.
11. **Do not confuse JWKS cache with introspection cache:** two different data sources and TTLs.
12. **Do not parse opaque tokens directly:** the RS checks introspection or trusted state lookup, never reading `kid` from the opaque string.
13. **Signed introspection if used:** verify the response JWT before trusting `active`; check response and token audiences for their respective purposes.
14. **Separate client `private_key_jwt`:** the AS registers the client's public key; do not use the AS signing key as a substitute.
15. **Manage DPoP/mTLS sender binding separately:** rotating keys/certs may require new tokens bound to the new key.
16. **Protect against JWKS DoS and key substitution:** issuer allowlist, bounded refresh, never fetch arbitrary `jku`.
17. **Distinguish rotate from revoke:** signing-key rollover does not automatically revoke access/refresh tokens, sessions, or grants.
18. **Test incidents and rollback:** an uncompromised key can be rolled back per policy; a compromised key must never be re-enabled.
19. **Distributed monitoring:** signer usage, signature failures, cache age, cutoff, and KMS errors.
20. **Fail closed:** if a signature cannot be verified or introspection lacks trusted evidence, do not grant access.

**Conclusion:** **Signing-key rotation** is the planned process of transitioning the **signature trust anchor** from key A to B. With JWTs, verifying parties need to know the new public key before the AS signs, and typically keep the old key while old tokens remain valid. When the old key is compromised, it is mandatory to **stop trusting that key urgently** instead of keeping a normal overlap. In an **opaque access token** system, the Resource Server typically **does not verify a JWT signing key on the token string**; it uses introspection to check `active`, audience, scope, expiration, and resource permissions. Rotation only has a direct impact when the AS uses keys related to an **internal opaque token format, signed introspection, or other JWTs/credentials**. Identifying this boundary accurately helps avoid both causing downtime and creating vulnerabilities that accept untrusted tokens.

### Reference Standards

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** roles of Client, Authorization Server, Resource Server, access token, and grant.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer tokens and errors at the Resource Server.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` and metadata of opaque access tokens.
- **RFC 7515 — JSON Web Signature (JWS):** JWT signatures, protected headers, and verification.
- **RFC 7517 — JSON Web Key (JWK):** JWK/JWKS format and key properties.
- **RFC 7518 — JSON Web Algorithms (JWA):** JWS/JWE algorithms and corresponding key types.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `aud`, `exp`, `iat`, and claims semantics.
- **RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants:** JWT client assertion.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** discovery/trust metadata of the AS.
- **RFC 8725 — JSON Web Token Best Current Practices:** preventing algorithm confusion, token type confusion, and key substitution.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** profile and validation of JWT access tokens.
- **RFC 9701 — OAuth 2.0 Token Introspection with JWT Response:** signed introspection response profile.
- **RFC 7009 — OAuth 2.0 Token Revocation:** difference between token revocation and signing-key replacement.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** cert/key binding.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained token keys.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** security recommendations and token management in OAuth 2.0.
