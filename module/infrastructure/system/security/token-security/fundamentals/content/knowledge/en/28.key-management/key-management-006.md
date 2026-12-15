# Active and retired keys

When an Authorization Server (AS) signs JWT access tokens, that signing key does not have to remain in service forever. A key may be replaced on a schedule, urgently revoked on exposure, or reach the end of its permitted window for creating new signatures. However, **stopping use of a key to sign new tokens does not mean immediately stopping verification of valid tokens already signed with that key**.

For example, suppose an AS uses key **K1** to sign 15-minute JWTs. At 10:00, the AS switches to **K2** for issuing new tokens. A JWT signed with **K1 at 09:59** can remain valid until 10:14 (plus leeway if policy allows). If the Resource Server (RS) removes public key K1 from its trust store right at 10:00, valid requests will be rejected. Conversely, if **K1's private key was compromised**, continuing to trust K1-signed JWTs merely because “the overlap window hasn't ended” creates severe risk.

Therefore, distinguish:

- **Active key:** the key designated by the system to **perform new operations** for its role — e.g., the AS may sign new JWTs with this private signing key.
- **Retired key:** a key **no longer used for new creation operations** yet optionally retained to **verify or decrypt older artifacts** for a bounded duration per policy.
- **Revoked/disabled/compromised key:** a key no longer trusted or prohibited from use due to risk/policy; verification may also need to stop immediately regardless of token expiration.
- **Destroyed key:** key material destroyed per procedure, unusable going forward; must account for backups, replicas, HSMs, and retention rules.

This lesson **“Active and retired keys”** belongs to the **Key management** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It connects key management to lifecycles of JWT/opaque access tokens, refresh tokens, OAuth 2.0/OIDC, checking `iss`/`aud`/`exp`/`scope`, issuance, verification, revocation, and preventing token theft/replay.

> **Principle:** **Retiring a signing key normally means “stop signing new tokens, continue conditional verification within the required window”.** It **does not** mean the key was compromised, nor does it automatically revoke old JWTs. When a key leaks or loses trust, apply separate **emergency distrust/revocation** rather than mechanically following the normal rotation schedule.

## 1. Distinguish the two directions of key usage

For **JWS JWT access tokens** using asymmetric signatures:

~~~text
Authorization Server (issuer)
  private signing key K1
         |
         | Sign(header.payload)
         v
  JWT with kid=K1
         |
         | Bearer token via client
         v
Resource Server
  public verification key K1
         |
         | Verify signature
         v
  Check iss, aud, exp, nbf, token type, scope,
  tenant, resource permissions, and revocation
~~~

When the AS stops **new signing** with K1, RSs may still need to keep **public verification key K1** to check valid unexpired JWTs. The two roles are separated by key usage permissions:

| Operation | Who performs it? | Key needed | Once K1 just retired |
|---|---|---|---|
| **Sign new JWTs** | AS/issuer signing service | Private key K1 | **Must not continue** |
| **Verify old JWTs** | RS/gateway | Public key K1 | **May be permitted** until trust window ends |
| **Issue new JWTs with K2** | AS | Private key K2 | **Yes**, once K2 is active and prepared |
| **Verify new JWTs with K2** | RS | Public key K2 | **Yes**, once RS fetched/trusted K2 |
| **Check API permissions** | RS | Claims + policy/state | **Always required**, regardless of active/retired key |

**Not all key schemes share this separation.** With HMAC/HS256, issuer and verifier hold the **same shared secret**. Any verifier knowing the secret retains the ability to forge valid MACs. With JWE, the rule may be **stop encrypting new content with the old key while keeping decrypt access for old ciphertexts**. Identify *key purpose* before assigning state.

### 1.1. “Active” and “retired” are internal lifecycle terms

JOSE/JWK defines fields like `kid`, `kty`, `alg`, `use`, and `key_ops`, yet **there is no mandatory standard JOSE flag named `status: retired`** universally enforced across all issuers. Active/retired states typically live inside the organization's **key registry, KMS/HSM metadata, and deployment policies**.

An internal key record might hold:

~~~yaml
kid: issuer-sign-2026-11
purpose: JWS_SIGNING
algorithm: RS256
issuer: https://auth.example.com
status: RETIRED
signing_stopped_at: "2026-11-23T03:00:00Z"
verify_until: "2026-11-23T03:20:00Z"
compromised: false
~~~

**This is an illustrative schema, not a standard public JWK.** Never publish private keys, sensitive KMS info, or internal lifecycle policies via JWKS simply because governance records store similar YAML.

### 1.2. Key state is not token state

Key K1 is retired, yet **a JWT signed with K1** can still be:

- Valid: signature passes, unexpired, right audience, and policy allows verifying with this key.
- Invalid: past `exp`, wrong issuer/audience, missing scope, or token revoked.
- Blocked immediately: if K1 was compromised and the RS distrusted K1.

**“JWT signed by a retired key” does not automatically mean “invalid JWT”.** Check the retirement definition and the effective **verification trust** window.

## 2. Complete key lifecycle

A clear operational design typically separates these states:

| State | Encrypt/Sign **new** data? | Verify/Decrypt **old** data? | Meaning |
|---|---|---|---|
| **CREATED / STAGED** | Not yet | Not yet, or test only | Key generated, assigned identity/permissions |
| **PREPUBLISHED / PENDING** | Not yet | Public key may be exposed for RS pre-fetch | Preparing distribution prior to cutover |
| **ACTIVE** | **Yes**, per policy | **Yes** | Current key for assigned purpose |
| **RETIRED / VERIFY_ONLY** | **No new signing** | **Conditionally yes**, until trust deadline | Supports older tokens/ciphertexts |
| **DISABLED / REVOKED** | **No** | **No**, when distrust policy applies | Stop accepting key |
| **DESTROYED** | No | Key material unusable | End of lifecycle per procedure |

**Some systems use other names:** `DEACTIVATED`, `ARCHIVED`, `SUSPENDED`, `COMPROMISED`, `DELETED`. Never map a KMS status to “JWT still valid” by label alone; know the exact **permitted cryptographic operations**.

~~~mermaid
flowchart LR
    A["CREATED / STAGED"] --> B["PREPUBLISHED"]
    B --> C["ACTIVE<br/>sign new tokens"]
    C --> D["RETIRED<br/>verify old tokens"]
    D --> E["DISABLED / DISTRUSTED"]
    E --> F["DESTROYED"]
    C -. "Compromise / emergency" .-> E
    D -. "Compromise / emergency" .-> E
~~~

In the diagram, `<br/>` in labels is purely for formatting; the **states are design examples**, not states mandated by RFC 7517.

### 2.1. Why is PREPUBLISHED needed?

RSs can cache JWKS for several minutes. If the AS signs tokens with K2 **before RSs fetch public key K2**, RSs see an unknown `kid=K2` and may reject valid requests. Hence, **publish public key K2 first**, wait an appropriate distribution/caching window, and then switch the signing key to K2.

### 2.2. Why is RETIRED needed?

Tokens already issued under K1 may remain unexpired past cutover. Retired K1 allows RSs to verify those old JWTs **until no valid tokens require that public key**, plus a margin per time-skew/distribution policy.

### 2.3. Why does DISABLED differ from RETIRED?

When private signing key K1 leaks, attackers can produce valid signatures for forged JWTs. Leaving K1 in the trusted verification set allows attacker-minted tokens to pass. **Evaluate emergency distrust**, even at the cost of broad invalidation, rather than treating a compromised key like an ordinary retired key.

### 2.4. Must the private key of a retired signing key be kept?

For **Resource Servers to verify asymmetric JWS**, only **public key** K1 is needed. In principle, the AS can disable/lock **sign** permissions on private key K1 after cutover; private key K1 never needs distribution to verifiers. Archiving/destroying the private key must follow KMS/HSM, backup/forensics, and safety procedures, yet **is not required to preserve public verification capability**.

## 3. Timing example: transitioning active K1 to K2

Suppose:

~~~text
Issuer: https://auth.example.com
Audience: https://api.example.com/orders
Max JWT access-token lifetime: 15 minutes
Max clock leeway at RS: 60 seconds
Signing key K1: RS256, kid=issuer-sign-1
Signing key K2: RS256, kid=issuer-sign-2
~~~

An illustrative rotation schedule:

| Time | What does AS do? | What must RS do? |
|---|---|---|
| **09:40** | Generate K2; place public K2 in trusted JWKS | Can begin discovering/refreshing K2 |
| **09:50** | K1 still ACTIVE; K2 PREPUBLISHED | Verifies K1 tokens, already knows K2 |
| **10:00** | Stop signing K1, start signing K2 | Accepts valid JWTs signed with **both K1 and K2** |
| **10:14** | K1 signs nothing new | K1 JWT issued at 09:59 can still be valid |
| **10:16** | K1 past example token/clock policy window | May stop trusting K1 per runbook and propagation |
| **Post-cutover** | K2 ACTIVE, K1 retired/disabled per policy | Continues accepting only keys with valid trust state |

**09:40 and 10:16 are examples only**, not standard minute values for every AS. If max access-token lifetime is one hour, a separate refresh JWT profile exists, or offline consumers exist, recalculate the window.

~~~mermaid
sequenceDiagram
    autonumber
    participant AS as Authorization Server
    participant JWKS as Trusted JWKS/CDN
    participant RS as Orders Resource Server
    AS->>JWKS: Publish public K1 + K2 (K2 not signing yet)
    RS->>JWKS: Refresh keys, obtains K1 + K2
    Note over AS: Cutover: K2 ACTIVE, K1 RETIRED
    AS-->>RS: New JWT: kid=K2
    RS->>RS: Verify using public K2
    Note over RS: Old token kid=K1 may still be unexpired
    RS->>RS: Verify K1 + check exp/aud/scope
    Note over AS,RS: After max old-token validity + margin
    AS->>JWKS: Stop publishing K1 per policy
    RS->>RS: Distrust K1 per schedule/refresh
~~~

### 3.1. Computing the minimum verification window

Notation:

- \(T_{\text{stop}}\): the **last** timestamp the AS could still sign with K1.
- \(L_{\max}\): the maximum lifetime across **all token classes** verifiable with K1.
- \(\Delta_{\text{clock}}\): maximum leeway/clock drift allowed by verifiers.
- \(\Delta_{\text{operations}}\): operational/distribution margin defined per SLA, if needed.

A conservative calculation:

\[
T_{\text{verify-until}} \ge T_{\text{stop}}
 + L_{\max} + \Delta_{\text{clock}}
 + \Delta_{\text{operations}}
\]

**Conditions:** the AS stops issuing K1 tokens after `T_stop`; lifetimes have an enforced upper bound; verifiers reject tokens past `exp`; and all consumers are accounted for. If any condition fails, the formula **is no longer a guarantee**.

### 3.2. Must use the max lifetime of tokens sharing that key

If K1 signs:

~~~text
Access token A: exp = issued + 15 minutes
ID token I:     exp = issued + 60 minutes
Client assertion C: exp = issued + 2 minutes
~~~

then you cannot keep K1 for only 16 minutes if OIDC clients may verify ID tokens **for 60 minutes** using **the same signing key** across token classes. Better yet, **separate keys by purpose/token profile**; otherwise, compute the validity horizon across **every message type** that still needs verification.

**Refresh tokens** may be opaque or JWT depending on the AS, with a distinct lifecycle. Do not assume all refresh tokens use the same JWS signing key or have a 15-minute TTL.

### 3.3. JWKS cache duration is not token lifetime

`Cache-Control: max-age=300` means clients/caches can retain the JWKS for ~5 minutes per HTTP policy; it **does not** extend a 15-minute access token's `exp` to 20 minutes. Still, caching governs **when RSs learn new K2 and when RSs stop trusting old K1**.

Two timelines must be managed **independently**:

1. Token validity horizon: `iat/nbf/exp`, token purpose, and revocation.
2. Key distribution/trust horizon: prepublication, JWKS cache/refresh, emergency invalidation.

### 3.4. Avoid continued K1 signing from a slow-updating node

In a multi-instance AS, cutover must guarantee **all signing nodes** switched to K2 or stopped minting with K1:

~~~text
AS node A: activeSigningKey=K2
AS node B: activeSigningKey=K2
AS node C: activeSigningKey=K1  <-- misconfig / stale state
~~~

Node C can emit K1 tokens **after** operators believed K1 retired, leaving valid JWTs beyond the pre-calculated window. Enforce deployment coordination, signer-side policy, `tokens_signed_by_kid` metrics, and verify actual last issuance time.

## 4. `kid` and trust in public signing keys

In the **JWS protected header**, `kid` (*key ID*) typically helps RSs select the trusted issuer's public key:

~~~json
{
  "alg": "RS256",
  "kid": "issuer-sign-2",
  "typ": "at+jwt"
}
~~~

The RS can fetch the trusted JWKS:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "issuer-sign-1",
      "use": "sig",
      "alg": "RS256",
      "n": "<public-modulus-K1>",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "kid": "issuer-sign-2",
      "use": "sig",
      "alg": "RS256",
      "n": "<public-modulus-K2>",
      "e": "AQAB"
    }
  ]
}
~~~

**The data above illustrates a public JWKS only.** Both `n` values are placeholders; signing private keys must never appear in a public JWKS.

### 4.1. `kid` does not authenticate the issuer

`kid=issuer-sign-2` supplied by a JWT header is **untrusted data until verified**. The RS must pick keys from the **registry/JWKS bound to an allowed issuer**, matching algorithm and token profile. An attacker can craft a token bearing the same `kid`; only verifying with the exact trusted key is meaningful.

### 4.2. `kid` should not be reused for different key material

When K1 retires and new K2 replaces it, using a **new `kid`** keeps operations straightforward:

~~~text
K1 public key bytes => kid=issuer-sign-1
K2 public key bytes => kid=issuer-sign-2
~~~

Changing the public key content while **keeping the same `kid`** causes confusion across JWKS caches, rollbacks, and multi-node sync. Never rely on a reusable key ID to determine key version.

### 4.3. `kid` is not necessarily globally unique

Two different issuers can share the same `kid`. Trust namespacing must combine **issuer + token purpose/profile + key ID** per policy; never use a single flat `kid -> publicKey` map across all tenants/issuers without checking context.

### 4.4. Do not fetch arbitrary `jku`/`x5u` from JWT headers

An attacker-signed token may specify:

~~~json
{
  "alg": "RS256",
  "kid": "my-own-key",
  "jku": "https://attacker.example/jwks.json"
}
~~~

If the RS fetches JWKS from a `jku` **outside the trust registry**, the attacker can swap the public key source or trigger SSRF. JWKS locations must be **configured/resolved from trusted issuer metadata**, never taken from an unverified header as an authorization directive.

### 4.5. `use` and `key_ops` are not active/retired status

`use=sig` or `key_ops=["verify"]` describes **purpose/operations**, not “this is the newest key”. A retired key can continue appearing publicly with `use=sig` so RSs verify old tokens. Signing-active status lives in the **AS key registry**; public JWKS alone may not tell which key **the AS currently uses to sign new tokens**.

## 5. Signing-key lifecycle differs from encryption-key lifecycle

Active/retired applies beyond JWT signing:

| Key | What does ACTIVE usually do? | What can RETIRED do? | Retention Horizon |
|---|---|---|---|
| **JWS issuer private key** | Signs new JWTs | No new signing; private key may be disabled/archived | Until destruction per policy |
| **JWS issuer public key** | Verifies current JWSs | Verifies old JWSs until verification deadline | Until no valid signed tokens need key |
| **JWE recipient public encryption key** | Encrypts new content/CEKs for RS | Do not create new ciphertext with old key | Per cutover contract |
| **JWE recipient private decryption key** | Decrypts current JWEs | Decrypts valid older ciphertexts | Per ciphertext/token validity |
| **HMAC secret (HS256)** | Creates and verifies MACs | May verify old ones, though holders can still forge MACs | Needs strict secret-exposure controls |
| **At-rest KEK in KMS** | Wraps new DEKs/CEKs | Unwraps old keys to read backups/data | May be long per data retention; requires rewrap |
| **mTLS client key** | Proves caller identity at handshake | Old cert can be distrusted per rollout | Per certificate/registration policy |

### 5.1. JWE: retired means decrypt-only

Suppose the AS encrypts JWTs for Orders RS using public key `E1`. When the RS rotates to key pair `E2`:

1. Register **public encryption key E2** with the token issuer.
2. Issuer encrypts **new tokens** with E2 once Orders RS is ready to decrypt E2.
3. Retain **private decryption key E1** long enough to decrypt **valid older JWEs**.
4. Once E1 tokens/ciphertexts expire and policy permits, stop decrypting and destroy/archive E1 per procedure.

**Do not misapply signing-key rules:** retired public signing keys can remain public to verify. For JWE, retired private decryption key E1 is an **extremely sensitive secret**; keeping it preserves decryption capability over past data, requiring strict access control, KMS/HSM, and deletion policies.

### 5.2. Data at rest has longer retention than JWTs

A KEK encrypting database backups may need to decrypt ciphertext years later, whereas access JWTs expire in minutes. Never use **JWT TTL** to schedule deleting encryption keys protecting databases/backups. Instead, **rewrap/re-encrypt** data under a new key before destroying the old key, or accept data becoming unreadable per retention policy.

### 5.3. HMAC/HS256 carries different risks than asymmetric signatures

With HS256, the issuer and every verifier hold **the same shared secret**. When a key is “retired for new signing yet still verifying”, sharing the secret with verifiers preserves **MAC forgery capability** if a verifier is compromised. There is no true public-key-only verification. In systems with multiple RSs/trust domains, prefer **asymmetric JWS signatures** so RSs hold only public keys and blast radius shrinks.

## 6. Normal rotation: an ordered state-transition protocol

Do not treat key rotation as two isolated commands “create new key” and “delete old key”. In distributed JWT issuance/verification systems, rotation is a **coordinated protocol**:

~~~mermaid
flowchart TD
    A["Generate K2, register issuer/alg/purpose"] --> B["PREPUBLISH public K2 to trusted JWKS"]
    B --> C["RS refreshes/prefetches K2; check availability"]
    C --> D["AS promotes K2 to ACTIVE signing key"]
    D --> E["K1 becomes RETIRED / no-new-sign"]
    E --> F["Keep public K1 for unexpired valid tokens"]
    F --> G{"Validity horizon ended and checks passed?"}
    G -->|No| F
    G -->|Yes| H["Remove K1 from trust set per runbook"]
    H --> I["Archive/destroy key material per policy"]
~~~

### 6.1. Step 1 — Generate key and establish identity

The AS generates a key pair or asks KMS/HSM to generate one with:

- Clear **issuer/trust domain**.
- Specific **key purpose**: JWS signing, JWE encryption/decryption, HMAC, mTLS, etc.
- Right **algorithm policy** (e.g., RSA-PSS/RS256/ES256), compliant key size, and approved crypto provider.
- **Unique `kid`** in the key namespace, never reused on rotation.
- **Key custody:** who may sign, verify, rotate, disable, destroy, and audit?

**Never generate keys from seeds/timestamps** or commit PEM private keys into Git/container images. When using an HSM or cloud KMS, **sign** rights belong on the issuer service; Resource Servers need only public verification keys.

### 6.2. Step 2 — Pre-publish public key K2

Add **public JWK K2** to the **trusted issuer's** JWKS while K1 remains the active signing key. Account for CDNs, proxies, RS caches, and multi-region propagation so K2 can be fetched in time. Use:

- Appropriate `Cache-Control` and `ETag` for JWKS;
- Scheduled refresh/prefetch at RSs;
- Canary verification with K2-signed test tokens in an appropriate environment;
- Tracking `unknown_kid` and `signature_invalid` rates.

**Never assume “AS published K2, so RSs surely know it”**: RSs may hold cached JWKS, be offline, or misconfigure issuer/JWKS URLs.

### 6.3. Step 3 — Switch signing key across all issuer nodes

At cutover:

~~~text
Before cutover:
  ACTIVE_SIGNING_KID=K1
  published_verification_keys={K1, K2}

After cutover:
  ACTIVE_SIGNING_KID=K2
  published_verification_keys={K1, K2}
  K1.private.sign_permission=DISABLED
~~~

Ensure:

1. Exactly one active signing key policy applies per **issuer/purpose** for each issuance transaction.
2. Issuer nodes do not pick signing keys from an unbounded stale cache.
3. New tokens carry `kid=K2`, private-K2 signature, and valid claims.
4. No silent fallback to K1 if K2/KMS temporarily errors.
5. Token issuance/audits record **kid, issuer alias, token type, and timestamp** without logging raw JWTs.

**Retired K1 must be enforced at the signer**, not merely shown as a label on a dashboard.

### 6.4. Step 4 — Retain public K1 during overlap

Post-cutover, K1 is forbidden from signing new tokens while RSs continue verifying **old, unexpired JWTs**. Keep public key K1 in JWKS/trust registries until a safe horizon, subject to:

- Only token types/profiles using K1 per issuer policy.
- Claims must satisfy `iss`, `aud`, `exp`, `nbf`, scope, and resource authorization.
- Only allowlisted algorithms accepted.
- No key compromise incident forcing early distrust.
- Reject abnormally far-future `exp` or `iat` after stop-signing per policy when the system has reliable evidence.

**Neither necessary nor safe to keep using private K1 to issue JWTs throughout the overlap.**

### 6.5. Step 5 — Remove K1 from trusted verification

Only after confirming **no valid tokens remain eligible for K1 verification**, operators schedule:

1. Stop publishing public K1 in JWKS per policy.
2. Push/enforce trust updates where required.
3. Monitor RS trust-state updates; never assume every node sees it immediately.
4. Confirm no service relies on K1 for other tokens (ID tokens, assertions, legacy clients).
5. Destroy/archive private key material once retention/forensics allow.

**Do not equate removing the public key from JWKS with destroying the private key.** Those two objects can have distinct lifecycles and operational owners.

## 7. JWKS caching turns rotation into a distributed systems problem

Public JWKs are typically served from the **JWKS URI** in trusted issuer metadata. RSs fetch the key set over HTTPS and cache it:

~~~http
GET /.well-known/jwks.json HTTP/1.1
Host: auth.example.com
Accept: application/json
~~~

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300
ETag: "jwks-version-42"

{"keys":[{"kty":"RSA","kid":"K1","use":"sig","n":"...","e":"AQAB"},
         {"kty":"RSA","kid":"K2","use":"sig","n":"...","e":"AQAB"}]}
~~~

Keys/values above are illustrative mocks only, **not an RSA JWKS capable of verifying real tokens**. Real issuers may use different URIs and cache directives.

### 7.1. Publishing the new key too late

~~~text
10:00:00 AS adds K2 to JWKS and starts signing K2
10:00:01 RS still holds JWKS cached before 10:00:00, containing only K1
10:00:02 RS receives JWT kid=K2 -> unknown kid
10:03:00 RS refreshes cache, finally learns K2
~~~

This is a **key-distribution authentication outage**, not “invalid signatures” on K2 JWTs. Prevention: **pre-publish K2 and verify K2 visibility prior to cutover**.

### 7.2. Retiring a key too early

~~~text
10:00:00 AS stops signing K1, starts signing K2
10:00:01 AS removes public K1 from JWKS
10:01:00 RS refreshes JWKS leaving only K2
10:01:01 Client sends K1 JWT with exp=10:15
10:01:01 RS cannot verify K1 -> user receives 401
~~~

This is a **retirement window** bug, unless policy deliberately invalidated all K1 tokens due to an incident. Normally, K1's public verification key must stay until old-token validity expires.

### 7.3. Unknown `kid` must never justify turning off verification

When an RS receives a JWT with an unseen `kid`:

1. Validate format/size/headers per policy; ignore arbitrary URLs.
2. If reasonable, perform a bounded, rate-limited refresh of the **trusted JWKS URI**.
3. Look up exact issuer/key/algorithm after refresh.
4. If still no valid key exists, **reject the token**.

Never:

~~~text
if unknown_kid:
    accept_unverified_jwt()   // DANGEROUS
~~~

Never fetch `jku` from an unverified token, never brute-force public keys across every issuer. Crucially, throttle refreshes when attackers flood random `kid`s to prevent **JWKS refresh DoS**.

### 7.4. When JWKS is unavailable

If the public key was **already fetched by the RS and remains valid in its trust cache per policy**, the RS can keep verifying offline per approved config. If the RS lacks a matching key, or policy requires fresh key revocation status that cannot be fetched, **fail closed** for affected requests.

**Never extend cache/trust indefinitely during an outage** when emergency distrust or key freshness bounds apply. Distinguish graceful JWKS outages from key compromise states.

### 7.5. CDNs, caches, and clocks

Monitor:

- `Cache-Control`, proxy behavior, and stale-cache semantics;
- Conditional GET/ETag where supported;
- `Last-Modified` if used, though never treat timestamps as cryptographic proof;
- Bounded timeouts/retries/backoff;
- Cache refresh jitter across RS instances;
- NTP and clock skew when checking JWT `exp`/`nbf`.

JWKS uses HTTPS with certificate validation, exact hostname, and issuer trust. **Public keys may be public, yet the source of public keys must be trusted.**

## 8. Does a retired key keep tokens valid forever?

**No**, provided the RS always validates token validity properly. A public key may sit in JWKS for days, yet JWTs signed by it must still be rejected once `exp` passes, `aud` mismatches, or the token is revoked.

### 8.1. Mandatory `exp` and `nbf` enforcement

Given JWT:

~~~json
{
  "iss": "https://auth.example.com",
  "aud": "orders-api",
  "scope": "orders.read",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000900
}
~~~

The RS must reject past `exp` per clock-skew policy, even if `kid` still appears in the trusted JWKS. **A signature can remain mathematically valid forever; an OAuth token does not live forever because of it.**

### 8.2. Checking `iat` against the key activation window helps, yet is imperfect

Systems can set policy:

~~~text
Token signed with K1:
  iat must be within allowed K1 issuance window
  exp must be <= iat + maxTokenTTL
  token's aud/iss/type must be correct
~~~

If an issuer accidentally signs with K1 post-cutover, these checks can catch it. Yet **never treat `iat` as unforgeable proof of signing time** when an attacker stole private K1: they can mint new JWTs with a **backdated `iat`** and an `exp` still inside the horizon. Handle key compromise via distrust/revocation, not solely an `iat` cutoff.

### 8.3. Abnormally far-future `exp` must be rejected

If AS policy caps access tokens at 15 minutes, the RS can enforce `exp - iat <= 15 minutes` where the contract permits. If you only check unexpired `exp` without bounding lifetime, an attacker holding a compromised key can forge JWTs with arbitrary far-future `exp`. **Max-lifetime checks harden defenses, yet do not replace key compromise response.**

### 8.4. Retired verification keys can still carry attack risk

A retired public key remains part of the **trusted verification set** during overlap. If private K1 fell into attacker hands, they can exploit that window. Therefore:

- Keep overlap **long enough, never indefinite**.
- Never let caches extend old JWTs past `exp`.
- Monitor tokens carrying `kid=K1` appearing **after K1 retired**.
- Upon suspected compromise, switch to incident response.

### 8.5. JWT key lifetime and revocation lifetime are two separate dimensions

A JWT signed by active K2 can be revoked **right after issuance**. A JWT signed by retired K1 may still be accepted because it is unexpired and unrevoked. **Key rotation does not replace access-token revocation**; RSs must check denylists, introspection, or state per security SLA when early revocation is required.

## 9. Emergency key compromise: never apply normal overlap

**K1 retired on a rotation schedule** is completely different from **K1 having its private signing key leaked**.

### 9.1. Dangerous scenario

An attacker extracts private K1 from a backup and can:

1. Sign new JWTs with `kid=K1`.
2. Set arbitrary `sub`, `scope`, `aud`, `iat`, `exp` within parser bounds.
3. Send forged JWTs to RSs still trusting public K1 during overlap.

Since the signature verifies against K1, RSs cannot tell from the signature alone that the JWT **was not issued by the real AS**. They need an authoritative issuance-state source, issued-token ID allowlist, introspection, or **to stop trusting K1**.

### 9.2. Response differs from normal rotation

~~~mermaid
flowchart TD
    D["Detect private signing key K1 compromised"] --> A["Stop signing with K1 across all issuer nodes"]
    A --> B["Switch to clean key K2/K3"]
    B --> C["Emergency distrust K1 at all RSs"]
    C --> E["Invalidate K1-signed tokens per policy"]
    E --> F["Check consistency/caches, prevent bypass/partition"]
    F --> G["Audit, forensics, revoke grants as needed"]
    G --> H["Rotate related secrets/keys and harden custody"]
~~~

**Do not wait until K1 overlap ends** once key compromise is known. You may need to pause certain APIs to avoid accepting forged tokens on RSs that have not yet received the distrust update.

### 9.3. Never just drop K1 from JWKS and declare safety

RSs may be caching K1. Even after the AS removes the key from JWKS, unrefreshed nodes/regions can still verify forged JWTs. You need:

- A control plane broadcasting **force-distrust** or a new trust-bundle version;
- Per-RS/per-region acknowledgments;
- Stale nodes **failing closed** on routes requiring guarantees;
- Where needed, network isolation/gateway blocking until the new trust state applies;
- Measuring elapsed time from incident/commit until K1-signed requests are actually blocked.

### 9.4. “Revoke all tokens signed by K1” has broad blast radius

Unlike denylisting a single `jti`, distrusting signing key K1 can invalidate **millions of valid JWTs** already issued under K1. Plan **forced reauthentication/token refresh** for legitimate clients via safe paths and communicate transparently. Never **keep trusting dangerous K1 just to avoid 401 errors**.

### 9.5. What if only the public key leaked?

With asymmetric signatures, **public verification keys are designed to be public**. Knowing the public key grants zero ability to forge new JWTs under secure algorithms. An incident is **private signing key leakage, trust registry tampering, or algorithm/key confusion**, not merely a client downloading the JWKS.

### 9.6. What if an HMAC secret was compromised?

With HS256/HS512, issuer and verifier hold the **same secret**. A secret leak at any RS lets attackers forge valid MACs. Rotate the secret, update all verifiers, and invalidate old-secret tokens per incident policy; there is no “keep the old public verification key” because **there is no public-only verifier**.

## 10. Key retirement in multi-issuer and multi-tenant environments

A Resource Server may trust:

~~~text
Issuer A: https://auth-a.example.com
  kid=a-2026-10 (retired)
  kid=a-2026-11 (active)

Issuer B: https://auth-b.example.com
  kid=b-2026-10 (retired)
  kid=b-2026-11 (active)
~~~

A tenant or API may accept tokens only from Issuer A. Even when an Issuer B JWT has a valid signature, it is **invalid for trust domain A**.

### 10.1. Key identifiers need sufficient namespacing

A secure key registry binds at minimum:

~~~text
(trusted_issuer, token_purpose, kid, key_material_fingerprint)
~~~

Separate **JWS signing verification** from **JWE decryption**, **client assertions**, **DPoP public keys**, and other token classes. `kid` can collide across issuers, versions, or key types; it is not globally unique.

### 10.2. Multi-tenant issuers and scopes

A JWT carrying `tenant_id=acme` from Issuer A does not automatically allow reading Globex's orders. After verifying a token with an active/retired key, the RS must still bind **user membership, scope, and object ownership** against trusted data.

### 10.3. Issuer discovery also has a lifecycle

RSs must choose the **exact trusted issuer/JWKS URI**, never treating an unverified `iss` as a command to fetch an arbitrary URL. In multi-issuer environments, use an allowlisted issuer registry and validate the token strictly against the selected issuer. Never fan out bearer JWTs/opaque tokens to endpoints outside trust policy.

## 11. Should key status appear inside a JWT or JWKS?

Normally there is **no need** to embed `key_status=ACTIVE` inside a JWT to check key lifecycle. Because JWTs capture claims at issuance time, that field goes **stale** once K1 retires. RSs must rely on live trust sets and policies, never static status inside the token.

### 11.1. Never trust a JWT claim to authorize key verification

Wrong:

~~~json
{
  "kid": "K1",
  "key_status": "ACTIVE",
  "sub": "user-42"
}
~~~

K1 may already be distrusted at the RS, yet an old token still says `key_status=ACTIVE`. **A token's signature or claims must not dictate whether a key is currently trusted.**

### 11.2. When is extended status metadata needed?

Systems may run a **trusted control-plane API** distributing key versions, effective windows, and emergency distrust flags. When doing so, verify the **provenance, integrity, freshness, and replay/rollback resistance** of the control-plane data itself.

Never treat a `retired=true` property in a JWKS loaded from an attacker URL as authoritative. Standard JWKS primarily distributes **JWK key material/metadata** and does not guarantee internal status semantics.

### 11.3. Does a JWT with an unknown `kid` mean revoked?

**Root cause cannot be concluded from one verification error.** `unknown_kid` could mean early AS rotation, stale RS cache, misconfigured issuer, or a forged token. The Resource Server **must reject the request**, while operations monitoring categorizes causes rather than labeling every failure “user token revoked”.

## 12. Java 17: expressing active/retired via key-policy metadata

The example below does not implement JWS itself. It expresses **internal policy rules** an issuer can evaluate before requesting KMS/HSM signing:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public final class SigningKeyLifecyclePolicy {
    public enum State {
        STAGED, PREPUBLISHED, ACTIVE,
        RETIRED, DISABLED, DESTROYED
    }

    // Holds metadata; MUST NOT hold private key bytes.
    public record KeyVersion(
        String issuer,
        String kid,
        String algorithm,
        State state,
        Instant signFrom,
        Instant stopSigningAt,
        Instant verifyUntil,
        boolean compromised
    ) {
        public KeyVersion {
            Objects.requireNonNull(issuer);
            Objects.requireNonNull(kid);
            Objects.requireNonNull(algorithm);
            Objects.requireNonNull(state);
            Objects.requireNonNull(signFrom);
            Objects.requireNonNull(stopSigningAt);
            Objects.requireNonNull(verifyUntil);
            if (!signFrom.isBefore(stopSigningAt)
                    || verifyUntil.isBefore(stopSigningAt)) {
                throw new IllegalArgumentException(
                    "Inconsistent key lifecycle window");
            }
        }
    }

    /** Only an ACTIVE key within its issuance window may sign new tokens. */
    public static boolean maySign(KeyVersion key, Instant now) {
        return key.state() == State.ACTIVE
            && !key.compromised()
            && !now.isBefore(key.signFrom())
            && now.isBefore(key.stopSigningAt());
    }

    /**
     * Illustrative metadata gate for verify; does not verify signature,
     * issuer, audience, exp, or JWT token type.
     */
    public static boolean mayVerify(KeyVersion key, Instant now) {
        boolean statusAllows =
            key.state() == State.ACTIVE
            || key.state() == State.RETIRED;

        return statusAllows
            && !key.compromised()
            && !now.isAfter(key.verifyUntil());
    }

    /** Do not fall back to RETIRED if there is not exactly 1 active key. */
    public static KeyVersion selectForSigning(
            String trustedIssuer,
            Instant now,
            List<KeyVersion> keys) {
        List<KeyVersion> allowed = keys.stream()
            .filter(k -> k.issuer().equals(trustedIssuer))
            .filter(k -> maySign(k, now))
            .toList();

        if (allowed.size() != 1) {
            throw new IllegalStateException(
                "Expected exactly one active signing key");
        }
        return allowed.get(0);
    }
}
~~~

### 12.1. Illustrating K1 retired, K2 active

~~~java
import java.time.Instant;
import java.util.List;

var stop = Instant.parse("2026-11-23T10:00:00Z");
var now = Instant.parse("2026-11-23T10:05:00Z");

var k1 = new SigningKeyLifecyclePolicy.KeyVersion(
    "https://auth.example.com",
    "issuer-sign-1", "RS256",
    SigningKeyLifecyclePolicy.State.RETIRED,
    Instant.parse("2026-10-01T00:00:00Z"),
    stop,
    Instant.parse("2026-11-23T10:20:00Z"),
    false
);

var k2 = new SigningKeyLifecyclePolicy.KeyVersion(
    "https://auth.example.com",
    "issuer-sign-2", "RS256",
    SigningKeyLifecyclePolicy.State.ACTIVE,
    stop,
    Instant.parse("2027-01-01T00:00:00Z"),
    Instant.parse("2027-01-01T00:20:00Z"),
    false
);

assert !SigningKeyLifecyclePolicy.maySign(k1, now);
assert SigningKeyLifecyclePolicy.mayVerify(k1, now);
assert SigningKeyLifecyclePolicy.maySign(k2, now);

var active = SigningKeyLifecyclePolicy.selectForSigning(
    "https://auth.example.com", now, List.of(k1, k2));
assert active.kid().equals("issuer-sign-2");
~~~

This is an **illustrative snippet exercising the previous class**, not a standalone Java file with external context. It checks **key selection policy**, does not issue real JWTs, and does not verify signatures.

### 12.2. Limitations of the Java sample

1. `mayVerify` is a **metadata gate**, not a replacement for the RS's JOSE verifier.
2. RS public trust registries may **lag behind** the AS key registry; update distribution must be engineered.
3. Never allow `status=RETIRED` to regain signing rights via side paths. Enforce **KMS/HSM sign permissions** independently.
4. `stopSigningAt` must reflect actual last issuance when calculating verification deadlines; deployment skew breaks assumptions.
5. `mayVerify` does not check `exp`, `aud`, `iss`, `scope`, or revocation. Verify signatures **before trusting claims**.
6. Sample code uses UTC `Instant`, yet cannot itself prove clocks have not drifted or rolled back.
7. If `compromised=true` or state is DISABLED, both sign and verify are denied; production needs **immediate propagation**.
8. Code does not model JWE encryption/decryption or symmetric HMAC secrets; apply statuses per exact key purpose.

### 12.3. Key selection must fail closed

If **two active signing keys exist for the same issuer/purpose**, that likely indicates a control-plane bug. Never “pick the first record from the database” arbitrarily. If no active key exists due to a KMS outage or bad rotation, **stop issuing new tokens** and fail rather than falling back to retired K1 for uptime.

### 12.4. Verify newly signed tokens before returning to clients

The issuer can validate/sanity-check signing service output: right `kid` version, allowlisted `alg`, valid `iss/aud/scope/exp`, and JWS created with an authorized private key. Never log full tokens solely for verification metrics.

## 13. Spring Security: public JWKS verification across key versions

With **Spring Boot 3 / Spring Security 6**, a Resource Server can load public keys from issuer JWKS to verify signed JWTs. Basic config:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.com
~~~

The library loads issuer metadata/JWKs as supported by that Spring version. When JWKS publishes K1 and K2 together, the verifier can select keys by `kid` and policy, yet **does not natively understand the AS's internal ACTIVE/RETIRED states**.

### 13.1. Enforcing algorithm, issuer, and audience

Java example:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

final class OrdersAudienceValidator
        implements OAuth2TokenValidator<Jwt> {
    private static final String EXPECTED =
        "https://api.example.com/orders";

    @Override
    public OAuth2TokenValidatorResult validate(Jwt jwt) {
        List<String> audience = jwt.getAudience();
        if (audience != null && audience.contains(EXPECTED)) {
            return OAuth2TokenValidatorResult.success();
        }
        return OAuth2TokenValidatorResult.failure(
            new OAuth2Error("invalid_token",
                "Wrong access-token audience", null));
    }
}

@Configuration
public class OrdersJwtDecoderConfiguration {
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

**Important:** In this config, **K1/K2 can coexist in the trusted JWKS** and the decoder verifies signatures per key matching/policy. Yet Spring Security **does not automatically learn** that K1 retired in the AS UI unless the public JWKS/trust config updates.

**When configuring a custom decoder**, still enforce token type/profile `at+jwt` (if using RFC 9068), scope, principal, tenant, ownership, max token lifetime, and revocation per contract. Never assume a passing signature completes authorization.

### 13.2. API authorization is a separate layer

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersApiSecurity {
    @Bean
    SecurityFilterChain apiFilterChain(HttpSecurity http)
            throws Exception {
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

This code is a **route security template**. It does not check tenants, row-level ownership, object permissions, or session revocation. A K1-retired JWT with matching audience/scope and unexpired lifetime **may still be accepted** under overlap policy.

### 13.3. Never choose `jwk-set-uri` from a token header

Wrong:

~~~java
// Wrong idea: picking a JWKS URL supplied by an attacker in the JWT.
String jwksUri = untrustedJwtHeader.get("jku");
createDecoder(jwksUri).decode(rawToken);
~~~

Right: RS uses **trusted issuer/JWKS configuration**. `kid` only looks up inside the trusted key set; it never has permission to “expand” key sources or break algorithm allowlists.

### 13.4. Retired keys and library caches

Some JWT verifiers refresh JWKS on unknown `kid`, some refresh solely on TTL, and some cache data longer. **Do not assume identical cache behavior across all library versions.** Test:

- New `kid=K2` tokens right after cutover;
- Old `kid=K1` tokens prior to `exp`;
- `kid=K1` tokens after trust withdrawal;
- JWKS unavailable;
- K1/K2 sharing a `kid` due to misconfiguration;
- Thousands of random `kid` tokens causing refresh storms.

### 13.5. Emergency key revocation requires changing trust state

If K1 is compromised, changing `signingActiveKid=K2` at the AS does not make Spring RS reject K1 immediately. You need force-refresh/clearing trust caches, a custom key-distrust gate, a new security config version, or central validation meeting SLAs; **sensitive routes may have to fail closed** until key updates are confirmed.

## 14. Key registry and operational data

An internal registry schema can track status, key purpose, and timestamps. **PostgreSQL** example:

~~~sql
CREATE TABLE signing_key_versions (
    issuer_id          TEXT NOT NULL,
    purpose            TEXT NOT NULL,
    kid                TEXT NOT NULL,
    algorithm          TEXT NOT NULL,
    kms_key_reference  TEXT NOT NULL,
    state              TEXT NOT NULL CHECK (
        state IN (
            'STAGED', 'PREPUBLISHED',
            'ACTIVE', 'RETIRED',
            'DISABLED', 'DESTROYED'
        )
    ),
    sign_from          TIMESTAMPTZ NOT NULL,
    stop_signing_at    TIMESTAMPTZ NOT NULL,
    verify_until       TIMESTAMPTZ NOT NULL,
    compromised        BOOLEAN NOT NULL DEFAULT FALSE,
    state_version      BIGINT NOT NULL DEFAULT 0,
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (issuer_id, purpose, kid),
    CHECK (stop_signing_at > sign_from),
    CHECK (verify_until >= stop_signing_at)
);

-- Only one ACTIVE key per issuer/purpose
-- in a "single active signing key" policy model.
CREATE UNIQUE INDEX uniq_active_key_per_issuer_purpose
ON signing_key_versions (issuer_id, purpose)
WHERE state = 'ACTIVE';
~~~

**This is an illustrative schema, not an RFC standard.** It stores zero private key bytes in the database, holding only the **KMS key reference**. Organizations may need a different design if intentionally supporting multiple active signing keys per partition/tenant; in that case, adjust unique indexes and selection policies accordingly.

### 14.1. Never store private keys in the shared registry

The registry should hold metadata, never a `private_key` column containing PEM private keys. Secret material must be protected by HSM/KMS or a strong secret manager with audits and separated permissions:

~~~text
Token issuer workload:
  permission: SIGN using active key reference
  no permission: EXPORT private key, DESTROY key

Resource server workload:
  permission: READ trusted public JWKS, VERIFY
  no permission: SIGN using issuer private key

Security operations:
  permission: APPROVE rotation/distrust, audit changes
  no permission: directly read private key plaintext
~~~

### 14.2. State transitions require transactions and revisions

Cutover K1→K2 should never look like:

~~~text
Update K2 ACTIVE on node A;
wait;
Update K1 RETIRED on node B;
~~~

This creates windows with **two active keys** or zero active keys. Use authoritative transactions/config revisions with proper consistency, signer-side validation, and atomic deployment semantics; when changing KMS policies separately, coordinate so **K1 tokens are never issued outside the window**.

### 14.3. Sufficient audit to answer “when was the last token signed by K1?”

A raw-token-free audit record:

~~~text
event=token_issued
issuer_alias=internal-auth
token_type=access_token
signing_kid=issuer-sign-1
issued_at=<secure-server-clock>
expiration_at=<token-exp>
signer_instance=as-node-a
correlation_id=<non-secret-id>
~~~

When retiring K1, rely on actual issuance data to confirm `T_stop` and `L_max`. **Never blindly trust the timestamp an operator clicked “Retire” if signing workers were out of sync.**

### 14.4. Govern state changes with least privilege

An arbitrary developer must never be able to flip a compromised key from `DISABLED` → `ACTIVE`. Enforce RBAC, change approvals/dual control where appropriate, immutable audits, incident tracking, and rollback procedures **that never resurrect a distrusted key**.

## 15. Race conditions in key rotation

Every stage of rotation can encounter races:

| Race | Example | Consequence | Prevention |
|---|---|---|---|
| **Key published late** | K2 ACTIVE before RS sees public K2 | K2 JWTs get 401 | Pre-publish/prefetch |
| **Stale signing** | AS node C keeps signing K1 post-cutover | Old-token horizon stretches | Signer-side revision/metrics |
| **Key removed early** | JWKS drops K1 while K1 tokens unexpired | Valid K1 JWTs get 401 | Sufficient overlap |
| **JWKS cache stale** | RS caches K1 after key compromise | Forged tokens may verify | Emergency distrust/forced update |
| **Reused `kid`** | K1 and K2 share an ID | Wrong public key selected | Versioned unique `kid` |
| **Issuer mismatch** | RS picks Issuer B's K2 | Cross-issuer trust bug | Issuer/kid namespacing |
| **Clock skew** | RS allows excessive leeway | Tokens accepted past SLA | Clock sync/bounded skew |
| **Backup restore** | AS reverts to K1 active config | Re-signs with retired/compromised key | Monotonic revision, KMS gate |
| **Blue-green deploy** | Old and new clusters hold different active keys | Hard to audit and mismatches | Deployment choreography |
| **Out-of-order events** | RETIRED event arrives before older ACTIVE event | Key unexpectedly reactivated | Versioned transitions/rollback defense |

### 15.1. Monotonic versions for key policies

A control-plane event:

~~~json
{
  "issuer": "https://auth.example.com",
  "purpose": "JWS_SIGNING",
  "kid": "issuer-sign-1",
  "state": "RETIRED",
  "version": 42,
  "effective_at": "2026-11-23T10:00:00Z"
}
~~~

Nodes apply only **newer** policy versions from authenticated sources. If event `version=41, state=ACTIVE` arrives after version 42, **K1 must never resurrect**. On compromise, use an **irreversible emergency distrust flag** until a security authority approves separate remediation.

### 15.2. Transactional outbox for trust updates

If the authoritative DB marks K1 disabled yet the message broker drops the event due to a process crash, RSs retain stale trust state. A **transactional outbox** and idempotent consumers reduce lost updates. Still, for emergency distrust, enforce a policy to **fail closed when consumers cannot prove they reached the required version**.

### 15.3. Never roll back unconditionally

Suppose K2 has already issued new JWTs and an operator rolls the app back to the K1 build. If K1 was properly retired, rollback **must not automatically restore K1 signing rights**. Code rollback and **security-state** rollback are distinct; the security authority keeps policies monotonic and the signer must fail if the current key is disallowed.

## 16. Active/retired keys across OIDC, OAuth, and token classes

Not only **JWT access tokens** need key lifecycle distinction:

| Subject | Key/Role | Retirement Considerations |
|---|---|---|
| **JWT access token** | AS signing key, RS verifies | Max AT TTL, audience/scope, key trust overlap |
| **OIDC ID token** | OP signing key, OIDC client verifies | ID token profile/lifetime, client `aud`, `nonce` |
| **JWT client assertion** | Client signing key, AS verifies | Client key registration and assertion expiry/replay |
| **DPoP proof JWT** | Client DPoP private key, AS/RS verifies | Sender key binding, proof replay window, token confirmation |
| **JWE token** | Recipient encryption/decryption key | Unexpired encrypted tokens needing decrypt, recipient key rotation |
| **Refresh token** | Opaque or JWT per AS | Family/rotation/revocation and token storage, do not assume JWS key |
| **mTLS-bound access token** | Client cert/key + AS signing key | Certificate binding/rotation independent of JWT signing key |
| **Opaque AT + introspection** | RS may have no public JWS verification key | AS introspection state and caller auth; internal key lifecycle differs |

### 16.1. OIDC clients must handle OP key rollover

Clients verify ID tokens from the OP via public JWKS. When the OP rotates signing keys, clients need the new key before the OP signs with it, while still verifying old ID tokens within the profile window. **OIDC `nonce` must still be checked** per transaction; knowing a new key does not replace issuer/client audience/nonce verification.

### 16.2. JWT client assertion keys belong to a separate trust domain

In `private_key_jwt`, an OAuth client signs assertions with the **client's private key**, and the AS verifies with the **client's registered public key**. When client key Kc1 retires:

- The client stops signing new assertions with Kc1.
- The AS may continue verifying unexpired assertions signed by Kc1 per contract.
- `iss`, `sub`, `aud`, `exp`, algorithm, and replay checks remain mandatory.

**Never mix Kc1 with the AS signing key issuing access tokens**, even though both create JWSs.

### 16.3. DPoP key rotation also binds access tokens

DPoP-bound access tokens carry `cnf.jkt` pointing to the DPoP key thumbprint. If a client switches to a new key while the old access token stays bound to the old key, proofs signed by the new key **are not automatically valid** for the old token. Apply proper token issuance/rotation policy. Never apply “retired issuer signing public key” rules to treat old/new DPoP client keys as interchangeable.

### 16.4. Key retirement does not replace token/grant revocation

A JWT signed by active K2 can be revoked on user logout or privilege removal. A JWT signed by retired K1 may still be unrevoked. **Token validity = signature/key trust + claims/time/audience + revocation/business policy**, not key state alone.

## 17. Operational contract for retirement timing

A vague instruction:

> “Swap the key on the 1st, delete the old key immediately.”

is insufficient for safe execution. Specify explicitly:

~~~text
Issuer: https://auth.example.com
Token profiles: access_token(at+jwt), id_token
Key purpose: JWS_SIGNING
Algorithm: RS256
New key K2 public prepublish at: <UTC time>
Earliest K2 signing activation: <UTC time>
Last K1 signing permitted at: <UTC time>
Max lifetime of all K1-signed profiles: <duration>
RS clock skew maximum: <duration>
JWKS max-age and refresh strategy: <policy>
Normal K1 trust removal no earlier than: <UTC time>
Emergency K1 distrust path: <runbook>
Actual per-node uptake proof: <metrics/check>
~~~

### 17.1. Minimum commitments required

- **No new tokens signed by retired K1** after cutover.
- **No premature rejection of valid K1 tokens** during normal rotation.
- **No acceptance of K1 tokens after trust removal** when policy requires, even with stale RS caches.
- **No acceptance of compromised keys** merely because token `exp` is unexpired.
- **No bypassing issuer/audience/scope** during key rotation or JWKS outages.

### 17.2. Metrics needed as proof

Useful indicators:

~~~text
issuer_signing_kid_active{issuer_alias="auth-A"} = K2
tokens_issued_by_kid_total{kid_alias="K1"}
tokens_issued_by_kid_total{kid_alias="K2"}
rs_unknown_kid_errors_total
rs_invalid_signature_errors_total
jwks_cache_age_seconds
jwks_refresh_failures_total
key_trust_policy_version
rs_key_distrust_ack_count
retired_key_verify_success_count
requests_with_unexpected_retired_kid_total
~~~

**Never put raw JWTs, secrets, private JWKs, user PII, or arbitrary attacker-set `kid`s into metric labels.** `kid` is an attacker-controllable string in the JWT header; metrics must normalize to **known key aliases** or an `unknown` bucket to prevent cardinality attacks.

## 18. Practical scenarios

**Scenario A — AS switches to K2 without publishing K2.**

10:00 AS issues JWT with `kid=K2`; Orders RS JWKS cache has only K1.

**Analysis:** The K2 JWT may be valid, yet the RS has no trusted key to verify it. This is a **prepublication/key distribution** bug. Never disable verification; pre-publish K2, refresh trusted JWKS, and synchronize cutover.

**Scenario B — Operator deletes K1 from JWKS immediately upon retiring.**

A K1-signed JWT from 09:59 has `exp=10:14`; RS refreshes JWKS at 10:02 and sees only K2.

**Analysis:** Normal rotation broke valid tokens. Retain the retired verification key until the deadline calculated from **last K1 issuance + max lifetime + clock policy**.

**Scenario C — Cannot refresh K2 due to JWKS outage.**

RS receives a new K2 JWT without possessing public key K2.

**Analysis:** Fail closed on the unverified token; distinguish an availability incident from a true `invalid_token`, never permitting a signed token without a trusted public key. Use prefetch, bounded retry/backoff, and monitoring instead of fallback bypasses.

**Scenario D — One AS node keeps signing with K1.**

AS A/B switched to K2; AS C on an older deploy kept signing K1 for 10 more minutes.

**Analysis:** Actual `T_stop` occurred later than planned; the old-token horizon lengthened. Enforce signer-side active policy, inspect all nodes, and audit issuance by `kid`. Never falsify token `exp` to mask the issue.

**Scenario E — K1 retired, K1 token still within `exp`.**

Orders RS verifies valid K1 signature, `aud=orders-api`, valid scope.

**Analysis:** Under normal overlap policy, the token **may** continue being accepted until `exp`, unless the grant/token was revoked or K1 was compromised. Retired does not automatically mean invalid.

**Scenario F — K1 compromised after retirement.**

An attacker extracts private K1 from a backup and signs a new JWT with `iat` backdated before the retirement timestamp.

**Analysis:** Checking that `iat` falls inside the signing window does not prove the real AS issued the JWT. You must **emergency distrust K1**, update RS caches/trust policies, and handle issued tokens.

**Scenario G — Public K1 appears on the Internet.**

An auditor reports “our public RSA key in JWKS leaked”.

**Analysis:** Public keys are designed for distribution. Verify whether there was a **private key leak**, JWKS integrity compromise, or algorithm/key confusion rather than treating fetching a public JWK as an incident by itself.

**Scenario H — Shared HS256 secret copied to 20 microservices.**

The AS stopped signing with secret K1, yet RSs keep K1 to verify old tokens.

**Analysis:** Every RS holding K1 can create valid MACs. Retired verify-only here is an **organizational policy**, not a cryptographic boundary of a shared secret. Consider moving to asymmetric JWS or narrowing shared-secret scope.

**Scenario I — Old encrypted JWTs fail to decrypt after rotation.**

The RS deletes private JWE decryption key E1 as soon as the issuer starts encrypting with E2.

**Analysis:** Unexpired old JWTs/JWEs still use E1; private E1 must be kept for a **decrypt-only window** or tokens re-issued by design. Different from JWS public verification keys.

**Scenario J — Old KEK destroyed, old backups cannot open.**

KMS deletes K1 used to wrap database backup encryption keys before rewrapping backup DEKs.

**Analysis:** Key retirement at rest must account for **data retention/rewrap/re-encryption**, never using access token lifetimes to schedule key deletion.

**Scenario K — JWT validly signed by K2 with `aud=payments-api`.**

Orders RS trusts K2 and signature passes.

**Analysis:** Still reject; **key trust does not grant resource access**. Check `aud`, `scope`, token purpose, tenant, and business permissions.

**Scenario L — ID token signed by K2 used as API bearer.**

ID token has valid `iss` and signature, yet `aud=oidc-client`.

**Analysis:** Orders RS must reject the wrong **token type/audience**, even after a clean OP key rotation. Never inspect only `kid` and signature.

**Scenario M — K1 JWT revoked prior to expiry.**

User logs out or admin disables account; retired K1 still has its public key in JWKS.

**Analysis:** The RS must enforce **token/grant revocation policy** if blocking before `exp` is required. Retired-key overlap does not override revocation.

**Scenario N — `kid` reused across two RSA keys.**

K1/K2 share `kid=2026`; RS caches hold conflicting public keys.

**Analysis:** Key mismatch and key-trust confusion. Use **distinct key IDs**, never mutate material under a cached key ID, and plan rollovers.

**Scenario O — Attacker injects `jku` into a new JWT.**

JWT has `kid=K3` and `jku=https://attacker.example/jwks`.

**Analysis:** The RS must never fetch arbitrary URLs; select keys only from an allowlisted **trusted issuer JWKS**. Never let rotation become a key-injection/SSRF vector.

**Scenario P — RS caches public K1 after emergency revocation.**

AS removed K1 from JWKS, yet a remote-region RS still trusts K1.

**Analysis:** Measure/propagate emergency distrust state, force refresh, fail closed, or isolate stale RSs. Updating JWKS **does not mean all consumers received it**.

**Scenario Q — Client assertion key Kc1 retired.**

OAuth client just rotated to Kc2; AS still receives an unexpired Kc1 assertion.

**Analysis:** A short verification overlap may be needed per contract, yet disallow the client from **signing new assertions** with Kc1. Still enforce audience, expiry, signature, and `jti` replay checks.

**Scenario R — Client's DPoP key changes.**

Access token is bound to DPoP key D1; client creates a new proof with D2.

**Analysis:** Proof D2 will not match token D1's `cnf.jkt`. Token reissuance/refresh under the new key is needed; this is not issuer K1/K2 rollover.

**Scenario S — Key status in JWT says `ACTIVE`.**

An attacker replays an old JWT containing `key_status=ACTIVE` after the RS distrusted the key.

**Analysis:** Token contents are a snapshot at issuance, never replacing a live trust registry. Never use a claim as authority to re-enable a key.

**Scenario T — Deployment rollback after signing-key compromise.**

An old build containing `activeKid=K1` is redeployed.

**Analysis:** KMS/signing service must reject K1 because security state distrusted it, regardless of app config rollback. Never equate code rollback with key policy rollback.

## 19. Common misconceptions

### 19.1. “Retired means revoked”

**False** in normal rotation. A retired signing key can keep verifying old tokens, whereas a compromised/revoked key requires immediate distrust.

### 19.2. “Switching the active signing key expires old JWTs”

**False.** Token lifetime is governed by claims/profile and RS validation, not the current active signing key.

### 19.3. “If a key is still in JWKS, the AS must still be signing with it”

**False.** JWKS can contain **both active and retired public verification keys** to support overlap.

### 19.4. “Once we stop signing with K1, we can delete K1 right away”

**False** if valid JWTs remain to verify or JWEs remain to decrypt with the old key. Calculate the validity/retention horizon by purpose.

### 19.5. “The JWS public key of a retired key must be kept secret”

**False.** Public verification keys are meant to be public. Only the **private signing key** must be protected and restricted.

### 19.6. “A retired HS256 secret is as safe as an RSA public verification key”

**False.** An HMAC secret permits both creating and verifying MACs. Sharing the secret increases token forgery risk.

### 19.7. “The JWT itself carries `key_status`, so no trust registry is needed”

**False.** Key trust is a **current** decision, never governed by an unverified token or stale claim.

### 19.8. “Refreshing JWKS is enough for key compromise”

**Not always true.** Consumers may cache long, run offline, or lose connectivity; emergency revocation demands trust-propagation/fail-closed guarantees.

### 19.9. “Token `iat` before retirement proves an attacker didn't sign it post-retirement”

**False when private K1 is compromised.** Anyone holding the key can sign a new token with a forged past `iat`.

### 19.10. “One `kid` can be kept forever by swapping the modulus”

**Risky.** JWKS caches and verifiers retain stale mappings, causing mismatches/confusion. Always version key IDs uniquely.

### 19.11. “If `kid` is unknown, skip verification and accept”

**Dangerous.** Unknown keys must lead to bounded trusted refresh or rejection, never failing open.

### 19.12. “The issuer's signing key can also decrypt JWEs”

**Wrong purpose/trust model.** Separate signing keys from recipient decryption keys; never casually reuse one RSA key pair.

### 19.13. “K1 is retired, so K1 tokens skip `exp` checks to avoid disruption”

**False.** Signatures must still pass, and `exp`, `nbf`, audience/scope/revocation are never waived.

### 19.14. “Removing the public key from JWKS deletes the private key from all backups”

**False.** JWKS, KMS/HSM, backups, restore images, and operator snapshots are separate locations needing inventory and destruction policies.

### 19.15. “One key policy fits all tenants/issuers”

**Risky.** Keys/trust domains and token types can differ; never merge all `kid`s into a single issuer-blind list.

## 20. Rotation and retired key test suite

| Test Case | Expected |
|---|---|
| K2 PREPUBLISHED in trusted JWKS, not yet active | RS loads K2; AS still signs new tokens with K1 |
| AS activates K2 after prepublication | New JWTs carry `kid=K2` and valid signature |
| K1 transitions to RETIRED | AS stops signing new JWTs with K1 |
| K1 retired, K1 JWT unexpired | RS still verifies per normal overlap |
| K1 retired, K1 JWT past `exp` | RS rejects |
| K1 retired, K1 JWT wrong `aud` | RS rejects |
| K1 retired, K1 JWT revoked | RS rejects per revocation policy |
| K1 retired yet stale AS node still signs K1 | Signer-side policy/test detects it |
| K1 retired and K2 active, no active key during KMS error | Issuer halts issuance, never falls back to K1 |
| Two keys simultaneously ACTIVE under single-active policy | Registry/issuer rejects state |
| JWKS lacks K2 during AS cutover | Pre-deployment test fails, rollout blocked |
| RS holds only cached K1, receives K2 token | Bounded trusted JWKS refresh; no bypass |
| RS receives JWT with random `kid` | Never fetches untrusted URL, rate-limits refresh |
| JWT carries attacker `jku` | Never loads arbitrary JWKS |
| JWT `alg=none` | Rejected |
| JWT header flips RS256 to HS256 | Rejects alg/key confusion |
| Colliding JWT `kid` across issuers | Never picks key from wrong trust domain |
| K2 reuses K1's `kid` with different key bytes | Rotation validation fails |
| JWT `iat` after K1 stop-signing | Rejected per issuer/key-window policy if enforced |
| K1 private compromised, attacker JWT has backdated `iat` | Emergency distrust blocks key acceptance |
| K1 compromised yet RS caches public K1 | Stale RS updated/isolated or fails closed |
| K1 only retired normally, no compromise | Does not break valid unexpired old tokens |
| Client assertion Kc1 unexpired and un-reused | Verified per allowed client-key window |
| Newly issued client assertion Kc1 post-retirement | Issuer/client policy rejects |
| Old OP-signed K1 ID token still in validity window | OIDC client verifies issuer/audience/nonce completely |
| JWE encrypted with public E1 prior to cutover | RS keeps private E1 to decrypt until expiry |
| New JWE encrypted with retired public E1 | Encryptor rejects per policy |
| Decryption key E1 deleted while old ciphertext needed | Lifecycle test fails |
| Old KEK destroyed before rewrapping backups | Retention/recovery test fails |
| Retired HMAC secret still held at multiple RSs | Security review flags MAC forgery capability |
| Issuer K1/K2 signer clock skewed | Never issues outside allowed window |
| JWT expiry leeway inflated excessively | Policy/test catches extended acceptance window |
| JWKS outage while RS already holds trusted K1/K2 | Operates strictly within bounded cache policy |
| JWKS outage while RS does not yet know K2 | Fails closed, never skips signatures |
| Cutover under network partition | Stale nodes do not violate required trust policy |
| App config rollback tries re-enabling compromised K1 | KMS/signer-side gate rejects |
| Disable key event arrives before older active event | Monotonic version prevents re-enabling |
| Public signing key K1 fetched from JWKS | Normal, not flagged as private key leak |
| Public JWKS contains private RSA parameters | Security test fails |
| API receives ID token as access token | Rejects purpose/audience |
| Right scope, yet order belongs to another tenant | Object authorization denies |
| User disabled while K2 JWT unexpired | Revocation/account-state policy enforced per SLA |
| Logs contain raw access token/private key/secret | Security test fails |

### 20.1. Unit tests layer

Verify key state transitions, `signFrom`, `stopSigningAt`, `verifyUntil`, `compromised`, duplicate active keys, issuer/algorithm namespacing, and fail-closed key selection.

### 20.2. AS integration tests layer

Sign tokens before/after cutover, check actual `kid`, KMS/HSM permissions, stale signer nodes, issuance concurrency, max token lifetime, replay/rollback policies, and auditing.

### 20.3. RS integration tests layer

Load public K1/K2 via trusted JWKS, test old/new JWT validity, issuer/audience/type/time/scope, unknown `kid`, invalid signatures, refresh/caching/outages.

### 20.4. Multi-region/chaos tests

Simulate stale CDN JWKS, network partitions, KMS failover, partial rollouts, cached deleted keys, active-key rollbacks, event backlogs, emergency distrust, and stale RSs. Measure when **APIs actually reject the compromised key**, not just when the publisher swapped JSON.

### 20.5. Security incident drill

Use **test keys/issuers in an isolated environment**, never production private keys. Simulate compromised K1 and verify K1 is blocked across all RSs, K2 continues working, metrics/alerts fire properly, and no signature-skipping fallbacks exist.

## 21. Runbook: normal key rotation and emergency distrust

### 21.1. Runbook A — Planned rotation

~~~text
PREPARE
  [ ] Inventory token types/issuers/consumers using K1
  [ ] Measure max token TTL, exp, skew, cache TTL, and retention
  [ ] Generate K2 in KMS/HSM; assign new kid and compliant policy
  [ ] Register K2 with issuer signing service

PREPUBLISH
  [ ] Publish public K2 to trusted JWKS
  [ ] Confirm CDN/RS caches/tenants/regions see K2
  [ ] Canary-verify K2 without logging raw JWTs

CUTOVER
  [ ] Atomically/control-plane switch active signing K1 -> K2
  [ ] Forbid K1 signing in signer/KMS policy
  [ ] Audit all issuer nodes sign only K2
  [ ] Keep public K1 + K2 in verification window

OVERLAP
  [ ] Old K1 JWTs still verify if exp/aud/scope valid
  [ ] New K2 JWTs verify normally
  [ ] Monitor unknown kid, signature errors, expired tokens
  [ ] Confirm zero K1 signing after cutover

SUNSET
  [ ] Confirm old-token validity horizon ended
  [ ] Remove K1 from JWKS/trust bundles per policy
  [ ] Confirm consumers received trust update
  [ ] Archive/destroy private material per policy
  [ ] Save rotation audit and verify recovery
~~~

### 21.2. Runbook B — Private signing key compromised

~~~text
DETECT
  [ ] Classify incident: private signing key vs public JWK?
  [ ] Identify affected issuers, kids, token classes, RSs
  [ ] Stop further use of compromised signing key

CONTAIN
  [ ] Activate clean K2/K3 and new signing service policy
  [ ] Force-distrust K1 at RSs; do not wait for normal expiry
  [ ] Require trust-policy version proof across every node
  [ ] Stale/offline RSs fail closed or are isolated as needed

RECOVER
  [ ] Revoke/invalidate K1 tokens per architectural capability
  [ ] Reissue legitimate tokens through secure trust chain
  [ ] Assess forged JWTs / abused privileges / accessed data
  [ ] Rotate associated credentials/keys as needed

VERIFY
  [ ] Test tokens signed with K1 are rejected by RSs
  [ ] New K2-signed tokens validate per policy
  [ ] No fallback to unverified JWTs/old HMAC secrets
  [ ] Review logs, backups, KMS policies, and access history
~~~

**Accurate claims:** completing **`disable K1` in KMS** does not prove all RSs distrusted public K1. Each RS has its own trust cache; an **end-to-end test** is required.

### 21.3. Who approves and owns accountability?

A minimum matrix:

| Role | Responsibilities |
|---|---|
| **Security / Key custodians** | Threat model, key protection, approval/distrust, audit |
| **AS owner** | Signer policy, issuance, JWKS publication, token lifetime |
| **RS/API owners** | Verification/trust refresh, audience/scope authorization |
| **SRE/Operations** | Multi-region rollout, outages, alarms, cache/secret rotation |
| **Product/Support** | Logout/relogin UX and client-impact communications |

Depending on the organization, operators may wear multiple hats, yet **permissions to alter key state** must never go unchecked.

## 22. Production checklist

1. **Define exact purposes:** signing vs. verify, encrypt vs. decrypt, HMAC vs. asymmetric, JWKS key vs. KMS key.
2. **Clear lifecycle:** staged/prepublished/active/retired/disabled/destroyed with controlled transitions.
3. **Never publish private keys:** public JWKS contains only public verification material; KMS/HSM governs private keys.
4. **Versioned, namespaced `kid`s:** never reuse for different key bytes; bind to issuer/token purpose.
5. **Algorithm allowlist:** RS blocks `alg=none`, HS/RS confusion, and wrong key types.
6. **Pre-publish new keys:** K2 must reach trusted consumers before the AS begins signing.
7. **Controlled signing switch:** issuer nodes use the exact active key; signer/KMS never fall back to retired K1.
8. **Retired = verify-only in normal rotation:** never drop old public keys prematurely while JWTs stay unexpired.
9. **Max token horizon:** compute from last issuance, all token profiles, `exp`, skew, and approved margins.
10. **Do not extend JWT lifetime via JWKS cache:** verification always checks token expiry and policy.
11. **Key status never comes from JWT claims:** use an authoritative key registry/trust policy, never self-declared status.
12. **Trusted JWKS source:** allowlisted HTTPS issuer metadata, SSRF/unverified `jku` defense, proper cache/ETag.
13. **Safe unknown `kid` handling:** bounded refresh then reject, never fail open or brute-force all keys.
14. **Independent emergency distrust:** when a private key is compromised, force-remove trust without waiting for normal overlap.
15. **Consistent trust updates:** monotonic revisions, RS ACKs/health, stale-node fail-closed policy.
16. **Proper HMAC shared-secret risk handling:** verifiers hold signing power; narrow trust domains or move to asymmetric keys.
17. **Separate JWE lifecycle:** encrypt new with E2, decrypt old with E1; keep private keys secure until no longer needed.
18. **Data-matched at-rest KEK retention:** rewrap/re-encrypt before destruction, test backup restores.
19. **Proper OIDC ID token client verification:** issuer/audience/expiry/nonce and key rollover.
20. **Separate JWT client assertions:** client key lifecycle and `jti` replay distinct from issuer signing keys.
21. **DPoP/mTLS sender binding:** client key/certificate rotation does not automatically rebind old access tokens.
22. **RS always authorizes:** issuer, audience, token type, expiry, scope, tenant, ownership, and revocation.
23. **Never use key rotation for logout:** refresh token family/grant revocation is a separate lifecycle.
24. **Safe observability:** known-kid aliases, rotation events, trust versions, zero raw tokens/secrets/private JWKs.
25. **Test concurrency/rollbacks:** multi-issuer nodes, JWKS caches, key reactivation, KMS availability.
26. **Maintain incident runbooks:** compromised signing key, decryption key, HMAC secret, and JWKS endpoint takeover.
27. **End-to-end tests:** unexpired old K1 tokens, new K2 tokens, compromised K1, and stale RSs all produce expected outcomes.
28. **Do not overclaim:** “K1 retired” does not mean all K1-signed JWTs are revoked or immediately rejected by RSs.

## 23. Self-check questions

**Question 1.** When K1 is RETIRED and K2 is ACTIVE, should an unexpired K1 JWT be accepted by an RS?

**Answer:** In **normal** rotation, possibly **yes**, if K1 remains within its trusted verification window and the token passes all JWT/authorization/revocation checks. If K1 was compromised or distrusted, reject.

**Question 2.** Why publish K2 before the AS begins signing with it?

**Answer:** RSs can cache JWKS. Without knowing K2, the RS has no trusted key to verify new JWTs. Pre-publishing prevents `unknown_kid` errors and cutover outages.

**Question 3.** AS stops signing K1 at 10:00, max access token TTL is 15 minutes, leeway is 60 seconds. Can K1 be removed from JWKS right at 10:00?

**Answer:** Usually **no** in normal rotation; K1 JWTs issued right before 10:00 remain valid until ~10:16 under these assumptions. Account for other token profiles, actual last issuance, and distribution/operational margins.

**Question 4.** K1's private key leaked, yet a JWT carries `iat` prior to retirement. Can that token be trusted?

**Answer:** Not based on `iat` alone. Attackers holding the private key can sign new JWTs with a backdated `iat`. You need emergency distrust/issued-token evidence or appropriate authoritative state.

**Question 5.** Does `use=sig` in a public JWK prove the key is currently ACTIVE?

**Answer:** No. It describes the **signature** purpose, not lifecycle status. Retired public keys can still be published to verify old JWSs.

**Question 6.** With HS256, does the Resource Server hold a “public verification key” akin to RS256?

**Answer:** No. HS256 relies on a **shared secret**, so any verifier holding the secret can also create MACs. When the secret leaks at an RS, there is no “public part” you can safely leave trusted.

**Question 7.** Why must rotating a JWE recipient encryption key retain the old private decryption key?

**Answer:** Older JWEs were encrypted for key E1; without private E1 and absent reissuance/re-encryption, the recipient cannot decrypt unexpired older ciphertexts.

**Question 8.** JWKS dropped K1 from its response while RS still caches K1. Is K1 immediately invalidated at the RS?

**Answer:** Not necessarily. The RS may not have refreshed and may keep verifying K1 tokens. Emergency distrust requires cache invalidation, trust-update propagation, and handling stale nodes per SLA.

**Question 9.** A K2-signed token passes signature verification yet carries `aud=payments-api` when sent to Orders API?

**Answer:** Orders must reject. A valid signing key does not replace **audience/scope/tenant and object-level authorization**.

**Question 10.** An admin revokes a refresh token, yet the RS still accepts an already-issued K2 JWT. Does key rotation fix that?

**Answer:** Not automatically. You need access-token revocation/denylist/introspection or to wait for `exp`; revoking the refresh token cuts off minting new tokens per AS policy.

## 24. References

- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS, `kid`, `use`, `key_ops`, and key representation.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signing, protected headers, algorithms, and signature verification.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): recipient decryption keys, encrypted content, and key management.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JWS/JWE algorithm identifiers, key types, and crypto parameters.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `iss`, `aud`, `iat`, `nbf`, `exp`, `jti`.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm/key trust, cross-JWT confusion, and issuer validation.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): token type, issuer/audience, algorithms, and claims validation.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): issuer metadata and discovery of endpoints/JWKS.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, access/refresh-token lifecycle.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token/grant revocation distinct from signing-key retirement.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): online token-state checks and caller authentication.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth threat model, token theft/replay, key/token best practices.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): JWT client assertions and public-key client authentication.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens and DPoP key binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound access tokens and mTLS client identity.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token signing/verification, issuer/audience/nonce, and OIDC clients.
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): cryptographic key lifecycle, cryptoperiods, key protection, and compromise.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWKS-backed JWT validation/decoding.
- [OWASP JSON Web Token for Java Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html): token signing, validation, storage, and operational security.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): key storage, rotation, algorithms, and protection.

**Remember:** An **active key** is the key authorized to perform **new** operations for its purpose, such as the AS signing new JWT access tokens. A **retired signing key** typically **stops signing new tokens while remaining available to RSs for verifying older JWTs** during a window defined by *last issuance + max token lifetime + clock/operational margins*. To transition keys safely, **pre-publish the new public key, coordinate all signer/RS nodes, retain the old public key long enough, and then withdraw trust per policy**. If a **private key is compromised**, never wait out overlap: trigger **emergency distrust and verify every RS updated its trust state**. Whether a token is signed with an active or retired key, Resource Servers must still enforce **signature/issuer/audience/token type/expiry/scope, revocation, tenant, and resource permissions**.
