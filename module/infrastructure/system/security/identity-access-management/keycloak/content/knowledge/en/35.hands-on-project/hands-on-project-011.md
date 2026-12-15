# Rehearsing Key Rotation and Testing Unexpired JWTs

When changing Keycloak's signing key, already-issued JWTs are not automatically re-signed. An API must continue verifying older tokens during a scheduled rotation transition window while simultaneously learning the new key to handle newly issued tokens. If the old key is removed too early or an application pins a static public key, logins may keep succeeding while API requests begin failing.

This hands-on lab belongs to the **Hands-On Projects** chapter. You will perform a signing key rotation from K1 to K2 in a test realm, test unexpired older JWTs, observe JWKS and API key caches, and separate scheduled rotation procedures from compromised-key incident response. The concepts apply to all languages and Keycloak integration platforms.

## 1. Objectives and Scope of the Drill

The exercise focuses on **asymmetrically signed JWT access tokens**, keeping the same algorithm throughout the key rotation. For instance, use RS256 for clarity. Never change algorithm, issuer, audience, and permission models at the exact same time as rotating keys, as doing so obscures root causes if tests fail.

Expected outcomes:

1. Token T1 is signed with K1 prior to rotation and accepted by the API per contract.
2. Token T2 is signed with K2 after rotation and accepted by the API.
3. During the overlap window, unexpired valid T1 remains accepted unless revoked for another reason.
4. Expired T1 is rejected even while public key K1 remains published or cached.
5. An API holding a stale cache learns the new key per published policy.
6. K1 is retired during scheduled rotation only after meeting defined retention criteria.
7. A distinct procedure exists to cease trusting a suspected compromised key across verifiers.

Do not use this lab to rotate TLS certificates, client secrets, or client authentication private keys. Those are different secret types with different consumers and rotation procedures.

## 2. Components That Must Be Distinguished

| Component | Function | What to Verify |
| --- | --- | --- |
| Realm private signing key | Keycloak signs tokens | Never exported to clients or stored in exercise evidence |
| Public key | API verifies signatures | Must originate from a trusted source matching allowed algorithms |
| `kid` in JOSE header | Key lookup hint in key set | Does not by itself prove the key or token is trustworthy |
| `alg` in JOSE header | Declares signing algorithm | Must belong to the API's allowlisted algorithms |
| JWKS | Public JWK set published to consumers | May contain multiple keys; filter by intended use and key type |
| API JWKS cache | Reduces key-fetch requests | Has refresh policy, staleness limits, and unknown-key handling |
| Token `exp` | Limits token acceptance window | Must be validated independently of signature |

JWK and JWK Sets are defined in [RFC 7517](https://www.rfc-editor.org/rfc/rfc7517.html). A key appearing in JWKS does not mean any token referencing that `kid` is valid; signatures and all token rules must still be verified.

An "unexpired" token satisfies only one condition. A token may still have remaining time yet carry the wrong issuer, wrong audience, insufficient permissions, be revoked by another mechanism, or reference an untrusted key.

## 3. Preparing the Environment and Test Contract

### 3.1. Test Entities

Create a dedicated realm `rotation-lab`, a token-requesting client, and resource server `rotation-api`. Choose either properly configured token flow:

- Authorization Code with PKCE if testing user integration.
- Client Credentials if generating access tokens purely for key rotation rehearsal.

This lab requires no real user passwords. The API exposes a synthetic read operation, such as:

```text
GET /lab/rotation-check
```

Configure the API to trust the exact issuer of `rotation-lab`, require audience `rotation-api`, check lab roles/scopes, and use a maintained JWT/OIDC library. Do not begin key rotation until tokens pass the API cleanly beforehand.

### 3.2. Two Verifier States

Prepare two independent processes or verifiers sharing identical security rules:

| Name | Initial State | Purpose |
| --- | --- | --- |
| `API-Warm` | Already verified T1 and cached pre-rotation keys | Tests reaction upon encountering a new `kid` |
| `API-Cold` | Empty cache, or freshly started when needed for testing | Tests the currently published key set |

If running only a single API, use fresh restarts in the test environment and log exact timestamps. Never clear caches on a production system merely to fabricate a test state.

### 3.3. Recording Parameters Affecting Outcomes

Document the Keycloak version, verification library, node count, reverse proxy path, cache TTL, refresh interval, anti-flood cooldown, and API clock skew tolerance.

You may set the test client's access token lifespan to 5 minutes so the drill stays observable. This is a lab choice, not a mandatory default. Measure actual token lifetimes directly because client overrides or other settings can alter expectations.

Synchronize clocks across Keycloak, the API, and the observer host. Use UTC in logs and never widen clock skew tolerance just to force an expiration test to pass.

## 4. Inspecting Current Keys and JWKS Source

### 4.1. Identifying Issuer and `jwks_uri`

Fetch OIDC metadata from the preconfigured trusted issuer:

```http
GET /realms/rotation-lab/.well-known/openid-configuration HTTP/1.1
Host: sso.example.test
```

Verify `issuer` matches API configuration and extract `jwks_uri`. For a typical Keycloak deployment, the key endpoint looks like:

```text
https://sso.example.test/realms/rotation-lab/protocol/openid-connect/certs
```

Use live metadata and real configuration rather than guessing paths from another environment. The roles of `issuer` and `jwks_uri` are described in [OpenID Connect Discovery](https://openid.net/specs/openid-connect-discovery-1_0.html#ProviderMetadata).

Never fetch keys from a `jku`, `x5u`, or arbitrary URL embedded in an unverified token. Key sources must stay strictly inside preconfigured trust boundaries.

### 4.2. Identifying K1

In Admin Console, navigate to Realm settings → Keys and open Providers. Identify the provider currently selected to sign access tokens for the lab's algorithm.

Record:

- Provider name and priority.
- Key type, algorithm, and signing use.
- Enabled and Active statuses.
- `kid` emitted in freshly issued access tokens.

In your report, label the current key K1 and log the actual `kid` separately in your evidence table. Never assume the first key in the JWKS array is the active signing key.

Keycloak selects signing keys by provider, status, and priority; a provider marked Active does not alone prove it is currently selected to sign lab tokens. Key management behavior is described in the [Keycloak realm keys documentation](https://raw.githubusercontent.com/keycloak/keycloak/main/docs/documentation/server_admin/topics/realms/keys.adoc).

## 5. Step 1: Issue T1 and Verify Baseline State

Obtain a fresh access token and label it T1. Store the token only inside a protected test workspace with a cleanup deadline; store redacted metadata in shared documentation rather than raw bearer tokens.

Record a table:

| Field | Value to Record |
| --- | --- |
| Token label | T1 |
| `kid` | K1 per lab label |
| `alg` | Chosen algorithm, e.g., `RS256` |
| `iss` | Exact issuer of test realm |
| `aud` | Contains `rotation-api` |
| `iat` | Observed issuance timestamp |
| `exp` | Observed expiration timestamp |
| API check timestamp | UTC and reference clock used |

Call the test endpoint through `API-Warm`. It must succeed per token permissions. Confirm `API-Warm` loaded keys from the expected source and cached K1.

Fetch JWKS independently and record published `kid` values. Inspect public keys only; never export providers or databases containing private keys as exercise evidence.

If the token fails, classify the error first: signature, issuer, audience, clock, or business permissions. Never rotate keys prematurely to "see if the error disappears."

## 6. Step 2: Prepare K2 Before Switching Signing

In the test realm, open Keys → Providers and add an appropriate new generated key provider, such as `rsa-generated` for the `RS256` exercise.

Select key parameters matching environmental policy and consumer support. Never weaken key strength just to speed up testing.

If your version permits, prepare K2 as Enabled without making it the active signer yet: Active Off or lower priority than the current provider. Confirm K2's public key is published in JWKS before switching signing.

If your version's workflow activates K2 immediately upon creation, treat that moment as the signing cutover, log the exact timestamp, and proceed straight to the next step's checks. Do not describe it as a pre-cutover preparation phase once new tokens are already signed with K2.

| Preparation Phase | Selected Signing Key | Keys Required for Verification |
|---|---|---|
| Before K2 | K1 | K1 |
| K2 published, not signing | K1 | K1 and K2 per actual published state |

Early publication gives consumers an opportunity to learn the key before tokens signed with K2 appear. However, never assume every library fetches JWKS spontaneously just because the server added a key; verify actual refresh schedules.

Leave K1 intact in this step. Do not delete the old provider and create a new one simultaneously if the goal is zero-downtime scheduled rotation.

## 7. Step 3: Switch Signing to K2

Promote K2 to become the active signing choice, e.g., raising K2 provider priority above K1 for the same algorithm and use. Verify Active/Enabled states per your version's UI.

To stop K1 from signing new tokens, transition K1 to passive by turning Active Off while leaving Enabled On. **Passive** serves verification of older signatures; it is not the same as Disabled.

After the change, mint a fresh token T2 and inspect:

```json
{
  "alg": "RS256",
  "kid": "{KID_OF_K2}"
}
```

This is an example JOSE header with a placeholder. Never rely solely on unverified header contents as proof; successful verification of T2 using public key K2 proves the signing-and-verification link.

If T2 still uses K1, check actual algorithm, active provider selection, client overrides, and cluster node states. With multiple Keycloak nodes, sample transactions across the real access path and collect sufficient evidence to pinpoint when all nodes ceased signing with K1.

Never rely on a single JWKS fetch from one node to conclude the whole cluster finished transitioning. Load balancers, intermediate caches, or replication delays can cause divergent observations.

## 8. Step 4: Prove Unexpired T1 Remains Valid

Immediately after switching signing, while T1 remains within its validity window, execute:

| Token | `API-Warm` | `API-Cold` | Scheduled Rotation Expectation |
| --- | --- | --- | --- |
| T1 signed by K1, unexpired | Call endpoint | Call endpoint | Succeeds if all other conditions remain valid |
| T2 signed by K2, unexpired | Call endpoint | Call endpoint | Succeeds after key refresh per policy |

The current JWKS must continue publishing K1 for verification alongside K2 for new tokens during the lab's overlap configuration. T1 does not need modification and does not magically change its `kid` to K2.

Key takeaway: ceasing to use K1 for new signatures does not automatically invalidate T1's signature. APIs still need K1's public key, key acceptance rules, and all other token checks.

If T1 fails immediately upon switching K1 to passive, check whether you turned Enabled Off or deleted the provider instead of turning only Active Off. Then inspect JWKS, caches, and verifier error details.

If `API-Cold` accepts T2 while `API-Warm` rejects it, cache refresh behavior is the issue to investigate. Never alter token lifespans or disable signature verification to bypass that failure.

## 9. Step 5: Test JWKS Refresh Mechanics

### 9.1. When the API Encounters an Unknown Cached `kid`

A sound verifier needs a strategy to fetch new keys from the trusted source. Depending on the library, it refreshes by TTL, refreshes on unknown `kid`, or combines both with rate limiting.

Pseudocode describing the test target:

```text
verifyAccessToken(token):
    parse header within allowed size limits
    verify declared algorithm belongs to accepted config
    look up matching key in trusted issuer's cache

    if key not found:
        reload JWKS with timeout and rate limiting
        retry matching key lookup

    if still missing or reload failed per policy:
        reject token

    verify signature using standard library
    validate issuer, audience, timestamps, and token type
    check scope, roles, and resource conditions
```

This describes behavior to evaluate, not instructions to write your own JWT verifier. Rules covering algorithms, keys, and verification context appear in [JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html#section-3).

### 9.2. Throttling Reloads Under Unknown `kid` Floods

Never trigger unbounded JWKS fetches for every token bearing a random `kid`. Enforce concurrency limits, refresh cooldowns, timeouts, and backoff when a reload fails.

In the test environment, send a small batch of invalid tokens carrying unknown `kid`s to verify the API rejects them without causing a JWKS fetch storm. Never run load tests on production systems outside approved scope.

### 9.3. When JWKS Is Temporarily Unreachable

Introduce a controlled network fault between the test API and the JWKS source:

- Tokens signed by already-cached keys behave per declared staleness and lifetime policies.
- Tokens signed by unknown keys must never be accepted merely because JWKS is unreachable.
- Restoring connectivity must allow the API to learn K2 via its designed mechanism.

Stale-cache behavior depends on library and policy; document actual bounds rather than claiming all libraries behave identically. Under no circumstances should signature or expiration checks be skipped to keep an API up.

## 10. Step 6: Prove Expiration Is Independent of Key Retention

Keep K1 available for verification, then test T1 after passing `exp` plus the lab's allowed clock skew. T1 must be rejected even though K1 remains in JWKS and cache.

Per the `exp` rule, current time must precede expiration time, optionally allowing a small configured skew. This rule is defined in [RFC 7519, Section 4.1.4](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.4).

Never edit `exp` inside T1's payload to fabricate an "expired" token and call it a complete test. Altering the payload breaks the signature, causing verifiers to reject at signature validation before reaching time validation. Use a validly signed token and wait past real expiration, or use a verifier's test clock in a controlled test.

Never turn the OS clock backward or forward on a host serving other services. If using a test clock, state clearly that it is a verifier unit check; you still need a real-time check representing integration.

Expected outcomes:

```text
T1 + K1 still trusted + unexpired  -> may be accepted
T1 + K1 still trusted + expired    -> must be rejected
T2 + K2 trusted + meets contract   -> continues to be accepted
```

## 11. Step 7 Planning: Determining When K1 May Be Retired During Scheduled Rotation

### 11.1. Do Not Rely Only on a Single Sample Token

T1 expiring does not prove every token signed by K1 has expired. Another client may have a longer access token lifespan, a node may still have signed with K1 after your observation, or other token types may depend on that key.

Inventory all signed tokens, cookies, and messages tied to the provider being retired. Depending on configuration, evaluate ID tokens, refresh-related tokens, offline tokens, action tokens, logout tokens, or SAML assertions. Never assume every artifact uses the same key and algorithm; verify actual scope.

A timing criterion for the inventoried token set can be expressed as:

```text
T_retire(K1) >= T_last_sign(K1) + L_max(K1) + S + M
```

Where:

- `T_last_sign(K1)` is the latest timestamp any scoped artifact could have been issued with K1 across all relevant nodes.
- `L_max(K1)` is the maximum lifetime of accepted artifacts within that scope.
- `S` is the clock skew tolerance of consumers.
- `M` is the chosen operational safety margin.

This is a lab planning guideline, not an automatic Keycloak formula. If a long-lived artifact has no reliable upper bound, plan to re-issue, refresh, force re-authentication, or accept approved impact before retiring the key.

### 11.2. Timing Example

Suppose all scoped access tokens ceased being signed by K1 at 09:01:05 UTC, maximum lifetime is 5 minutes, allowed skew is 30 seconds, and safety margin is 60 seconds. The earliest planned retirement under this formula is 09:07:35 UTC.

If one node continued signing with K1 until 09:03, recalculate from 09:03. Never treat clicking Save in the Admin Console as the actual end of signing without evidence of cluster-wide convergence.

### 11.3. Non-Time Preconditions

Before retiring the old key, confirm:

1. All critical consumers verify K2 tokens cleanly.
2. No signing path within scope still emits K1.
3. Long-lived artifacts have an explicit handling plan.
4. Monitoring shows no unresolved new-key or JWKS-refresh errors.
5. A recovery plan exists if a rarely used integration surfaces later.

Caches holding public key K1 past retirement do not extend `exp` on valid tokens. However, if K1 is compromised, those caches become a trust-revocation problem; never apply scheduled rotation timelines as if waiting for real tokens to expire suffices.

## 12. Step 7: Retiring K1 Once Criteria Are Met

In the test realm, move K1 to Disabled by turning Enabled Off per your running version. Confirm a fresh JWKS fetch no longer returns K1 in the expected verification set.

Then re-run:

- T2 or fresh K2 tokens still verify.
- Expired T1 remains rejected.
- `API-Cold` initialized from the current key set works normally.
- `API-Warm` updates state per recorded cache policy.

At this stage, T1 failing due to expiration does not prove the API evicted K1 from cache. To test the effect of retiring a key against an unexpired JWT, run the separate scenario in the next section.

Deleting a provider is a different lifecycle operation from turning Active or Enabled off. In this lab, prefer preserving needed configuration traces until complete evidence is gathered, then clean up per test environment policy. Never copy private keys into documents to "make rollback easier."

## 13. Separate Scenario: Retiring a Key While an Old JWT Remains Unexpired

Run this scenario in an isolated rehearsal using fresh key and token labels so results never mix with the scheduled rotation just completed. For instance, use K3, K4, and T3.

1. Issue T3 with K3 using a lifespan long enough to test.
2. Have `API-Warm` verify T3 and cache key K3.
3. Switch signing to K4 and remove K3 from the published key source.
4. While T3 remains unexpired, test against `API-Warm` and `API-Cold`.
5. Record cache states, reload timestamps, and verification decisions.

Possible observed outcomes:

| Verifier | Held Key Data | Unexpired T3 After K3 Removed at Source |
| --- | --- | --- |
| `API-Warm` | Still caches K3 without an eviction policy | May still accept |
| `API-Cold` | Fetches only current key set without K3 | Fails verification against current trusted source |
| API enforcing K3 blocklist | May retain cache entry yet policy distrusts K3 | Must reject |

Actual outcomes depend on library and revocation mechanics. What the lab must prove is that actions in Keycloak and trust inside individual APIs do not synchronize instantaneously by default.

Do not assume "Enabled Off in Keycloak immediately blocks all old JWTs on every API" when consumers verify locally using cached keys. That is the difference between updating the key source and updating active consumer trust.

## 14. Separating Compromised-Key Response from Scheduled Rotation

### 14.1. Why Not Wait for Legitimate Tokens to Expire?

If private key K1 is compromised, an attacker holding that key can mint fresh signatures and forge arbitrary claims, including future expirations. While APIs still trust that key, waiting for legitimately issued tokens to expire does not eliminate forgery risk.

Scheduled rotation prioritizes continuity for valid tokens. Compromised-key incidents prioritize severing trust in the affected key. Keycloak advises generating a new key and removing the compromised one; that action must also be coordinated with consumers per [Keycloak compromised key guidance](https://www.keycloak.org/docs/latest/server_admin/index.html#realm_keys).

### 14.2. Sample Incident Response Runbook

```text
1. Identify affected realm, provider, algorithm, and kid.
2. Secure admin access, key storage, and forensic evidence.
3. Generate and verify a replacement key; switch signing to the new key.
4. Cease publishing or using the compromised key per procedure.
5. Force consumers to stop trusting the old key via a verified mechanism.
6. Verify every critical API, gateway, and application.
7. Handle sessions, long-lived tokens, and forced re-authentication per incident scope.
8. Monitor for tokens or requests still referencing the revoked key.
9. Investigate leak vector and close exposure paths before closing incident.
```

Mechanisms in step 5 may include forced key-set/cache refreshes, issuer-scoped key blocklists, or revocation protocols actually supported by consumers. Test every integration; never assume a Keycloak push or not-before update takes effect automatically across all JWT libraries.

When using a key blocklist, scope entries by issuer alongside key identifier and policy. `kid` is not globally unique across all realms. Blocking a `kid` also never replaces verifying signatures on remaining accepted tokens.

Never roll back to a compromised key to fix compatibility outages. Temporary disruption of certain integrations while patching verifiers may be necessary and should be accounted for in the response plan.

## 15. Acceptance Matrix

| ID | Test Case | Expected Result |
| --- | --- | --- |
| R01 | T1 signed by K1 pre-rotation, meets contract | Allow |
| R02 | T2 issued post-rotation | `kid` reflects K2 and signature verifies with matching key |
| R03 | Unexpired T1 while K1 is passive | Allow absent other denial conditions |
| R04 | `API-Cold` receives T2 | Allow using current JWKS source |
| R05 | `API-Warm` encounters T2 with new `kid` | Refreshes per policy and handles cleanly |
| R06 | T1 expired while K1 remains available | Rejected due to time |
| R07 | T1 with tampered payload and original signature | Rejected due to integrity |
| R08 | Validly signed token with wrong audience | Rejected |
| R09 | Token from untrusted issuer | Rejected |
| R10 | Unknown `kid`, JWKS source healthy | Rejected when no matching key found |
| R11 | Unknown `kid`, JWKS source disrupted | No fallback bypassing verification |
| R12 | Burst of unknown-`kid` tokens within small scope | Rejected; JWKS fetches remain bounded |
| R13 | Retire K1 past retention milestone | K2 tokens and `API-Cold` continue working |
| R14 | Separate run retiring K3 while T3 unexpired | Clearly observes Warm/Cold difference and eviction policy |
| R15 | Simulate distrusting K3 across consumers | K3 tokens blocked at all scoped enforcement points |
| R16 | Multi-node cluster issuing post-rotation tokens | Stops signing with old key within announced milestone |

R08 requires a validly signed token intended for a wrong audience on the test API. Simply editing `aud` inside a payload tests bad signatures without isolating the audience check.

Mark R16 executed only if your environment truly runs multiple nodes with appropriate observation methods. On a single-node lab, mark out-of-scope rather than extrapolating.

## 16. Collecting Evidence and Diagnostics

Minimum results table:

| Field | Content |
| --- | --- |
| UTC timestamp | Configuration change milestones and verification timestamps |
| Key/token labels | K1, K2, T1, T2, and recorded `kid`s |
| Provider state | Priority, Enabled, Active, algorithm |
| Verifier | Warm/Cold, version, and cache settings |
| Token state | Unexpired, expired, or policy-revoked |
| Decision | Accept/reject and reason category |
| Observed key set | Relevant `kid` list, fetch time, and source |

Never log raw JWTs, private keys, or secret-bearing exports. For `jti`, `sub`, and identifying fields, store only pseudonymized metadata needed per policy.

Common failure patterns:

- Only new tokens fail: check JWKS source, refresh-on-unknown-`kid`, and allowed algorithms.
- Only unexpired old tokens fail immediately: check whether K1 was disabled or deleted prematurely.
- Subset of replicas fail: check per-replica caches, config versions, and JWKS connectivity.
- Expired tokens still succeed: check clocks, leeway, auth decision caches, and whether requests actually pass through token verification.
- Revoked-key tokens still succeed: check cached key trust, revocation policies, and actual validation paths.

## 17. Completion Criteria and Turning This into an Operational Runbook

The lab is complete when you prove that valid older tokens continue working across the scheduled transition window, new tokens verify across all scoped consumers, expired tokens are rejected, and key retirement relies on measurement rather than guesswork.

A runbook should specify operators, scoped keys and algorithms, how old-key signing cessation is confirmed, retention duration, cache checks, abort criteria, and recovery steps. For scheduled rotations, rollback is considered only while the old key remains trustworthy and with a plan for tokens already signed by the new key.

Reports must separate scheduled rotation drill results from compromised-key simulation results. The core verification chain is **signing key selected → public key published → consumer cache → signature and claim verification → access decision**. Flipping provider states in Keycloak alone does not prove that entire chain is secure.