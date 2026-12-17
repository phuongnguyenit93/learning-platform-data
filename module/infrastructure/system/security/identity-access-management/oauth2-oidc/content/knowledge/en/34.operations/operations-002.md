# JWKS Rotation and Maintaining an Appropriate Overlap Window

## Lesson Objectives

After this lesson, learners can explain the signing key rotation lifecycle in OAuth 2.0/OpenID Connect (OIDC); distinguish a private signing key from the public key published in JWKS; plan publishing the new key before signing begins; calculate overlap windows based on caching, token lifetimes, and clock skew; coordinate verifiers across multiple services and regions; retire the old key safely; and distinguish planned periodic rotation from emergency key compromise response.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module distinguishes OAuth 2.0 for authorization from OpenID Connect for authentication, then covers authorization codes, PKCE, scopes, access tokens, and ID tokens. Learners continue with token verification, session management, consent, refresh and revocation, and attack defenses applied to web, mobile, and service applications. This lesson covers protocol-level key operations and token verification, independent of Java, Spring, or Spring Security.

## What Role Do JWKS and Signing Keys Play?

An OpenID Provider (OP) or authorization server can sign ID tokens and JWT access tokens with a private signing key. Clients and resource servers verify signatures using the corresponding public key. These public keys are typically published via a JSON Web Key Set (JWKS) at the `jwks_uri` obtained from trusted issuer metadata.

A JWKS is a JSON object containing a `keys` array. Each JWK describes a public key and the metadata needed for a verifier to select the appropriate key, such as `kid`, `kty`, `use`, `key_ops`, and algorithm-specific parameters.

Abbreviated JWKS example:

```json
{
  "keys": [
    {
      "kty": "EC",
      "crv": "P-256",
      "kid": "signing-2026-01",
      "use": "sig",
      "alg": "ES256",
      "x": "PUBLIC_KEY_X",
      "y": "PUBLIC_KEY_Y"
    }
  ]
}
```

These values are illustrative placeholders. A JWKS publishes public keys only. Private keys must be kept inside an HSM, KMS, or equivalently controlled storage; never place private keys, seeds, or signing secrets into a JWKS, repository, container image, or log.

When signing a JWT, the issuer usually places `kid` in the JWT header so the verifier can select the matching public key from the JWKS. `kid` is a key-selection identifier, not a secret and not proof that the token is trustworthy. The verifier must still validate the signature, issuer, audience, expiration, and token profile.

## Why Must Keys Be Rotated?

Signing keys must be replaced periodically or when risk or infrastructure changes occur. A well-planned rotation reduces the exposure window of a single key, satisfies cryptographic governance requirements, and limits impact when a key change is needed.

Common reasons include:

- Scheduled rotation required by cryptographic policy or governance.
- Changes to algorithms, key sizes, or security baselines.
- Changes to HSM/KMS, key storage, or key operational procedures.
- Changes to issuers, tenants, or trust boundaries.
- Suspected private key exposure or unauthorized access.

Periodic rotation is a planned operation. If a private key is compromised, it is an incident requiring emergency containment. Do not apply a long normal-rotation overlap window to a compromised key, because verifiers continuing to trust that key could accept forged JWTs.

## Components That Must Coordinate

| Component | Responsibility During Rotation |
|---|---|
| Key management/HSM/KMS | Generate, protect, activate, deactivate, and audit private keys. |
| Authorization server/OP | Select the signing key for JWTs and publish the corresponding public key. |
| Discovery metadata | Publish `jwks_uri` and issuer so verifiers locate the correct key set. |
| JWKS endpoint/CDN | Distribute public keys consistently with an appropriate cache policy. |
| OIDC clients | Fetch JWKS and verify ID tokens against trusted issuer/client configuration. |
| Resource servers/API gateways | Fetch JWKS and verify access tokens against the API's audience/profile. |
| Caches/replicas/regions | Keep key sets up to date and avoid prolonged divergence across regions. |
| Operations/monitoring | Track `kid` usage, signature errors, JWKS fetches, and cutover timestamps. |

Rotation is complete only when the issuer is signing with the new key and dependent verifiers can verify it; the old key should be removed only when no valid tokens still require it for verification and caches/replicas have been handled as planned.

## Core Principle: Publish First, Sign Later

For periodic rotation, a safe sequence typically follows:

1. Generate a new key pair in the HSM/KMS.
2. Publish the new public key in the JWKS while the issuer continues signing with the old key.
3. Wait for metadata/JWKS propagation and give verifiers sufficient time to fetch the new public key.
4. Switch the issuer to sign new tokens with the new private key and new `kid`.
5. Keep the old public key in the JWKS to verify tokens signed before the cutover.
6. Wait until the last token signed with the old key expires, plus accepted clock skew and an appropriate operational margin.
7. Confirm no verifiers still depend on the old key, then remove the old public key from the JWKS and complete key cleanup per policy.

```mermaid
sequenceDiagram
    participant K as HSM/KMS
    participant OP as Issuer / OP
    participant J as JWKS endpoint
    participant V as Clients / Resource Servers
    K->>K: Generate new key pair
    OP->>J: Publish new public key (new kid)
    J-->>V: JWKS contains old key and new key
    V->>V: Fetch and cache new key
    OP->>OP: Switch signer to new private key
    OP-->>V: Issue tokens with new kid
    V->>V: Verify tokens with new public key
    OP->>J: After overlap, remove old public key
    J-->>V: JWKS no longer contains old key
    V->>V: Refresh cache per policy
    K->>K: Disable/archive old key per policy
```

The key point is that verifiers must have the new public key before receiving tokens signed with the new key. If the issuer switches signers before the JWKS propagates, verifiers can encounter an unknown `kid` and reject legitimate tokens.

## What Makes Up the Overlap Window?

“Overlap” is the period during which the JWKS simultaneously publishes both the old public key and the new public key. It enables verifiers to transition without losing the ability to verify tokens already in circulation.

No single overlap duration fits every system. It must be calculated from:

- Maximum JWKS cache duration verifiers are permitted to hold.
- Propagation delay across CDNs, reverse proxies, DNS, and multiple regions.
- Client/resource server JWKS refresh intervals.
- Behavior on encountering an unknown `kid`: whether it refreshes immediately or waits for cache expiry.
- Maximum lifetime of ID tokens and access tokens signed with the old key.
- Accepted clock skew when checking `exp`, `nbf`, and `iat`.
- Whether tokens may be verified offline by infrequently connected services.
- Whether partners/integrations maintain separate caches or pin keys.

### Two Intervals to Calculate Separately

**Prepublication window:** from publishing the new public key until signing with the new key begins. This interval must be long enough for the updated JWKS to reach verifiers, accounting for stale caches, propagation delay, and refresh cycles.

**Retirement window:** from the last time the issuer signs with the old key until the old public key is removed. This interval must cover the remaining lifetime of the last token signed by the old key, clock skew, and a margin for verifiers to process/refresh per policy.

A conservative planning formula:

```text
prepublication_window >= max(JWKS_cache_TTL, verifier_refresh_interval)
                         + distribution_delay
                         + operational_margin

retirement_after_last_old_signature >= max_old_token_lifetime
                                       + accepted_clock_skew
                                       + verifier/cache_margin
```

These are planning formulas, not mandatory standard constants. Actual system values must be used, including stale-if-error caching, offline verifiers, and external partners. If maximum cache duration or token lifetimes are unknown, you lack sufficient data to schedule a safe retirement.

## Overlap Calculation Example

Suppose an issuer has the following illustrative characteristics:

- Maximum JWKS cache TTL: 20 minutes.
- Verifier periodic refresh interval: 15 minutes.
- CDN/replication propagation: up to 5 minutes.
- Additional operational margin: 10 minutes.
- Maximum access token TTL: 30 minutes.
- Maximum ID token TTL: 10 minutes.
- Accepted clock skew: 2 minutes.

The prepublication window should exceed the governing cache/refresh interval plus propagation and policy margin. Under these assumptions, the operations team might choose at least a 35-minute window before signing with the new key, then verify in practice that all verifiers have fetched the key.

The retirement window is measured from the last signature made with the old key. The longest-lived token in this example is the 30-minute access token; add 2 minutes of clock skew and the design margin for verifier/cache convergence. The team might choose at least 42 minutes, or longer if slower verifiers/partners exist. These numbers only illustrate the calculation and are not universal defaults.

If a client caches JWKS for several hours, a resource server stays offline for days, or tokens have longer TTLs, expand the windows accordingly or adjust distribution/refresh mechanisms before rotating.

## State-Based Rotation Planning

| Phase | JWKS State | Key Used by Issuer to Sign | Transition Condition |
|---|---|---|---|
| Prepare | Old key only | Old key | New key generated and verified in KMS/HSM. |
| Prepublish | Old key + new key | Old key | New public key distributed; verifiers have fetched and recognized new `kid`. |
| Cutover | Old key + new key | New key | New tokens verify successfully on representative verifiers. |
| Overlap | Old key + new key | New key | No new tokens issued with old key; old tokens may still be valid. |
| Retire | New key only | New key | Old tokens expired per policy; partners/caches ready. |
| Cleanup | New key only; old key disabled/archived per policy | New key | Audit, inventory, and operational docs updated. |

Do not proceed to cutover solely because the JWKS endpoint returns the new key. Verify that actual verifiers have received the key, not just the origin server.

## Managing `kid` and JWK Attributes

Each key should have a new `kid`, unique within the active issuer/JWKS scope. Do not reuse an old key's `kid` for a new key, as caches and verifiers may become confused or continue mapping that `kid` to the old public key.

When publishing a JWK, check:

- `kid` follows a manageable naming convention and contains no secret material.
- `kty` and public key parameters match permitted algorithms.
- `use` matches signing intent, typically `sig`.
- `key_ops`, if present, permits `verify`.
- `alg`, if published, matches the key and verifier allowlist.
- No private parameters such as `d`, `p`, `q`, `dp`, `dq`, or `qi` appear in the public JWKS.
- Keys are not confused between signing (`sig`) and encryption (`enc`).

Verifiers must use `kid` to select a key from the trusted issuer's JWKS, never to construct URLs or fetch keys from arbitrary sources. Cache keys must be namespaced by both issuer and `kid`, not `kid` alone.

## Coordinating Verifiers and Caches

Verifiers can include web backends, API gateways, resource servers, mobile backends, partners, or batch services, each caching differently. Before rotating, build a verifier inventory documenting:

| Attribute | Operational Question |
|---|---|
| JWKS source | Which URI does the verifier fetch JWKS from? Does it match the issuer? |
| Cache TTL | What is the maximum cache duration? Is stale-if-error enabled? |
| Refresh trigger | Does it refresh on a schedule, on expiration, or on unknown `kid`? |
| Network path | Can CDNs, proxies, firewalls, or DNS slow propagation? |
| Deployment | Are there replicas, regions, or blue-green versions not yet updated? |
| Partner | Do third parties pin public keys or cache outside your control? |
| Fallback | When JWKS is unreachable, does the verifier fail closed or use stale cache? |

When a verifier encounters an unknown `kid`, it may perform a controlled JWKS refresh once and retry verification. Apply rate limiting or single-flight coalescing so concurrent requests with the same unknown `kid` do not trigger a JWKS fetch storm. If no matching key is found after refreshing, reject the token.

Never disable signature verification when the JWKS endpoint fails. For systems requiring high availability, you may continue using trusted cached keys within approved bounds, provided there is a strict TTL/maximum stale limit and it does not apply to compromised keys.

## Monitoring Cutover

During prepublication and cutover, monitor:

- Whether JWKS responses in every region/CDN edge contain the new key.
- Percentage of verifiers that have loaded the new JWKS version.
- Volume of tokens signed with the new `kid`.
- Unknown `kid` and invalid signature counts by issuer/resource server.
- Verification success rates for new and old tokens.
- JWKS endpoint latency, error rate, cache hit/miss, and refresh rate.
- Whether partners have confirmed receipt of the new key.
- Whether the issuer is still issuing tokens with the old key after cutover.

Do not watch only aggregate error rates. A single region or low-traffic API might still be using the old key set without noticeably shifting system-wide totals.

## Rollback Scenario During Planned Rotation

If the new key exhibits an operational issue with no sign of compromise, rolling back to signing with the old key may be considered while the old key remains safe and its public key is still published. Before rolling back:

1. Identify the root cause: signer configuration, algorithm, JWK metadata, HSM/KMS permissions, or verifier compatibility.
2. Confirm the old key has not been compromised and remains permitted by policy.
3. Keep both old and new public keys in the JWKS to verify tokens issued with either key.
4. Switch the signer back to the old key following an approved procedure.
5. Monitor token issuance and verifier errors; resolve the issue with the new key before the next cutover attempt.

Never roll back to an old private key if there is any indication of compromise. In a key compromise incident, continuing to use the old key preserves the attacker's ability to forge tokens.

## Emergency Rotation When Key Compromise Is Suspected

When a private signing key is compromised, the objective is to stop both the issuer and verifiers from trusting that key. This is not a standard overlap procedure.

Actions typically requiring coordination:

1. Stop using the affected key to sign new tokens.
2. Revoke signing permissions or disable the key in the HSM/KMS; preserve key access audit logs.
3. Generate a new key pair in the protected boundary.
4. Publish the new public key and verify propagation.
5. Remove the compromised key from JWKS or block it under emergency policy; do not retain it merely because old tokens have not expired.
6. Require all verifiers to refresh caches and reject tokens signed with the compromised key identity.
7. Assess forged tokens that may have been issued and resulting sessions/API actions.
8. Revoke sessions/grants, require reauthentication, or take remediation actions based on scope.
9. Restore control over Discovery, DNS, CDN, pipelines, and signing systems before restoring trust in the issuer.

If verifiers still cache the old public key, removing the key from JWKS does not automatically stop verifiers from accepting tokens. You need emergency cache invalidation/refresh, blocking by issuer + `kid`/fingerprint, or equivalent mechanisms designed and tested in advance.

## Distinguishing Normal Rotation from Emergency Rotation

| Criterion | Periodic Rotation | Emergency Rotation (Compromise) |
|---|---|---|
| Goal | Controlled key replacement while maintaining service continuity. | Prevent attacker from continuing to sign or use forged tokens. |
| Publishing new key | Before signing with the new key begins. | As quickly as possible while still verifying source and safe propagation. |
| Retaining old key | Retained long enough to verify valid unexpired old tokens. | Removed/blocked immediately under the emergency plan. |
| Verifier cache | Follows TTL and refresh schedule. | Emergency invalidation/refresh and per-verifier confirmation. |
| Old tokens | Valid until expiration per policy. | Re-evaluate trust; a valid signature is no longer sufficient if the key is compromised. |
| Coordination | Change management and rollout. | Incident commander, security, OP, API owners, and partners. |

Never use a long overlap schedule to handle key compromise. Conversely, never remove an old key prematurely during normal rotation if valid tokens still need verification.

## Operational Example: Scheduled Key Rotation

An OP issues JWT ID tokens and access tokens. The current key has `kid=signing-2026-a`; operations prepares `kid=signing-2026-b`.

1. Security team approves the change and generates the new key in the HSM/KMS.
2. OP team validates the public JWK, algorithm, `use`, `key_ops`, and `kid`.
3. The new public key is added to the JWKS; the signer still uses `signing-2026-a`.
4. Operations checks JWKS across regions and confirms representative verifiers have fetched `signing-2026-b`.
5. OP switches the signer to the new key; new tokens carry `kid=signing-2026-b`.
6. API teams monitor new token verification, unknown `kid`, invalid signatures, and cache refreshes.
7. Once the last token signed with the old key expires plus clock skew/margin, the team confirms partners and verifiers no longer need the old key.
8. The old public key is removed from the JWKS; caches update per policy.
9. The old private key is disabled or archived under retention/audit policy and is never used to sign again.
10. The change record documents publish, cutover, last old signature, retirement timestamps, and approvers.

## Common Operational Mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Signing with the new key before publishing the public key | Verifiers lack the key and reject valid tokens. | Prepublish, wait for cache/propagation, and verify verifiers before cutover. |
| Removing the old key immediately after cutover | Unexpired old tokens cannot be verified. | Retain the old key until old token TTL plus skew/margin elapses. |
| Guessing overlap durations arbitrarily | Slow verifiers or long caches are missed. | Calculate from cache TTL, refresh interval, propagation, token lifetime, and clock skew. |
| Reusing a `kid` | Caches or verifiers may map to the wrong key. | Generate a new, unique `kid` within the issuer/JWKS. |
| Publishing private keys in JWKS | Exposes token-signing capability. | Publish only public parameters; verify no private JWK fields exist. |
| Failing to check all regions/replicas | Part of the system uses a stale key set. | Verify across regions, verifiers, and partners. |
| Unbounded JWKS refreshes on unknown `kid` | Susceptible to DoS via forged tokens with random `kid` values. | Rate-limit, single-flight, and bound refreshes. |
| Retaining stale cache indefinitely when endpoint fails | Retired or compromised keys remain trusted. | Enforce maximum stale limits and emergency invalidation. |
| Treating emergency rotation like planned rotation | Attacker continues using the compromised key during overlap. | Stop signing, block key, invalidate caches, and investigate forged tokens. |
| Deleting old key without notifying partners | Partners may reject tokens or keep caching the old key. | Maintain a partner inventory and coordinate changes/incidents. |

## Pre-, During-, and Post-Rotation Checklist

**Before rotation:**

- Are the owner, change record, issuer/tenant, and client/API scope clearly defined?
- Was the new key generated in an HSM/KMS with the private key remaining inside the protected boundary?
- Have `kid`, `kty`, `alg`, `use`, `key_ops`, and public parameters been verified?
- Are cache TTL, refresh interval, token TTL, clock skew, and partner behaviors known?
- Is the prepublication window long enough for all verifiers to fetch the new key?

**During rotation:**

- Has the new public key appeared consistently across JWKS endpoints/CDNs/regions?
- Have representative verifiers validated test tokens signed with the new key?
- Did the issuer switch signers on schedule and do new tokens carry the new `kid`?
- Are unknown `kid`, invalid signatures, JWKS errors, and token issuance being monitored?
- Is the old public key still retained while old tokens remain valid?

**At retirement:**

- Has the timestamp of the last signature using the old key been established?
- Have the longest token TTL, clock skew, and verifier/cache margins elapsed?
- Are partners, regions, offline verifiers, and replicas ready?
- Has the old public key been removed from the JWKS and have caches updated?
- Has the old private key been disabled/archived per policy and blocked from signing?
- Have audit/change records and inventories been updated?

## Self-Check

1. What type of key does a JWKS publish, and why must it never contain private signing keys?
2. Why must a new public key be published before the issuer starts signing tokens with it?
3. How do the prepublication window and retirement window differ?
4. Which factors determine a safe overlap duration?
5. Why must expiration be calculated from the last token signed by the old key rather than from the start of cutover?
6. How should `kid` be managed to prevent cache confusion?
7. Why do unknown `kid` refreshes require rate limiting and single-flight coalescing?
8. When is it acceptable to roll back to an old key during a periodic rotation?
9. Why must an emergency rotation not keep a compromised key just to verify old tokens?
10. How do you confirm that all verifiers have stopped trusting an old key?

Safe JWKS rotation requires coordinating public key publication timing, signer cutover, token lifetimes, and every verifier's cache. Publish the new key before signing, retain the old key long enough to verify unexpired tokens, and retire it only after confirming verifiers and partners have updated. When a key is compromised, switch to the emergency incident process: stop signing, block the key, purge caches, and assess issued tokens instead of applying a planned rotation overlap.

# JWKS Rotation and Maintaining an Appropriate Overlap Window

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, the authorization server (AS) signs ID tokens and JWT access tokens with a private signing key; the OpenID Provider (OP) and resource servers (RS) use the corresponding public key to verify signatures. The JWKS endpoint publishes the set of public keys as a JSON Web Key Set. When rotating keys, the AS must publish the new public key before beginning to sign with the new private key, while continuing to publish the old public key long enough for already issued tokens to still be verified.

**Key overlap** is the period during which the JWKS contains both the old public key and the new public key simultaneously. Overlap allows the system to transition without interrupting token verification. Two separate milestones must be planned: the time for the new public key to propagate to RS caches before cutover; and the time to keep the old public key after the last signature made with the old key, at least until all related JWTs expire plus clock skew and a safety margin.

Periodic rotation is a normal operational activity. Emergency rotation when a private key is exposed is a different incident response process: it requires disabling the key, removing the compromised public key, refreshing RS caches, and handling affected tokens/sessions. Merely deleting a JWK from an endpoint does not guarantee every RS stops trusting that key immediately, because they may still hold stale cached copies.

## 1. Role of Signing Keys and JWKS

With asymmetric signatures, the AS keeps the private key to sign tokens; verifying components only need the public key. This avoids distributing a private signing secret to every API.

- **Private signing key:** held inside an HSM, KMS, or controlled key protection boundary; only the signer is permitted to use it.
- **Public key:** published in the JWKS so OIDC clients or RSs verify tokens according to trust configuration.
- **JWKS URI:** endpoint declared in the issuer's verified metadata/discovery document.
- **kid:** key identifier in the JOSE header, helping verifiers select the matching JWK in the trusted key set.
- **Issuer:** identifier of the token-issuing authority; each issuer has its own key set and cache.

A JWKS publishes public material only. Never put private keys, secrets, or sensitive data that could reconstruct a private key into a JWKS. Do not load keys from a `jku` or `x5u` URL self-declared by a token; verifiers must obtain the JWKS URI from a configured and verified issuer.

## 2. Lifecycle States of a Key

Operational procedures should maintain explicit states for each key:

| State | Meaning | Action |
|---|---|---|
| Generated | Key pair just created in protected boundary | Not yet used to sign tokens |
| Published / Prepublished | Public JWK has appeared in JWKS | Wait for RSs to fetch and cache the key |
| Active for signing | Private key selected to sign new tokens | Monitor signer and verification errors |
| Retired for signing | Stopped issuing new tokens with private key | Old public JWK remains published |
| Removed from JWKS | Public JWK no longer published | Execute only after retention period |
| Destroyed / Archived | Private key destroyed or archived per policy | Never reused for signing |

Do not use a single “active” flag without distinguishing active-for-signing from published-for-verification. During overlap, a new key may be published but not yet signing; an old key may have stopped signing but still need publication to verify old tokens.

## 3. Planned Key Rotation Procedure

A periodic rotation typically involves these steps:

1. Generate a new key pair in the HSM/KMS or key management system.
2. Assign a new `kid`, unique within the issuer scope; do not reuse an old `kid`.
3. Add the new public JWK to the JWKS while continuing to sign with the old key.
4. Wait for RSs to receive the updated JWKS or proactively refresh caches.
5. Verify across multiple deployment regions that the new `kid` is visible.
6. Switch the signer to the new private key.
7. Continue keeping the old public JWK in the JWKS to verify old tokens.
8. Monitor signature errors, unknown `kid`, token validation, and JWKS fetches.
9. After all tokens signed with the old key have expired plus clock skew and a safety margin, remove the old public JWK from the JWKS.
10. Disable or destroy the old private key according to retention and audit policies.

Do not invert the order of publish and cutover. If the AS begins signing with the new key before RSs hold the corresponding public key, new tokens can be rejected en masse.

## 4. Overlap Timeline Diagram

~~~mermaid
sequenceDiagram
    participant AS as Authorization Server
    participant JWKS as JWKS endpoint/CDN
    participant RS as Resource Servers
    Note over AS: Generate new key K2
    AS->>JWKS: Publish public K2, still keep public K1
    JWKS-->>RS: K1 + K2
    Note over RS: Cache updates and recognizes K2
    AS->>AS: Switch signer from K1 to K2
    AS->>RS: Issue new tokens with kid=K2
    RS->>JWKS: Use K2 to verify new tokens
    Note over AS,JWKS: K1 stops signing while public K1 stays published
    Note over AS: Wait for last token signed with K1 to expire + skew
    AS->>JWKS: Remove public K1 after overlap period
~~~

Two key intervals can be expressed via timestamps:

- `t_publish`: when the new public key is published.
- `t_switch`: when the AS begins signing new tokens with the new private key.
- `t_last_old`: the last time a token is signed with the old private key; typically right before `t_switch`.
- `t_remove_old`: when the old public key is removed from the JWKS.

Ensure `t_switch` is late enough for verifiers to have an opportunity to receive the new key, and `t_remove_old` is late enough that valid old tokens can still be verified.

## 5. Calculating Wait Time Before Switching the Signer

After publishing a new public key, RSs may not fetch the JWKS immediately because they hold a still-fresh cache. The AS needs to understand the actual caching behavior of verifiers and CDNs.

One way to estimate:

~~~text
T_publish_to_switch >=
    max(JWKS cache freshness across verifiers)
  + multi-region distribution/update delay
  + safety margin
~~~

This is not a protocol constant. If RSs support proactive refresh and the system can confirm every region has received the new key, the wait window can be shortened in a controlled way. If cache TTLs are unknown or uncontrollable external verifiers exist, use a conservative wait window and test beforehand.

Do not check only that the JWKS endpoint returns `K2`. Confirm that actual RSs can fetch and use the new key, accounting for in-process caches, gateways, CDNs, and multi-region environments.

## 6. Calculating Retention Time for the Old Public Key

After cutover, the AS stops signing new tokens with `K1`, but previously issued tokens may still be valid. Public `K1` must remain in the JWKS until those tokens expire.

Simple planning formula:

~~~text
t_remove_old >=
    t_last_old
  + max_lifetime_of_all_JWT_signed_by_old_key
  + allowed_clock_skew
  + safety_margin
~~~

Or using the largest `exp` claim among tokens signed by `K1`:

~~~text
t_remove_old >= latest_exp_for_K1 + allowed_clock_skew + safety_margin
~~~

`max_lifetime_of_all_JWT_signed_by_old_key` must account for every type of JWT issued by that signing key, such as ID tokens, JWT access tokens, logout tokens, or internal assertions if they share the same key set. Do not use only the access-token TTL if the issuer also produces longer-lived JWT types.

Illustrative example: the longest JWT lifetime is 15 minutes; verifiers allow 2 minutes of clock skew; the operations team adds a 1-minute safety margin. The old public key should be kept for at least roughly 18 minutes after the last signature with the old key. This is only an example; each system must use its own actual TTLs and skew.

## 7. Two Overlap Windows Solve Two Different Problems

| Window | Purpose | If Too Short |
|---|---|---|
| Publish new key before cutover | Allow RSs to receive the new public key | RSs do not yet know `K2` and reject new tokens |
| Retain old public key after cutover | Verify unexpired tokens signed with `K1` | RSs reject old tokens before they expire |

A fixed overlap number cannot fit all systems. Cache freshness, number of regions, JWT lifetimes, clock skew, number of issuers, and JWKS refresh capabilities all shape the plan.

Overlap also does not mean two private keys must keep signing in parallel. Usually only one key is chosen as the active signer; both old and new public keys are published for verification during the transition.

## 8. Designing JWK and `kid`

A public JWK must include parameters appropriate to the chosen key type and profile. Illustrative example for an RSA signing key:

~~~json
{
  "kty": "RSA",
  "use": "sig",
  "alg": "RS256",
  "kid": "as-signing-2026-12-b",
  "n": "PUBLIC_MODULUS_BASE64URL",
  "e": "AQAB"
}
~~~

Notes:

- `kid` must be stable and unique within the issuer's key set; never reuse an identifier previously bound to another key.
- `kty` and key parameters must match the key type.
- `use`, if present, must suit signing.
- `alg` must belong to the allowlist agreed upon by issuer and verifiers.
- Never publish a JWK containing private parameters such as `d`, `p`, `q`, or `k`.
- Do not let multiple keys share the same `kid`, creating ambiguous key selection.
- Verifiers must enforce allowed algorithms from trusted configuration, rather than blindly following `alg` in the token header.

Do not change the `kid` on a token signed by the old private key and expect verifiers to locate the new key. The `kid` in the protected header must accurately identify the public key corresponding to the signature.

## 9. JWKS Caching and HTTP Cache Headers

RSs usually cache JWKS to reduce latency and load on the issuer. The AS should publish an operable cache policy, for example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/jwk-set+json
Cache-Control: public, max-age=300
ETag: "jwks-version-42"
~~~

Verifiers can use `If-None-Match` to receive `304 Not Modified` when the key set has not changed. Cache TTL must balance performance against how quickly key changes are detected.

The AS must:

- Set `Cache-Control` aligned with rotation objectives.
- Use `ETag` or versioning mechanisms if supported by infrastructure.
- Serve the same consistent key set across all regions.
- Monitor CDN cache invalidation and propagation delays.
- Never cache error responses as a valid JWKS.
- Never return an empty key set temporarily during a regional deployment.

The RS must:

- Cache by trusted issuer/JWKS URI.
- Support refreshing on TTL expiration and on encountering an unknown `kid`.
- Retain stale caches under controlled rules during brief endpoint errors, per security policy.
- Avoid fetching JWKS on every request.
- Rate-limit refresh frequency to avoid forced continuous fetching.

## 10. Handling Unknown `kid` Without Creating a DoS

When a token carries a `kid` absent from the cache, the verifier may try refreshing the JWKS once and looking it up again. However, an attacker can send many forged tokens with random `kid` values to force the RS to call the JWKS endpoint continuously.

Controls:

- Use single-flight: concurrent requests trigger only one fetch per issuer.
- Apply a per-issuer refresh cooldown or rate limit.
- Maintain a short negative cache for nonexistent `kid` values after a successful refresh.
- Enforce timeouts, response size limits, and redirect restrictions when fetching JWKS.
- Never fetch from a URL supplied inside the token.
- Record unknown-`kid` and refresh failure metrics to detect anomalies.

If a refresh fails due to a network issue, do not accept tokens with unknown `kid` values. For tokens verified by keys already in the current cache, behavior during JWKS endpoint outages must follow defined policy; never automatically trust unverified tokens just to maintain availability.

## 11. Switching the Signer Safely

Once RS receipt of the new public key is confirmed, the AS switches the signer to the new private key. Cutover must be atomic or coordinated so no instance signs with an unpublished key.

In multi-instance/multi-region deployments:

- Generate the key and publish via a central configuration source.
- Wait for JWKS propagation confirmation or cache freshness window expiration.
- Distribute the signing-key version to signers.
- Switch all instances to the same new `kid`.
- Monitor issued tokens in each region.
- Detect any instance unexpectedly still signing with the old key.
- Have a rollback procedure if the new signer fails, without deleting the old public key while old tokens may still be needed.

Do not let two regions rotate keys independently without a registry or coordination. If each region issues tokens with a different key, the JWKS must publish all active public keys and every verifier must handle them.

## 12. Rollback During a Planned Rotation

If a new key is published before cutover, you can cancel the plan and remove the new public key once certain no tokens were signed with it.

If cutover has already occurred and `K2` tokens have been issued, rolling the signer back to `K1` requires care:

- `K1` private key is still available and uncompromised.
- Public `K1` remains published.
- Already issued `K2` tokens still retain public `K2` in the JWKS until expiration.
- Decide clearly whether the signer continues with `K1` or transitions to a fresh key `K3`.
- Never reuse a `kid` or swap key contents under the same `kid`.

In many cases, if `K2` has an operational failure without compromise, you can temporarily revert the signer to `K1` while keeping both `K1` and `K2` public. However, verify policies, audits, and issued tokens before acting.

## 13. Emergency Rotation When a Private Key Is Compromised

If private signing key exposure is suspected, do not follow the normal overlap schedule mechanically. An attacker can mint forged tokens with signatures valid under the public key currently trusted by RSs.

An emergency procedure prepared in advance should cover:

1. Activate incident response and identify the issuer, `kid`, timestamp, and scope of compromise.
2. Disable signing permissions for the affected private key in the HSM/KMS.
3. Generate a replacement key inside the protected boundary.
4. Publish the new public key and switch the signer under the emergency process.
5. Remove the compromised public JWK from the JWKS.
6. Proactively purge/refresh JWKS caches at gateways and RSs; do not wait for TTLs to expire if risk is high.
7. Revoke sessions, grants, refresh token families, and related credentials as scoped.
8. Use introspection, denylists, or stateful verification mechanisms if tokens must be blocked prior to `exp`.
9. Investigate token/API activity, identify accessed data, and preserve audit trails.
10. Notify integration partners and confirm every verifier has received the updated key set.

Removing a public JWK from JWKS does not automatically delete the cached public key inside an RS. Without emergency cache invalidation or forced refresh, an RS may keep accepting forged tokens until its cache expires. Test purge/refresh capabilities before an incident occurs.

## 14. Comparing Periodic Rotation vs. Compromise Response

| Aspect | Periodic Rotation | Key Compromise |
|---|---|---|
| Goal | Controlled key replacement without disruption | Stop trusting the exposed key immediately |
| New public key | Published before cutover | Emergency publication per incident plan |
| Old public key | Retained until old tokens expire + skew | Removed/denied immediately per response decision |
| JWKS cache | Updated per TTL/propagation plan | Purged or force-refreshed |
| Old tokens | Continue verifying until expiration | May require immediate rejection even before expiration |
| Sessions/grants | Usually no bulk revocation needed | Assess and revoke based on compromise scope |
| Communication | Maintenance notice if needed | Incident notification and emergency coordination |

During a compromise, continuity for old tokens may have to yield to system protection. Removing a key may break some valid tokens; this impact should be documented and communicated during incident response.

## 15. Types of JWTs That Must Count Toward Overlap

Access tokens are not the only artifacts an issuer key may sign. Depending on architecture, the same key set may sign:

- ID tokens for OIDC clients.
- JWT access tokens for resource servers.
- Logout tokens for OIDC Back-Channel Logout.
- JWT assertions or internal tokens under deployed profiles.
- JWTs used in related integrations.

When calculating `latest_exp_for_old_key`, include every token type actually signed by that key. If token types have different TTLs, use the maximum value or calculate per profile and retain the key until the longest-lived category expires.

Refresh tokens are typically opaque credentials and are not necessarily signed with a JWKS key. However, if a system uses JWT refresh tokens, include them in the inventory and overlap calculations.

## 16. Multi-Issuer, Multi-Tenant, and JWKS Partitioning

Multi-tenant systems may use a shared issuer or per-tenant issuers. Each issuer needs its own trust configuration, JWKS URI, key cache, and rotation state.

Never use `kid` alone as a global cache key. The same `kid` can appear across two different issuers; verifiers must select the key under the verified/configured issuer and its corresponding JWKS.

With multiple issuers:

- Store exact issuer identifiers.
- Map each issuer to its trusted JWKS URI.
- Cache per issuer without merging unrelated key sets.
- Track rotation state per issuer.
- Do not let tenants point the JWKS URI to arbitrary hosts.
- When a tenant stops trusting an issuer, handle sessions/tokens per tenant policy.
- Ensure issuer migrations do not mix up keys or `kid` values across tenants.

If one issuer is compromised, prevent cross-impact on other issuers by isolating caches, signing keys, policies, and operational permissions.

## 17. Monitoring and Alerting During Rotation

Operational metrics and logs should include:

| Signal | Purpose |
|---|---|
| JWKS fetch success/failure | Detect endpoint or network errors |
| JWKS propagation by region | Confirm the new key has reached all regions |
| Unknown `kid` rate | Detect anomalous tokens or unrefreshed caches |
| Signature validation failure | Detect key mismatches, algorithm mismatches, or forged tokens |
| Active signing `kid` per instance | Detect signers that have not cut over |
| Old-key token count | Estimate remaining old tokens needing verification |
| Cache age / ETag | Track freshness |
| Rotation phase and timestamps | Cross-check against runbook and SLA |
| Revocation/denylist status | Track post-compromise token handling |

Never log raw tokens, private keys, or secrets. Log `kid`, issuer alias, request ID, event timestamp, and reason codes. Avoid placing subject identifiers or personal claims into telemetry unnecessarily.

Alert if a region has not received the new key before cutover, a signer keeps using an old key past deadline, unknown-`kid` spikes unexpectedly, or RSs repeatedly fail to fetch JWKS.

## 18. Testing Rotation Before Production

Tests should cover both normal and failure cases:

- Publish `K2` while `K1` still signs; RSs receive both keys.
- Cut over to `K2`; new tokens verify across all regions.
- Unexpired `K1` tokens continue verifying during overlap.
- Expired `K1` tokens are rejected even while public `K1` remains in JWKS.
- After removing `K1`, no valid tokens still depend on `K1`.
- RS holds stale cache prior to publishing `K2`; verify proper propagation/refresh.
- JWKS endpoint returns `304`, timeout, `5xx`, or malformed responses.
- Concurrent unknown `kid` requests trigger only a single refresh.
- An attacker sending many random `kid` values does not cause a fetch storm.
- One region updates slowly or loses connectivity.
- Rollback after `K2` has already issued tokens.
- Emergency compromise and cache purge work within SLA.

Tests must run against real verifiers/libraries, gateways, CDNs, and multi-region setups. Unit testing a JWK parser is insufficient to prove an end-to-end rotation process.

## 19. Periodic Rotation Runbook

A runbook can use the following checkpoints:

| Phase | Tasks | Gate to Proceed |
|---|---|---|
| Prepare | Generate key, check HSM/KMS, assign `kid` | Key pair and metadata valid |
| Publish | Add new public JWK to JWKS | Endpoint returns new key accurately |
| Propagate | Wait for cache or refresh verifiers | RSs/regions confirm receipt of key |
| Cutover | Switch signer to new key | New tokens verify successfully |
| Observe | Monitor errors and old tokens | No anomalies, signers consistent |
| Retain | Keep old public key until `latest exp + skew + margin` | No unexpired old tokens remain |
| Retire | Remove old public key, disable private key | No verifiers depend on old key |
| Close | Save audit records, update inventory and next schedule | Runbook complete, owner signs off |

Assign owners in the runbook for the AS, JWKS/CDN, RS, KMS/HSM, and each integration. Every step must record timestamps, evidence, and responsible parties.

## 20. Common Operational Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Signing with the new key before publishing | RSs reject new tokens | Publish and propagate before cutover |
| Removing the old key immediately after cutover | Unexpired old tokens are rejected | Retain until `latest exp + skew + margin` |
| Counting only access-token TTL | Longer-lived ID/logout JWTs fail | Inventory every signed JWT type |
| Unknown JWKS cache TTLs | Some RSs miss the new key | Measure caches and size propagation windows |
| Duplicate or reused `kid` | Wrong JWK selected or cache collision | Unique `kid`, never reused |
| Merging JWKS across issuers | Cross-issuer key confusion | Cache and trust per issuer |
| Refreshing on every unknown `kid` | JWKS fetch DoS | Single-flight, cooldown, short negative cache |
| Deleting key from JWKS only on compromise | RS caches still trust old key | Force refresh/purge and revoke tokens/sessions |
| Multi-region unsynchronized cutover | Intermittent token validation failures | Coordination and readiness checks |
| Lacking rollback/incident plan | Prolonged outage | Rehearse runbooks before production |

## 21. JWKS Rotation and Overlap Checklist

- [ ] Private signing keys are managed in an HSM/KMS or appropriate protected boundary.
- [ ] Key inventory tracks owner, issuer, algorithm, `kid`, creation date, and state.
- [ ] New public JWK is published before the signer uses it.
- [ ] New `kid` is unique and never reused.
- [ ] JWKs contain only public parameters; no private material is exposed.
- [ ] RSs, gateways, CDNs, and all regions receive the new key before cutover.
- [ ] `Cache-Control`, `ETag`, refresh TTL, and unknown-`kid` behaviors are tested.
- [ ] Signer cutover is coordinated; no instance signs with an unpublished key.
- [ ] Old public key is retained until `latest exp` of all old JWTs + clock skew + safety margin.
- [ ] TTLs of ID tokens, access tokens, logout tokens, and other JWTs are accounted for.
- [ ] Overlap is not treated as requiring parallel signing with two private keys.
- [ ] Unknown `kid` refreshes are controlled with single-flight and rate limiting.
- [ ] Old/new tokens, stale caches, multi-region behavior, and rollback are tested.
- [ ] Emergency compromise, key disablement, JWKS purge, revocation, and audit procedures exist.
- [ ] After retirement, the old private key is never used to sign; the old public key is removed only when safe.
- [ ] Rotation evidence and results are stored in audit/change records.

## 22. Key Takeaways

- JWKS publishes public keys for verifiers to validate; private signing keys must remain inside protected storage.
- Publish the new public key first, wait for propagation, and only then switch the signer.
- Retain the old public key after cutover until the last JWT signed with it expires plus clock skew and a safety margin.
- The publish-to-switch window and the old-key retention window are two distinct intervals.
- Calculate overlap across every type of JWT actually signed, not just access tokens.
- Cache TTL, `ETag`, CDN, and multi-region propagation directly impact rotation.
- `kid` must be unique; verifiers select keys by trusted issuer/JWKS and an algorithm allowlist.
- Unknown `kid` handling requires controlled refreshes to prevent fetch storms.
- Removing a JWK from an endpoint does not clear stale caches on every RS.
- Compromise demands an emergency runbook: disable the private key, remove the public key, purge caches, revoke sessions/grants, and investigate token usage.
- Scheduled rotation and key compromise response are two distinct runbooks.

Safe JWKS rotation is an ordered, evidence-backed process: publish the new verification key, confirm verifiers have received it, switch the signer, keep the old key throughout the validity lifetime of old tokens, and only then remove it. During a compromise, trust in the exposed key must be actively eliminated at both the endpoint and verifier caches; merely updating the JWKS file is never enough.
