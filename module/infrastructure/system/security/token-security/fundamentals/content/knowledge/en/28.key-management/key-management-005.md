# JWKS and public key distribution

A **Resource Server** receives a JWT access token issued by an Authorization Server. The JWT carries an `RS256` signature, yet the Resource Server does not hold the Authorization Server's private key. So how can the API verify the signature **without sharing the secret signing key** across dozens of services?

The answer is **public key distribution**: the Authorization Server keeps the **private signing key** inside its security boundary and publishes **public verification keys** via a trusted source, typically a **JSON Web Key Set (JWKS)**. The Resource Server retrieves the public key, identifies the exact key permitted to verify the signature, and then validates **issuer, audience, expiration, token type, scope, and resource permissions**.

However, “having a JWKS” does not mean “any JWT whose signature matches some public key should be accepted”. If a Resource Server fetches keys from a URL declared by the token itself, picks the wrong issuer's key, or trusts any `kid`/algorithm chosen by an attacker, public key distribution can become a **trust-boundary bypass**.

**Core principle:** **public keys can be distributed widely; trust in a public key must come from configured trusted issuer/Authorization Server settings, permitted algorithms, and key lifecycle policy.** JWKS is a **format and distribution mechanism for keys**, not standalone proof of which issuer owns a key or whether a token carries sufficient authorization.

This lesson belongs to the **Key management** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It connects key management to trust models and lifecycles of JWTs, opaque tokens, access tokens, refresh tokens, OAuth 2.0/OIDC, claim issuance and validation, scope/audience, storage, revocation, and preventing stolen-token replay.

After this lesson, you will be able to read a JWKS, configure the trust chain from issuer to public key, implement proper JWT verification, design caching and key rotation, distinguish token revocation from revoking key trust, and test multi-issuer, unknown `kid`, network outage, wrong algorithm, and compromised signing key scenarios.

## 1. The public key distribution problem

With asymmetric digital signatures, the Authorization Server holds a **key pair**:

- **Private signing key:** used only by authorized signers; must be protected in an appropriate KMS/HSM/secret store.
- **Public verification key:** received by Resource Servers and authorized verifiers to check signatures; does not enable minting new signatures on the issuer's behalf.

~~~mermaid
flowchart LR
    AS["Authorization Server\nprivate signing key"] -->|Sign JWS| JWT["JWT access token"]
    AS -->|Publish public keys| JWKS["Trusted JWKS endpoint"]
    JWT -->|Bearer token| RS["Resource Server"]
    JWKS -->|HTTPS + cache, right issuer| RS
    RS --> V{"Verify signature + claims"}
    V -->|Pass| A["Policy/scope/resource checks"]
    V -->|Fail| D["Reject"]
~~~

| Component | Distributed to Resource Servers? | Reason |
|---|---|---|
| **RSA/EC/OKP public key** for JWS verification | **Yes**, via trusted JWKS/config | Used to verify signatures, cannot sign tokens |
| **Private signing key** | **No** | Exposing the key allows others to forge tokens |
| **Symmetric HMAC secret** for HS256 | **Never publish** via public JWKS | Anyone knowing the secret can create valid MACs |
| **Signed JWT** | Sent to client/RS per flow | It is a credential, not a public key |
| **Opaque access token** | Not distributed as a public key | RS typically needs introspection/state source |
| **Refresh token** | **No** | Sensitive credential used at the token endpoint |

Public keys can appear in certificates or JWKS without being secrets. Yet **choosing the right public key to trust** is the decisive step. An attacker can generate their own key pair and publish their public key too: the Resource Server **must not trust that key** merely because it loaded over HTTPS.

## 2. How do JWK, JWKS, JWS, and JWT differ?

| Concept | Role | Relevant Standard |
|---|---|---|
| **JWK — JSON Web Key** | JSON format representing a key and its metadata | RFC 7517 |
| **JWKS — JSON Web Key Set** | JSON object containing a `keys` array of JWKs | RFC 7517 |
| **JWS — JSON Web Signature** | Mechanism for signing/MACing and verifying content integrity | RFC 7515 |
| **JWA — JSON Web Algorithms** | Algorithm identifiers and key representations | RFC 7518 |
| **JWT — JSON Web Token** | Claim structure protectable by JWS/JWE per profile | RFC 7519 |
| **JWE — JSON Web Encryption** | Mechanism for encrypting content | RFC 7516 |
| **OIDC Discovery/AS metadata** | How to resolve issuer, endpoints, and `jwks_uri` via trusted config | OIDC Discovery / RFC 8414 |

**A JWKS is not a list of JWTs**, nor is it a token introspection endpoint. It is a **set of keys**. A JWT can include a JOSE header with `kid` to hint at selecting a key from this set.

### Example JWKS carrying two public keys

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "sig-2026-11",
      "use": "sig",
      "alg": "RS256",
      "n": "<base64url-rsa-modulus>",
      "e": "AQAB"
    },
    {
      "kty": "EC",
      "kid": "sig-ec-02",
      "use": "sig",
      "alg": "ES256",
      "crv": "P-256",
      "x": "<base64url-x-coordinate>",
      "y": "<base64url-y-coordinate>"
    }
  ]
}
~~~

Values in angle brackets are **illustrative placeholders** and do not form valid JWKs for real verification. A real JWKS contains properly encoded key material matching algorithm lengths and parameters.

### Why are there multiple keys?

The AS may publish **old and new keys** during rotation, or support **multiple algorithms/key types** for distinct token groups. This **does not mean every public key in the JWKS may verify every JWT**. The RS must filter by **issuer, algorithm/key type, purpose, token profile, and `kid`** before choosing a key.

## 3. Structure of a JWK: what does each field mean?

| Field | Meaning | Notes |
|---|---|---|
| `kty` | Key type: `RSA`, `EC`, `OKP`, `oct` | Public JWKS must never expose symmetric `oct` keys |
| `kid` | Key ID aiding key selection | Identifier, **not proof of a trusted key** |
| `use` | Usage: typically `sig` (signing) or `enc` (encryption) | Do not use an encryption key to verify signatures outside contract |
| `key_ops` | Advertised key operations, e.g., `verify` | If present, must stay consistent with purpose and policy |
| `alg` | Intended algorithm for the key, e.g., `RS256` | **Never let this field override the policy alg allowlist** |
| `n`, `e` | RSA modulus/exponent | Public values, Base64URL per JWK |
| `crv`, `x`, `y` | Elliptic curve and public key coordinates | Must validate curve and key validity |
| `x` with `kty=OKP` | Public key for certain OKP curves | Use only with explicitly supported algorithms/providers |
| `x5c` | X.509 certificate chain represented inside the JWK | **Does not create trust by itself** without checking certificate/profile |
| `x5t`, `x5t#S256` | Certificate thumbprints | Do not replace issuer identity/trust policy validation |
| `d`, `p`, `q` ... | Private key parameters in certain JWK types | **Never publish** in a public signing JWKS |
| `k` with `kty=oct` | Symmetric secret | **Never publish** at a public `jwks_uri` |

**Do not treat every JWK field as mandatory.** Some fields are optional metadata and may be omitted; the verifier must rely on the contract, key standard, algorithm, and issuer policy.

### Example public RSA key

~~~json
{
  "kty": "RSA",
  "kid": "issuer-main-key-03",
  "use": "sig",
  "alg": "RS256",
  "n": "<public-modulus-base64url>",
  "e": "AQAB"
}
~~~

**Never add `d`** (RSA private exponent) or private factors to this response. If a serializer emits an `RSAKey` containing private fields due to using the wrong object/method, the JWKS endpoint will immediately leak the private signing key.

## 4. Distributing public keys is not distributing private keys

Ideally, signing keys are managed by **KMS/HSM**, granting **sign** permission solely to the token-issuing component. The JWKS publishing component exports only **public components** or public certificates. Resource Servers receive **verify** capability, never signing capability.

~~~text
Key generation / custody:
    Trusted KMS / HSM or controlled key manager
        |
        +-- Private key: sign operation (AS only)
        |
        +-- Public key: export/distribute as JWK
                    |
                    +-- HTTPS JWKS endpoint
                    +-- Resource Server key cache
                    +-- Trusted verifier
~~~

### Critical error

~~~json
{
  "keys": [
    {
      "kty": "oct",
      "kid": "hs256-production",
      "alg": "HS256",
      "k": "<symmetric-secret-base64url>"
    }
  ]
}
~~~

This is a **forbidden example** for a **public JWKS**. A JWK can represent a symmetric key in an appropriate protected environment, yet **the secret `k` must never be exposed on a public endpoint**. Anyone knowing the HMAC key can forge valid MAC tags themselves.

For RSA/EC/OKP as well, verify that **private fields** are never serialized, private keys are not exported as PEMs, and secrets are not embedded inside `x5c` or other JSON metadata. **Public JWKS output must use an explicit field allowlist**, rather than blindly serializing an in-memory key object.

## 5. Trust chain: issuer → metadata → jwks_uri → key

When a Resource Server receives a JWT, the authoritative **JWKS URL** must never come from a client-supplied parameter or an unverified JWT. A proper trust model:

~~~mermaid
flowchart TD
    C["RS config: trusted issuer\nhttps://auth.example.org"] --> M["Trusted metadata / discovery"]
    M --> U["jwks_uri\nhttps://auth.example.org/.well-known/jwks.json"]
    U --> T["HTTPS/TLS + host/redirect policy"]
    T --> J["Parse JWKS, validate key structure"]
    J --> K["Select permitted kid/kty/alg/use"]
    K --> S["Verify JWS signature"]
    S --> P["Validate iss, aud, exp, nbf, token type, scope"]
    P --> A["Resource Server authorization"]
~~~

The **trust anchor** is the deployed issuer/AS configuration, not whatever `iss` an attacker writes into a JWT payload.

Illustrative metadata example:

~~~json
{
  "issuer": "https://auth.example.org",
  "authorization_endpoint": "https://auth.example.org/oauth2/authorize",
  "token_endpoint": "https://auth.example.org/oauth2/token",
  "jwks_uri": "https://auth.example.org/.well-known/jwks.json",
  "id_token_signing_alg_values_supported": ["RS256"]
}
~~~

**Note:** `id_token_signing_alg_values_supported` belongs to OIDC provider metadata; do not automatically assume all access tokens use that exact algorithm. For APIs, access-token algorithms/profiles must follow the **AS–RS contract**, such as RFC 9068 where applicable.

Resource Server rules:

1. Accept only **registered issuers**.
2. Follow the right discovery/metadata profile and confirm returned `issuer` matches the expected issuer.
3. Read an approved `jwks_uri` per policy; TLS server authentication must succeed.
4. Prevent the JWKS URL from redirecting to sensitive hosts/IPs/ports via unapproved redirects.
5. Fetch and parse the key set with bounds on response size, key count, key types, and structure.
6. Select trusted keys matching issuer and algorithm.
7. **Only after verifying the signature**, rely on token claims for authorization decisions.

**A JWT carrying the right `iss` inside an unverified payload proves nothing about origin.** It becomes a trusted claim only after signature verification against a key bound to the right issuer, followed by policy issuer checks.

## 6. Two configuration modes: discovery vs. pinned JWKS URL

**Option A — controlled issuer discovery:** the RS is configured with a fixed issuer; the client library fetches metadata, verifies `issuer`, and reads `jwks_uri`. Fits when the AS exposes compliant OIDC/OAuth metadata and the environment allows HTTPS discovery.

**Option B — pinned JWKS URL in config:** the RS has both issuer and `jwks_uri` configured at deployment time; no runtime discovery needed when the contract is fixed. This reduces discovery dependencies, but requires an endpoint update and monitoring workflow.

| Criterion | Issuer discovery | Pinned JWKS URL |
|---|---|---|
| Trust source | Fixed issuer + verified metadata | Deployment-controlled issuer and URL |
| Changing JWKS URL | Updatable via trusted metadata per policy | Requires config update/rollout |
| Notable risks | Failing to verify metadata issuer, following arbitrary redirects | Pinning wrong env/issuer or stale URL |
| Caching | Both metadata and JWKS need proper caching | JWKS still needs proper caching |
| Best fit | Standard OP/AS with stable discovery | Internal systems requiring tight egress rules |

**Neither option allows trusting URLs from `jku`, `x5u`, request headers, or client-supplied domains.** The two options differ in how **approved configuration** is distributed, not in the nature of signature verification.

## 7. `kid`: key identifier, not authority

A JWS JOSE header may contain:

~~~json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "sig-2026-11"
}
~~~

`kid` helps the verifier find a **candidate key** inside a trusted JWKS; it **does not state who owns the key** and carries no authority to “fetch any key”.

Requirements:

- Use `kid` for lookup inside the **trusted issuer's key set**.
- Manage `kid`s to prevent collisions/confusion within the same set and validity window.
- If multiple keys share the same `kid`, never pick one randomly; handle safely per policy or reject due to ambiguous keys.
- Only check keys with permitted `kty`, algorithm, `use`/`key_ops`, and status.
- Missing or unknown `kid` is never a reason to fetch an arbitrary URL from the token header.
- `kid` is untrusted input: bound length, charset/path handling, logging, and prevent injection.

**Never concatenate `kid` directly into a file path** or SQL string:

~~~text
Wrong:
  readFile("/keys/" + jwt.header.kid + ".pem")
  query("SELECT key FROM jwks WHERE kid='" + jwt.header.kid + "'")

Right in principle:
  look up a format-bounded key ID in an
  in-memory trusted key registry or parameterized query.
~~~

If an attacker sends `kid=../../secrets/private.pem` or a multi-megabyte `kid`, the parser must block it at the boundary; **JWKS must never become a path traversal, injection, or memory amplification primitive**.

## 8. `alg`, `kty`, and key purpose: preventing algorithm confusion

A JWT header can state `alg=HS256`, `RS256`, `ES256`, `PS256`, or other values. **Attackers control the header before signature verification**, so the verifier must enforce an **algorithm allowlist bound to key/issuer/token profile**.

~~~text
Trusted RS policy:
  issuer = https://auth.example.org
  access_token_algorithms = [RS256]
  expected_token_type = at+jwt
  accepted_key_type = RSA

Untrusted header:
  alg = HS256
  kid = sig-2026-11

Decision:
  Reject before allowing an attacker-selected HMAC verification path.
~~~

### The `none` algorithm

An `alg=none` token may be an unsigned JOSE structure under certain profiles, yet **a Resource Server requiring signed access tokens must reject it**. Never enable `none` just for “compatibility” with a JWT that has plausible claims.

### Never use an RSA public key as an HMAC secret

The classic **RS256/HS256 confusion** flaw happens when a verifier trusts `alg` from the token to switch to HMAC and uses the (public) RSA public key as the shared secret. Knowing the public key, an attacker can compute valid MAC tags against this critical bug.

**Defenses:** reputable JOSE libraries, `alg` allowlists per issuer/client/token purpose, verifying `kty` and key usage, and never falling back across algorithms on verification failure.

### `use` and `key_ops`

Signing JWKs commonly carry `use=sig`; if `key_ops` is present, it may specify `verify`. Do not feed an encryption key into signature verification merely because `kid` matches. These fields **help express intent, but do not replace local policy**; missing `use` can be handled per contract, while conflicting values should be rejected.

## 9. JWT access tokens: verifying the signature is only step one

Upon receiving a JWT access token via `Authorization: Bearer`, an RS typically needs:

~~~mermaid
flowchart TD
    A["Bearer JWT"] --> B["Check structure/size/token profile"]
    B --> C["Trusted issuer config + JWKS cache"]
    C --> D["Select permitted key and algorithm"]
    D --> E{"JWS signature valid?"}
    E -->|No| X["Reject"]
    E -->|Yes| F{"iss/aud/exp/nbf/type valid?"}
    F -->|No| X
    F -->|Yes| G{"Scope and client/grant policy valid?"}
    G -->|No| X
    G -->|Yes| H{"Tenant/object-level access valid?"}
    H -->|No| X
    H -->|Yes| I["Allow request"]
~~~

**Illustrative, unsigned** payload example:

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:read",
  "iat": 1795400000,
  "exp": 1795400900,
  "jti": "at-example-003"
}
~~~

| Check | What Happens If Skipped |
|---|---|
| **Signature** | Accepts forged tokens not signed by the AS |
| **Issuer (`iss`)** | Accepts tokens signed by a different AS |
| **Audience (`aud`)** | Uses a Payments API token at Orders API |
| **Expiration (`exp`) / `nbf`** | Accepts expired tokens or tokens not yet valid |
| **Token type/purpose** | Accepts ID/refresh tokens as access tokens |
| **Scope** | Permits actions beyond granted permissions |
| **Tenant/object authorization** | Reads/modifies objects belonging to another user/tenant |
| **Revocation/current policy** | Keeps accepting tokens after grant/user is disabled when early revocation is required |

**Public keys in JWKS solve only the signature verification step.** JWKS is not a permissions database, holds no token revocation status, and does not replace the Resource Server's authorization filter.

## 10. JWT issuance and initial JWKS retrieval flow

Suppose:

~~~text
Authorization Server issuer:
  https://auth.example.org

JWKS:
  https://auth.example.org/.well-known/jwks.json

Resource Server:
  orders-api

AS signing key:
  kid=sig-a, algorithm=RS256
~~~

Standard flow:

~~~mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Orders API
    participant J as AS JWKS Endpoint
    C->>AS: Valid OAuth authorization/token request
    AS->>AS: Sign JWT with private key sig-a
    AS-->>C: Access token with header kid=sig-a
    C->>RS: Authorization: Bearer JWT
    RS->>RS: Identify issuer from trusted configuration
    RS->>J: GET JWKS over HTTPS on cache miss
    J-->>RS: Public JWK sig-a
    RS->>RS: Check kid/kty/alg/use + verify JWS
    RS->>RS: Check iss/aud/exp/type/scope/policy
    RS-->>C: API response if permitted
~~~

**No need to call the JWKS endpoint on every request.** Public keys are typically cached because JWT verification does not require a per-request network call. Nor should you **download a public key from each JWT**: the verifier uses a **trusted, controlled-cache key set**.

### Illustrative HTTP JWKS response

~~~http
GET /.well-known/jwks.json HTTP/1.1
Host: auth.example.org
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300
ETag: "jwks-revision-17"

{
  "keys": [
    {
      "kty": "RSA",
      "kid": "sig-a",
      "use": "sig",
      "alg": "RS256",
      "n": "<rsa-public-modulus>",
      "e": "AQAB"
    }
  ]
}
~~~

Cache headers and URIs in this example **only illustrate policy**. `max-age=300` means the HTTP representation may be cached for **5 minutes** per directive; it **is not a guaranteed upper bound on response latency when a private key is compromised**. Systems must balance performance, rotation, emergency invalidation, and trust-state freshness.

## 11. Caching JWKS differs from caching token active status

A **JWKS cache** stores **public verification keys**. An **introspection cache** may store **`active=true`** results for a specific token. The two caches have very different semantics and risks.

| Property | JWKS cache | Introspection cache |
|---|---|---|
| Data | Public keys and metadata | Token status/claims |
| Typical cache unit | Issuer/JWKS URL + key set revision | Token fingerprint + issuer/RS/caller context |
| When a token is revoked | Key may remain valid | `active` may change to false |
| During normal key rotation | May need to fetch new key by `kid` | Does not inherently require fetching JWKS |
| When a signing key is compromised | Must address **trust in the key** | May need to block tokens tied to that key/issuer per policy |
| TTL | Per HTTP headers and key-lifecycle policy | Per revocation freshness policy, never exceeding token `exp` |
| Safe to cache long? | Yes, if rotation and emergency behavior are accounted for | Caching `active=true` too long delays revocation |

**Never use a token's `exp` as the JWKS TTL.** A public key may verify many tokens with differing lifetimes. Conversely, **never treat JWKS `max-age` as an access token's TTL**.

### JWKS cache key

Typically the **trusted issuer identity and JWKS endpoint/config revision**. Never use `kid` alone system-wide because **two issuers can pick the same `kid`** with different keys. If a library caches individual JWKs by `kid`, ensure **issuer namespacing** plus token-type and algorithm policies.

### HTTP conditional fetch

If the JWKS endpoint supports **ETag**:

~~~http
GET /.well-known/jwks.json HTTP/1.1
Host: auth.example.org
If-None-Match: "jwks-revision-17"
~~~

~~~http
HTTP/1.1 304 Not Modified
ETag: "jwks-revision-17"
Cache-Control: public, max-age=300
~~~

The verifier can retain its verified/cached representation per HTTP policy. **HTTP 304 does not mean “a revoked key became valid again”**; it merely indicates the representation has not changed per cache validator. Systems need an **explicit distrust** mechanism when key compromise or issuer policy demands retiring a key.

## 12. Normal key rotation: publish first, sign later

A proper rotation must prevent the **AS from signing with key B before Resource Servers know public key B**.

~~~text
Phase 0:
  JWKS = [A]
  Signing = A

Phase 1 — Prepublish:
  JWKS = [A, B]
  Signing = A
  Wait at least the needed cache/distribution window.

Phase 2 — Switch signing:
  JWKS = [A, B]
  Signing = B
  A remains usable to verify older JWTs.

Phase 3 — Retire A:
  Wait for A-signed tokens to expire + clock leeway + propagation.
  JWKS = [B]
  Signing = B
~~~

~~~mermaid
gantt
    title JWT signing rotation from key A to key B (illustrative)
    dateFormat YYYY-MM-DD
    axisFormat %d/%m
    Key A signs tokens            :a1, 2026-11-01, 15d
    Key A published for verify    :a2, 2026-11-01, 25d
    Publish public key B          :b1, 2026-11-12, 14d
    Key B starts signing          :b2, 2026-11-16, 10d
~~~

This chart shows an **illustrative timeline**, not standard dates/TTLs for every system.

### Milestones to calculate

1. **Generate B:** generate key via CSPRNG/KMS/HSM with purpose and algorithm bound.
2. **Publish B:** publish **public JWK** with a new `kid`, retaining A.
3. **Propagation:** wait at least **actual cache TTL/refresh lag/cold starts** and RS rollouts; verify real RSs can fetch B.
4. **Switch signer:** AS signs new tokens with B. Avoid an AS cluster where nodes sign with A/B outside policy in ways JWKS does not reflect.
5. **Overlap verification:** keep A in JWKS long enough for **validly A-signed tokens** still within their allowed window to verify.
6. **Retire A:** once necessary tokens pass `exp` and no leeway/cached validators need A, remove A per policy; disable A signing rights.
7. **Observe:** watch token failures from unknown `kid`, counts of JWTs signed by A/B, fetch errors, and cache lag.

### How long should the overlap be?

One approach uses **max lifetime across all tokens that A could have signed**, plus **clock skew allowance** and relevant **distribution/cache delays**. Do not count only access tokens if the same key also signs **ID tokens, logout tokens, or JWT assertions** with different lifetimes.

**You are not required to use one signing key for every token type.** Key separation by token purpose/issuer/risk can make rotation and incident recovery much easier to control.

## 13. Compromised key: emergency rotation differs from planned rotation

When **private signing key A leaks**, attackers can mint JWTs bearing valid signatures from A. The planned rotation rule **“keep A long enough for old tokens to expire”** becomes dangerous.

~~~text
Planned rotation:
  prioritizes compatibility with validly issued tokens
  retains A to verify during a controlled overlap.

Compromise response:
  prioritizes restoring trust integrity
  stops signing A, removes A from trusted verifier sets
  or applies emergency deny policy as fast as possible.
~~~

Incident-severity response steps:

1. **Verify and scope:** which keys/issuers/token types are affected, suspected exposure time, signs of forgery.
2. **Stop using compromised private key:** disable key signing in KMS/HSM/AS; lock down access and audit.
3. **Generate and publish replacement public key** via trusted JWKS/metadata.
4. **Propagate distrust signal** to Resource Servers: cache purge, key denylist, config update, or isolation.
5. **Assess issued JWTs:** accept that old A-signed tokens **may have to be rejected** and users/clients forced to reauthenticate.
6. **Revoke or invalidate related grants/refresh tokens** if the threat model requires, while avoiding assuming RT revocation stops an attacker holding the private signing key.
7. **Verify end-to-end:** nodes with stale caches, gateways, third-party RSs, and DR environments no longer trust A as required.
8. **Monitor and communicate:** reason codes, time-to-distrust, replay, and incident handling without posting raw keys/tokens.

**Merely removing A from the JWKS endpoint may not suffice.** Resource Servers may hold **cached stale JWKS**, retain public key A, and keep verifying forged tokens. Emergency response needs **distrust push mechanisms or bounded cache lifetimes**, plus outage handling that never fails open.

### Revoking a token vs. revoking a signing key

| Action | Impact | Limitations |
|---|---|---|
| Revoke a refresh token (RFC 7009) | Blocks using that RT per AS policy | Does not block forged JWTs signed by leaked key |
| Revoke access token by `jti`/denylist | Blocks a specific token | Attacker holding the key can invent new `jti`s |
| Retire key A | Stops issuing new tokens with A | Stale RS caches may still trust A |
| Distrust public key A at all verifiers | Blocks JWTs bearing A's signature | Can invalidate unexpired legitimate tokens; availability impact to manage |
| Replace entire issuer trust/metadata | Handles wide-scope compromise | Major impact across all clients/RSs |

**Do not declare “we swapped the private key on the AS” as closing a compromise** before verifying all verifiers removed the old key from their trust sets.

## 14. Unknown `kid`: controlled refetch without causing DoS

When an RS receives a JWT bearing `kid=sig-new` while its cache holds only `sig-old`, the AS may have just rotated. Reasonable behavior is a **controlled refresh of the trusted JWKS** followed by a single retry. However, an attacker can send endless random `kid`s:

~~~text
kid=attacker-000001
kid=attacker-000002
kid=attacker-000003
...
~~~

If the RS calls the JWKS endpoint **every time it sees an unknown `kid`**, an attacker can amplify HTTP requests, exhaust connection pools, and overload the AS metadata service.

### Defenses

- Bound JOSE header length, format, and structure.
- Refresh only from the **pinned trusted JWKS endpoint**, never changing URL based on `kid`.
- **Rate-limit** JWKS refreshes per issuer (minimum interval/backoff).
- **Single-flight**: coalesce concurrent refresh requests rather than firing hundreds of simultaneous GETs.
- Consider **short negative-caching of unknown key IDs**, carefully tuned against planned rotation so new keys are not blocked too long.
- Never treat unknown `kid` as permission to fall back to **some arbitrary public key**.
- If a valid refresh still finds no matching key, **reject the JWT**.

~~~mermaid
flowchart TD
    A["JWT header kid missing from cached JWKS"] --> B{"Trusted JWKS refresh permitted by rate limit?"}
    B -->|No| X["Reject / bounded retry policy"]
    B -->|Yes| C["Single-flight fetch JWKS from pinned URL"]
    C --> D{"HTTPS / schema / key set valid?"}
    D -->|No| X
    D -->|Yes| E{"New key has valid kid/alg/kty?"}
    E -->|No| X
    E -->|Yes| F["Verify JWS signature + validate claims"]
    F --> G{"Full token validation passes?"}
    G -->|No| X
    G -->|Yes| H["Allow per resource policy"]
~~~

**An unknown `kid` does not prove a token is forged**; it may reflect a fresh rotation. Yet **without verifying the key, you must reject**, never disable signature verification.

## 15. JWKS endpoint unavailable: ensuring availability without failing open

When the JWKS service errors, two cases differ:

| RS State | Acceptable Policy Options | What to Strictly Avoid |
|---|---|---|
| Cached trusted key within hard trust TTL, not distrusted | May continue verifying JWTs with this key within policy | Never extend indefinitely after compromise |
| JWT needs unseen new key, JWKS fetch fails | Reject or report appropriate dependency failure | Never skip signatures |
| Cached key has been emergency-distrusted | Must reject JWTs relying on that key | Never use stale key just because AS is down |
| JWKS response malformed/HTTP 5xx | Keep last-known-good **within approved bounds**, log error | Never substitute key from token header |
| No trusted key exists | Cannot verify signed token | Never allow based on decoded payload |

A **last-known-good JWKS cache** improves availability, yet must enforce **hard upper bounds, emergency invalidation, and trust policies**. Do not confuse HTTP cache freshness with the ability to revoke trust upon key compromise.

### Classifying API responses

A token with a bad signature should be **rejected as an invalid credential**. When the JWKS dependency is unavailable to verify a new key, the RS may return **503** instead of 401 per contract to indicate an infrastructure fault; in both cases, **the protected operation is not executed**.

**Never return “success” merely because a library decoded the JWT payload.** Base64URL decoding is not signature verification.

## 16. Protecting the HTTP JWKS endpoint and cache

A public JWKS endpoint typically does not require reader authentication, because **public key** data is designed for distribution. Nonetheless, the endpoint's integrity and availability remain security assets.

### Operational requirements

1. **HTTPS/TLS** with proper server identity and valid certificate chain.
2. **Public-only serialization**: verify zero `d`, `k`, or private factors.
3. **Bounded key set**: cap response size, key count, key strengths, and formats.
4. **Proper caching**: `Cache-Control`, `ETag`/revalidation, and hard TTLs aligned with rotation policy.
5. **Availability**: serve many RSs, cache/CDN if compatible with trust policy and emergency purge capability.
6. **Integrity of publication**: key-publishing pipeline has strict permissions/audits so no arbitrary CI job can inject an attacker's key into JWKS.
7. **Monitoring**: JWKS fetch error rate, ETag/cache hit, unknown `kid`, issuer mismatch, key count, key age.
8. **Response consistency**: AS nodes/CDN PoPs must all serve the necessary keys during overlap.
9. **Egress control** at RSs: allow calls only to approved hosts/ports.
10. **No silent fallback** to HTTP, untrusted self-signed TLS, or attacker metadata endpoints.

### HTTP headers are not authorization policy

JWKS can use `Cache-Control: public` because it serves public keys. That **does not mean every key in the response is allowed to sign tokens**: the verifier still needs issuer, key purpose, algorithm, and trust status.

### A CDN failure mode

The AS publishes B and switches signing to B, yet an edge CDN keeps serving JWKS `[A]` due to misconfigured TTLs. RSs receive JWT `kid=B` and reject it, causing an outage. Fix: **pre-publish, verify edge propagation, sane cache TTLs, ETag/purge**, and `unknown_kid` metrics; never “fix” it by disabling signature checks.

## 17. Headers `jku`, `jwk`, `x5u`, and `x5c`: never self-create trust sources

A JOSE header may include key-hint parameters:

- **`jku`**: URL to a JWK Set.
- **`jwk`**: JWK embedded directly inside the JOSE header.
- **`x5u`**: URL to a certificate chain.
- **`x5c`**: Embedded certificate chain.
- **`kid`**: ID aiding key selection.

An unverified JWT is **caller-constructible data**. If an RS executes:

~~~text
if (jwt.header.jku != null):
    keySet = http.get(jwt.header.jku)
else:
    keySet = trustedJwks

verifyWith(keySet)
~~~

then an attacker can host **their own public key** on an HTTPS endpoint they control and sign a forged JWT with their corresponding private key. Signature verification may evaluate **mathematically true**, yet **against the wrong trust source**.

### Specific hazards

| Untrusted Input | If Used Blindly | Proper Approach |
|---|---|---|
| `jku=https://attacker.example/jwks` | Accepts attacker's key | Ignore if profile forbids; if profile allows, **bind URL to trusted issuer/registration** |
| `jku=http://169.254.169.254/...` | SSRF to metadata service | Egress allowlist, block private/link-local, never fetch arbitrary URLs |
| `jwk={...attacker-public-key...}` | Self-verifies token with key carried by token itself | Never use embedded JWK as trust anchor |
| Arbitrary `x5u` | Fetches cert from attacker host/SSRF | Trusted URL + certificate/path/purpose validation per profile |
| Self-attached `x5c` | Mistakes self-signed/signed cert as issuer's | Verify trust anchors and exact issuer/client binding |
| Path-like `kid` | Path traversal/local file inclusion | Look up ID in trusted registry; never concatenate filesystem paths |

**HTTPS on `jku` does not make the key trustworthy.** HTTPS only authenticates the server for the accessed domain; if the attacker owns the domain, the attacker can easily obtain a valid TLS certificate.

### When can headers carry keys?

Certain protocols genuinely use `jwk` or certificates in headers for **proof-of-possession** or client assertions. In those cases, the **protocol's trust model** establishes **who the key is bound to** (such as a JWK thumbprint or client registration); you cannot port “any header JWK is the issuer's signing key” over to JWT access tokens.

**Do not ban every `jwk` across all standards**, but **never treat it as the Authorization Server's public key** unless the profile and trust binding explicitly permit it.

## 18. `x5c`, certificate chains, and JWK thumbprints

A public key can be represented directly via `n/e`, `x/y`, or linked to an X.509 certificate via `x5c`. Certificates carry validity dates, subjects, and chains, yet **do not themselves prove an OAuth issuer registered them for use**.

Example:

~~~json
{
  "kty": "RSA",
  "kid": "sig-with-cert-01",
  "use": "sig",
  "alg": "RS256",
  "x5c": ["<base64-der-certificate>"],
  "n": "<base64url-rsa-modulus>",
  "e": "AQAB"
}
~~~

**Certificate/modulus values are placeholders.** If both JWK public parameters and a certificate appear, implementers must verify **they actually represent the same public key** per library profile. If chain validation is required, validate the chain and purpose per policy, not merely that the certificate parses.

### JWK thumbprint (RFC 7638) differs from `kid`

A **JWK thumbprint** computes a digest over a canonicalized set of public fields per standard rules — e.g., RSA public `kty`, `n`, `e` — rather than hashing raw JSON in arbitrary field order. A key can have:

~~~text
kid = sig-2026-11 (assigned by issuer, changeable)
JWK thumbprint = SHA-256 over canonical required public JWK members
~~~

Thumbprints help identify **exact key material** in certain mechanisms, such as proof-of-possession binding, yet **do not prove the issuer authorized the key to sign access tokens**.

**DPoP** can place a JWK in the proof header and link an access token to a JWK thumbprint; that is the **client/sender's key**, not the Authorization Server's key for signing JWT access tokens. Mixing those two key sets can cause severe security flaws.

## 19. Multiple issuers, multiple tenants: isolating trust stores

Suppose Orders API accepts tokens from two registered ASs:

~~~text
Issuer A:
  https://auth-a.example.org
  jwks_uri=https://auth-a.example.org/keys
  kid=key-1, public key A

Issuer B:
  https://auth-b.example.org
  jwks_uri=https://auth-b.example.org/jwks
  kid=key-1, public key B
~~~

Two issuers sharing `kid=key-1` is entirely possible. **Never use a global cache keyed by `kid` and end up verifying Issuer B tokens with Issuer A's public key.**

### Per-issuer trust policy

~~~text
TrustedIssuerConfig:
  issuerId
  exactExpectedIssuer
  trustedJwksUri
  allowedSigningAlgorithms
  acceptedTokenTypes
  expectedAudiences
  keyCacheNamespace
  securityIncidentControls
~~~

In multi-tenant systems, **tenant context** does not equal issuer: one AS may serve multiple tenants, or each tenant may have its own AS. Configure approved tenant/issuer mappings, check claims after signature verification, and enforce **object-level authorization**; never use an unverified tenant to open an arbitrary JWKS URL.

### Caution when selecting an issuer from an unverified token

Some libraries read an unverified `iss` to **select a candidate issuer**. This is safe only when the RS looks up inside a **fixed issuer allowlist** and then verifies the signature/`iss`; never dynamically create clients/configs or fetch metadata from an arbitrary `iss`.

~~~text
Untrusted iss claim:
  "https://attacker.example"

Unsafe:
  discover("https://attacker.example")
  -> trust its keys

Safe:
  if iss not in approvedIssuers: reject
  else select that issuer's trusted decoder
  -> verify signature
  -> validate exact issuer and audience
~~~

If the same API route permits multiple issuers, **audience and resource policies** must still apply. A JWT validly signed by AS-B is not automatically usable on a resource accepting only AS-A.

## 20. OpenID Provider JWKS vs. access tokens at Resource Servers

An OIDC RP uses the OP's public keys to verify **ID tokens** per OIDC validation rules. A Resource Server uses the AS's public keys to verify **JWT access tokens** per the access-token profile/contract.

| Token | Who typically verifies? | Critical Checks |
|---|---|---|
| **OIDC ID token** | Relying Party/client | `iss`, `aud` = client ID, signature, exp, nonce/azp where applicable, OIDC profile |
| **JWT access token** | Resource Server | `iss`, `aud` = API/resource, exp/nbf, scope, token type, RS policy |
| **Opaque access token** | Resource Server via AS/introspection or trusted state service | `active`, issuer/audience/scope/type, and token policy |
| **Refresh token** | Authorization Server at token endpoint | Client/grant binding, rotation/reuse/revocation, lifetime |
| **Back-Channel Logout Token** | OIDC Relying Party | Signature from OP, type/events, `jti` anti-replay, sid/sub, and profile |

**The same public key may sign multiple token types**, yet the verifier must still enforce **token type confusion defense**: for example, an API must never accept an **ID token** as an access token merely because the ID token bears a valid signature from the right issuer.

### RFC 9068: JWT access token profile

If the AS/RS uses **RFC 9068**, JWT access tokens have rules for JOSE header `typ`, claims, and validation. Resource Servers must implement the **exact profile** and check **audience/resource**. Do not see an `RS256` JWKS and treat all OP-signed JWTs as access tokens.

### Sender-constrained tokens

**mTLS-bound access tokens** or **DPoP-bound access tokens** also require proving the client/sender holds the matching key. The RS verifying the **AS signature via JWKS** only authenticates the **issuer**; it **does not** replace **holder-of-key** proof. Systems must verify `cnf` and proof/mTLS binding per profile.

## 21. Java/Spring Security: configuring trusted JWKS URI and issuer

In a Spring Security Resource Server application, JWTs should use **maintained libraries and frameworks**, never hand-parsing JWTs and calling `Signature.verify` on a header-supplied public key.

A **Java/Spring Security 6-style** configuration example, applicable when the AS issues **RS256 JWT access tokens** under an agreed profile:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;

@Configuration
public class ResourceServerJwtConfig {
    private static final String ISSUER = "https://auth.example.org";
    private static final String JWKS_URI =
            "https://auth.example.org/.well-known/jwks.json";
    private static final String AUDIENCE = "orders-api";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder =
                NimbusJwtDecoder.withJwkSetUri(JWKS_URI)
                        .jwsAlgorithm(SignatureAlgorithm.RS256)
                        .build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
                JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audience = jwt ->
                jwt.getAudience().contains(AUDIENCE)
                        ? OAuth2TokenValidatorResult.success()
                        : OAuth2TokenValidatorResult.failure(
                            new OAuth2Error(
                                    "invalid_token",
                                    "Unexpected audience",
                                    null));

        // Example when AS issues access tokens conforming to RFC 9068.
        OAuth2TokenValidator<Jwt> accessTokenType = jwt -> {
            Object typ = jwt.getHeaders().get("typ");
            boolean accepted = "at+jwt".equals(typ)
                    || "application/at+jwt".equals(typ);
            return accepted
                    ? OAuth2TokenValidatorResult.success()
                    : OAuth2TokenValidatorResult.failure(
                        new OAuth2Error(
                                "invalid_token",
                                "Unexpected token type",
                                null));
        };

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                        issuerAndTime, audience, accessTokenType));
        return decoder;
    }
}
~~~

**This is an illustrative configuration**, not a claim of a complete application: Spring Security/Nimbus versions may differ in APIs, defaults, and `typ` handling. Compile/test in a real project and configure `SecurityFilterChain`/resource-server bearer processing and environment authorization rules.

### What the code demonstrates

- **Pinned JWKS URI**: deployment-trusted and configured URL; never taken from the token.
- **Allowed algorithm RS256**: prevents clients from picking HS256/`none`.
- **Issuer validation**: expected `iss` is verified, not just any key.
- **Audience validation**: token must be intended for `orders-api`.
- **Access-token type**: example requires `at+jwt`/matching profile, helping avoid ID-token confusion.

### What still remains to implement

- `scope`/authorities mapping and **object-level authorization**.
- Token revocation/current user/tenant policy if early revocation is needed.
- Cache TTLs, trust refresh, unknown `kid` throttling, and emergency distrust per library/config.
- Server-side HTTP TLS/egress policy and metadata/JWKS endpoint observability.
- Other JWT profiles if the issuer does not use RFC 9068; never force `at+jwt` onto a contract that does not use that profile without review.
- `cnf`/DPoP/mTLS sender proof checks if access tokens are sender-constrained.

**Never build a decoder directly from a URL in the `iss` claim or `jku` without an allowlist.** `jwksUri` must come from trusted deployment context.

## 22. When verifying JWTs without Spring

With raw JCA/JCE, a digital signature verifier must understand **JOSE signing input and signature encoding**:

~~~text
JWS Compact Serialization:
  BASE64URL(protectedHeader) .
  BASE64URL(payload) .
  BASE64URL(signature)

JWS signing input:
  ASCII(BASE64URL(protectedHeader) + "." + BASE64URL(payload))
~~~

With RSA `RS256`, the library must map **RSASSA-PKCS1-v1_5 with SHA-256** per JWS. With ECDSA, JWS signature encoding **differs from the DER encoding some JCA APIs expect**; never feed bytes straight into `Signature.verify` ignoring conversion/profile.

**Writing your own JOSE parser/verifier is discouraged.** Use Nimbus JOSE + JWT or a vetted library; JCA `Signature.verify` is only one primitive inside a flow that also parses, bounds headers, selects trusted keys, checks alg, validates claims, and enforces authorization.

### Preventing `kid` collisions during key selection

In a JWKS with multiple candidate keys:

~~~text
Candidates = trustedKeys[expectedIssuer]
    .filter(kid == jwtHeader.kid)
    .filter(kty/alg/use compatible with RS policy)

if candidates not unambiguous:
    reject

verify signature using selected trusted key
~~~

This is **pseudocode**. A library may test multiple valid keys within the same trust set, yet the application must never turn key ambiguity into **“try keys from every issuer until one succeeds”**.

### Do not rely on JWK ordering inside `keys`

A JWKS `keys` array is not an ordered list where “the first key is the active signing key”. During rotation multiple keys are published simultaneously and only the AS knows which one signs new tokens. Verifiers must select keys by matching attributes/metadata and signature; **never pick `keys[0]` as a security rule**.

If `kid` is empty, follow library/profile policy and ensure it creates no path to try arbitrary issuers/algs. In environments with multiple active keys, **issuing tokens with clear, non-colliding `kid`s** is good practice to avoid ambiguity.

## 23. Key management does not end at JWKS

Public key distribution is only one part of the **signing key lifecycle**:

~~~text
Generate -> Store -> Authorize sign -> Publish public part
    -> Monitor -> Rotate -> Retire -> Destroy/Archive per policy
                       |
                       +--> Emergency compromise response
~~~

| Stage | Required Controls |
|---|---|
| **Key generation** | CSPRNG, algorithms/key sizes meeting standards and security requirements |
| **Private key custody** | KMS/HSM, least privilege, non-exportable when feasible |
| **Signing authorization** | Only approved AS/workloads have Sign permission, usage audited |
| **Public JWKS publication** | Public members only, approved/controlled publishing pipeline |
| **Distribution** | HTTPS, metadata/issuer pinning, cache/availability |
| **Verification** | `kid`/alg/kty/use, signature, token profile, issuer/audience |
| **Rotation** | Pre-publish, switch signer, overlap, timely retirement |
| **Emergency distrust** | Revoke signing capability, purge key caches, deny forged tokens |
| **Retirement/destruction** | Drop trusted key when unneeded, manage copies/backups per policy |

### Caution when one key serves multiple purposes

If the same signing key is used for access tokens, ID tokens, and an internal webhook system, a key compromise hits **multiple trust domains**. **Purpose/key separation** (at least in policy and with separate keys where appropriate) bounds incident blast radius and reduces token misuse.

Each key should have an **owner, issuer, algorithm, purpose, creation/activation/retirement dates, next rotation plan, emergency contact, and audit trail**. JWKS normally omits most of this governance metadata; it belongs in internal operations.

### Signing service authorization

Non-exportable private keys are not enough; if any workload can invoke the KMS/HSM `Sign` API with an arbitrary payload, an attacker can **get the KMS to sign forged JWTs without extracting key bytes**. Therefore you need:

- Least privilege and explicit workload identity for token signing.
- Auditing every signing operation by issuer/key/purpose and investigating anomalies.
- Enforcing issuance policy **before** calling sign: subject, client, grant, scope, audience, TTL.
- Quotas/rate limits and anomaly monitoring, especially on shared signing infrastructure.

**KMS/HSM protects key material, not flawed token-issuance authorization logic.**

## 24. Observability, alerting, and SLOs for JWKS distribution

Useful metrics:

| Metric | Purpose | When to Alert |
|---|---|---|
| **jwks_fetch_success_rate** | Rate of JWKS fetches from AS/CDN | Sharp drop or TLS/5xx errors |
| **jwks_fetch_latency** | Key distribution latency | p95/p99 spikes impacting cold starts |
| **unknown_kid_rate** | Rate of JWTs bearing unknown `kid`s | Rises after rotation or under abuse |
| **signature_validation_failure_rate** | JWS verification failures | Spikes after deploy/rotation |
| **active_signer_kid** | Which key the AS is signing with | Signing with B before B is published |
| **published_key_set_revision** | JWKS representation revision | Nodes/CDNs serving mismatched revisions |
| **last_successful_jwks_refresh_age** | Age since last trusted sync | Exceeds hard cache policy |
| **key_distrust_propagation_latency** | Time for RSs to stop trusting compromised key | Exceeds incident response SLO |
| **alg_rejection_count** | Tokens requesting disallowed algs | Misconfiguration or attack |
| **unexpected_key_count/type** | Unplanned changes in public JWKS | Key exposure/broken publishing flow |

### Safe auditing

~~~json
{
  "event": "jwt_verification_rejected",
  "issuer_ref": "auth-main",
  "resource_server": "orders-api",
  "reason_code": "UNKNOWN_KID",
  "jwk_set_revision": "17",
  "request_id": "req-example-004"
}
~~~

Never log **full JWTs, access tokens, refresh tokens, Authorization headers, secret keys, or private JWK members**. `kid` is untrusted input, so bound/sanitize it in logs or metric labels to prevent log injection and cardinality explosion. For incident analysis, use **issuer references**, **reason codes**, and **HMAC token fingerprints** only when genuinely needed under dedicated access controls.

### SLOs worth tracking

- After **planned rotation**, every RS must know the new key **before the AS signs with it**.
- After **emergency distrust**, the time for all RSs to stop trusting the compromised key must have a **measured target/limit**, not just an announcement that “JWKS was updated”.
- During a **JWKS outage**, RSs maintain availability only when valid cached trusted keys remain within policy; never **bypass signatures**.

## 25. Real-world incident: planned rotation causes APIs to return 401

Suppose:

~~~text
AS:
  09:00 JWKS = [A]
  09:05 signs JWT with B (kid=B)
  09:10 JWKS updated to [A, B]

RS:
  JWKS cache [A] until 09:08
  receives JWT kid=B at 09:06
~~~

### Why did it fail?

The RS had the right **issuer**, right algorithm, and right access token `aud`, yet lacked **public key B** to verify the signature. Rejecting at 09:06 is the **right security behavior**; the bug was in the AS rotation ordering.

### How NOT to fix it

- Never disable signature validation.
- Never trust the JWT payload just because `iss` looks like the real issuer.
- Never load `jku` from the header instead of trusted JWKS.
- Never use public key A to “try verifying” a `kid=B` JWT if key selection disallows it.
- Never inflate clock leeway to bypass a missing-key error.

### Proper remediation

Revert to signer A if A remains trusted and policy permits, **publish B first**; verify all RSs/caches receive B via distribution checks, then switch the signer. Use staged rollouts, canary verifiers, and `unknown_kid` metrics; never “fix” by disabling signature checks.

**A rotation availability failure differs from a compromise.** If A is not compromised, overlap is usually the right goal. If A is compromised, prioritize distrusting A even if some old tokens fail.

## 26. Real-world incident: RSA JWT signing key leaked

An AS uses private key A to sign access tokens. Following a secret-management incident, private key A leaks. Attackers can now craft a JWT with:

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "admin-example",
  "aud": "orders-api",
  "scope": "orders:write",
  "exp": 1795400900
}
~~~

If an attacker truly possesses private key A, the forged JWT **passes signature verification under key A**. Checking `iss`, `aud`, `exp`, and `scope` inside the token **cannot distinguish** forged tokens from real issuer-signed tokens, since the attacker controlled the payload before signing.

**Response:** disable A signing, issue key B, push **distrust A** to all RSs, purge JWKS caches/deny key A per policy, force reissuance of legitimate tokens as needed, hunt for forged tokens, and measure distribution lag. Resource Servers must still enforce object-level policies, never treating that as an excuse to delay restoring key trust.

### Order of priority

1. Issue zero additional tokens with A.
2. Prevent every verifier from continuing to trust A per incident policy.
3. Ensure B is sufficiently trusted to restore service.
4. Assess token/issuer impact and re-issue per procedure.
5. Prove every node, cache/CDN, DR region, and integrated consumer updated its trust state.

A public JWKS without private keys **cannot prevent a private key leaked elsewhere from being abused**. Trust revocation policy at RSs determines how fast the blast radius shrinks.

## 27. JWKS and public key distribution test matrix

Testing should cover **AS publishing**, **RS fetch/cache**, **JWS verification**, **claims validation**, **rotation**, **emergency distrust**, and API authorization. Asserting only “JWT payload decodes” has zero signature-verification value.

| ID | Category | Scenario | Expected Outcome |
|---|---|---|---|
| **S01** | JWKS | HTTPS endpoint returns public RSA JWK with valid `n/e/kid` | RS parses and uses key to verify per profile |
| **S02** | JWKS | `keys` contains A and B during planned rotation | RS verifies valid tokens signed by A or B per policy |
| **S03** | HTTP cache | JWKS has `ETag`, conditional GET returns 304 | RS retains last-known-good representation per contract |
| **S04** | JWT | RS256 token signed by trusted private key | Signature verification passes |
| **S05** | JWT | Token has valid `iss`, `aud`, `exp`, type, scope | Proceeds to policy evaluation |
| **S06** | Rotation | Public key B published before AS signs with B | RS learns B before signer switch |
| **S07** | Multi-issuer | A and B share `kid` with different keys | RS picks key for the right issuer/trust namespace |
| **S08** | Availability | Temporary JWKS outage while cached trusted key within hard TTL | RS verifies old tokens if policy permits |
| **F01** | Disclosure | Public JWKS contains `d` of RSA/EC/OKP | Publish check fails; private key exposure incident |
| **F02** | Disclosure | Public JWKS contains `kty=oct` with `k` | Reject publish/emergency HMAC secret leak |
| **F03** | Trust | JWT has attacker `iss` self-advertising a JWKS | RS rejects issuer outside allowlist |
| **F04** | Trust | JWT header `jku` points to attacker.example | Does not fetch/accept attacker key |
| **F05** | SSRF | `jku` points to link-local/loopback/private IP | Never accesses attacker-specified address |
| **F06** | Trust | Header has attacker-created embedded `jwk` | Does not treat embedded key as AS signing key |
| **F07** | Certificate | `x5c` certificate mismatches JWK public key | Reject per profile/key validation |
| **F08** | Certificate | `x5u` triggers redirect chain outside allowlist | Does not fetch cert from untrusted URL |
| **F09** | Algorithm | JWT `alg=none` | Rejected under signed access-token requirement |
| **F10** | Algorithm | JWT `alg=HS256` when RS only allows RS256 | Rejected; never use RSA public key as HMAC secret |
| **F11** | Algorithm | Header `alg=RS256` with `kty=EC` key | Reject key-type mismatch |
| **F12** | Usage | JWT verified against JWK `use=enc` | Reject key used for wrong purpose |
| **F13** | Usage | `key_ops` conflicts with `use` or profile | Reject ambiguous/invalid key metadata |
| **F14** | Key ID | `kid` missing from trusted JWKS | Bounded refresh then reject if still unknown |
| **F15** | DoS | 10,000 JWTs with random `kid`s | RS rate-limits/single-flights JWKS fetches; AS not overloaded |
| **F16** | Injection | `kid=../../secrets/private.pem` | Never accesses local files |
| **F17** | Injection | Overly long `kid` or control characters | Parser bounds input, logs sanitized |
| **F18** | Ambiguity | Trusted JWKS has two keys sharing `kid` with conflicting metadata | Never pick arbitrarily; handle safely |
| **F19** | Ordering | RS picks `keys[0]` instead of selecting proper key | Test catches key-selection bug |
| **F20** | Signature | JWT payload modified after signing | Signature validation fails |
| **F21** | Signature | Token signed by private key not belonging to trusted issuer | RS rejects |
| **F22** | Issuer | Token validly signed by AS-B while `iss` requires AS-A | Reject wrong issuer/key binding |
| **F23** | Audience | Validly signed JWT with `aud=payments-api` sent to Orders API | Reject |
| **F24** | Expiration | Validly signed token past `exp` or before `nbf` | Reject |
| **F25** | Token type | ID token presented as access token at RS | Reject per type/profile/audience |
| **F26** | Scope | Valid token lacking `orders:write` | Deny write API |
| **F27** | Tenant | Token with right audience/scope accesses another tenant's order | Deny per object-level authorization |
| **F28** | Revocation | JWT revoked at AS while RS only verifies offline | Test highlights limit; do not claim instant revocation |
| **F29** | Rotation | AS signs with B before publishing B | Canary/RS rejects token, catches availability regression |
| **F30** | Rotation | AS removes A too early while valid A JWTs remain | Test catches customer 401s violating rollout plan |
| **F31** | Rotation | `kid=A` reused for public key B during overlap | Test catches key ID reuse/ambiguity |
| **F32** | Rotation | CDN serves JWKS missing B after signer switched to B | Test catches stale edge publication |
| **F33** | Compromise | Private key A leaked, RS keeps cached A past incident SLO | Test fails, requires emergency distrust/purge |
| **F34** | Compromise | AS revokes only RT while forged JWTs using key A still accepted | Detects unaddressed key-trust incident |
| **F35** | Cache | Issuer A token verified with Issuer B cached key due to matching `kid` | Reject cross-issuer key confusion |
| **F36** | Cache | JWKS fetch TLS certificate invalid | Fail closed, never disable TLS verification |
| **F37** | Availability | No trusted public key and JWKS times out | Never bypass signature, return proper error |
| **F38** | Availability | Last-known-good cache exceeds hard trust TTL | Stop trusting indefinitely |
| **F39** | Metadata | Discovery returns issuer differing from expected issuer | Reject metadata/key endpoint |
| **F40** | Privacy | API logs full bearer JWT on verification failure | Test catches token leakage |
| **F41** | Multi-tenant | Unregistered tenant sends arbitrary `iss` | Never auto-create trusted decoder from unverified issuer |
| **F42** | Sender constraint | DPoP-bound access token signed by AS yet missing DPoP proof | Reject per sender-constrained profile |
| **F43** | Token purpose | JWT logout token presented as API access token | Reject token confusion |
| **F44** | Access | Valid JWT while current resource policy denies permission | Deny per policy, independent of signature |

**Evaluation must observe actual behavior**: which keys are published, which key the AS signs with, caches at each RS/CDN, JWT verification results, and API decisions. Simply asserting HTTP 200 on the JWKS endpoint is insufficient; the endpoint can return the **wrong public key** or **private material** with a 200 status.

## 28. Integration tests: three mandatory boundaries

### Test A — Planned rotation with a real cache

~~~text
Given:
  AS uses private key A to sign JWTs.
  RS has cached trusted JWKS [A] with a fixed TTL policy.
  Token A is unexpired with right issuer/audience.
When:
  AS publishes JWKS [A,B] while still signing A.
  RS refreshes JWKS per TTL or controlled refresh.
  AS switches signer to B after RS has B.
Then:
  JWT A still verifies during overlap.
  JWT B verifies immediately once AS starts signing B.
  RS never downgrades signature verification.
  After all supported A JWTs expire, AS removes A
  and RS removes A per retirement policy.
~~~

**Test variant:** leave one CDN/RS node holding only JWKS `[A]`, then switch signer to B. The system must alert/surface `unknown_kid`, never silently let token B through.

### Test B — Unknown `kid` and JWKS fetch storm

~~~text
Given:
  Trusted issuer and trusted JWKS URI are pinned.
  RS caches valid key set [A].
When:
  Attacker sends thousands of JWTs with kid=random-X.
Then:
  RS caps total JWKS refetches per issuer.
  Does not fetch URLs in jku/x5u headers.
  Does not use token-supplied candidate keys to self-verify.
  All unverifiable JWTs are rejected.
  AS/JWKS is not hit with thousands of concurrent HTTP GETs.
~~~

**Test variant:** AS genuinely publishes B amidst unknown-key traffic. Negative caching/rate limits must avoid **blocking B too long**; backoff tuning must satisfy the rotation availability SLO.

### Test C — Emergency signing-key compromise

~~~text
Given:
  RS cached public key A.
  AS issued valid JWTs with A.
  Incident confirms private key A is compromised.
When:
  AS stops signing A and publishes B.
  Operations pushes distrust A command per incident policy.
Then:
  RSs reject A-signed tokens within the committed SLO,
    even if stale JWKS caches still contain A.
  B-signed tokens with valid issuer/audience/type/scope are
    accepted once trust rollout completes.
  Never use AS outage or stale cache to skip distrust.
  Audit shows elapsed time from incident decision until
    verifiers stopped trusting A on every node.
~~~

**This test differs from planned rotation**: early rejection of A tokens is an intentional security decision upon key compromise, not a regression to fix by extending overlap.

## 29. Pre-production JWKS checklist

1. **Issuer trust:** Does the RS have a fixed/approved issuer list and verify `iss` after signature?
2. **JWKS discovery:** Does `jwks_uri` come from trusted discovery/config with an exact metadata issuer match?
3. **TLS/egress:** Is TLS verification enabled, with redirects, SSRF, and private IP access restricted?
4. **Public-only:** Does JWKS never expose `d`, `k`, or private key parameters?
5. **Key custody:** Are private signing keys inside KMS/HSM/secret store with least-privilege signer identity?
6. **Key purpose:** Are `use`, `key_ops`, `kty`, and `alg` verified against the token profile?
7. **Algorithms:** Is there an explicit allowlist rejecting `none` and RS/HS confusion?
8. **JOSE headers:** Are `kid`, `jku`, `jwk`, `x5u` handled strictly per trust contract without fetching arbitrary URLs?
9. **Key IDs:** Are `kid`s unique within the active key set, never reused during overlap, with ambiguous IDs handled?
10. **Cache namespace:** Are key caches isolated by issuer, environment, and trust policy rather than global by `kid`?
11. **Cache TTL:** Are ETag/Cache-Control/hard bounds, last-known-good policies, and emergency purges in place?
12. **Unknown key:** Are bounded refresh, single-flight, backoff, and sane negative caching implemented against fetch storms?
13. **Rotation:** Is the new key published and propagation verified before the signer uses it?
14. **Overlap:** Is the old key kept long enough for valid unexpired tokens **when no compromise occurred**?
15. **Compromise:** Is there a distrust command and process measuring propagation to every RS, including CDNs/DR?
16. **Signature:** Does a JOSE library verify real signatures rather than merely Base64URL-decoding payloads?
17. **Claims:** Are `iss`, `aud`, `exp`, `nbf`, token type/profile, and `jti` checked per policy?
18. **Authorization:** Are scope, tenant, client/grant, and object permissions still enforced independently?
19. **Token types:** Do APIs reject ID tokens, refresh tokens, logout tokens, or DPoP proofs as access tokens?
20. **Sender constraints:** When tokens carry `cnf`/DPoP/mTLS binding, does the RS verify the sender proof?
21. **Revocation:** Are early-revocation limits of offline JWT validation agreed upon without claiming instant revocation?
22. **Privacy:** Are bearer JWTs, secrets, and full Authorization headers kept out of logs, with `kid`/claims sanitized/bounded?
23. **Monitoring:** Are `unknown-kid`, signature failures, JWKS cache age, key-set revisions, and emergency distrust SLOs tracked?
24. **Tests:** Do tests cover positive, malformed JWK, alg confusion, issuer swap, audience, rotation overlap, stale CDN, key compromise, and SSRF?
25. **Governance:** Are key owners, activation/retirement schedules, access reviews, recovery/rollback, and incident contacts defined?

## 30. Self-assessment questions

**1. What is JWKS used for?** Publishing a set of **JWKs** so verifiers fetch public keys from a trusted source; most commonly verifying JWT signatures issued by an AS/OP.

**2. Why are private keys absent from a public JWKS?** Because anyone possessing the private key can mint tokens impersonating the issuer. A public JWKS must contain only non-secret key material appropriate for distribution.

**3. Does `kid` prove a key belongs to the AS?** No. It only assists in finding a key **within an already-configured trust set**.

**4. Should a JWT with `jku=https://attacker.example/jwks` whose signature matches a key there be accepted?** No, if that URL is not trusted by the issuer/profile. HTTPS does not replace a trust anchor.

**5. What is the difference between JWKS and introspection?** JWKS distributes **public verification keys**; introspection supplies **active status/metadata of a token** from the AS to authorized callers.

**6. Why doesn't the same `kid` across two issuers mean the same key?** `kid` is not a global identifier; caches and verifiers must isolate by issuer.

**7. Should a public JWK with `use=enc` be used to verify a JWS signature?** Not automatically. Follow key purpose/algorithm and policy; typically a `sig` key is required.

**8. What if a JWT has a valid RS256 signature yet the wrong `aud`?** The Resource Server must still reject it because the token is not intended for that API.

**9. Why not select the first key in the JWKS array?** During rotation, JWKS contains multiple keys; array order does not identify the key needed for the incoming token.

**10. When an uncached new `kid` arrives, what should the RS do?** Perform a bounded refresh of the **trusted JWKS** and re-check, never fetching from a token-declared URL; reject if still unverifiable.

**11. Why publish public key B before switching signing to B?** So RSs caching JWKS can retrieve B before encountering new tokens, avoiding widespread verification failures.

**12. When can public key A be removed after a normal rotation?** When valid A-signed tokens no longer need to be accepted, accounting for TTL, clock leeway, and propagation/consumers per policy.

**13. If private key A leaks, should A be kept until old tokens expire?** Not by default. Prioritize emergency distrust of A to stop forged JWTs; old tokens may need rejection and reissuance.

**14. Is removing key A from the JWKS endpoint enough when A leaks?** Not necessarily. RSs may hold cached JWKS containing A; revoke trust at verifiers and measure propagation.

**15. Does using JWKS mean refresh tokens or opaque tokens are verified by signature?** Not by default. Those tokens follow separate AS/introspection/token-endpoint models, independent of JWKS presence.

**16. Is a DPoP key in a JWT proof an issuer JWKS key?** No. DPoP pertains to sender proof; the issuer key signing access tokens is a separate trust domain.

**17. If the JWKS endpoint goes down, may signature verification be disabled to preserve uptime?** No. Use only policy-permitted cached trusted keys or reject when evidence is missing.

**18. Does a JWT whose signature verifies prove the user can read every object?** No. The RS must still verify tenant, resource ownership, scope, and authorization policy.

## 31. Standard references and summary

Foundational references for real-world implementation:

- **RFC 7517 — JSON Web Key (JWK):** JWK/JWKS format and key fields.
- **RFC 7518 — JSON Web Algorithms (JWA):** key representations and JOSE algorithms.
- **RFC 7515 — JSON Web Signature (JWS):** structure and signature/MAC verification.
- **RFC 7516 — JSON Web Encryption (JWE):** encryption and key-purpose boundaries.
- **RFC 7519 — JSON Web Token (JWT):** JWT claim structure.
- **RFC 7638 — JSON Web Key (JWK) Thumbprint:** computing thumbprints from canonicalized public key members.
- **RFC 8725 — JSON Web Token Best Current Practices:** algorithm checks, avoiding token/key/issuer confusion, and trust boundaries.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata** and **OIDC Discovery 1.0:** issuer identification and `jwks_uri`.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** profile-specific validation requirements for JWT access tokens.
- **RFC 6749 — OAuth 2.0**, **RFC 7009 — Token Revocation**, **RFC 7662 — Token Introspection:** roles of issuance, revocation, and token status checks.
- **Java JCA/JCE, Spring Security Resource Server, Nimbus JOSE + JWT:** API and library docs to check against your exact deployment versions.

Not every AS/OP uses the same algorithms, exposes the same JWKS profile, supports the same JWK fields, or follows the same caching/rotation strategy. **Only apply illustrative examples after checking the exact contract and testing against the real provider**; never assume any `jwks_uri` found on the network is trustworthy.

**Remember:** **JWKS distributes public keys, not automatic trust.** The Resource Server must start from a **trusted issuer and metadata/JWKS URI**, choose the **right key by `kid`, `kty`, algorithm, and purpose**, verify the **actual JWS signature**, and still validate **issuer, audience, expiration, token type, scope, and resource permissions**. During normal rotation, **publish the new key before signing with it and maintain a controlled overlap**; when a private signing key is compromised, **stop trusting the old key at every verifier**, including caches. Only by protecting private keys, blocking URL/key injection, managing caches, and handling revocation properly can the token lifecycle stay secure from issuance to expiration.
