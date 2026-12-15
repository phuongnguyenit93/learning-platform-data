# Key compromise

## 1. How can a compromised key break the token trust model?

In the **Cryptography** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, **key compromise** refers to a situation where a cryptographic secret or the capability to use a key is obtained by an unauthorized party. In token security, this incident is more than "losing a secret string": it can allow an **Authorization Server (AS) / OpenID Provider (OP)** to be impersonated, an unauthorized **client** to be accepted, or a **Resource Server (RS)** to keep trusting tokens minted by an attacker.

Consider the Shop system:

~~~text
                          Sign JWT with private key K1
Authorization Server  -----------------------------------+
                                                        |
                                                        v
                                             JWT Access Token T1
                                                        |
                                                        v
Orders API / Billing API  <-- JWKS contains public key K1 to verify signatures
~~~

When **private key K1** is stolen, an attacker can forge new JWTs with valid signatures matching public key K1. If the API only verifies signature, issuer, audience, `exp`, and scope without having been told to stop trusting K1, it may accept forged tokens.

Example of a JWT payload an attacker **could arbitrarily choose** after stealing the signing key:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "victim-user-42",
  "aud": ["https://orders.example.com"],
  "scope": "orders:read orders:write",
  "iat": 1893492000,
  "exp": 1893495600,
  "jti": "attacker-minted-001"
}
~~~

This is merely an illustrative payload, **not a complete JWT**. The danger is that with a compromised real signing key, an attacker can create signatures that an ordinary RS treats as valid, even though the AS **never issued** a token with those claims.

**A valid cryptographic signature proves a token was signed with the matching key, not that the key is still controlled exclusively by the legitimate issuer.** Once a signing key is compromised, the **trust anchor** is broken, so checking the signature alone is no longer enough.

### 1.1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **signing keys**, **verification keys**, **encryption keys**, **HMAC shared secrets**, **client authentication keys**, **DPoP**, **mTLS**, and other secrets.
2. Explain why exposing a **public verification key** is fundamentally different from exposing a **private signing key**.
3. Determine the blast radius of keys for JWTs/ID tokens, opaque tokens, refresh tokens, client assertions, and sender-constrained tokens across architectures.
4. Distinguish **planned key rotation** from **emergency compromise response**.
5. Handle JWKS, `kid`, algorithm allowlists, RS caching, and revocation propagation safely.
6. Design key lifecycles using KMS/HSM, least privilege, auditing, backups, rotation, separation of duties, and post-incident recovery.
7. Understand why tokens can still be accepted by APIs **even after the AS removes the key from JWKS**.
8. Propose Java/Spring Security implementations and multi-node/multi-region incident testing.

## 2. Key models and three trust boundaries

### 2.1. Authentication, authorization, and cryptography are three distinct layers

For a JWT access token, an RS typically needs:

~~~text
Cryptographic verification:
    Are signature, algorithm, and key valid?

Token validation:
    Are iss, aud, exp, nbf, token type, scope, and profile correct?

Business authorization:
    May this principal perform this action on this resource/tenant?
~~~

Signing key compromise breaks **cryptographic verification trust**. Issuer, audience, and role checks inside a **JWT that the attacker can forge signatures on** may fail to protect the system if those checks rely solely on claims inside the forged token itself.

However, business policies **backed by independent trusted sources**—such as checking resource owner/tenant in a database—can still limit certain actions. That is defense in depth, **not** an excuse to keep trusting a compromised key.

### 2.2. JWS, JWE, JWT, and opaque tokens

| Concept | Role | Typical key compromise risk |
|---|---|---|
| **JWS** | Signature/MAC protecting integrity and claim origin | Compromised signing/MAC key can allow forging signatures/tokens |
| **JWT** | Claims format; usually protected by JWS, optionally by JWE | Depends on the keys, algorithms, and profiles used |
| **JWE** | Encrypts token contents | Compromised decryption key can expose secret claims; does not automatically grant signature forgery |
| **Opaque access token** | Non-self-describing string for the RS | Risk depends on token store, generator, introspection, and secrets |
| **Refresh token** | Credential used to request new tokens at the AS | Risk from token theft or compromise of verification/acceptance secrets |
| **OIDC ID token** | Authentication assertion for a Relying Party | Compromised OP signing key can allow forging ID tokens if RPs still trust the key |

**JWT does not automatically mean encryption.** A JWS compact JWT's payload is normally readable via Base64url decoding; a valid signature never guarantees confidentiality.

### 2.3. Signing keys vs. verification keys

With asymmetric algorithms:

~~~text
AS / OP:
    private signing key K1_private    => must remain secret.

RS / RP:
    public verification key K1_public => distributed via JWKS.
~~~

Publishing a public key in JWKS is **by design**, not a "key leak" merely because anyone can download it. Possessing the public key **does not enable an attacker to forge valid RS256/ES256/EdDSA signatures**.

Conversely, when the **private signing key** is compromised, every verifier still trusting the corresponding public key is exposed to forged tokens.

### 2.4. HMAC differs from asymmetric signing

With `HS256`, the exact same HMAC secret is used to **sign and verify**. If every RS holds this secret to validate tokens, compromising a single RS gives an attacker the ability to **mint new tokens**.

~~~text
Asymmetric signing (RS256 / ES256 / EdDSA):
    AS holds private key.
    RS holds public key.

Symmetric MAC (HS256):
    AS and RS both know the secret.
    Any secret holder that is compromised can mint MACs.
~~~

In multi-Resource-Server architectures spanning trust domains, asymmetric signing helps **minimize shared secrets**. Never use weak HS256 secrets, hardcode them in source code, or distribute them to third-party partners just so they can verify access tokens.

## 3. Types of keys that can be compromised in OAuth 2.0/OIDC

Not every "key compromise" carries identical impact; before responding, identify **which key, what purpose, where it lives, and who trusts it**.

| Key / secret type | Typical holder | Impact if leaked / abused |
|---|---|---|
| **AS JWT signing private key** | AS/KMS/HSM | Can sign forged JWTs/ID tokens accepted by verifiers trusting the key |
| **HS256 shared secret** | AS and configured verifiers | Any party holding the secret can produce valid MACs |
| **JWE encryption/decryption key** | Encrypting/decrypting parties per profile | Can decrypt claims or forge encrypted tokens depending on key mode |
| **OAuth client secret** | Confidential client/AS | Can impersonate that client on secret-authenticated endpoints; not an AS signing key |
| **`private_key_jwt` client private key** | Confidential client | Can sign forged client assertions for that specific client |
| **DPoP holder private key** | Client/device | Can sign DPoP proofs; raises abuse risk for tokens bound to that key |
| **mTLS client private key** | Client/device or HSM | Can impersonate client while certificate stays trusted and key access holds |
| **TLS server private key** | Reverse proxy / service endpoint | Can enable server impersonation under certain conditions; does not automatically decrypt all past TLS traffic |
| **Session signing/encryption secret** | RP/BFF | Can forge or read cookies/state depending on framework secret usage |
| **Opaque token MAC/derivation secret** | AS/issuer | Impact depends on opaque format; may allow forging/verifying tokens if self-authenticated by MAC |
| **Refresh token storage/verifier secret** | AS/token store | Can threaten verification or correlation; does not automatically recover random tokens |
| **KMS credential / IAM role** | Service principal | Can call KMS Sign/Decrypt even if the private key is non-exportable |

### 3.1. Compromise of *signing capability* does not require exporting the private key

An attacker may obtain:

- A copy of the **private key** on disk, in backups, or in a secret store.
- Credentials/IAM permissions to call **KMS Sign** on a non-exportable key.
- Deployment pipeline access to alter the **JWKS public key** or trust configuration.
- Access to an AS host to mint tokens through internal APIs.
- Admin console access to issue invalid grants or claims without touching raw key bytes.

These scenarios produce similar damage at the RS yet require **different containment paths**. Rotating a private key file alone fails if the attacker retains IAM `Sign` permissions or can modify trust metadata.

### 3.2. Blast radius depends on *where the key is used*, not just the `kid` label

One signing key might have been reused across:

~~~text
Key K1:
    issuer A access tokens
    issuer A ID tokens
    issuer B tokens (broken isolation)
    client assertions (broken key separation)
~~~

The blast radius can exceed what the current JWKS shows. Investigate **key fingerprint/material**, issuers, audiences, environments, services, and historical versions—never search solely for tokens with `kid="K1"`.

### 3.3. `kid` is a lookup hint, not trusted proof

In a JWS header:

~~~json
{
  "alg": "RS256",
  "kid": "issuer-2026-11",
  "typ": "at+jwt"
}
~~~

`kid` helps the verifier pick a key from the **trusted key set**. Because an attacker can place any `kid` inside a forged JWT header:

- Never auto-fetch arbitrary `jku` or `x5u` URLs declared in an unverified JWT.
- Never select an issuer or trust root based on an untrusted token's `kid`.
- Never treat `kid` as globally unique across the internet; scope it per issuer/key set.
- Never let a token header switch `alg` from RS256 to HS256 or `none`.
- Never rely on blocking `kid` alone if the same key material exists under multiple key IDs.

**Revoking trust must target the exact key material, issuer, and key versions**, optionally supplemented by `kid`, never just blacklisting a mutable header string.

## 4. Attacker capabilities when an issuer's signing key is compromised

### 4.1. Token forgery differs from token theft

**Token theft**: an attacker steals an already-issued access token T1 and reuses it within T1's existing lifetime and scope. **Key compromise**: an attacker can **mint arbitrarily many fresh tokens**, choosing `sub`, `scope`, `aud`, `iat`, `exp`, and `jti`, unless the RS enforces independent checks outside cryptographic and token claims verification.

~~~text
Theft:
    Attacker holds a copy of T1.
    Capabilities are generally bounded by T1's claims and TTL.

Signing key compromise:
    Attacker gains signing capability to mint T2, T3, T4...
    Can fabricate claims within K1's trust domain.
~~~

Once a signing key is compromised, **checking K1's signature cannot reliably distinguish AS-issued tokens from attacker-forged tokens**. AS issuance logs can help correlate, yet should only serve as **independent forensic evidence** when complete and tamper-resistant.

### 4.2. Why checking `iss`, `aud`, and `exp` is still insufficient

When an RS validates only claims signed by K1, an attacker fills in compliant values:

~~~text
iss = issuer trusted by the RS.
aud = Orders API.
scope = orders:write.
exp = future unexpired timestamp.
sub = victim user or impersonated service principal.
~~~

The RS sees well-formed claims and a mathematically valid K1 signature, yet **K1 is no longer exclusively controlled by the AS**.

An **independent control** such as cross-checking grant/token IDs against protected issuer state can catch unissued tokens, though it must be engineered to resist forged IDs, stale caches, and state-store compromise.

### 4.3. `iat` does not prove a token predates the compromise

Suppose K1 exposure is discovered at 10:00 and the RS tries blocking JWTs with:

~~~text
iat >= 10:00 => DENY.
iat <  10:00 => ALLOW.
~~~

**Wrong** when `iat` is merely a claim signed by K1: an attacker holding private K1 can **sign a fresh token backdated to `iat=09:00`**. Likewise, a self-asserted `jti` proves nothing about AS issuance.

A time cutoff only helps when backed by **independent issuance provenance / an authoritative allowlist** or state checks an attacker cannot bypass via forged claims.

### 4.4. Token lifetime caps and active policies still matter

The RS must continue enforcing:

- Valid `exp`, `nbf`, and `iat` per profile and clock skew.
- Maximum accepted token lifetime where mandated by security policy.
- `iss`, expected `aud`, `typ`, `alg`, and strict scope grammar.
- Business authorization per resource, tenant, and action.
- Current revocation and key trust state.

These controls contain many failure modes, **yet never replace removing compromised key K1 from trusted keys**.

## 5. Distinguishing public key exposure, private key exposure, and key substitution

### 5.1. Public keys in JWKS are normal

Abbreviated example of a JSON Web Key Set:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "issuer-k1",
      "alg": "RS256",
      "n": "<PUBLIC_MODULUS_BASE64URL>",
      "e": "AQAB"
    }
  ]
}
~~~

`n` and `e` are **public components**. There are no `d`, `p`, `q`, or private key bytes. Downloading this JWKS document at an API **is not a security incident**.

By contrast, a document like the following **must never be distributed** to Resource Servers as a public verification key set:

~~~json
{
  "kty": "RSA",
  "kid": "issuer-k1",
  "n": "<PUBLIC_MODULUS>",
  "e": "AQAB",
  "d": "<PRIVATE_EXPONENT>",
  "p": "<PRIVATE_PRIME>",
  "q": "<PRIVATE_PRIME>"
}
~~~

This example merely names secret fields without real keys. If a private JWK is ever accidentally published on a public JWKS endpoint, treat it as a full compromise, distrust the key material immediately, and investigate exposure scope.

### 5.2. Unauthorized tampering with public JWKS is equally dangerous

Suppose an attacker **lacks K1_private** yet compromises the JWKS host or metadata publishing pipeline and replaces public K1 with **the attacker's public key KX**. Once RSs fetch and trust that tampered key set, the attacker signs tokens with KX_private and RSs accept them.

That is a **trust-source / key substitution compromise**, distinct from **private key disclosure**, though producing equivalent impact at the verifier.

Therefore protect:

- OIDC/OAuth issuer discovery and `jwks_uri` over TLS from trusted config sources.
- Permissions controlling JWKS/metadata publishing, CI/CD, DNS, and reverse proxies.
- Algorithm allowlists and issuer binding at the RS.
- Key-set change approvals, audit logs, and anomaly alerts.
- Key trust distribution/caches; if trust pinning is used by policy, pair it with safe rotation procedures.

### 5.3. Never fetch keys from an unverified JWT header

Anti-pattern:

~~~java
// WRONG pseudocode: NEVER do this in a JWT verifier.
String arbitraryJwksUrl = untrustedJwtHeader.get("jku");
PublicKey key = httpGet(arbitraryJwksUrl);
return verifyWith(key, token);
~~~

An attacker can point `jku` to their own server or internal addresses to trigger SSRF. The verifier must select the **trusted issuer / configured JWKS** independently of any URL declared by the token, then match `kid`/`alg` strictly inside that trust set.

### 5.4. Algorithm confusion and key-type confusion

Never let a JWT declare:

~~~json
{
  "alg": "none",
  "kid": "issuer-k1"
}
~~~

and cause the verifier to skip signatures; likewise never accept switching `RS256` to `HS256` and passing the **public RSA key** as an HMAC secret. Modern security libraries block these attacks when configured right, though custom parsers or legacy compatibility code can still misbehave.

Safer configuration:

~~~text
Trusted issuer:
    allowed algorithms = RS256 (or approved list).
    key set = that issuer's trusted HTTPS JWKS.
    expected token type = at+jwt when using RFC 9068.
    expected audience = https://orders.example.com.

JWT header:
    only hints which key to pick from the trust set,
    NEVER defines trust policy.
~~~

## 6. Detecting key compromise: evidence, indicators, and limits

Not every incident starts with "a private key appeared on GitHub." Signals also come from infrastructure, logs, token verification, or API behavior.

### 6.1. Indicators warranting investigation

| Signal | What to inspect |
|---|---|
| Private key/secret found in repo, build artifact, ticket, chat, or logs | Distribution path, commit/artifact history, read access, exposure window |
| KMS `Sign` calls from unexpected IAM role or region | Caller principal, key version, timestamps, target/algorithm, audit completeness |
| Validly signed JWT lacks a matching issuance record | Are issuance logs/stores authoritative and complete? Are other AS nodes active? |
| Token shows unusual `aud`, `sub`, `scope`, or `exp` | AS policy, token profile, key ID, and exercised permissions |
| JWKS/key metadata changed outside an approved change request | Compromise of publisher, deployment pipeline, DNS, or trust store |
| `private_key_jwt` assertions sent from an unexpected IP/service | Client key access, certificate/registered key, client environment |
| DPoP proofs originating from unexpected devices/networks | Holder key theft, attacker control, replay telemetry |
| Certificates/private keys exported against policy | HSM/KMS/PKI audit logs, host/device compromise |
| Sudden algorithm/key-type fallback | JWT verifier config regression or malicious probe tokens |

A validly signed token missing an issuance log entry is a **strong indicator worth investigating**, yet logs can omit entries due to sampling, outages, batch issuance, or retention limits. Never treat "missing log" as the sole proof on its own.

### 6.2. Establish the earliest possible compromise window

The detection timestamp `T_detect` **is not** when the attacker first gained access. For example:

~~~text
T_exposure_start?   Private key sat in an overly broad backup.
T_compromise?       Attacker may have read it last week.
T_detect            Security receives an alert today.
T_contain           Key K1 is distrusted across AS and RSs.
T_recover           System relies exclusively on controlled key K2.
~~~

During an incident, track an **uncertainty interval** for exposure/compromise time; never assume `T_detect` safely separates valid tokens from forged ones.

### 6.3. A key inventory is essential for incident scoping

A minimal **key registry** tracks:

~~~text
keyReference / KMS key ARN
publicKeyFingerprint (e.g., appropriate JWK thumbprint)
issuerId
purpose = SIGN_JWT_AT / SIGN_OIDC_ID / CLIENT_AUTH / ENCRYPT_JWE ...
algorithmAllowlist
environments / regions
owningService / owningTeam
allowedSigners (IAM principals)
verifiers / JWKS distribution paths
createdAt / activatedAt / retiredAt
lastKnownUsage
revocationOrDisableStatus
~~~

Never store private keys inside the inventory. Fingerprints reveal where the same key material appears under multiple `kid` values, though public-key thumbprints must stay separate from secret fingerprints. An incomplete inventory leads to underestimating incident scope.

### 6.4. Separating true key compromise from false positives

Seeing a **public JWK** in logs generally does not mean a signing key leaked. By contrast, exposing a **private key / JWK `d`**, KMS signing IAM access, an HMAC secret, or trusted JWKS publishing control is critical.

Never forward raw keys over chat or email to investigators "to double-check". Use fingerprints/metadata and protect chain of custody while minimizing how many people and systems handle secrets.

## 7. Assessing blast radius by issuer, audience, and key reuse

A compromised private signing key puts **more than a single JWT** at risk because an attacker can sign arbitrary claims accepted by any verifier trusting that key under its policy.

### 7.1. Blast-radius analysis model

~~~text
Compromised capability:
    key material / KMS Sign authority / JWKS publisher control

Affected trust domains:
    all issuers and key sets using that capability

Potentially forgeable token types:
    access tokens, ID tokens, client assertions... depending on key reuse

Affected verifiers:
    Resource Servers, Relying Parties, token endpoint,
    introspection/custom services...

Affected operations:
    logins, API calls, client auth, account linking, token exchange...
~~~

Never assume "only `orders:read` is affected" simply because the latest legitimate token had that scope. An attacker can mint claims **broader than that** unless the RS enforces independent controls.

### 7.2. Signing key used for ID tokens

If an OP's ID token signing key is compromised, any RP still trusting that key might accept a **forged ID token** naming another user's `sub`, if other OIDC flow checks can also be bypassed in that RP's flow/implementation.

Even so, **do not equate** "holding the ID token signing private key" with "automatically logging into every OAuth callback": the RP still enforces issuer, audience, nonce/state, Authorization Code + PKCE, and response binding. Key compromise is severe, though actual exploitation depends on how tokens enter the flow.

### 7.3. Signing key used for JWT access tokens

If Orders API validates offline with public K1 and trusts JWT claims:

~~~text
Potentially forgeable:
    sub / client_id / scope / aud / exp / custom role claims.

Potential independent controls:
    current account active status
    resource ownership / tenant membership
    token issuance allowlist / grant state
    server-side transaction and approval policies
~~~

Never regard independent controls as sufficient while RSs still accept tokens signed by a compromised key; they are damage-limiting layers, not containment.

### 7.4. Client auth keys vs. issuer signing keys

Suppose client `expense-sync` uses `private_key_jwt` to authenticate at the AS:

~~~text
Client holds C1_private.
AS trusts C1_public for client_id=expense-sync.
~~~

Leaking `C1_private` lets an attacker mint **client assertions** impersonating that client within token-endpoint limits, yet **does not grant permission to sign access tokens** like OP key K1. Revoke client key C1, update client registration/JWKS bindings, and audit grants/tokens issued to the impersonated client.

### 7.5. TLS server key compromise does not automatically decrypt recorded TLS history

With modern TLS supporting **forward secrecy** (such as TLS 1.3), compromising a long-term server private key **does not automatically decrypt previously recorded sessions**. Still, it can enable active impersonation or other weaknesses depending on certificates, key exchange, key usage, and revocation state.

Avoid sweeping claims like "TLS key leak = all historical HTTPS decrypted" or "TLS 1.3 makes it harmless". Audit actual configuration, certificate revocation, key replacement, and exposed sessions/endpoints.

## 8. Response strategy: stop signing abuse first, then revoke trust

When a **signing private key is believed compromised**, priorities are **cutting off the attacker's signing capability** and **stopping verifiers from trusting signatures from that capability**.

### 8.1. High-level response playbook

1. **Declare the incident and scope it:** key type, fingerprints, issuers, verifiers, owners, timeline, and confidence level.
2. **Preserve evidence:** audit KMS/IAM, deploys, key registry, login/API telemetry; never copy secrets across insecure channels.
3. **Contain the signing capability:** disable/restrict the KMS key or IAM signer, revoke credentials, isolate compromised hosts/pipelines.
4. **Generate fresh key K2** via trusted CSPRNG/KMS/HSM with clean access controls and verified environments.
5. **Cut over signing to K2** once required verifiers can retrieve the new key; manage disruption risks explicitly.
6. **Distrust K1 across all verifiers** in that trust domain, including RS JWKS caches, pinned key sets, and all regions.
7. **Audit affected tokens, grants, and sessions**, revoking and forcing reauthentication per policy; never rely on `exp` alone for K1 tokens.
8. **Monitor convergence and abuse**, confirming every relevant API rejects K1-signed tokens.
9. **Remediate and harden:** fix the leak root cause, IAM, secret delivery, key separation, retention, and CI checks.
10. **Assess impact:** review accessed data, executed API actions, impacted users/tenants/partners, and notification obligations.

### 8.2. Why rotating keys inside the AS alone is not enough

~~~text
AS starts signing new tokens with K2.
AS JWKS drops K1.
Orders API still caches public K1 for 30 minutes.
Attacker still holds private K1.

=> Orders API can continue accepting forged K1 JWTs.
~~~

**Switching the signing key** and **removing the verification key from every RS's trust set** are **two separate operations**. During an emergency, execute both and measure convergence across every RS.

### 8.3. Never keep trusting compromised K1 just to "avoid logging users out"

During planned rotation, keeping public K1 in JWKS until older valid tokens expire prevents outages. During **known or suspected signing key compromise**, keeping K1 trusted leaves signing power in the attacker's hands.

Organizations weigh certainty, blast radius, and business continuity, yet must never declare **"emergency rotation complete"** while RSs still accept K1 beyond approved risk tolerances.

### 8.4. Never publish a private key to prove revocation

Verifiers need only verified key IDs, fingerprints, public-key trust state, and issuer/algorithm metadata. Never embed private keys or HMAC secrets in security events, tickets, dashboards, or downstream notifications.

## 9. Planned rotation vs. emergency compromise rotation

Token systems run periodic **key rotation**. Without compromise, rotation proceeds in overlapping stages so unexpired valid tokens stay valid. Under signing key compromise, priority shifts from **backward compatibility** to **eliminating trust in the compromised key**.

### 9.1. Planned rotation: overlapping keys for zero disruption

~~~text
Time  --------------------------------------------------->

Phase A:    K1 signs; K1 public published in JWKS.
Phase B:    K1 signs; K1 + K2 public published in JWKS.
Phase C:    K2 signs; K1 + K2 public published in JWKS.
Phase D:    K2 signs; only K2 public remains trusted
            after valid K1 tokens expire, accounting
            for caches, clock skew, and policy.
~~~

General rules:

- Publish public K2 to JWKS and allow verifiers to refresh before the AS begins signing with K2.
- Use stable `kid` identifiers, matching key material/algorithms, and trusted metadata.
- Shift issuance to K2 under close monitoring.
- Retain public K1 while legitimately issued K1 tokens remain valid.
- Retire K1 afterward per retention, audit, and backup policies.

### 9.2. Emergency compromise: block trust immediately per risk policy

~~~text
K1 private exposed!
    |
    +--> Disable/contain K1 signing capability.
    +--> Generate, protect, and activate K2.
    +--> Emergency-distrust K1 at RS/RP.
    +--> Purge/override JWKS caches and pinned key sets.
    +--> Verify K1 tokens are rejected across all regions.
    +--> Revoke grants/sessions commensurate with risk.
~~~

Do not wait for K1 tokens to "expire naturally" if doing so violates incident objectives. An attacker holding K1 can choose arbitrary forged `exp` claims; only independent RS TTL policies and active key-trust blocks limit that.

### 9.3. Managing availability if K2 has not propagated everywhere

Real incidents can hit an awkward state:

~~~text
AS already disabled K1.
Some RSs have not received K2 yet.
~~~

When **blocking forged tokens** takes priority, those RSs should temporarily **fail closed** rather than reverting to accepting K1. Options include:

1. Pushing K2 and trust policy over an authenticated emergency config channel.
2. Routing through introspection / authoritative token state on endpoints that support it.
3. Throttling or temporarily halting sensitive endpoints until new key trust is confirmed.
4. Restoring full traffic once validators accept K2 and reject K1.

This is a deliberate security/availability tradeoff requiring pre-approved runbooks and decision authority. Never "fix" availability by fetching a public key from a caller-supplied URL.

### 9.4. Never reuse key material inside K2

"Changing `kid` from `K1` to `K2`" while keeping identical private key bytes **is not rotation**. Likewise, placing the exact same key material behind another KMS alias leaves the compromised capability intact.

~~~text
K1 (kid=old)  -> modulus/fingerprint F1
K2 (kid=new)  -> modulus/fingerprint F1

=> Identical key material; attacker holding K1_private can still sign.
~~~

K2 must be **newly and securely generated**, share zero private key material with K1, and be verified clean of the compromised build or secret pipeline.

## 10. JWKS propagation: removing a key from one endpoint is not enough

In OIDC/OAuth JWT setups, RSs and RPs commonly pull public keys from a trusted `jwks_uri`. Effective emergency distrust requires tracing **every cache and trust store layer**.

### 10.1. Where public K1 might still live

~~~text
Authorization Server
   |
   +--> HTTPS JWKS endpoint
   |       |
   |       +--> CDN / reverse proxy cache
   |       +--> Service mesh / gateway cache
   |
   +--> Resource Server A local JWKS cache
   +--> Resource Server B local JWKS cache
   +--> Embedded public key in mobile/partner app
   +--> API Gateway verifier key store
   +--> Cloud function / batch worker JWT verifier
   +--> Multi-region edge authorizer
~~~

Updating the origin JWKS response does not **erase cached copies of K1** everywhere else. Even after the AS removes K1, an RS holding public K1 in memory continues validating signatures forged with private K1.

### 10.2. Cache-Control and key refresh

JWKS endpoints emit cache headers/ETags, and JWT libraries keep **in-memory caches**. During planned rotation, caching reduces load. During an emergency:

- Purge CDN/proxy caches where applicable.
- Provide a **security trust-state push** or emergency config refresh channel to RSs.
- Bound and enforce **maximum stale duration** on every verifier.
- Separate local JWKS caches from token/introspection caches.
- Never rely solely on seeing a new `kid` to trigger cache refresh; forged tokens keep presenting the old cached `kid` K1.
- Verify rolling deploys and restarts: newly launched nodes may load stale trust stores baked into container images, sidecars, or static configs.

**Refreshing JWKS only on unknown `kid`** misses attacks where the adversary keeps signing with the already-cached `kid` K1.

### 10.3. Key trust policy must bind issuer + algorithm

An RS protecting Orders API should hold trust configuration shaped like:

~~~yaml
# Illustrative application schema, not default Spring config.
trusted_issuers:
  - issuer: https://login.example.com
    jwks_uri: https://login.example.com/.well-known/jwks.json
    allowed_signing_algorithms: [RS256]
    expected_audiences:
      - https://orders.example.com
    emergency_blocked_key_fingerprints:
      - "<THUMBPRINT_OF_COMPROMISED_K1>"
    policy_version: 18
~~~

`emergency_blocked_key_fingerprints` must originate from a **trusted source**, never from JWT headers. `policy_version` stops stale configs from overwriting newer policies; production implementations can vary while still guaranteeing monotonic trust decisions.

### 10.4. Blocking `kid` alone can fall short

An attacker holding `K1_private` can:

- Keep sending `kid=K1` if RSs still trust the key.
- Mint tokens with `kid=K2` signed by K1; a sound verifier rejects them if K2 holds different key material.
- Exploit misconfigured verifiers that fall back to a default key regardless of `kid`.
- Exploit setups where the same K1 public key is also published under **another `kid`**.

Emergency containment should therefore target **public-key thumbprints / key material** wherever trusted, optionally paired with blocking `kid`. Never rely on an unverified token header alone to govern trust status.

### 10.5. `jti` denylists are insufficient once a signing key is compromised

Normally, revoking an access token by recording `iss+jti` in a denylist works well. After signing-key compromise:

~~~text
Attacker mints T_fake_1, jti=randomA.
RS denylist does not contain randomA.
Attacker mints T_fake_2, jti=randomB.
RS denylist does not contain randomB.
~~~

**You cannot denylist unknown future `jti` values one by one as your sole defense.** You need key distrust or an **independent issuance allowlist / token authorization state** that forged JWT claims cannot fabricate.

### 10.6. Issuance allowlists as a supplemental defense

A system may tie issued tokens to **authoritative server-side issuance records** (or opaque references), having RSs check that the record exists with matching issuer/client/scope/audience and active status.

Key questions to verify first:

- Is the issuance store isolated from the same compromised actor?
- What is the online lookup / stale-cache freshness budget at the RS?
- Can forged tokens reuse the `jti` of a legitimate token? Full token identity/claims or token digests must be bound per policy.
- Are write permissions to the issuance store separated from the compromised signing capability?

A weak allowlist checking only a guessable or copyable `jti` can still be bypassed. **Removing trust in the key** remains fundamental after signing-key compromise.

## 11. Key compromise and revocation propagation

Revoking a single access token, refresh token, or grant across distributed nodes is hard enough; revoking **trust in a signing key** carries an even wider blast radius.

### 11.1. Milestones and what each does *not* prove yet

| Milestone | Action | What it does **not** prove yet |
|---|---|---|
| `T_detect` | Security detects K1 exposure signal | True earliest compromise timestamp |
| `T_kms_disable` | KMS Sign / IAM disabled for K1 | That exported private key copies are gone |
| `T_as_switch` | AS begins signing with K2 | That RSs stopped trusting K1 |
| `T_jwks_publish` | Public JWKS drops K1 | That CDN/RS caches purged K1 |
| `T_rs_apply` | One RS applies K1 block policy | That all regions/instances applied it |
| `T_all_verifiers_reject` | All in-scope verifiers reject K1 | That previously read data was recovered |

### 11.2. Architecture for broadcasting key-distrust events

~~~mermaid
sequenceDiagram
    participant I as Incident Controller
    participant K as KMS/Key Registry
    participant AS as Authorization Server
    participant B as Trusted Security Event Bus
    participant R1 as Orders API
    participant R2 as Billing API
    I->>K: Disable K1 signing / mark compromised
    K-->>I: New security policy version 18
    I->>AS: Activate trusted K2, distrust K1
    AS->>B: KeyDistrust(issuer, fingerprint K1, version=18)
    B-->>R1: Security event
    B-->>R2: Security event
    R1->>R1: Persist block, evict key cache, verify readiness
    R2->>R2: Persist block, evict key cache, verify readiness
    R1-->>I: Enforcement applied
    R2-->>I: Enforcement applied
    Note over I,R2: Must actively test that K1-signed tokens are rejected
~~~

This depicts a custom **internal security control plane**, not an automatic feature of JWKS or OIDC. Never equate a message broker ACK with verified enforcement at the RS.

### 11.3. Outbox, idempotency, versioning, and snapshots

When using event-driven invalidation:

- Persist the `COMPROMISED`/`BLOCKED` decision and outbox event atomically in the same transaction.
- Deliver durably (retries, consumer checkpoints, replay).
- Make consumers **idempotent**: duplicate deliveries never corrupt trust state.
- Enforce **monotonicity**: stale policy v17 (`K1 trusted`) arriving after v18 (`K1 blocked`) never revives K1.
- **Bootstrap cleanly**: newly scaled RS instances load the latest trust snapshot before handling sensitive traffic.
- **Reconcile periodically**: compare local security policy against the authoritative registry.
- **Define fail modes**: when local trust state goes stale, RSs do not silently keep trusting K1 forever.

Never put private keys inside security events. Publish only issuer/key fingerprint, policy version, reason code, and required metadata from authenticated producers.

### 11.4. Measuring the RS exposure window

~~~text
Key compromise known at T_detect.
K1 blocked at AS at T_as_switch.
Orders API rejects K1 at T_orders.
Billing API rejects K1 at T_billing.

Enforcement lag for Billing = T_billing - T_as_switch.
~~~

Systems can target an emergency propagation SLO—for example blocking compromised keys within seconds or minutes per risk policy. That is an **internal SLA/SLO**, not an RFC guarantee. Measure P99 and the slowest node/region; low-traffic services may need synthetic probes to confirm enforcement.

### 11.5. Network partitions and fail-closed behavior

~~~text
Region A:
    Security policy v18: K1 BLOCKED.

Region B partitioned:
    Security policy v17: K1 TRUSTED.
    JWT signed with K1 still verifies mathematically.
~~~

If emergency key blocking mandates near-real-time convergence, Region B needs a **freshness deadline**. Once expired without policy updates, sensitive JWT-protected endpoints should **fail closed**. Serving "last known keys indefinitely" breaks emergency revocation commitments.

Fail-closed thresholds must be pre-approved because they trade availability for security. Above all, **never declare incident response complete** while any region still ALLOWs K1-signed tokens.

## 12. KMS/HSM and key lifecycle design to reduce compromise impact

Key management exists to **restrict who sees key material, constrain where keys run, and detect misuse**, not just to rotate secrets on a monthly calendar.

### 12.1. Safe key generation and purpose separation

A key used to sign JWT access tokens should not blindly be reused for:

- JWT ID tokens across issuers with different trust policies.
- `private_key_jwt` client assertions of an OAuth client.
- JWE payload encryption or database encryption.
- Cookie signing, CSRF secrets, or password-reset tokens.
- Shared dev/test/staging and production environments.

Key separation shrinks the **blast radius** and prevents cross-purpose confusion. Depending on profile, one issuer may sign multiple token types with the same key when strictly isolated by `typ`, `aud`, and validators—make that a deliberate choice, never an accidental shortcut.

### 12.2. Non-exportable KMS/HSM keys can still be abused

~~~text
KMS key K1 = non-exportable.
AS role holds kms:Sign permission.

Attacker compromises AS role/credentials.
    -> Can call KMS to sign attacker-controlled payloads.
~~~

Private key bytes never leave the HSM, yet **signing capability is compromised**. Enforce IAM least privilege, key-usage conditions, service identity binding, network/region bounds, key policies, anomaly detection, and `Sign` audit trails.

Investigations must distinguish:

- **Key material disclosure**: private bytes copied outside the trust boundary.
- **Sign oracle abuse**: unauthorized calls to signing APIs.
- **Policy/publisher compromise**: attacker alters public trust state or key aliases.
- **Host/application compromise**: attacker controls the token-issuing app and claims logic.

All are severe, yet require distinct containment actions.

### 12.3. Preventive controls

| Control | Security benefit |
|---|---|
| CSPRNG/KMS/HSM key generation | Avoids weak or predictable private keys |
| Keep key material non-exportable when unnecessary | Eliminates extractable secret copies |
| IAM least privilege and separation of duties | Restricts who can sign vs. alter key policy |
| Separate keys per issuer, environment, and purpose | Shrinks blast radius and cross-env leakage |
| Zero hardcoded secrets in source or artifacts | Prevents leaks via repos, build logs, binaries |
| Secret scanning + pre-commit/CI blocks | Catches accidental commits and build artifacts |
| Key-usage auditing and alerting | Spots abnormal signing rates or JWKS edits |
| Key versioning + rotation runbooks | Enables safe planned and emergency transitions |
| Controlled JWKS publishing | Prevents key substitution attacks |
| Encrypted backups + strict access/retention | Prevents leaks from old backups |
| Chaos drills and incident exercises | Measures system-wide K1 distrust convergence |

### 12.4. Why not distribute HMAC secrets to every Resource Server?

With HS256, every RS holding the verification secret can also **sign tokens**. Across multi-team, vendor, or multi-tenant environments, that massively expands trust boundaries.

When HMAC is genuinely required by profile:

- Generate secrets with sufficient CSPRNG entropy.
- Store them in a secret manager/KMS—never commit or log them.
- Isolate secrets per environment and purpose.
- Maintain rotation mechanisms to revoke old secrets across all verifiers.
- Minimize which services ever receive the secret.

Never switch JWT verification from RS256 to HS256 purely for config convenience without threat-modeling the added signing exposure.

### 12.5. Backups and restores can resurrect distrusted keys

After emergency distrust, restoring an older backup snapshot can cause:

~~~text
Current state:
    K1 = COMPROMISED, BLOCKED.

Restoring yesterday's snapshot:
    K1 = ACTIVE.
~~~

If state recovers without replaying **security revocation events / policy versions**, the AS or RS might accept K1 again. Use **monotonic security tombstones**, authoritative high-watermarks, and trust verification on restore.

## 13. DPoP holder keys and mTLS certificate-bound tokens

**Sender-constrained tokens** bind token usage to a client private key or certificate, mitigating the risk of an attacker **stealing just the bearer token string** and replaying it.

However, **if the holder key itself is compromised**, an attacker possessing both the token and signing capability can generate compliant proofs.

### 13.1. DPoP binds tokens to a client's key

In OAuth DPoP (RFC 9449):

~~~text
Client:
    holds DPoP private key D1.
    proves possession of D1 via DPoP proof JWTs.

AS:
    binds issued access token to public D1's thumbprint.

RS:
    validates DPoP proof, key binding, method, URI, freshness, and replay.
~~~

When an attacker steals only token T1 without `D1_private`, sound AS/RS verification limits replay. Once **`D1_private` leaks**, key binding loses its barrier—an attacker holding both token and key can craft valid proofs unless additional defenses intervene.

### 13.2. Mandatory DPoP proof validations

A DPoP-aware RS must validate profile constraints including:

- HTTP method `htm` and normalized target URI `htu` match the request.
- `iat` sits inside the acceptable window; `jti` checked against replay.
- `ath` binds the proof to the presented access token as required.
- Public JWK inside proof matches the token's `cnf.jkt` thumbprint when bound.
- Server-provided `nonce` matches DPoP nonce policy if required.
- Supported, secure proof signing algorithm; reject `alg=none`.

**DPoP key compromise differs from issuer signing key compromise.** Exposing D1 lets an attacker forge proofs for client D1, **not** mint arbitrary issuer-signed access tokens. Revoke D1-bound access/refresh tokens per policy and re-bind future issuances to a new key D2.

### 13.3. mTLS client authentication and certificate-bound access tokens

For mTLS-bound access tokens, the client certificate/private key proves sender identity on mTLS endpoints. If the client private key leaks:

- Impersonation risk depends on cert validity, PKI trust, TLS handshakes, and endpoint checks.
- Rotate certificates/keys, revoke trust for the client key per policy, and review active bound tokens.
- Practical effectiveness of CRL/OCSP revocation depends on verifier freshness, caching, and fail mode.
- Revoke or rebind `cnf`-bound tokens carrying that certificate fingerprint.

Never assume "we revoked the certificate" means every microservice immediately rejects bound tokens; **certificate trust propagation** is itself distributed.

### 13.4. Rotate the exact layer where the leak happened

| Incident | Fix first here | Do not mistake for |
|---|---|---|
| AS signing private key K1 leaked | AS/KMS + all RSs/RPs trusting K1 | Merely one stolen refresh token |
| DPoP private key D1 leaked | Client/device key + AS token binding + RS policy | Compromised AS signing key K1 |
| mTLS client key C1 leaked | Client cert/key, PKI, AS/mTLS trust | Merely clearing browser cookies |
| `private_key_jwt` client key leaked | Client registration public key + AS client auth | Compromised OP ID token key |
| Browser session cookie leaked | RP session store, cookie security, session revocation | Compromised AS JWT signing key |

### 13.5. Never substitute sender constraints for token revocation

When a user is disabled, a client is decommissioned, or a device holding private keys is lost, **revoke grants and tokens** too. Sender constraints mitigate token-string theft in transit/storage, rather than guaranteeing keys are unstealable or users remain authorized.

## 14. JWE encryption key compromise differs from signing key compromise

JWTs may be **signed (JWS)**, **encrypted (JWE)**, or both (nested JWT). Separate **confidentiality** from **authenticity/integrity**.

### 14.1. Signatures do not hide claims

A JWS access token carrying:

~~~json
{
  "sub": "alice-123",
  "email": "alice@example.com",
  "scope": "orders:read"
}
~~~

has a Base64url-readable payload. JWS does not conceal the email address from anyone holding the token. If an RS does not need sensitive fields, **leave them out of the token** instead of assuming "it's signed so it's encrypted".

### 14.2. JWE protects confidentiality

If a JWE encryption/decryption key leaks, an attacker can:

- Decrypt intercepted JWE ciphertexts protected by that key, depending on algorithm and key management.
- Potentially forge certain encrypted tokens if the system relies purely on symmetric AEAD without independent issuer/binding checks.
- Exploit missing checks for token type, issuer, audience, or key usage.

Still, **do not conclude** losing a decryption key automatically lets an attacker sign JWSs using a separate **AS signing private key**. In a properly validated **sign-then-encrypt** nested JWT, decrypting JWE still leaves the inner JWS signature intact against forgery.

### 14.3. Encryption-key rotation impacts older ciphertexts

Before rotating JWE keys, determine:

1. Are ciphertexts stored or looked up later under the old key?
2. Must data at rest be re-encrypted or old ciphertexts retired?
3. Which recipients hold decryption keys and how many copies exist?
4. Could previously captured ciphertexts now be decrypted?
5. Are AEAD integrity checks and strict algorithm allowlists enforced?
6. Will removing the old key break valid in-flight messages?

Confidentiality compromises require **exposure assessment over past ciphertexts**, not just killing active sessions.

### 14.4. Never reuse a key across signing and encryption

Separate `sig` vs. `enc` key purposes, usage flags, and allowed algorithms per profile. Standards enforce distinct constraints per key type; never "share one key to keep things simple" or blindly trust an unverified `use` field.

## 15. Opaque tokens and refresh tokens: not every compromise mints JWTs

An opaque access token is typically a **random reference pointing to server-side state** or an internal format opaque to RSs. If the AS generates opaque tokens with a CSPRNG and validates via server-side lookup, **losing JWT signing key K1 does not automatically let attackers mint valid opaque tokens**.

### 15.1. Risks depend on how opaque tokens are generated and validated

| Design | Impact if a key/secret leaks |
|---|---|
| Opaque random reference + authoritative DB lookup | Leaking JWT signing key cannot forge random handles; compromising the DB/token store is critical |
| Self-contained MAC-protected opaque token | Leaking MAC key can allow token forgery if format/state checks permit |
| Opaque token stored as AS hash/fingerprint | Leaking hash pepper does not trivially invert CSPRNG tokens; review entropy and verification |
| Introspection endpoint compromised | RS can be tricked by `active=true` responses depending on channel trust |
| Random refresh token directly leaked | Attacker holds credential to attempt refresh, bounded by client binding, rotation, and sender constraints |

Never say "opaque tokens revoke instantaneously" if RSs cache `active=true` introspection results; measure cache TTL and propagation lag.

### 15.2. Revoking keys vs. revoking grants/refresh families

A leaked JWT signing key requires distrusting the key across RSs/RPs. A leaked refresh token requires:

- Revoking the token, token family, or grant at the AS.
- Enforcing rotation reuse detection where implemented.
- Blocking issuance of new access tokens.
- Evaluating still-active access tokens and revocation propagation.
- Hardening storage, sender constraints, and TTLs against bearer theft.

If both signing key and refresh tokens are compromised, contain **both boundaries**. Rotating K1 does not revoke refresh token R1 unless state policies link them.

### 15.3. Key compromise can threaten both APIs and logins

If an AS signs both access tokens and ID tokens with the same key, attackers may target:

- API authorization (forged JWT access tokens), and
- RP logins/account linking (forged ID tokens if authentication/profile validation has gaps).

Evaluate every **token type and audience**, not merely `/userinfo` or Orders API.

## 16. Java/Spring Security: pin JWT keys via configuration, never via token hints

A Spring Security OAuth2 Resource Server verifies JWTs from a **trusted issuer**. Responding to key compromise requires aligning **JWKS trust state, algorithm allowlists, and policy freshness** alongside `iss`, `aud`, and `exp` validators.

### 16.1. Configuring issuer and audience

Example `application.yml`:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.com
~~~

**Never treat `issuer-uri` alone as enforcing audience, business authorization, or rapid key distrust.** Frameworks cache discovered JWKS keys according to internal cache settings—understand the exact refresh and stale behavior in use.

Orders API must verify:

~~~text
Allowed issuer:
    https://login.example.com

Expected audience:
    https://orders.example.com

Allowed signing algorithms:
    RS256 per issuer contract

Key trust:
    only currently trusted issuer public keys
    not marked in emergency blocked state

Business policy:
    authorized subject, action, order, and tenant
~~~

### 16.2. A custom validator is only **one layer**

The Java snippet below blocks flagged `kid` values **after JWT decoder signature verification**. It cannot catch an attacker changing `kid` aliases, does not flush JWKS caches itself, and **cannot substitute for removing key material K1**.

~~~java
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

@Configuration
public class OrdersJwtSecurityConfig {

    private static final String ISSUER =
        "https://login.example.com";
    private static final String JWKS =
        "https://login.example.com/.well-known/jwks.json";
    private static final String AUDIENCE =
        "https://orders.example.com";

    @Bean
    JwtDecoder jwtDecoder(EmergencyKeyPolicy keyPolicy) {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(JWKS)
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

        OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
            if (jwt.getAudience().contains(AUDIENCE)) {
                return OAuth2TokenValidatorResult.success();
            }
            return fail("Wrong audience");
        };

        OAuth2TokenValidator<Jwt> emergencyKidGuard = jwt -> {
            Object kid = jwt.getHeaders().get("kid");

            // Secondary key-ID guard only; production must also distrust
            // K1 key material inside trusted JWKS / key resolution.
            if (!(kid instanceof String)
                    || keyPolicy.isBlocked(ISSUER, (String) kid)
                    || !keyPolicy.isFreshEnough()) {
                return fail("Signing key not trusted");
            }
            return OAuth2TokenValidatorResult.success();
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(ISSUER),
                audienceValidator,
                emergencyKidGuard));

        return decoder;
    }

    private static OAuth2TokenValidatorResult fail(String reason) {
        return OAuth2TokenValidatorResult.failure(
            new OAuth2Error("invalid_token", reason, null));
    }
}
~~~

`EmergencyKeyPolicy` is a **custom application interface**, not a Spring Security class. Control its policy source, TTL, consistency, and fail mode carefully. This snippet shows:

1. Decoder allows only approved **RS256**.
2. Expected issuer is validated via the default issuer validator.
3. Orders API audience is checked explicitly.
4. Emergency key policy is consulted before accepting the JWT.
5. **Crucially, the decoder's trust set itself must purge compromised public key material** and refresh caches.

A `kid`-only blocklist is **defense in depth**, not a full fix. If K1 is republished under another alias or a verifier falls back to a default key, anchor blocks at the **public-key fingerprint / key resolver layer**.

### 16.3. Never let tokens dictate key sources

Wrong:

~~~java
// WRONG pseudocode: NEVER use in production.
String url = parseUnverifiedJwtHeader(rawToken).jku();
JWKSet keys = downloadAnyUrl(url);
verify(rawToken, keys);
~~~

Right direction:

~~~java
// Architectural pseudocode:
TrustedIssuer issuer =
    trustedIssuerRegistry.getExpectedIssuerForApi("orders-api");

KeyTrustSnapshot snapshot =
    trustStore.requireFreshSnapshot(issuer.id());

VerifiedJwt jwt = jwtVerifier.verify(
    rawToken,
    issuer.configuredJwksEndpoint(),
    issuer.allowedAlgorithms(),
    snapshot.allowedPublicKeyFingerprints());

authorizationService.requireAudience(jwt, "orders-api");
authorizationService.requireActionOnResource(jwt, action, resource);
~~~

`TrustedIssuer`, `KeyTrustSnapshot`, `VerifiedJwt`, and `jwtVerifier` are **pseudocode types**, not Spring classes. In production implementations, the key resolver and verifier must bind the actual cryptographic key used against trusted fingerprints—never sourcing trust from an unverified JWT.

### 16.4. Configuring public keys is not issuing credentials

A Resource Server needs only public verification keys; it **never needs the AS private key** to verify signatures. Asking to grant KMS signing permissions to Orders API "so it can verify JWTs" signals a broken architecture.

### 16.5. `scope` and business permissions still apply

~~~java
// Spring MVC + method security pseudocode, not a complete production app.
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
@GetMapping("/api/orders/{orderId}")
public OrderDto read(
        @PathVariable String orderId,
        Authentication authentication) {
    VerifiedActor actor =
        actorMapper.fromValidatedAuthentication(authentication);

    return orderService.readIfAuthorized(actor, orderId);
}
~~~

Even with a clean K2-signed, unrevoked JWT, the API must still verify subject/tenant/owner. Key rotation never fixes BOLA/IDOR.

### 16.6. Define clear fail modes when state services fail

If `EmergencyKeyPolicy.isFreshEnough()` loses contact with the key registry:

- Never default to `true` indefinitely.
- You may accept a local **signed/trusted snapshot** inside a strict freshness deadline.
- Past that deadline on sensitive endpoints, **fail closed** or shed traffic cleanly.
- Separate "JWT signature invalid" from "key trust service unavailable" in telemetry to avoid misleading diagnostics.

HTTP 401 vs. 503 should align with API contracts; the non-negotiable rule is **never ALLOW when required trust evidence is missing**.

## 17. Java pseudocode: issuing tokens with KMS without exposing private keys

A sound pattern lets the AS ask KMS to sign JWT bytes under **an approved purpose and issuer** instead of loading raw private keys into container memory.

~~~java
// Architectural pseudocode; NOT a specific AWS/GCP/Azure KMS SDK.
SignedToken issueAccessToken(
        VerifiedGrant grant,
        TrustedIssuer issuer,
        KeyRegistry registry,
        KmsSigner kms) {

    SigningKeyRef active = registry.requireActiveKey(
        issuer.id(), "JWT_ACCESS_TOKEN");

    issuerPolicy.requireGrantAllowed(grant, issuer);
    issuerPolicy.requireSigningKeyAllowed(active, issuer);

    JwtHeader header = JwtHeader.forApprovedAlgorithm(
        active.keyId(), "RS256", "at+jwt");
    JwtClaims claims = claimIssuer.buildBoundAccessTokenClaims(
        grant, issuer, clock.instant());

    byte[] signingInput = jwtEncoder.encodeSigningInput(
        header, claims);

    // Service can sign only under this specific key/purpose,
    // without export permission or authority over issuer trust policy.
    byte[] signature = kms.sign(
        active.kmsReference(),
        signingInput,
        "RSASSA_PKCS1_V1_5_SHA_256");

    return jwtEncoder.compose(header, claims, signature);
}
~~~

**Important:** `JwtHeader`, `JwtClaims`, `KmsSigner`, and helpers are **illustrative types**, not complete implementations. With real KMS APIs, signing algorithms, digest/prehashed inputs, and JWS signature encodings must match both KMS and JOSE specs exactly. For RSA-PSS, EC, or EdDSA, never reuse RS256 encodings.

### 17.1. What if the AS's IAM identity is compromised?

Even with non-exportable KMS keys, an attacker holding `Sign` permissions can forge payloads. Mitigate this with:

- IAM roles restricted to keys matching the exact purpose/issuer and network/origin constraints where supported.
- Separation of duties between **Sign** and **Disable/Rotate/Publish JWKS**.
- Immutable audit logs shipped to an isolated account the signing role cannot alter or delete.
- Alerts on request spikes, unexpected principals, regions, or key versions.
- Putting a trusted token-issuance policy tier ahead of KMS rather than exposing raw arbitrary-byte signing to broad callers.

### 17.2. Re-issuing keys cleanly after compromise

Workflow pseudocode:

~~~text
Incident declares K1 compromised.
    |
Security disables K1 Sign privilege.
    |
KMS generates non-exportable K2.
    |
Key Registry marks K2 pending.
    |
JWKS publishes K2 public to trusted endpoint.
    |
AS switches token issuance to K2.
    |
Security policy blocks K1 verification in RS/RP.
    |
Every verifier applies monotonic policy version.
    |
Test tokens signed K1 => REJECT.
Test tokens signed K2 => ACCEPT (with valid claims).
    |
Close incident only after enforcement evidence.
~~~

Never reuse old key bytes behind a new `kid`. Never restore K1 from backups once marked compromised.

### 17.3. Key-protection flow

~~~mermaid
flowchart TD
    A[Verified OAuth Grant] --> B[AS Issuance Policy]
    B --> C[Trusted Key Registry]
    C --> D[KMS Sign by constrained IAM role]
    D --> E[JWT K2]
    E --> F[Resource Server]
    F --> G[Trusted Issuer + JWKS + Key Trust]
    G --> H{K2 still trusted and token valid?}
    H -- No --> X[Reject / fail closed]
    H -- Yes --> I[Business authorization]
    I --> J{Allowed on resource?}
    J -- No --> X
    J -- Yes --> K[Allow]
    L[Security Incident Controller] --> M[Monotonic Emergency Block K1]
    M --> G
~~~

This diagram underscores that **key trust** and **business authorization** are two separate gates—requests must pass both.

## 18. Data, auditing, and event-driven distrust in distributed systems

An incident does not end when an operator updates config on one AS node. Every verifier must converge on the same **security policy** without older snapshots or replicas rolling it back.

### 18.1. Illustrative key registry schema

~~~sql
-- Conceptual internal schema; not a JOSE/OAuth standard table.
CREATE TABLE signing_keys (
    issuer_id VARCHAR(256) NOT NULL,
    key_fingerprint VARCHAR(256) NOT NULL,
    key_id VARCHAR(128) NOT NULL,
    kms_key_reference VARCHAR(512),
    algorithm VARCHAR(32) NOT NULL,
    purpose VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    activated_at TIMESTAMP,
    blocked_at TIMESTAMP,
    security_version BIGINT NOT NULL,
    PRIMARY KEY (issuer_id, key_fingerprint)
);

CREATE TABLE security_events_outbox (
    event_id VARCHAR(128) PRIMARY KEY,
    issuer_id VARCHAR(256) NOT NULL,
    aggregate_fingerprint VARCHAR(256) NOT NULL,
    event_type VARCHAR(64) NOT NULL,
    security_version BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    published_at TIMESTAMP NULL
);
~~~

Status values may be defined as:

~~~text
PENDING
ACTIVE
RETIRING
RETIRED
COMPROMISED
BLOCKED
~~~

**Never allow `BLOCKED -> ACTIVE`** merely because an older backup or management API replays `ACTIVE`. To recover, provision a **new key generation**, never resurrect compromised key material K1.

### 18.2. Policy and outbox transaction

~~~sql
-- Transaction pseudocode; requires authz, version locking, row-count check.
BEGIN;

UPDATE signing_keys
SET status = 'COMPROMISED',
    blocked_at = CURRENT_TIMESTAMP,
    security_version = :next_version
WHERE issuer_id = :issuer_id
  AND key_fingerprint = :fingerprint
  AND status <> 'COMPROMISED'
  AND security_version < :next_version;

INSERT INTO security_events_outbox (
    event_id,
    issuer_id,
    aggregate_fingerprint,
    event_type,
    security_version,
    created_at
) VALUES (
    :event_id,
    :issuer_id,
    :fingerprint,
    'SIGNING_KEY_DISTRUST',
    :next_version,
    CURRENT_TIMESTAMP
);

COMMIT;
~~~

In production, **avoid inserting an event when the `UPDATE` modified zero rows** if exact state transitions matter. Rely on transactions, unique event IDs, optimistic locking/row locks, or equivalent concurrency control.

### 18.3. Secret-free event schema

~~~json
{
  "event_id": "evt-key-2026-001",
  "type": "SIGNING_KEY_DISTRUST",
  "issuer_id": "login-prod",
  "public_key_thumbprint": "thumbprint-of-K1",
  "kid_hints": ["issuer-k1"],
  "policy_version": 18,
  "reason_code": "PRIVATE_KEY_EXPOSURE",
  "occurred_at": "2026-11-23T03:00:00Z"
}
~~~

This is an illustrative internal event, **not an RFC standard event**. Producers must be authenticated and authorized to modify issuer trust policies. Verifiers must separate **distrust events** from **key-addition events** so unauthorized publishers cannot inject `"KX trusted"`.

### 18.4. Consumer version and idempotency handling

~~~java
// Pseudocode: Store, EventVerifier, BrokerOffset are helpers.
void applyEmergencyKeyEvent(SecurityEvent event) {
    eventVerifier.requireTrustedPublisher(event);
    eventVerifier.requireValidSchemaAndIssuer(event);

    trustPolicyStore.transaction(() -> {
        TrustState current = trustPolicyStore.lockIssuer(event.issuerId());

        if (event.policyVersion() <= current.version()) {
            return; // duplicate or stale event
        }

        if (!"SIGNING_KEY_DISTRUST".equals(event.type())) {
            throw new UnsupportedSecurityEventException();
        }

        trustPolicyStore.blockFingerprint(
            event.issuerId(),
            event.publicKeyThumbprint(),
            event.policyVersion());

        // Block stale trust immediately rather than relying only on cache eviction.
        trustedJwksCache.invalidateIssuer(event.issuerId());
    });

    brokerOffset.ackAfterDurableApply(event.eventId());
}
~~~

**Atomicity** across durable state, cache eviction, and broker acks depends on implementation details. When `invalidateIssuer` cannot join the DB transaction, enforce **policy-version/fingerprint checks on every verification request** or reconcile before allowing traffic. Never declare "exactly-once" solely from a broker flag.

### 18.5. Preventing trust cache fill races

~~~text
t0: RS begins fetching old JWKS containing K1.
t1: Event v18 BLOCKED K1 arrives; RS clears cache.
t2: Slow fetch from t0 finishes and writes old JWKS with K1 into cache.
t3: Attacker submits token signed with K1.
~~~

Resolvers trusting raw caches suffer a **stale cache fill** race. Prevent this by:

- Versioning trust snapshots with high-watermarks.
- Isolating **monotonic deny/block state** from potentially stale JWKS caches.
- Rejecting cache writes carrying older versions than security policy v18.
- Checking deny policies directly inside verifiers or trusted key resolvers.
- Failing closed whenever policy freshness cannot be confirmed.

### 18.6. Bootstrapping a new RS instance

Autoscaled instances launched from older images may hold public K1 in bundled caches. Before joining the load balancer:

1. Load the **trusted security policy snapshot** with the current high-watermark.
2. Sync JWKS from the trusted issuer.
3. Confirm K1's fingerprint is blocked even if present in local artifacts.
4. Set readiness `true` only once policy freshness meets thresholds.
5. Consume/replay events starting from the snapshot watermark—never subscribe at `latest` and skip prior blocks.

An instance treating "empty cache = every key is fine" creates a dangerous fail-open gap.

## 19. Observability, metrics, and data protection

### 19.1. Key metrics

| Metric | Question answered |
|---|---|
| `kms_sign_calls_by_key_principal` | Who calls sign, from where, at what rate? |
| `jwt_signer_key_version` | Which key/version is the AS signing with? |
| `jwks_publication_version` | What version is the public JWKS serving? |
| `rs_key_trust_policy_version` | Have RSs applied the latest emergency policy? |
| `compromised_key_rejections` | Are verifiers actively rejecting K1 tokens? |
| `last_trust_sync_age` | How stale is a node's current trust state? |
| `key_event_consumer_lag` | Is the event bus or consumer lagging? |
| `jwt_signature_or_alg_errors` | Are forged tokens or config mismatches spiking? |
| `access_token_minted_without_issuance_record` | Are there signs of issuer signing abuse where issuance logs are authoritative? |
| `sensitive_actions_by_claimed_subject` | Are anomalous API actions occurring per actor/tenant? |

Never report **"average propagation 100 ms" as proof of safety** if an RS in a distant region still ALLOWs K1 for minutes. Track **P95/P99, outliers, and maximum stale age**.

### 19.2. What to log vs. what to exclude

Acceptable fields per policy:

~~~text
traceId
trustedIssuerId
keyReference or publicKeyFingerprint
clientRegistrationId
tokenType
resourceServerId / region
policyVersion
validationDecision=ALLOW|REJECT
rejectionCategory=KEY_BLOCKED|UNKNOWN_KID|ALGORITHM_REJECTED
securityEventId
issuedAt/expiry category where allowed
~~~

Never log:

~~~text
privateSigningKey
HMACSecret
DPoPPrivateKey
mTLSPrivateKey
Authorization: Bearer <ACCESS_TOKEN>
refresh_token=<REFRESH_TOKEN>
client_secret=<SECRET>
IDToken=<SIGNED_JWT_WITH_PII>
KMS credential
~~~

Even public key fingerprints, `kid`, issuer, subject, IP, and `clientId` can be sensitive metadata. Enforce retention limits, access controls, and minimization; keep raw JWTs out of crash dumps and stack traces.

### 19.3. Avoid logging raw JWTs as forensic evidence

Raw JWTs often contain personal data and double as bearer credentials when they are access tokens. During investigations:

- Reference tokens via trusted token IDs or **HMAC token fingerprints** keyed by a dedicated audit key.
- Log signature verification metadata, public key fingerprints, and claim categories.
- When malicious samples must be retained for analysis, isolate them in restricted evidence vaults with tight retention and access control.
- Never paste raw tokens or private keys into shared issue trackers.

Never treat an **unkeyed SHA-256 hash of a token** as anonymous; depending on token type and entropy, correlation attacks may still apply. Keyed HMACs work better for log correlation.

### 19.4. A single dashboard never proves containment

Seeing this metric:

~~~text
AS signing_key = K2
~~~

only shows an AS instance reports issuing under K2; it does not verify:

- Whether another AS instance still signs with K1.
- Whether KMS Sign access for K1 is blocked against attackers.
- Whether RS caches still accept K1.
- Whether RPs reject K1 ID tokens.
- Which data was already accessed prior to containment.

Only **direct enforcement evidence** backed by a complete inventory proves an incident is contained.

## 20. Threat model: mistakes that amplify key compromise

| Threat / mistake | Consequence | Essential control |
|---|---|---|
| **Private signing key leaked** | Attacker mints validly signed JWTs/ID tokens | Emergency distrust across all verifiers |
| **HMAC secret shared across RSs** | Compromising one RS grants token-minting power | Asymmetric signatures or strict secret scoping |
| **KMS `Sign` IAM compromised** | Attacker signs without exporting key bytes | Least-privilege IAM, key policy, KMS audit |
| **JWKS publisher compromised** | Attacker swaps public keys trusted by RSs | Secure publishing, issuer binding, change review |
| **Issuer discovery hijacked** | Verifier pulls JWKS from rogue source | Trusted issuer metadata, TLS, config integrity |
| **Arbitrary `jku`/`x5u` honored** | Loads attacker key or triggers SSRF | Ignore untrusted URL headers; pin key sets |
| **`alg=none` accepted** | Unsigned tokens treated as valid | Strict algorithm allowlist, vetted library |
| **HS/RS algorithm confusion** | Public key used as HMAC secret | Pin key type and approved algorithms |
| **Confusing `kid` with trust** | Untrusted keys accepted under matching `kid` | Bind to trusted issuer / key fingerprint |
| **Rotating `kid` without new key bytes** | Attacker keeps signing with K1 private | Generate fresh K2, verify distinct fingerprint |
| **Sharing keys across dev/prod** | Staging leak breaks production | Strict per-environment and per-purpose keys |
| **JWE decryption key leaked** | Confidentiality of encrypted claims lost | Data breach response, re-encryption/key renewal |
| **DPoP holder key leaked** | Attacker forges DPoP proofs for bound tokens | Revoke bound tokens/keys, device containment |
| **mTLS client key leaked** | Attacker impersonates client cert holder | Cert rotation, revocation, token rebinding |
| **`private_key_jwt` client key leaked** | Client impersonation at token endpoint | Rotate client key, block old assertions |
| **Signing keys inside Docker images** | Registry/image readers extract keys | Non-exportable KMS/HSM, image scanning |
| **Secrets leaked into logs** | Secrets replicated across SIEM/analytics | Redaction, strict ACLs, key rotation |
| **Private keys inside old backups** | Leaks/restores keep old keys exposed | Encrypted backups, retention, emergency purge |
| **Stale JWKS caches holding K1** | RSs keep trusting forged tokens after AS rotation | Emergency invalidation and policy freshness |
| **Stale CDN JWKS cache** | Delayed propagation across verifiers | CDN purge + propagation telemetry |
| **New RS consumes events from `latest`** | Misses pre-startup K1 blocklist | Snapshot/replay/high-watermark readiness |
| **Out-of-order trust events** | `ACTIVE` v17 overwrites `BLOCKED` v18 | Monotonic versioning and tombstones |
| **Cache-fill race** | Stale fetch puts K1 back after eviction | Version-checked cache writes + separate deny state |
| **Network partition fails open** | Partitioned region trusts K1 indefinitely | Freshness deadlines / fail-closed policy |
| **Denylisting a single `jti`** | Attacker mints new tokens with fresh `jti`s | Distrust signing key or enforce issuance state |
| **Filtering only `iat > T_detect`** | Attacker backdates `iat` on forged JWTs | Never trust self-asserted claims as provenance |
| **Revoking refresh tokens only** | Forged K1 JWTs remain accepted at RSs | Manage signing key trust independently of grants |
| **Authorizing solely from JWT role claims** | Forged admin role grants resource access | Token trust + live server-side resource/role policy |
| **OP and AS share one signing key** | Login and API security collapse together | Key separation or cross-profile incident response |
| **Emergency rotation causes outage** | RSs reject all traffic before receiving K2 | Pre-tested push/fallback without re-trusting K1 |

### 20.1. Never draw conclusions from a single generic "401"

A forged token might fail at Orders API because of **wrong audience**, not because Orders API blocked K1. Verifying emergency distrust requires controlled comparison tests:

~~~text
T_K1:
    valid claims for Orders API, signed by K1 -> REJECT because K1 is blocked.

T_K2:
    matching claims, signed by K2 -> ACCEPT if grant/policy passes.

T_wrong_aud:
    signed by K2, wrong aud -> REJECT due to audience mismatch.
~~~

Only once failure reasons and fixtures are verified can you confirm **key trust converged**.

### 20.2. Never fall back to trusting unknown keys

A custom verifier must never do:

~~~text
if kid not found:
    download arbitrary key URL from JWT
    or skip verification
    or try every HMAC secret
~~~

Always **reject** if no matching key exists in the **allowed trust set**; refresh JWKS only against configured issuer URLs and algorithm policies, never under direction from an untrusted JWT.

## 21. Test matrix for key compromise, rotation, and propagation

A single unit test passing for K2 JWT verification is not enough. Test **signing paths**, **verification paths**, **key distribution**, and **incident lifecycles**.

### 21.1. JWT/JWS verification

| Test case | Expected result |
|---|---|
| Valid K2 JWT with matching issuer/audience | Passes token validation, proceeds to business authorization |
| Pre-incident K1 JWT after K1 marked BLOCKED | RS rejects per key trust policy |
| Attacker-signed K1 JWT with future `exp` post-emergency | RS rejects despite valid claims and timestamps |
| K1 JWT with backdated `iat` prior to detection | RS rejects; refuses to trust backdated `iat` |
| K1 JWT carrying swapped `kid` yet identical K1 bytes | RS rejects via trust resolver / key fingerprint |
| JWT with `alg=none` | Rejected |
| JWT with `alg=HS256` on RS256-only RS | Rejected without HS/RS confusion |
| JWT `jku` pointing to attacker URL | Never fetches or trusts arbitrary URL |
| JWT `x5u` pointing to internal metadata service | No SSRF; rejects untrusted key source |
| JWT matching no key in trust set | Rejected |
| Validly signed K2 JWT with wrong `iss` | Rejected |
| Validly signed K2 JWT with wrong `aud` | Rejected |
| Expired K2 JWT or future `nbf` | Rejected |
| JWT ID token sent as access token | RS rejects wrong token type/audience |
| JWT access token sent to OIDC client as ID token | Client rejects wrong token type/profile |
| Issuer A token using `kid` identical to Issuer B | Never mixes key sets across issuers |
| Key K1 listed under two `kid` aliases in JWKS | Every reference to K1 material is blocked |
| Valid K2 token with `scope=admin` lacking resource permission | Denied by business policy |

### 21.2. KMS, CI/CD, and key lifecycle

| Test case | Expected result |
|---|---|
| AS calls `KMS Sign` for authorized issuer/purpose | Permitted only for its designated key |
| RS attempts `KMS Sign` | Denied; RS handles public verification keys only |
| Non-AS IAM role attempts export/sign on K1 | Denied and triggers alert |
| Non-exportable KMS key | No API exposes raw private bytes |
| `KMS Sign` from anomalous region/role | Triggers alert and containment workflow |
| Build artifact contains private key/secret | Pipeline security gate fails |
| Secret scanner detects private JWK in git repo | Alerts; executes compromise response beyond rewriting git history |
| K1 rotated to K2 sharing identical fingerprint | Test fails: key material unchanged |
| Planned K1 rotation with unexpired valid tokens | Accepts K1 per overlap policy until retirement |
| Emergency compromise of K1 | Distrusted across all verifiers within SLO |
| Old backups retain K1 private key post-incident | Enforces retention purge/isolation; prevents reuse |
| Snapshot restore shows K1 ACTIVE | Reconciliation blocks K1 resurrection |
| KMS alias switched back to K1 post-emergency | Policy/registry prevents reusing K1 |
| Untrusted pipeline pushes JWKS update | Key-set modification rejected |

### 21.3. Distributed JWKS and Resource Servers

| Test case | Expected result |
|---|---|
| AS removes K1 from JWKS | Every RS/RP updates trust within SLO |
| CDN serves stale JWKS still holding K1 | CDN purge or local blocklist rejects K1 |
| RS local JWKS cache retains K1 beyond TTL | Freshness policy detects and blocks |
| RS receives duplicate distrust events | Idempotent; policy version never decreases |
| RS receives `ACTIVE v17` after `BLOCKED v18` | Never restores K1 |
| Slow v17 JWKS fetch completes after v18 event | Cache fill does not re-trust K1 |
| Newly scaled RS boots from stale image holding K1 | Readiness requires policy snapshot v18 or fails closed |
| RS restarts while event bus is unreachable | Uses safe snapshot/fallback and configured fail mode |
| Region B partitioned for 20 minutes | Stops ALLOWing K1 once freshness budget expires |
| Consumer crashes after DB apply before broker ack | Replays safely without regression |
| Outbox publish fails after DB commit | Retries/reconciles so event reliably reaches consumers |
| Stale policy registry read replica | Enforces consistency/freshness guarantees |
| Rogue RS omitted from event consumer group | Inventory/audit catches unpatched verifier |
| JWKS URI redirects to untrusted host | Rejects cross-origin redirect / enforces TLS policy |
| RP login verifier retains K1 after APIs block it | Test fails if K1 ID tokens remain accepted against scope |

### 21.4. Other key types and token security

| Test case | Expected result |
|---|---|
| Public JWK downloaded from JWKS | Normal behavior; not flagged as a private-key leak |
| Private JWK containing `d` exposed publicly | High-severity incident; immediate emergency distrust |
| Client `private_key_jwt` private key compromised | AS blocks old assertions and rekeys client |
| DPoP-bound token string stolen without private key | RS proof/binding blocks replay |
| DPoP holder key compromised | Revokes/rebinds tokens and investigates device/client |
| DPoP proof mismatched `htu`/`htm`/`ath` | Rejected |
| DPoP proof `jti` replayed | Rejected per replay/nonce policy |
| mTLS client certificate/key compromised | Cert/key rotated; endpoint trust updated |
| JWE decryption key leaked | Assesses past ciphertext exposure; re-encrypts where needed |
| High-entropy opaque refresh token after JWT key rotation | Survives unless grant/token state explicitly revoked |
| Introspection returns `active=true` with wrong audience | RS still rejects |
| Valid K2 access token with matching scope targeting another tenant | Denied by business authorization |
| Both signing key K1 and refresh family compromised | Addresses both key trust and grant/token revocation |

### 21.5. Designing a meaningful chaos drill

1. Provision test **fixture keys K1/K2** strictly in non-production (never touch production keys).
2. Issue valid test JWTs with K1 (`iss`, `aud`, `scope`, `exp`) and confirm test RSs accept them pre-incident.
3. Mark K1 `COMPROMISED/BLOCKED` in the authoritative registry and record the commit timestamp.
4. Ensure AS switches off K1 and signs fresh valid JWTs under K2.
5. Send both pre-existing K1 tokens and backdated self-signed K1 tokens to **every** verifier in scope.
6. Simulate event-broker stalls in one region, stale RS JWKS caches, and stale CDN caches retaining K1.
7. Scale out a fresh RS node from a pre-incident container image and check readiness / snapshot enforcement.
8. Inject duplicate/out-of-order events and cache-fill races.
9. Assert **every RS rejects K1**, while valid K2 tokens pass crypto checks and still honor business authorization.
10. Measure propagation lag from commit to the slowest node/region.
11. Observe fail-closed behavior during unsynchronized partitions against SLO targets.
12. Verify logs, traces, and reports contain **zero private keys or raw JWT tokens**.

**Never attempt to mint tokens with a suspected compromised key against real production APIs** outside explicitly authorized red-team exercises. Conduct drills with isolated fixtures and approved change controls.

## 22. Reasoning scenarios: pinpointing the affected key and boundary

### Scenario A — Public JWKS downloaded externally

Security observes external requests downloading `https://login.example.com/.well-known/jwks.json`, containing RSA `n`, `e`, and `kid`.

**Question:** Is this a signing private-key leak?

**Answer:** Not by itself. JWKS public keys are intentionally **published so RSs/RPs can verify signatures**. Still confirm no private fields (`d`) leaked, no key substitution occurred, and metadata publishing remains secure.

### Scenario B — Private key found in CI build artifact

A build artifact contained `private-key.pem` from the production AS and several developers downloaded it.

**Question:** Is deleting the artifact enough?

**Answer:** No. Assume the key material is compromised; identify who accessed it, revoke signing capability, generate fresh K2, distrust K1 across all RSs/RPs, and audit potential forged tokens and API activity. Deleting the file does not erase downloaded copies.

### Scenario C — KMS blocks private-key export

K1 is non-exportable in KMS, yet an attacker compromised an IAM role authorized to call `Sign`.

**Question:** Can the team claim "no compromise because the private key never left KMS"?

**Answer:** No. The attacker abused the **signing capability** to produce valid signatures. Revoke the IAM access, audit KMS usage, fix issuance boundaries, and rotate/distrust K1 per incident scope.

### Scenario D — Backdated JWT forged prior to detection time

Security discovered K1 exposure at 10:00. At 10:05 an attacker signs a JWT backdated to `iat=09:00`.

**Question:** May RSs accept all tokens with `iat < 10:00`?

**Answer:** No. An attacker holding K1 can forge any `iat`. Distrust K1 completely or enforce independent issuance provenance; detection time never proves when a token was truly issued.

### Scenario E — Swapping `kid` while reusing the same private key

The AS changes `kid=issuer-2026-11` to `kid=issuer-2027-01` while still signing with `K1_private`.

**Question:** Is the compromise fixed?

**Answer:** No. The underlying key material is still K1, so the attacker can keep signing valid tokens. K2 must have genuinely new key material, a new fingerprint, and isolated signing permissions.

### Scenario F — AS stops signing with K1 while Orders API trusts cached K1

The AS switched to K2; Orders API caches JWKS containing K1 for another 30 minutes.

**Question:** Can an attacker still use forged K1 JWTs?

**Answer:** Yes, as long as the RS trusts K1's signature and the attacker supplies compliant claims. Push emergency block/cache invalidation to RSs rather than changing only AS issuance.

### Scenario G — Signed JWT absent from AS issuance logs

Orders API receives a K1-signed JWT with `jti=X123`, which does not appear in the AS issuance database.

**Question:** Is this definitely a forgery?

**Answer:** It is a strong red flag, though first verify whether logs/stores are authoritative and complete. After signing-key compromise, an independent issuance allowlist aids blocking and forensics rather than relying on sampled logs.

### Scenario H — K1-signed JWT carrying admin scope

An attacker signs a token with private K1 setting `scope=admin` and `aud=orders-api`.

**Question:** Are signature, audience, and scope checks enough?

**Answer:** Not once K1 lost trust—those claims are attacker-chosen. The RS must distrust K1 and independently enforce business authorization over actions, resources, and tenants.

### Scenario I — `jti` denylist blocks T1

Security denylists `jti=T1`. The attacker holding K1 mints T2 with `jti=T2`.

**Question:** Can denylisting individual `jti` values stop forgery?

**Answer:** No. The attacker can generate endless fresh `jti` values. Distrust K1 across verifiers or require strong independent issuance records rather than chasing individual `jti`s.

### Scenario J — Verifier fetches JWK URL from token header

A JWT header sets `jku=https://attacker.example/jwks.json`. The verifier downloads that key and accepts the signature.

**Question:** What vulnerability is this?

**Answer:** Key-source trust confusion. An unverified JWT must never pick its own public key trust anchor; doing so also risks SSRF. Trust JWKS strictly from vetted issuer configuration.

### Scenario K — HS256 secret shared with an external vendor

Orders API uses HS256 and shares its HMAC secret with a vendor so the vendor can verify tokens.

**Question:** What happens if the vendor is breached?

**Answer:** Holding the shared secret enables the vendor (or its attacker) to forge MACs like the issuer. Switch external/multi-party RS verification to asymmetric signing with key separation, or at minimum rotate and restrict secret holders while investigating.

### Scenario L — JWE decryption key compromised

A recipient's private JWE decryption key leaks, while inner JWTs are signed by a separate uncompromised signing key.

**Question:** Can the attacker automatically sign forged valid ID tokens?

**Answer:** Not from knowing the decryption key alone. Ciphertext **confidentiality** is compromised; inspect inner JWS verification settings and data exposure without conflating decryption with signing.

### Scenario M — DPoP token string stolen without holder key

An attacker steals a DPoP-bound access token yet does not possess DPoP private key D1.

**Question:** Can it be replayed like a plain bearer token?

**Answer:** Not if AS/RS properly enforce sender constraints—the attacker lacks valid proofs bound to the token and HTTP requests. Still retain revocation policies rather than assuming D1 can never be stolen.

### Scenario N — DPoP holder key also compromised

An attacker obtains both the DPoP token and `D1_private`.

**Question:** Does DPoP still prevent replay completely?

**Answer:** No. The attacker can sign valid proofs unless other controls block them. Revoke/rebind affected tokens, replace D1, and investigate device compromise. Issuer signing key K1 is not automatically exposed.

### Scenario O — Client `private_key_jwt` key stolen

Client `expense-sync` uses `C1_private` to sign client assertions, and an attacker steals C1.

**Question:** Can the attacker directly mint arbitrary JWT access tokens for every API?

**Answer:** Not directly. C1 authenticates that **client**, not the issuer's access-token signing key. Still, the attacker can impersonate that client at the AS within its registered grants/scopes to obtain real tokens. Rotate the client key, block old assertions, and audit issued grants.

### Scenario P — mTLS certificate revoked while RS holds stale status

A client mTLS private key C1 leaks and the CA revokes its cert, yet one verifier skips revocation checks or serves stale cache.

**Question:** Is the certificate blocked across all endpoints automatically?

**Answer:** No. Certificate revocation and trust propagation depend on PKI/verifier enforcement and caching. Verify every relevant AS/RS endpoint and token binding.

### Scenario Q — One region misses the emergency distrust event

Region A applies `K1=BLOCKED`, while partitioned Region B still runs on `K1=TRUSTED`.

**Question:** Can the incident be closed as contained?

**Answer:** No while Region B can accept K1 tokens. Enforce freshness deadlines / fail-closed policy or isolate traffic until convergence passes SLO.

### Scenario R — Stale event resurrects K1

Security event v18 blocked K1, then delayed snapshot v17 (`ACTIVE`) arrives and overwrites state.

**Question:** How is this fixed?

**Answer:** Use monotonic security versions, tombstones, and idempotent handlers so stale trust state never overrides an emergency block. If new signing is needed, issue a fresh key rather than restoring K1.

### Scenario S — Valid signature, wrong resource owner

A valid, unrevoked K2 JWT has `orders:read`, yet the user queries another tenant's order.

**Question:** Does key security prevent this on its own?

**Answer:** No. The RS must enforce owner/tenant/action/resource authorization. A valid signature is only one layer, never blanket authorization across resources.

### Scenario T — Staging signing key leaks while shared with production

Security discovers the staging private key leaked, and staging/production share key fingerprint F1.

**Question:** Is rotating staging alone sufficient?

**Answer:** No, because production trusts identical key material F1. Contain and rotate production's trust domain immediately—this underscores why keys must be separated by environment from day one.

### Scenario U — OP key compromise and OIDC login

OP signing key K1 leaks, and an RP verifies ID tokens from K1 to authenticate `sub`.

**Question:** Is every callback instantly hijacked?

**Answer:** Not automatically—RPs still check `state`, `nonce`, authorization codes, PKCE, and issuer bindings. Even so, forged ID tokens pose severe risk if any path trusts K1 directly. Distrust K1 immediately and audit flows/logins.

### Scenario V — Pre-incident K1 JWT already expired while cache trusts K1

An older K1 token passed `exp`, though RS caches still retain public K1.

**Question:** Can that expired token be replayed?

**Answer:** If the RS checks `exp` properly, that specific old token fails. However, an attacker with `K1_private` can sign **fresh tokens** with future `exp` claims. That is why K1 must be distrusted rather than waiting for older tokens to expire.

### Scenario W — TLS server private key compromised

A TLS 1.3 server private key leaks, and ops declares "all past recorded HTTPS traffic can now be decrypted."

**Question:** Is that conclusion accurate?

**Answer:** Not by default. TLS 1.3 provides forward secrecy for properly negotiated sessions, so long-term key disclosure does not automatically decrypt recorded history. Still revoke/rotate certificates and inspect active impersonation exposure and configuration.

### Scenario X — Restoring an older key registry snapshot

After blocking K1 in an emergency, ops restores a registry snapshot where K1 is still `ACTIVE`.

**Question:** How must the system behave?

**Answer:** Reconcile against the authoritative security high-watermark, replay `BLOCKED` events, and forbid older snapshots from reviving K1. Verifiers lacking fresh state must fail closed per policy.

## 23. Playbook for responding to a compromised JWT issuer signing key

When an AS/OP private signing key may be compromised, handle the event as **loss of a trust anchor**, never merely as one stolen token.

### 23.1. Phase 1 — Verify and contain further exposure

1. Pinpoint the **exact affected key material/capability** using fingerprints, KMS references, issuers, and the key registry.
2. Restrict investigation access; never copy raw private keys into chats or tickets.
3. Trace exposure vectors: git repos, artifacts, host memory, VM snapshots, CI logs, KMS IAM, JWKS publishers, developer laptops.
4. Preserve forensic logs across KMS, AS, RS, CI/CD, registry, and access trails per retention policy.
5. Confirm compromised environments are **isolated before generating or distributing K2**—otherwise K2 risks immediate leakage.

### 23.2. Phase 2 — Contain signing capability

~~~text
Compromised K1_private exported?
    -> Cannot erase external copies by deleting origin host.
    -> Must distrust public K1 across all verifiers.

Compromised KMS Sign role?
    -> Disable/revoke IAM capability and audit access policies.
    -> Plan key rotation and review prior signatures.

Compromised JWKS publisher?
    -> Restore metadata/key trust from verified sources.
    -> Hunt for key substitution; verify issuer discovery.
~~~

Once raw key bytes were exported, merely **disabling the KMS key** stops nothing if external copies exist. Public trust in K1 must be removed at every RS and RP.

### 23.3. Phase 3 — Mint K2, switch issuance, block K1

- Generate clean K2 inside a verified KMS/HSM/CSPRNG with strict purpose and algorithm controls.
- Separate issuer signing permissions from key publishing and RS trust management.
- Publish public K2 via trusted JWKS/configuration paths.
- Cut AS issuance over to K2; stop K1 signing.
- **Block K1's fingerprint** across all relevant verifiers—do not wait for K1 tokens to expire if outside emergency objectives.
- Flush JWKS, CDN, and local caches; handle lagging regions/deployments.
- Enforce readiness checks and fail-closed modes for verifiers lacking up-to-date security policies.

When sacrificing availability to halt forged tokens on sensitive APIs, follow pre-authorized approval and communication protocols—never fail open secretly.

### 23.4. Phase 4 — Grants, sessions, and credential lifecycles

Key-trust revocation and token/grant revocation are **complementary**, not interchangeable.

1. Evaluate access/ID tokens minted during K1's exposure window; K1 tokens may no longer be trustworthy.
2. Force RP re-login wherever OIDC authentication assurance was impacted.
3. Revoke refresh grants or bump session security epochs when credential theft or forged-token escalation is plausible.
4. Audit affected `client_id`, `sub`, `aud`, `scope`, token exchanges, and delegated tokens.
5. Check whether sibling client secrets, DPoP keys, or mTLS keys lived on the same compromised host or secret store.
6. Monitor resource-level authorizations and harden APIs against replay and forgery.

**Never promise** that "rotating the signing key revokes all refresh tokens" or "revoking refresh tokens prevents K1 forgery". They govern separate trust boundaries.

### 23.5. Phase 5 — Verify convergence, not just metadata edits

Incident containment verification checklist:

~~~text
[ ] K1 signing / IAM capability disabled or isolated.
[ ] Zero AS nodes still minting with K1.
[ ] Public K2 distributed to all in-scope verifiers.
[ ] All inventoried RSs/RPs reject K1 JWTs carrying valid-looking claims.
[ ] Tested K1 tokens with backdated iat and unexpired future exp.
[ ] JWKS, CDN, and sidecar caches reflect updated policy.
[ ] Partitioned regions enforce fail mode within freshness budget.
[ ] No stale event or replay resurrects K1 trust.
[ ] Valid K2 tokens pass signature, issuer, and audience checks.
[ ] Resource, action, and tenant authorization continue enforcing rules.
[ ] Suspicious API access monitoring and incident audits active.
~~~

You cannot verify **every** consumer cleanly if your inventory is incomplete. Track inventory coverage, hunt unknown consumers, and state unverified gaps transparently instead of claiming "100% done".

### 23.6. Phase 6 — Forensics and accountability

Exposure may predate detection; examine:

- API calls using suspicious K1 tokens, especially anomalous scopes, audiences, or `sub`s.
- Sensitive account links, privilege grants, transfers, and approvals executed in window.
- Tokens or sessions lacking trusted issuance records.
- Read or exfiltrated data (already-exposed data cannot be "revoked").
- Root exposure vectors: IAM, repos, build artifacts, backups, hosts, secret managers.
- Regulatory, partner, or user notification duties per policy and law.

Rejecting K1 tokens post-incident does not undo past unauthorized reads or mutations. Incident closure requires **assessing user and data impact**, not stopping once JWKS updates.

### 23.7. Phase 7 — Post-mortem and recurrence prevention

- Isolate keys by purpose, issuer, and environment.
- Migrate signing to least-privilege KMS/HSM.
- Harden CI/CD pipelines, JWKS publishers, and developer access.
- Upgrade key inventories, audit trails, and automated secret scanning.
- Establish emergency trust-propagation SLOs.
- Add automated regression tests for K1 rejection, K2 acceptance, and stale caches.
- Run multi-region key-compromise game days.
- Shorten token TTLs where practical alongside stateful revocation and object authorization.
- Add independent issuance logs/checks to detect abnormal signing calls.

Never treat "shortening rotation from 90 days to 30 days" as complete remediation; if CI still leaks artifacts, every rotated key leaks too.

## 24. Anti-compromise design checklist

1. **Identify key types:** JWT signing, JWE encryption, HS256, DPoP, mTLS, `private_key_jwt`, TLS server, session/cookie, or opaque-token secrets.
2. **Map scope:** which issuers, clients, resource servers, and regions trust each key, and whether keys cross environments/purposes.
3. **Anchor trust properly:** pull public verification keys from trusted metadata/JWKS, never unverified JWT `jku`/`x5u` headers.
4. **Enforce algorithms:** pin key-type allowlists, ban `alg=none`, prevent HS/RS confusion, enforce JOSE/JWT profiles.
5. **Enforce key separation:** never give private signing keys to RSs; avoid unwarranted shared HMAC secrets.
6. **Generate cleanly:** KMS/HSM/CSPRNG, totally fresh K2 key material, verify public-key fingerprints.
7. **Restrict permissions:** least-privilege IAM, separate `Sign`/`Decrypt`/`Rotate`/`Publish` duties, isolate service principals.
8. **Secure storage:** keep keys out of repos, images, mobile apps, client bundles, logs, crash dumps, and tickets.
9. **Protect public JWKS:** never emit private JWK fields; serve issuer/JWKS URIs over TLS from vetted pipelines.
10. **Maintain inventory:** track key IDs/fingerprints, issuer/purpose, owners, verifiers, activation/retirement dates, and history.
11. **Run planned rotations:** pre-publish K2 before switching signing; retire K1 after valid overlap considering TTL/caches.
12. **Prepare emergency rotation:** kill K1 signer, distrust K1 across all RSs/RPs without waiting for token expiry past SLO.
13. **Control JWKS caches:** purge CDNs, proxies, sidecars, and verifiers; stop cache-fill races and stale JWKS retention.
14. **Version policies:** enforce monotonic trust states/tombstones, authentic events, outboxes, replay safety, and snapshots.
15. **Handle partitions:** enforce freshness deadlines / fail closed appropriately; never trust K1 indefinitely offline.
16. **Validate complete JWTs:** issuer, expected audience, `exp`/`nbf`, token type, signature, `alg`, key trust, and scopes.
17. **Reject backdated exceptions:** never accept `iat` inside a K1 JWT as proof of pre-compromise issuance.
18. **Pair revocation properly:** signing-key trust and refresh-token/grant revocation solve different layers; run both when scope demands.
19. **Handle sender constraints:** DPoP/mTLS compromises require rotating holder keys and revoking/rebinding bound tokens.
20. **Protect encryption:** JWE decryption leaks demand reviewing ciphertext confidentiality, not just access expiration.
21. **Enforce business rules:** a cryptographically valid token never replaces owner/tenant/action checks.
22. **Preserve evidence:** protect KMS/JWKS/AS/RS audits without saving raw secrets; distinguish detection time from compromise time.
23. **Test thoroughly:** prove every node/region REJECTs K1 post-emergency and ACCEPTs valid K2 tokens.
24. **Guard recovery:** ensure restores/backups cannot resurrect K1 and risk reviews include data accessed during exposure.

### 24.1. Quick decision flow by key type

~~~mermaid
flowchart TD
    A[Suspected key exposure detected] --> B{Which key type?}
    B --> C[AS JWT signing / HMAC]
    B --> D[Client DPoP / mTLS / private_key_jwt]
    B --> E[JWE decryption]
    B --> F[TLS / session secret]
    C --> G[Block signing + mint K2 + distrust K1 at RS/RP]
    D --> H[Block client/holder key + rebind and revoke tokens]
    E --> I[Assess exposed ciphertext data + rotate key]
    F --> J[Rotate key/cert + invalidate affected sessions]
    G --> K[Verify enforcement across all trust boundaries]
    H --> K
    I --> K
    J --> K
    K --> L[Investigate impact and run post-mortem]
~~~

### 24.2. One-minute summary

~~~text
Public verification key:
    Meant to be public via JWKS.

Private signing key / HMAC secret:
    If stolen, attackers can mint valid signatures/MACs.

JWKS rotation:
    Does not automatically flush K1 from RS caches.

kid / alg / iat / jti inside JWT:
    Cannot prove legitimate issuance once signer is compromised.

Emergency trust removal:
    Block K1 by key material / trust policy across all RSs/RPs.

DPoP / mTLS client key:
    Proves sender possession, not AS signing authority.

JWE decryption key:
    Confidentiality exposure; distinct from JWS signature trust.

Valid JWT signature:
    Insufficient once the signing key is compromised.

Trusted token + policy:
    Still must verify principal, action, resource, and tenant.
~~~

**Conclusion:** **Key compromise is a failure of the trust model**, not just a misconfiguration or a single token to revoke. When an **issuer signing private key or signing capability** is compromised, attackers can mint validly signed JWTs—including tokens **never issued by the AS**. Fixing only the AS or changing `kid` is never enough: the system must **distrust the compromised key material across every verifier**, manage JWKS/caches/multi-region propagation, and audit affected grants, sessions, accessed data, and sibling keys within the trust boundary. For JWE, DPoP, mTLS, or client authentication keys, tailor response to **each key's specific role**. Prevent incidents with KMS/HSM isolation, key separation, least privilege, trusted distribution, auditing, distributed testing, and resource-level authorization.

## References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS protected headers, signatures, `alg`, `kid`, and verification.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): encryption, key management, and confidentiality in JOSE.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): public/private JWKs, JWK Sets, `kty`, `use`, and `kid`.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): HMAC, RSA, ECDSA, and JOSE key-management algorithms.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims such as `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, and `jti`.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): computing thumbprints of public JWK material.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm checks, cross-JWT confusion, key/issuer binding, and JWT security.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access token JWT validation of issuer, audience, claims, and token type.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS, RS, grants, refresh/access tokens, and client authentication.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): token protection, refresh rotation, and trust boundaries.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint and distributed enforcement limits.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque token `active` status and cache/introspection security.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): holder keys, DPoP proofs, replay protection, and sender-constrained tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client keys and token binding.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token validation, issuer, subject, and OIDC client authentication.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): trusted issuer metadata, `jwks_uri`, and OP discovery.
- [Spring Security Reference — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): `NimbusJwtDecoder`, issuer validation, and custom token validators.
- [Spring Security Reference — OAuth 2.0 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html): securing APIs with JWT/opaque tokens.
- [OWASP JSON Web Token for Java Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html): JWT storage, key management, and token revocation.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret storage, management, rotation, and auditing.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): key management, key lifetimes, algorithms, and secret storage.
- [NIST SP 800-57 Part 1 Revision 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): key lifecycles, protection, compromise, and management policy.
