# Revoking Trust When an Issuer or Key Is Compromised

**A token with a valid signature is not necessarily still trustworthy.** If the private key used to sign JWTs is exposed, an attacker can mint new access tokens whose signatures will still be accepted by APIs. If the issuer (issuing authority) itself is compromised, issued tokens, published public keys, and even token status check responses can all be manipulated. In such cases, the system must **revoke trust in the key or issuer** everywhere tokens are verified, rather than merely waiting for tokens to expire.

This lesson belongs to the **Trust Model** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, focusing on trust boundaries in authentication, authorization, and OAuth 2.0/OpenID Connect (OIDC). We distinguish JWTs, opaque tokens, access tokens, refresh tokens, claim checks, audience, scope, storage, and revocation—building a response strategy when the root of trust breaks.

After this lesson, you will be able to explain how a stolen token differs from a stolen signing key; distinguish token revocation, key revocation, and issuer revocation; understand JWKS caching risks; and outline a workflow to block forged tokens, recover systems, and verify across all Resource Servers.

## 1. A Token's Trust Chain

In OAuth 2.0, an **Authorization Server** issues access tokens so clients can call a **Resource Server** (API). A self-contained JWT access token is typically signed by the issuer using a private key. The Resource Server can verify the signature using a public key retrieved from a trusted key set, commonly published via **JWKS (JSON Web Key Set)**. In OIDC, clients must also validate **ID tokens** issued by the OpenID Provider; ID tokens must never be used in place of access tokens to call APIs.

~~~mermaid
flowchart LR
    AS["Authorization Server / Issuer<br/>Signs and issues tokens"] -->|Access token| C["Client"]
    C -->|Bearer access token| API["Resource Server"]
    CONF["Trust config:<br/>issuer, audience, algorithm"] --> API
    JWKS["Trusted JWKS / public key"] -->|Verify signature| API
    API -->|Resource authorization| DATA["Business data"]
~~~

To accept a JWT, an API must check multiple **independent** conditions:

1. **Issuer:** the *iss* claim matches the issuer configured and trusted by the API; never trust an issuer simply because a token declares it.
2. **Key and signature:** the signature is valid under a key belonging to a trusted issuer, the key is not disabled, and the algorithm is in the configured allowlist.
3. **Recipient and timestamps:** the *aud* claim matches the Resource Server; check *exp*, *nbf* (if present), and other time constraints per policy.
4. **Token type and permissions:** right token type for the API call context; scopes/permission claims fit the operation, while also checking permissions on the specific object.
5. **Revocation status:** reject revoked tokens, keys, or issuers if policy provides a checking mechanism.

A signature proves that the token matches the **key currently trusted by the verifier**. It **does not prove the private key has not been stolen**. That is the fundamental weakness when the root of trust is compromised.

| Component | Responsibility | Scope of Trust |
|---|---|---|
| Issuer | Issues tokens and identifies token origin | All tokens accepted from this source |
| Signing private key | Creates digital signatures | Any token that can be signed with that key |
| Public key/JWKS | Supplies verification material | Verifiers that received and trust this key |
| Access token | Lets client call APIs within granted scope | A specific API call credential/session |
| Refresh token | Requests new access tokens at the Authorization Server | Ability to sustain future authorization sessions |

## 2. How Does a Leaked Token Differ from a Compromised Key or Issuer?

### 2.1. A Single Bearer Access Token Is Stolen

An attacker holds a **specific token** and can replay it within its valid *aud*, *scope*, and lifetime. They normally **cannot alter claims and re-create a valid signature** without the signing key. Mitigations include secure token storage, HTTPS, short-lived tokens, per-token revocation via state or *jti* identifier where supported, and sender-constraining mechanisms such as DPoP/mTLS where appropriate.

### 2.2. A Private Signing Key Is Exposed

An attacker can **mint brand-new JWTs** with any identity (*sub*), permission scope (*scope*), audience (*aud*), and lifetime (*exp*) they choose. Forged tokens can pass signature checks at any Resource Server still trusting the corresponding public key. Claim checks remain mandatory, yet those claims may have been **forged using a legitimate key**.

Shortening token lifetimes **does not fix the root incident**: as long as the key remains trusted, the attacker can continuously mint fresh JWTs, even if each lives only a few minutes. You must therefore **block the key at every verifier**, including keys held in caches.

### 2.3. The Issuer or Authorization Server Is Compromised

An incident can impact authentication mechanisms, token issuance pipelines, user identities, permissions, private keys, JWKS, and introspection responses. **Generating a new key does not automatically make the issuer safe**, because a compromised system can still tamper with keys or mint new tokens. Until unaffected components are isolated and proven clean, treat the **entire issuer as untrusted** until recovered and independently re-verified.

### 2.4. The JWKS or OIDC Metadata Endpoint Is Tampered With

If a verifier fetches public keys or issuer metadata from an attacker-controlled source, the attacker can inject their own key into the trusted set. Forged tokens can then be created **even without exposing the original private key**. Protecting HTTPS, configured metadata/JWKS URLs, infrastructure change privileges, and key distribution pipelines is part of the trust model.

### 2.5. Shared Secrets with Symmetric Algorithms

With MAC schemes like HS256, the secret used to **verify** is also enough to **create** MACs. If many APIs share that secret, a leak in one place widens who can forge tokens. With asymmetric signature algorithms like RS256/PS256/ES256, APIs typically need only the public key; exposing a public key **does not mean** exposing the private signing key. Both architectures require different incident plans and blast-radius containment.

## 3. Three Non-Interchangeable Levels of Revocation

| Level | Action | What Does It Stop? | What Remains Unsolved? |
|---|---|---|---|
| **Token/session** | Denylist *jti*, invalidate session, revoke refresh token/token family | Stops reuse of one credential or minting more tokens via that session | Does not stop an attacker holding the private signing key from signing other credentials |
| **Signing key** | All Resource Servers stop trusting the affected key | Blocks forged JWTs signed by that key, regardless of claims or expiration | A compromised issuer can still issue tokens under another key |
| **Issuer** | Disable the issuer in all verifiers' trust configurations | Rejects all tokens from the suspected compromised trust root | May disrupt legitimate logins and API calls; requires a recovery plan |

Note in particular: **revoking a refresh token** blocks many attempts to get new access tokens, yet does not necessarily invalidate already-issued JWT access tokens. Likewise, **removing a public key from JWKS** does not immediately invalidate JWTs signed by that key on Resource Servers caching the key.

**Planned key rotation** differs from **emergency key revocation**. During normal rotation, old keys are kept around for a grace period so unexpired tokens keep working. When a key is compromised, continuing to trust the old key during a grace window allows forged tokens. You must actively block the exposed key, accepting that legitimate access tokens signed by that key will also be rejected.

## 4. Incident Response Runbook for Compromised Keys or Issuers

The workflow below is architectural. An organization should predefine who has authority to trigger it, affected systems, out-of-band communication channels, and verification procedures.

### Step 1: Detect, Isolate, and Scope

Gather the suspected compromise timestamp, affected issuer, key identifier (*kid*), **public key fingerprint**, APIs/regions/clients trusting the issuer, token issuance records, and JWKS or configuration changes. Preserve evidence for investigation. Stop signing with the suspected exposed key, restrict anomalous access to key management, and isolate issuer components showing signs of compromise.

Looking at *kid* alone is insufficient: it is a key-selection label from the JWT header, not cryptographic proof in itself; two sources must never be treated as the same key just because *kid* collides, and *kid* values should never be reused across different key material.

### Step 2: Block the Untrusted Source at **Every Verifier**

- **Only one signing key exposed, issuer verified clean:** reject the exposed key scoped by issuer and trusted key fingerprint; remove it from allowed key sets and push a block policy that overrides cached keys.
- **Issuer, JWKS source, or issuance infrastructure compromised / scope unclear:** temporarily reject the issuer across Resource Servers, API gateways, and relevant OIDC clients validating ID tokens. Never switch automatically to another issuer or key URL suggested by a token.
- **Verifiers not yet updated:** treat them as an open vulnerability; update all instances, services, gateways, and deployment regions. For sensitive APIs, if tokens cannot be verified safely, reject requests or enter a pre-designed restricted operating mode.

~~~mermaid
flowchart TD
    A["Suspected issuer / signing key compromise detected"] --> B["Scope, isolate, and preserve evidence"]
    B --> C{"Only key exposed,<br/>issuer proven clean?"}
    C -->|Yes| D["Block key across all verifiers"]
    C -->|No / unclear| E["Reject entire issuer"]
    D --> F["Purge caches, push policy, verify"]
    E --> F
    F --> G["Restore clean infrastructure, generate new key"]
    G --> H["Issue fresh tokens and restore trust after verification"]
~~~

### Step 3: Halt New Issuance and Revoke Related Credentials

Stop using the exposed key for issuance. Revoke refresh tokens, login sessions, refresh token families (*token family*), and active grants within the blast radius. If opaque access tokens are validated via introspection, verify that the introspection source itself is clean before trusting *active* responses, and address introspection caches across APIs.

This reduces the risk of **further token issuance**, though already-issued JWTs still require blocking the key/issuer at verifiers.

### Step 4: Re-Establish the Trust Chain

Identify and remediate the root cause; generate new signing keys in a **verified clean environment**, protecting private keys with least privilege, auditing, and HSM/KMS where appropriate. Audit the Authorization Server, OIDC metadata, JWKS, CI/CD pipelines, and service accounts capable of modifying signing configurations.

If the issuer was compromised, redeployment or migrating transparently to a rebuilt issuer may be necessary. Accept new keys only after independently verifying the issuing authority and key distribution path. Affected users or clients may need to re-authenticate or re-authorize.

### Step 5: Verify Revocation Effectiveness

Verify across all Resource Servers, gateways, and relevant OIDC clients:

1. **Test tokens signed with the old key** are rejected even if a verifier still holds the old JWKS in cache.
2. The blocked issuer is rejected across all instances; no APIs bypass the gateway or remain in un-updated deployment regions.
3. New tokens are accepted only when signature, issuer, audience, timestamps, and permissions all pass.
4. Revoked refresh tokens/sessions cannot obtain new tokens; refresh token rotation detects reuse where enabled.
5. Monitoring confirms every verifier has received the same policy version and no longer accepts the revoked key.

Run negative tests using **controlled test** keys/tokens in authorized environments and procedures; never probe production systems with unauthorized forged tokens.

## 5. Why Does JWKS Caching Make Key Revocation Harder?

Self-contained JWTs can be verified locally. Resource Servers commonly cache JWKS to avoid calling the Authorization Server on every request. Caches can live inside JWT libraries, API gateways, proxies, sidecars, or multiple instances across regions.

Consider a timeline:

1. 09:00 — Attacker obtains private key **K1**.
2. 09:05 — Issuer removes public key K1 from JWKS and starts using key **K2**.
3. 09:06 — Orders API still has K1 cached and still verifies JWTs signed by the attacker with K1.
4. 09:10 — A block rule for K1 is pushed to Orders API, Payments API, and the gateway, taking precedence over JWKS cache; K1 tokens are now rejected everywhere.

Timestamps are **illustrative only**, not SLAs or standard propagation times. The point is that **publishing a new JWKS differs from distributing and enforcing a revocation command**.

Key verification principles to enforce strictly:

- Look up keys only within the **key set of a trusted configured issuer**, over HTTPS and verified metadata/JWKS.
- Enforce an algorithm allowlist server-side; never trust the *alg* header just because a token declares it.
- Never download keys from *jku*, *x5u*, or similar token-provided URLs and treat them as trusted.
- Bind keys to issuer, environment, and verification policy; never reuse a key from another issuer just because *kid* matches.
- When no sufficiently trusted key exists to verify a signature, **reject the token**. Never "fail open" by skipping signature or issuer checks.
- Provide emergency cache refresh/purge mechanisms, combined with pushing key/issuer block rules that override cached entries.

During routine network blips, some systems may fall back to cached keys per availability policy. However, **once a key/issuer compromise is confirmed**, caching is no excuse to keep trusting a revoked source.

## 6. Impact on JWTs, Opaque Tokens, Access Tokens, and Refresh Tokens

| Token Type | Typical Verification Mechanism | Response When Trust Root Is Compromised |
|---|---|---|
| **JWT access token** | API checks signature, issuer, audience, lifetime, and scopes locally | Block key or issuer at all APIs; purge stale caches; re-issue tokens after recovery |
| **Opaque access token** | API performs introspection or status lookup at Authorization Server | Invalidate token state, verify introspection itself is trustworthy, handle introspection caches |
| **Refresh token** | Authorization Server validates when client exchanges tokens | Revoke token/token family, monitor rotation and replay, force re-authorization as needed |
| **OIDC ID token** | Client/Relying Party verifies token issued by OpenID Provider | Block issuer/key where ID tokens are verified and restore identity authentication |

**JWT** is a token format; **access token** is the purpose of accessing APIs; **refresh token** serves to obtain new tokens. Not every access token is a JWT, and not every JWT is an access token. Never substitute an ID token for an access token at a Resource Server.

Opaque token revocation can take effect faster when Resource Servers introspect on every request, yet if the Authorization Server is compromised, introspection responses themselves can lie. Introspection response caching also introduces delay. Consequently, **trusting the verification source** matters for both self-contained and reference tokens.

## 7. Complete Example: An Orders Issuer Incident

Suppose issuer **https://login.example.org** issues JWTs for two APIs: **orders-api** and **payments-api**. Each API accepts only tokens whose issuer matches configuration and whose audience matches that service. Initially both verify signatures using public key **K1**.

### Scenario A: Only Private Key K1 Is Exposed

The issuer is verified to still operate cleanly and has stopped signing with K1. The response team generates **K2** in a clean environment, updates the key source, and **pushes a K1 denial rule to all APIs and gateways**, including those caching K1. Users/clients obtain fresh K2 tokens via re-authentication or valid refresh; legacy K1 tokens are rejected.

API verification rules should reflect this logic:

~~~text
Receive access token
  -> look up expected issuer from API config
  -> if issuer is blocked: reject
  -> select key only from issuer's trusted key set
  -> if key is revoked or algorithm disallowed: reject
  -> verify signature (do not trust claims before this step)
  -> validate iss, aud, exp, nbf if present, and token type
  -> validate scope and permissions on the specific resource
  -> allow only when every step passes
~~~

This is **architectural pseudocode**; in Java or other systems, use maintained JWT/OAuth libraries configured with exact algorithms, issuers, and audiences—never write cryptographic signature verification or parsers yourself.

### Scenario B: The Entire Issuer Is Compromised

Even if the issuer just published K2, there is no basis to conclude that key is safe: an attacker could generate K2 themselves, alter metadata/JWKS, or mint fake permissions. Both Orders API and Payments API must temporarily **reject the issuer** until issuance infrastructure, keys, configuration, and authentication data are rebuilt and independently verified. Re-enabling trust must rest on secure validation procedures, not simply because "K2 signatures verify."

## 8. Pre-Incident Readiness and Measuring Response Effectiveness

To respond rapidly, maintain a live map of **who trusts which issuer, via which keys, and where caches sit**. Runbooks should answer:

| Question | Capability to Prepare |
|---|---|
| Who is authorized to block an issuer/key? | Incident response roles, approvals, and communication channels independent of the issuer |
| Which components verify tokens? | Inventory of Resource Servers, gateways, OIDC clients, deployment regions, libraries, proxies |
| Can K1 be untrusted immediately? | Emergency key/issuer denylist policy push that overrides cache |
| Are new keys trustworthy? | Clean-environment rebuild procedures, private key governance, and JWKS verification |
| How are tokens stored on clients handled? | Refresh token/session revocation, re-login flows, and re-issuance of access tokens |
| How do we confirm blocking is complete? | Telemetry on trust policy version per instance, negative tests with old keys, alerts on revoked-key acceptance |
| What if JWKS is unreachable? | Rules rejecting unverifiable tokens and degraded-mode procedures |

Monitor anomalous JWKS changes, unusual access to signing services, tokens issued with unfamiliar issuers/audiences/scopes, spikes in verification errors, APIs running stale policy versions, and traffic presenting revoked keys. Logs must suffice for investigation **without logging raw bearer tokens, refresh tokens, or private keys**.

Preventive practices include centralized key management, least privilege, HSM/KMS where appropriate, environment isolation, JWKS change controls, risk-appropriate short access token lifetimes, refresh token protection, refresh token reuse detection, and rotation/revocation drills. The goal is minimizing time from detection until **every verifier genuinely stops trusting the compromised source**.

## 9. Self-Check Questions

1. **Can a JWT validly signed with K1 still be forged?** Yes, if private key K1 was exposed. A signature proves only a match with the key, not that the signer is the legitimate issuer.
2. **Is removing K1 from JWKS enough?** No. Verifiers may cache or pin K1 in static configuration, so you must explicitly block the key and verify all verifiers updated.
3. **Does revoking a refresh token immediately invalidate old JWT access tokens?** Not necessarily. APIs that verify signatures and expiration locally may keep accepting them without extra revocation checks.
4. **When an issuer is compromised, does generating a new K2 key make things safe right away?** No. The issuance environment, key distribution pipeline, and trust configuration must all be verified; if uncertain, keep the issuer blocked.
5. **Why must audience and scopes still be checked after recovery?** Because a valid signature does not automatically grant access to every API or resource. Token provenance and authorization are two separate boundaries.

**Remember:** Revoking **one token**, revoking a **signing key**, and revoking an **issuer** are three actions with different scopes. When a key or issuer is compromised, the priority is ensuring **every token verification point stops trusting the affected source**, even when JWTs are unexpired and signatures remain mathematically valid. Issue replacement tokens and restore service only after building, distributing, and verifying a new trust chain.
