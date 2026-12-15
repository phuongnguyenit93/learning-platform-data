# Migration Rollback in HTTP Request HMAC Authentication

## 1. Goals and Scope

In the **Migration** chapter, **Migration Rollback** answers a practical operational question: when transitioning an HTTP HMAC request signing/authentication mechanism and error rates, latency, or security risk spike, how do you return the system to a stable state **without weakening established authentication guarantees**?

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The system uses a **shared secret** and a **canonical request** comprising HTTP method, URI, signed headers, and/or body per a versioned contract. The verifier checks HMAC signatures, validates timestamp/nonce anti-replay, manages key rotation, handles proxy/gateway transformations accurately, and **separates authentication from authorization**.

A migration rarely changes just one library. It can simultaneously impact:

- client SDKs building requests and canonical bytes;
- signature formats, HMAC algorithms, and key selection;
- Spring MVC/WebFlux or gateway verifiers;
- shared secret stores and `ACTIVE` / `VERIFY_ONLY` / `REVOKED` states;
- timestamp windows and nonce TTLs in the replay store;
- route rewrites, signed headers, and TLS termination;
- how authenticated principals and authorities are constructed post-verification;
- multi-region rollouts, parallel old/new backends, and unupgraded partners.

**Rollback does not always mean redeploying version N-1.** Sometimes the older software does not understand new signatures; sometimes it still accepts revoked keys; sometimes reverting configuration reopens HMAC-V1 in violation of current policy. In those situations, **rolling forward with a compatibility patch** or **controlled containment** is safer than a direct rollback.

After this lesson, learners will be able to:

1. Distinguish rollbacks across code, configuration, traffic, contract, credentials, and security policy.
2. Build a client–gateway–verifier–key–nonce-store compatibility matrix before migration.
3. Define **security invariants** that must never be violated during rollback.
4. Identify safe rollback targets per migration phase, with stop conditions and blast-radius controls.
5. Build rollback runbooks, canaries, metrics, and service recovery decisions.
6. Verify HMAC contract rollbacks using golden vectors, integration tests, multi-node replay tests, and proxy/gateway tests.
7. Respond to failures after key rotation, secret leaks, security downgrades, or authorization bugs triggered by auth changes.
8. Write verifiable migration/rollback reports without claiming success solely from HTTP 2xx rates.

**Principle:** roll back only when the target state **still satisfies current security policy**. Never trade away request integrity, anti-replay, or key revocation to reduce `401` errors.

## 2. Rollback Has Multiple Distinct Layers

Identify the exact **target** and **scope** being reverted before touching production. Layers are not interchangeable.

| Rollback type | Example | Specific risk |
| --- | --- | --- |
| **Binary/application rollback** | Replace backend image N+1 with N. | N may lack the V2 verifier, recent security fixes, or fail-closed logic. |
| **Gateway/ingress rollback** | Restore pre-migration route rewrites or TLS settings. | Alters signed public target/authority, trust boundaries, and mTLS. |
| **Feature/config rollback** | Disable V2 routing or revert a cohort config. | A flag might simultaneously disable MAC verification or open `permitAll`. |
| **Traffic rollback** | Shift traffic off the canary onto the prior backend pool. | Older backends may fail to enforce new request suite/key policies. |
| **Client/SDK rollback** | Revert signer from V2 to V1. | Server policy may already require V2; V1 keys may be revoked or unprovisioned. |
| **Contract rollback** | Revert to old canonicalization or change signed header order. | Alters **signed bytes**, inviting signature confusion or downgrade. |
| **Credential rollback** | Reuse key ID/secret from before rotation. | Can resurrect leaked or revoked secrets. |
| **Security policy rollback** | Re-allow HMAC-V1 after its sunset milestone. | May violate minimum security policy and threat model. |
| **State/store rollback** | Restore Redis nonce store or DB cache from a snapshot. | Can **forget already-accepted nonces**, enabling replay of signed requests. |
| **Operational rollback** | Abort rollout, isolate new nodes, keep current safe build. | Must verify the remaining build still enforces current policy. |

Use precise language in incident channels—for example, "**roll back gateway path rewrite for the 5% canary**," rather than "roll back HMAC." Exact scope tells responders which components **must not** be reverted together.

### Distinguishing rollback from roll forward

**Rollback** returns a component to a previously verified state; **roll forward** ships a new patch fixing the bug while keeping the new security requirements intact.

For instance, once a V1 key is declared compromised and V1 acceptance is forbidden, an N-1 backend that still passes V1 is an **invalid rollback target**. Solutions include shipping N+2 to fix V2 canonicalization, or temporarily blocking sensitive operations while deploying the patch. Returning a controlled `503` is safer than returning `200` on requests signed with a compromised secret.

## 3. Security Invariants That Must Never Be Rolled Back

Before designing any "rollback" switch, encode **invariants** as tests and deployment gates.

### 3.1. Mandatory authentication guarantees

For requests within HMAC scope:

1. **MAC must be valid** over the versioned canonical bytes covering exact method/URI/headers/body per contract. Never drop signed fields to work around mismatches.
2. **Shared secret must match exact scope** (client/tenant/key ID); never iterate through all secrets or other tenants until a tag matches.
3. **Key state must be valid:** `REVOKED` or `EXPIRED` must never revert to `ACTIVE` via a software or config rollback.
4. **Suite/algorithm must be policy-permitted;** never let a client capability header bypass the server-side allowlist.
5. **Timestamp** must be signed and checked for freshness against a trusted clock and policy. Never allow an unbounded time window.
6. **Signed nonce** must be atomically reserved in the shared replay store; never permit reuse due to lost state or failover.
7. If key store or replay store is untrusted/unavailable, **fail closed**; never establish an authenticated principal when dependencies fail.
8. **Gateway assertions** may be trusted only from an authenticated verifier bound to the proper trust boundary; never trust client-supplied headers.
9. Establish `Authentication` only after full HMAC verification passes; **authorization** still checks authorities/scopes independently.
10. Every ingress, route alias, and node in scope must enforce the same minimum baseline policy.

Rollback **must never** turn `401` bad-signature rejections into `200`, `403` insufficient-permission rejections into `200`, or replay-store failures into accepted requests.

### 3.2. Why "restoring old secrets" is so dangerous

Suppose a V1 key leaks. Even though HMAC-SHA256 remains mathematically sound, an attacker holding the secret can mint fresh requests with new timestamps and nonces. Re-enabling the V1 key to fix old client errors reopens full forgery capability.

Therefore:

- **Revocation is a security decision**, not an application version toggle to auto-undo.
- Changing credential state back requires security-owner approval against the threat model, auditing, and evidence; **never auto-undo revocations**.
- On key leak, issue fresh credentials over a secure channel and assess client impact—never reuse exposed secrets "because clients haven't updated yet."
- Binary rollbacks must read the active key policy; never bake old credential snapshots into artifacts/containers.
- Where caches retain keys, verify TTLs, invalidations, and maximum revocation propagation windows.

**Security policy is the minimum floor**, not a dial to turn down automatically whenever SLOs dip.

## 4. Example Migration: HMAC-V1 to HMAC-V2

This lesson uses two illustrative suites, **not Spring Security defaults**.

| Property | HMAC-V1 | HMAC-V2 |
| --- | --- | --- |
| Algorithm | HMAC-SHA256 | HMAC-SHA512 |
| Java JCA name | `HmacSHA256` | `HmacSHA512` |
| Tag | 32 bytes | 64 bytes |
| Encoding | Standard Base64 of full tag | Standard Base64 of full tag |
| Canonical version | `HMAC-V1` | `HMAC-V2` |
| Signed data | Method, public URI/authority, selected headers, body digest, timestamp, nonce | Same data groups, with explicit version/algorithm binding |
| Key ID | V1 key per credential scope | V2 key per credential scope |
| Replay guard | Shared atomic nonce store | Shared atomic nonce store |
| Server policy | Transitional legacy per client | Preferred/required for migrated cohorts |

Suite names and signed fields are merely an example versioned contract. In production, if V2 changes URI canonicalization or body digest calculation, you need dedicated golden vectors and a dedicated migration plan. HMAC-SHA512 alone does not cure missing method/body coverage or leaked shared secrets.

### 4.1. How reversible is each rollout phase?

```mermaid
flowchart LR
    A["A: Baseline V1"] --> B["B: Deploy dual-support verifier"]
    B --> C["C: Provision V2 key + canary signer"]
    C --> D["D: Migrate client cohorts"]
    D --> E["E: Pin min-suite V2"]
    E --> F["F: Sunset V1 + revoke old key"]
    B -. "Traffic rollback possible while policy permits V1" .-> A
    C -. "Halt canary or revert client to V1 if permitted" .-> B
    D -. "Cohort rollback with policy gate" .-> C
    E -. "Never auto-reopen V1" .-> E
    F -. "Never resurrect revoked key" .-> F
```

| Phase | State | Acceptable rollback | What to avoid |
| --- | --- | --- | --- |
| A — V1 baseline | Only V1 accepted | Revert to baseline if no security mandate requires V2 | Using a baseline that violates current policy. |
| B — Verifier supports V1+V2 | Clients still sign V1; new backend reads V2 | Roll back new deploy if V1 allowed and no V2 clients active | Pulling V2 verifier while clients already send V2. |
| C — Provision V2 + canary | Small cohort signs V2 | Stop canary; use V1 **only if keys/policy remain valid** | Auto-downgrading signer to V1 on 401s. |
| D — Migrating cohorts | V1/V2 active concurrently | Move cohort to a compatible, approved safe path | Routing V2-only clients to V1-only backends. |
| E — Pin minimum V2 | Cohort banned from V1 | Roll forward fixing V2 or isolate cohort | Lowering `minSuite` to V1 to boost 2xx. |
| F — Sunset/revoke V1 | V1 retired, old keys revoked | Never roll back policy/keys; roll back only components keeping V2 intact | Restoring revoked keys or legacy suites on deploy failure. |

**A migration has a "point of no safe return" for legacy policy:** once V1 is banned for confirmed risk, every fallback target must uphold that ban. This does not ban code rollbacks altogether; it bans **rollbacks that drop protection**.

### 4.2. Capability is not authorization

A client may know how to sign both V1 and V2. However, `supportedByClient={V1,V2}` differs from `allowedByServerForCredential={V2}`. An unauthenticated `X-Client-Capabilities` header cannot reopen V1. If a V2 request returns `401`, the cause could be MAC, timestamp, nonce, key, or gateway—never an invitation to automatically retry V1.

## 5. Compatibility Matrix Before Designing Rollback

Safe rollback requires **knowing who sends what and who can verify it**. Lock down a matrix before each phase.

| Client | Suite / key | Gateway | Backend | Server policy | Expected outcome |
| --- | --- | --- | --- | --- | --- |
| Old SDK | V1 / active V1 key | G1 dual | B1 dual | V1 still allowed for cohort | Passes with fresh nonce and valid permissions. |
| New SDK | V2 / active V2 key | G1 dual | B1 dual | V2 permitted | Passes. |
| New SDK | V2 / active V2 key | G1 dual | B0 V1-only | V2 required | **Incompatible**; never route V2 traffic to B0. |
| Old SDK | V1 / revoked V1 key | G1 dual | B1 dual | V1/key banned | Rejected **even with exact MAC**. |
| New SDK | V1 / V2-only key | G1 dual | B1 dual | Key restricted to V2 | Rejected for key/suite mismatch. |
| New SDK | V2 / active V2 key | G0 V1-only | B1 dual | V2 permitted | Gateway path not ready; block rollout. |
| New SDK | V2 | G1 new path rewrite | B1 uses old URI | V2 permitted | Signature mismatch unless public target is preserved. |
| New SDK | V2 | G1 verifies HMAC, backend takes assertion | Backend trusts only authenticated gateway | V2 permitted | Passes when trust boundary holds; direct bypass blocked. |
| New SDK | V2 | G1 dual | B1 dual | Replay store unavailable | Fails closed; zero business execution. |
| New SDK | V2 | G1 dual | B1 dual | Valid MAC, lacks authority | `403`, not signature failure. |

Test every positive compatibility row **with fresh timestamps and nonces**. Sending the same signed request across two backends sharing a replay namespace causes the second node to return `401` for **valid** replay protection, not incompatibility.

### 5.1. Who owns the decision?

Rollback decisions must involve:

- **Security owner:** approves or rejects rollback targets based on minimum suite, key state, and threat model.
- **API/backend owner:** ensures verifier, security chain, and handlers remain compatible.
- **Gateway/platform owner:** ensures edge policy, TLS, routing, trusted forwarding, and direct-backend protection.
- **Credential owner:** governs revocation/rotation and shared-secret scopes.
- **SRE/incident commander:** coordinates execution, canaries, abort/recovery, and impact assessment.
- **Client/partner owner:** coordinates cohort SDKs/provisioning and incompatibility mitigation.

A runbook must never let a deploy pipeline automatically "re-enable V1 for everyone" when `401`s spike. Any action capable of relaxing security policy needs **dedicated change control**, auditing, and explicit approval.

## 6. Architecture Separating Code Rollback from Policy Rollback

### 6.1. Never bake all security policy into old binaries

Suppose version N+1 supports V1 and V2; after V1 sunset, central policy bans V1. If binary N still hard-codes `allowV1=true`, rolling back to N reopens V1 regardless of current policy.

Safer design:

- Maintain an authoritative policy source scoped by client/tenant/key/route/suite/time, with access control and auditing.
- Each verifier processes only suites **both supported by the implementation and allowed by policy**.
- Key state and revocations are read from a trusted source with proper freshness/invalidation.
- Binary rollback **cannot** lower minimum policy; if a binary cannot enforce current policy, it **fails readiness** for protected traffic.
- Verifiers define fail-closed handling when the policy store is unavailable: never default to allow-all or legacy V1.
- Deployments verify policy compatibility **before shifting traffic** and monitor drift across nodes.

Distinguish **cached policy within valid TTL** from **stale untrusted policy**. During emergency key revocation, un-invalidated caches are unacceptable even with long TTLs. Revocation SLAs and behavior when disconnected from policy authority must be designed explicitly.

### 6.2. Suite selection rule

```text
effectiveAllowedForRequest =
    implementationSupported
    ∩ endpointAllowed
    ∩ clientCredentialAllowed
    ∩ policyAllowedAtDecisionTime

request.suite ∈ effectiveAllowedForRequest
AND credential.state == usable
AND credential.scope == claimed client/tenant
AND signature == expected MAC over selected contract
AND timestamp within freshness window
AND nonce atomically reserved
```

This models the required conditions, not a client-driven server policy selection. Pre-verification `request.suite` and `keyId` are only **untrusted lookup hints**; the authenticated principal is established only after MAC and all security checks pass.

### 6.3. Configuration generation and preventing policy reversion

When policies sync across nodes, attach versions/generations:

```yaml
policy_generation: 83
allowed_suites:
  partner-a: [HMAC-V2]
minimum_suite:
  partner-a: HMAC-V2
credential_revocations:
  - key-v1-compromised
effective_at: '2026-12-02T00:00:00Z'
```

Values are illustrative; real systems may keep identifiers and key states in a credential service with finer-grained policies. **Never** hard-code production secrets in this config.

If an older binary understands only a prior policy schema, there are two safe options: **route no traffic to that binary**, or update the binary/shim to **enforce all new policy fields**. Never ignore unknown fields and default to allow.

Note: storing `policy_generation` inside a rollback-prone config file **is not sufficient anti-rollback protection**. You need a trusted policy source with restricted write access, auditing, external floor state not wiped by the same rollback, and fail-closed semantics. If a policy store is restored from an old snapshot, any counter inside that snapshot rolls back too. Systems need an independent anti-rollback boundary or controlled state-restoration governance.

## 7. Never Roll Back Nonce Store State

HMAC proves request integrity, not uniqueness against an attacker **replaying an exact captured signed request** within the timestamp window. Anti-replay usually pairs a signed nonce with an atomic insert-if-absent operation in a shared store.

```text
SET replay:<scoped-credential>:<nonce> 1 NX PX <ttlMillis>
```

`NX` creates the key only if absent, and `PX` sets TTL atomically. Namespace must use the verified credential/client scope; never let an unverified `X-Client-Id` choose a higher-privilege replay space.

### 7.1. Restoring a Redis snapshot can reopen replay

Suppose request `R` is accepted at 12:00:00 and its nonce recorded. After a bad deploy, operators **restore Redis to an 11:59:00 snapshot**. That snapshot lacks `R`'s nonce; while `R`'s timestamp stays within the freshness window, copies of `R` can be accepted again.

Therefore:

- Never treat the replay store as a harmless cache to roll back.
- Never clear or bypass nonce namespaces when switching V1 ↔ V2 without proving safety.
- Never fall back to per-node local nonce caches during rollback to "avoid Redis dependency."
- If replay-store integrity is lost, protected operations must **fail closed or enter containment** until safe recovery is established.
- Audit all requests accepted since the snapshot and their business impacts, including idempotency/transaction side effects.

If a client retries a signed request with a **fresh nonce**, it can authenticate validly and **still cause duplicate side effects**. Nonces never replace business idempotency keys.

### 7.2. Timestamp windows and nonce TTL

Suppose policy allows timestamps up to 300 seconds in the past and 30 seconds in the future. A nonce first reserved when its timestamp sits 30 seconds in the future may need retention for **330 seconds or longer** (plus inter-verifier skew bounds and margin).

```text
minimum_nonce_ttl >= maxPast + maxFuture
                     + boundedRelativeClockSkew
                     + operationalMargin
```

This is a **conservative design estimate**, not a substitute for proving real clock/store expiry behavior. If a code rollback drops TTL back to 300 seconds, a valid request can remain acceptable after its nonce expires. Add regression tests for TTL, shared stores, multi-node races, and Redis eviction/failover.

### 7.3. Should nonce namespaces change with keys/suites?

There is no universal rule that nonce namespaces **must** embed the suite. It depends on protocol, credential scope, cross-suite replay requirements, and key reuse.

- If V1 and V2 use **two separate keys** with distinct key IDs, credential-scoped namespaces may fit.
- If the same shared secret spans the transition, explicitly design domain separation, suite binding, nonce uniqueness, and cross-format replay defense.
- Never add or strip suite segments from Redis keys merely to silence `NONCE_REPLAY` during rollback.
- Keep reserved V1 and V2 nonces valid as long as either may still be accepted under policy.
- Never use namespace mismatches as an excuse to skip nonce checks.

Any namespace change is a **security protocol change** requiring a threat model and tests.

## 8. Key Rotation Rollback: Asymmetric State Transitions

Key rotation typically follows this lifecycle:

```mermaid
stateDiagram-v2
    [*] --> PREPARED
    PREPARED --> ACTIVE: Provision and activate
    ACTIVE --> VERIFY_ONLY: Stop new signing
    VERIFY_ONLY --> REVOKED: Revoke or retire
    ACTIVE --> REVOKED: Compromise
    REVOKED --> [*]
```

This diagram illustrates one policy; not all platforms use identical state names. As a rule, transitioning from `REVOKED` back to `ACTIVE` is never an automatic technical rollback.

| Scenario | What may be rolled back? | What must never be rolled back? |
| --- | --- | --- |
| New SDK signs invalid canonicalization | Roll back signer for cohort if old key still allowed, or roll forward fixing signer. | Never restore leaked/revoked keys. |
| Client missed V2 key provisioning | Pause cohort move, fix provisioning; keep client on V1 key within valid grace window. | Never let client use another tenant's key or skip key lookup. |
| Backend missed key cache update | Fix invalidation/readiness, route back to compatible backend. | Never leave stale keys open indefinitely. |
| Old key discovered leaked in logs | Rotate/revoke key, isolate logs, audit. | Never re-enable old key just because 401s rose. |
| Verify-only overlap expired | Adjust rollout schedule pre-cutoff if policy allows, with approval. | Never extend verify-only after security-incident revocation. |
| Secret store unavailable | Containment, restore store, fail closed. | Never fall back to hardcoded shared secrets from old builds. |

Key ID and algorithm/contract version are **two distinct axes**. A V2-only key must not be used to verify V1 requests merely because both use HMAC. The server must bind allowed suites in key metadata.

### 8.1. Never use an old secret-store snapshot as a rollback plan

An old snapshot can omit recent revocations, hold compromised secrets, or carry broader permissions. Restoring a secret manager requires a dedicated **security state recovery procedure** with audits and revocation verification—never assume restoring a backup yields a safe acceptance state.

## 9. Proxy/Gateway Rollback Without Breaking Canonical Targets

A migration may simultaneously alter ingress, TLS termination, upstream HTTP version, or path prefix stripping. When rolling back a gateway, identify the **authoritative HMAC verification point**.

### Example

Client signs:

```text
POST /public/api/orders?source=partner
Host: api.example.test
X-Timestamp: 2026-12-02T03:00:00Z
X-Nonce: <unique test nonce>
```

The new gateway strips `/public` to `/api/orders` before the backend. If the backend builds the canonical URI from the rewritten path instead of the **signed public target** specified by contract, signature mismatches spike.

Rolling back the route rewrite may help **if** the previous config still satisfies contract and trust boundaries. However, if the new backend expects only the new target shape, rolling back only the gateway creates a different mismatch.

### Three common verification patterns

1. **Backend verifies:** the backend must obtain a trusted preserved public target/authority or authenticated metadata forwarded by the gateway. Never trust client-supplied `X-Original-URI`.
2. **Gateway verifies before rewrite:** edge checks MAC + timestamp + nonce, then forwards a principal assertion over an authenticated channel like mTLS/service auth; backend still runs authorization.
3. **TLS passthrough:** backend terminates TLS directly; still enforces routing, key state, and replay policy.

**TLS termination does not mean HMAC authentication passed.** Changing mTLS, `Host`, `Forwarded`, and `X-Forwarded-*` alters trust boundaries; rollback tests must cover spoofed forwarding headers, direct-backend access, and alternate ingresses.

### Gateway regression matrix

| Gateway change | Positive test | Negative/security test |
| --- | --- | --- |
| Prefix stripping | Client signs public URI, verifier receives exact contract bytes. | Altering signed path after signing fails; never drop path signing. |
| Query normalization | Known query vectors pass through real ingress. | Altered percent-encoding/order/duplicates behave strictly per policy. |
| Host/authority rewrite | Public `Host` and HTTP/2 `:authority` accurate at verify point. | Forged `X-Forwarded-Host` cannot alter canonical authority. |
| Header forwarding | Signed headers preserved/normalized per grammar. | Duplicate signed headers and forged identity assertions rejected. |
| Body compression/decompression | Body bytes hashed properly at verify point. | Signing body A and sending body B rejected. |
| HTTP/2 ↔ HTTP/1.1 | Contract compatible or verified at edge. | No bypass via method override/smuggling ambiguity. |
| Upstream retries | Idempotency/replay behave per contract. | Same signed request never executes side effects twice. |
| TLS/mTLS reconfiguration | Trusted certs/identities work. | Untrusted certs/direct-backend bypasses rejected. |

Never "fix" rollback by dropping method, URI, body digest, or headers from signed fields. That is a **security coverage reduction**, not a compatibility fix.

## 10. Decision Framework: Rollback, Roll Forward, or Containment?

Decide based on the **security validity of the target state**, not solely recovery speed.

| Symptom | Preferred direction | Rationale |
| --- | --- | --- |
| Backend N+1 crashes; N enforces current V1/V2 policy accurately | Verified binary or traffic canary rollback. | Rollback target preserves all security invariants. |
| V2 client fails canonical serialization; V1 remains policy-valid for cohort | Controlled client rollback; prioritize fixing signer/golden vector. | Do not lower server min-suite while policy permits V1. |
| V2 client fails, cohort already pinned V2-only | Roll forward V2 or containment. | V1 rollback violates minimum suite. |
| V1 secret leaked and revoked | Roll forward or temporarily block protected operation. | V1 is no longer a valid security state. |
| New gateway mis-rewrites signed URI; old gateway holds valid trust boundary | Roll back gateway canary after gateway contract tests. | Restores canonical target without lowering auth assurance. |
| Old gateway lacks newly required mTLS/identity-assertion verification | Roll forward; never roll back to old gateway. | Backward deployment opens the trust boundary. |
| Replay store times out / state lost on failover | Fail closed, restore store safely; optional traffic containment. | Never fall back to local nonce caches or restore stale nonce snapshots. |
| Server policy applied wrong client/tenant scope from config rollout | Roll back **only the erroneous policy scope** via audited/security-reviewed change, keeping revocations and minimum floor. | Distinguish fixing misconfiguration from reopening banned policies. |
| HMAC p99 spikes after JDK upgrade | Profile stages/CPU, roll back runtime if security-compatible. | Performance regressions never justify dropping MAC/replay. |
| `403`s spike post-migration | Check authority/principal mapping, fix authz policy precisely. | `403` is not a signature mismatch. |
| `401`s spike from node clock skew | Fix time source / isolate node; do not roll back crypto suite. | Widening timestamp windows increases replay exposure. |

### Decision tree

```mermaid
flowchart TD
    A["Migration error / SLO drop"] --> B["Classify error: 401/403/5xx/latency/replay"]
    B --> C{"Bypass, key compromise, or policy violation?"}
    C -->|Yes| D["Containment + security incident response"]
    D --> E["Never auto-rollback keys/min-suite"]
    C -->|No| F["List specific rollback targets"]
    F --> G{"Does target enforce min-suite, key revocations, replay, and authz?"}
    G -->|No| H["Roll forward / controlled rejection"]
    G -->|Yes| I["Compatibility + negative security tests"]
    I --> J{"Tests and readiness PASS across all verify points?"}
    J -->|No| H
    J -->|Yes| K["Canary rollback by cohort/traffic"]
    K --> L{"Metrics and invariants stable?"}
    L -->|No| D
    L -->|Yes| M["Expand gradually, monitor, close change"]
```

For confirmed bypasses or key compromises, the incident commander and security owner drive containment. Never run automated rollback pipelines lacking security guardrails.

## 11. Defining Safe Rollback Targets Before Starting Migration

A solid rollback plan is written **before cutover**, not improvised during an outage.

### 11.1. Baseline dossier

Record **secret-free** facts:

- Artifact/image digests of client SDKs, gateways, backend verifiers, and security config.
- Contract versions, algorithm IDs, canonical byte grammars, and golden vector IDs.
- Credential metadata: key IDs, scopes, states, allowed suites, effective/expiry times; **never store shared secrets in rollout docs**.
- Policy generation, per-cohort minimum suites, and sunset/revocation milestones.
- Replay store namespace schema, TTL, failover/eviction policy, and time-sync configuration.
- Topology of verification points, ingress/Host/path rewrites, TLS/mTLS boundaries.
- Baseline p50/p95/p99 latencies, `401`/`403`/`5xx` rates, key lookup/replay RTTs, and client counts by suite.
- Protected endpoints and expected authorities, including direct-backend paths.

Across multiple regions, document what each region/node actually runs. "Everything is on N+1" is often false during rolling deploys.

### 11.2. Rollback trigger criteria

**Illustrative** examples:

- Unexpected `401` rate in **validly signed traffic** breaches SLO/error budget or approved baseline threshold.
- `5xx` spike traced to credential/replay stores or gateway rollout; prove root cause first.
- p99 authentication or end-to-end latency breaches operational limits.
- A new release diverges from golden vectors on body/method/URI/header signing contracts.
- V2 canary fails on a subset of verifier nodes.
- New security flaw: unsigned, revoked, replayed, or wrong-scope requests accepted. This triggers **containment**, not default rollback.

Thresholds must fit the actual system; no single "p99 < 500 ms" or "401 < 1%" fits all HMAC APIs.

### 11.3. Non-rollback criteria (hard stops)

Enforce **hard stops**:

- Target verifier accepts revoked keys or legacy suites outside policy.
- Shared/atomic nonce enforcement or store integrity cannot be guaranteed.
- Target drops signed fields, letting verifier and handler see different requests.
- Gateway rollback opens direct backend access or trusts spoofed identity assertions.
- App rollback drops authority checks or turns `403` into `200`.
- Migrated V2 clients cannot be identified and target lacks V2 support.
- A confirmed leaked secret would have to be restored to roll back.
- Canaries/negative tests did not run or accepted tampered/replayed requests.

When no target is valid, **roll forward** or isolate sensitive operations cleanly.

## 12. Phased Rollback Runbook

### Phase 0 — Trigger and coordinate

1. Log incident/change ID, UTC timestamp, and symptoms.
2. Assign incident commander, security owner, and gateway/backend/credential owners.
3. **Freeze concurrent rollouts** altering signers, verifiers, policies, or credentials to avoid masking root causes.
4. Bound scope: route, client cohort, region, key/suite, gateway path, and environment.
5. Classify errors: signature mismatch, malformed tag, timestamp, nonce, key state, authorization, `5xx` dependency, or performance.
6. Assess security impact: were unauthenticated requests accepted, keys exposed, or replays allowed?
7. Capture **sanitized config metadata/snapshots**, versions, and audit telemetry.

**Never** attach shared secrets, raw signatures, or real canonical requests to tickets. Reproduce using synthetic fixtures/golden vectors.

### Phase 1 — Select rollback target and type

1. Using the compatibility matrix, identify verifier and gateway versions capable of serving **active clients**.
2. Confirm the target binary enforces server-side min-suite, key revocations, nonce TTL, authorization, and TLS trust boundaries.
3. Decide between **traffic**, **binary**, **gateway config**, or **client cohort** rollback vs rolling forward.
4. Explicitly isolate changes that **must not revert**: revoked keys, post-sunset minimum policy, replay state, mandatory security patches.
5. Define stop/abort rules, rollback-of-the-rollback steps, and required approvers.

### Phase 2 — Verify target before shifting traffic

Run against production-like canary/staging:

- V1/V2 golden vectors via an independent signer; canonical bytes and tags unchanged.
- Valid requests with fresh timestamps, fresh nonces, active keys, and proper authorities.
- Negative mutations on signature, body, method, URI, and headers.
- Revoked/expired keys, tenant mismatches, unknown suites.
- Expired/future signed timestamps, single-node and multi-node replays, key/replay store timeouts failing closed.
- Gateway public path/authority, signed headers, TLS/mTLS, and direct-backend bypasses.
- Real MVC `SecurityFilterChain` or WebFlux `SecurityWebFilterChain` enforcement.
- Positive `2xx`, expected `401`/`403`/`413`/`429`/`503`, and **zero side effects** from rejected requests.

If the target fails, **abort rollback** rather than deleting failing tests.

### Phase 3 — Canary rollback

- Shift a small slice of cohort/route/region using **verified** traffic controls, never raw client headers as identity.
- Retain the shared replay store and all reserved nonces.
- Keep min-suite policy and revocations pinned at the trusted source; never restore old snapshots.
- Confirm routed edge nodes and backends support the cohort's suites.
- Monitor actual accepted RPS and unexpected `401`s, not just aggregate HTTP `2xx`.
- Halt immediately if tampered/replayed/revoked requests pass, wrong principals appear, `403`s vanish, or direct paths bypass checks.

**Never auto-downgrade V2 clients to V1 on canary `401`s.** If changing the signer is an official rollback action, it must stay within approved policy/cohort rules using valid keys.

### Phase 4 — Gradual expansion

Once the canary meets observation windows and criteria:

1. Expand region/cohort/route incrementally with stop readiness.
2. Verify identical policy generations and key revocations across all instances.
3. Watch latency percentiles, error budgets, credential/replay store RTT, nonce duplicates/errors, and CPU/GC.
4. Confirm active client versions are not falsely rejected by routing changes.
5. Verify valid MACs lacking permissions **still return `403`**.
6. Compare against baseline under matched traffic mix, body sizes, and gateway topology.
7. Inventory remaining versions: verify no unexpected old nodes linger.

### Phase 5 — Stabilize and post-check

- Lock down configuration drift and resolve any paused migration rollouts explicitly.
- Verify nonce store and key-state consistency post-rollback; zero valid entries lost.
- Reconcile rejected transactions, retries/idempotency, and affected side effects.
- Add regression tests capturing the exact root cause without altering baseline golden vectors to fit broken outputs.
- Update timelines, decision logs, SLOs, rollback runbooks, and ownership.
- If security policy forbade rollback, document why and track the roll-forward plan.

## 13. Spring Security: Rollbacks Must Enforce the Same HMAC Guarantees

Some migrations only refactor how the verifier registers in `SecurityFilterChain` or `SecurityWebFilterChain`, yet rolling back an older binary can alter **filter order** or authentication fallbacks.

### Spring MVC

Check for these pitfalls:

- Do `securityMatcher` and `requestMatchers` cover all protected routes post-rollback?
- Did a `permitAll` rule for health/status accidentally cover `/api/**`?
- Is the custom HMAC filter inside the security chain, or auto-registered externally and running twice?
- Does `AuthenticationException` inside the filter map cleanly to the auth failure/entry point?
- Does another Basic/Session/JWT provider authenticate principals on **HMAC-mandatory** routes?
- Does a body-reading filter supply a replayable wrapper for `@RequestBody`? `ContentCachingRequestWrapper` does not make an already-consumed stream replayable by itself.
- Do `AuthorizationFilter` and method security still enforce business scopes?

Conceptual configuration illustrating invariants:

```java
@Bean
SecurityFilterChain partnerApi(
        HttpSecurity http,
        HmacAuthenticationFilter hmacFilter) throws Exception {

    http
        .sessionManagement(sm -> sm.sessionCreationPolicy(
            SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/health/live").permitAll()
            .requestMatchers("/api/partner/**")
                .hasAuthority("orders:write")
            .anyRequest().denyAll())
        .addFilterBefore(hmacFilter, AuthorizationFilter.class);

    return http.build();
}
```

**Do not treat this skeleton as a complete defense.** `HmacAuthenticationFilter` must ensure every protected request passes HMAC verification and establishes a principal only upon success; distinguish HMAC principals from session/bearer principals where required. `permitAll` is an authorization rule and does not bypass custom filters automatically. `addFilterBefore` orders filters relatively without guaranteeing exception translation in every setup—verify actual filter/entry-point behavior via integration tests.

### Spring WebFlux

In WebFlux, verify:

- `AuthenticationWebFilter` or custom `WebFilter` composes `Mono`/`Flux` cleanly and **invokes downstream only after verification succeeds**.
- No `onErrorResume(... -> chain.filter(exchange))` when key/replay stores fail.
- No `switchIfEmpty(chain.filter(exchange))` bypassing unauthenticated requests.
- `ReactiveSecurityContextHolder`/Reactor Context is used properly, never ThreadLocal principals.
- Body verification over `Flux<DataBuffer>` uses bounded buffering/decorators, releases pooled buffers, and passes exact signed bytes to handlers.
- Retries/resubscriptions neither bypass the nonce guard nor run the handler twice.

A WebFlux test binding only the controller without `SecurityWebFilterChain` **does not prove HMAC protects the endpoint**; test with the full security application context or a real HTTP server.

## 14. Java: Policy Gate Independent of Binary Version

The example below illustrates **a policy gate enforcing suite rules after rollback**. It is not a built-in Spring component and does not replace a full verifier.

```java
import java.util.EnumSet;
import java.util.Set;

enum SignatureSuite {
    HMAC_V1, HMAC_V2
}

enum KeyStatus {
    ACTIVE, VERIFY_ONLY, REVOKED, EXPIRED
}

record CredentialPolicy(
    String clientScope,
    String keyId,
    KeyStatus status,
    Set<SignatureSuite> allowedSuites,
    long generation) {}

final class HmacPolicyGate {

    void requireAllowed(
            SignatureSuite declaredSuite,
            CredentialPolicy credential,
            Set<SignatureSuite> endpointAllowed,
            Set<SignatureSuite> implementationSupported) {

        if (credential.status() == KeyStatus.REVOKED
                || credential.status() == KeyStatus.EXPIRED) {
            throw new SecurityException("HMAC credential not usable");
        }

        // ACTIVE or VERIFY_ONLY proceeds to further checks;
        // validity windows / revoked flags must still be enforced.
        if (!credential.allowedSuites().contains(declaredSuite)
                || !endpointAllowed.contains(declaredSuite)
                || !implementationSupported.contains(declaredSuite)) {
            throw new SecurityException("HMAC suite not allowed");
        }
    }
}
```

**Safety prerequisites for using this pattern:**

- `CredentialPolicy` must come from an **authoritative server-side source**, scoped by client/tenant/key ID; `generation` must be checked against the current trusted policy floor, not just a value from a rollback-capable snapshot.
- Pre-HMAC `declaredSuite` is **untrusted input**; parse via an exact allowlist. Afterward, suite identity must sit inside canonical bytes proven by the MAC.
- `allowedSuites` and `endpointAllowed` must never come directly from `X-Client-Capabilities`.
- `VERIFY_ONLY` may verify only within the key's validity/overlap window; the sample omits time bounds, which production must check.
- Actual HMAC logic must validate canonical bytes, tag length, constant-time comparison, timestamp, atomic nonce reservation, and fail-closed behavior.
- `SecurityException` illustrates fail-closed; production Spring code maps failures to proper authentication exceptions/responses without leaking key existence.
- When binary N-1 lacks V2 support, `implementationSupported` excludes V2: requests must be **safely rejected**, and V2-only cohorts must not be routed to that node.

**Important:** `CredentialPolicy.generation` alone does not prevent policy rollbacks. Operations require an independent policy-authority version floor and tested refresh/invalidation mechanics.

## 15. Java: Testing Rollback Policy Does Not Reopen Revoked Keys

A regression test should prove neither new nor old binaries/logic can reuse revoked credentials.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.util.EnumSet;
import org.junit.jupiter.api.Test;

class HmacRollbackPolicyTest {

    private final HmacPolicyGate gate = new HmacPolicyGate();

    @Test
    void revokedV1KeyStaysRejectedAfterBinaryRollback() {
        CredentialPolicy revoked = new CredentialPolicy(
            "partner-a",
            "key-v1-revoked",
            KeyStatus.REVOKED,
            EnumSet.of(SignatureSuite.HMAC_V1),
            83L);

        assertThrows(SecurityException.class,
            () -> gate.requireAllowed(
                SignatureSuite.HMAC_V1,
                revoked,
                EnumSet.of(SignatureSuite.HMAC_V1,
                           SignatureSuite.HMAC_V2),
                EnumSet.of(SignatureSuite.HMAC_V1)));
    }

    @Test
    void v1NotAcceptedWhenEndpointRequiresV2() {
        CredentialPolicy key = new CredentialPolicy(
            "partner-a",
            "key-v1-active",
            KeyStatus.ACTIVE,
            EnumSet.of(SignatureSuite.HMAC_V1),
            83L);

        assertThrows(SecurityException.class,
            () -> gate.requireAllowed(
                SignatureSuite.HMAC_V1,
                key,
                EnumSet.of(SignatureSuite.HMAC_V2),
                EnumSet.of(SignatureSuite.HMAC_V1,
                           SignatureSuite.HMAC_V2)));
    }

    @Test
    void v2OnlyRequestCannotUseOldVerifier() {
        CredentialPolicy key = new CredentialPolicy(
            "partner-a",
            "key-v2-active",
            KeyStatus.ACTIVE,
            EnumSet.of(SignatureSuite.HMAC_V2),
            83L);

        assertThrows(SecurityException.class,
            () -> gate.requireAllowed(
                SignatureSuite.HMAC_V2,
                key,
                EnumSet.of(SignatureSuite.HMAC_V2),
                EnumSet.of(SignatureSuite.HMAC_V1)));
    }
}
```

These tests check the **local policy gate**, not credential lookup, HMAC, replay store, or the Spring Security chain. In the release suite, add an **HTTP integration test** sending a genuinely valid V1 MAC signed with a revoked key, valid timestamp, and fresh nonce, asserting rejection **due to key state**. Sending a bad MAC and getting `401` proves nothing about revocation enforcement.

### 15.1. Golden vectors must be independent

To verify V1/V2 migration and rollback:

- Maintain input method/URI/headers/body, expected canonical bytes, test secret bytes, and expected MAC per suite.
- Expected values must be generated/verified by an **independent implementation**, not by calling the production signer/verifier under test.
- Cover `LF`/`CRLF`, trailing newlines, percent-encoding, query ordering, duplicate signed headers, Unicode bodies, and Base64 tags.
- Use `Clock.fixed` in freshness tests and a **fresh nonce** per positive request.
- Altering signed body/headers/URI post-signing must fail even on the rollback target.
- Never auto-update golden snapshots when tests fail; distinguish regressions from intentional breaking contract updates.

## 16. Pre- and Post-Rollback Test Suite

A release-gating suite requires **positive, negative, and failure-injection** cases. Each case should assert **HTTP outcome, authentication decision, and side effects**.

| Case | Test input | Invariant to uphold |
| --- | --- | --- |
| `P01` | V1 client + active V1 key, V1 still allowed, fresh nonce | Passes per support policy without disrupting unmigrated clients. |
| `P02` | V2 client + active V2 key, V2 allowed, fresh nonce | Passes across all routed gateways/backends. |
| `P03` | Multi-byte UTF-8 body and JSON whitespace, exact bytes signed | MAC passes when wire bytes match fixture; handler reads exact bytes. |
| `N01` | Missing signature on protected route | Authentication rejects; handler never runs. |
| `N02` | Sign body A, send body B | MAC mismatch; zero side effects. |
| `N03` | Alter signed method/URI/header after signing | MAC mismatch per contract; never omit signed fields. |
| `N04` | Unknown/duplicate/unsupported suite ID | Rejected; never defaults to legacy or tries all suites. |
| `N05` | Valid MAC with `REVOKED` key | Rejected by key state post-rollback. |
| `N06` | Valid V1 MAC on endpoint with min-suite V2 | Rejected; never lowers policy. |
| `N07` | Tenant B's key with Client A ID | Never establishes Principal A. |
| `N08` | **Validly signed** expired timestamp | Rejected for freshness; not confused with MAC mismatch. |
| `N09` | **Validly signed** far-future timestamp | Rejected for freshness. |
| `N10` | Same signed request sent twice | Replay rejected; at most one side effect. |
| `N11` | Concurrent identical nonce across two nodes | Atomic reservation; at most one success. |
| `N12` | Replay store timeout/unavailable | Fails closed; no principal issued. |
| `N13` | Restored replay state missing still-valid nonces | Test catches anomaly / prevents putting store into service. |
| `N14` | Gateway alters signed path/Host/body | Verified at trusted boundary; never drops signed fields. |
| `N15` | Forged `X-Authenticated-Client`/`Forwarded` | Cannot bypass identity trust boundary. |
| `N16` | Valid HMAC lacking `orders:write` | `403` authorization; zero side effects. |
| `N17` | Gateway rate limit hit | `429` per policy; not lumped with signature mismatch. |
| `N18` | Body exceeds limit | `413`; no OOM or pre-body-verify bypass. |
| `N19` | Retried signed request | HMAC replay/idempotency holds; no duplicate transactions. |
| `N20` | Build N-1 unaware of suite V2 | Node receives no V2-only cohort traffic or fails closed. |

**Important:** `N08`/`N09` requests must be signed **with the expired/future timestamp itself**, not altered afterward. Mutating the header while keeping the old MAC only proves signature tampering fails.

### 16.1. Never confuse 401 and 403

- `401` for missing/invalid MAC, rejected key, invalid timestamp/replay: **authentication failure** in the illustrative scheme.
- `403` when an authenticated principal lacks authority: **authorization failure**.
- `503` when the replay store is unavailable and policy requires fail-closed: **infrastructure error**, not MAC mismatch.
- `413` for oversized bodies, `429` for throttling: request/resource policy errors.

HTTP `401` needs `WWW-Authenticate` semantics fitting the HTTP auth contract. Never assume custom `X-*` HMAC schemes are automatically standardized by frameworks; document challenge and error behavior explicitly.

## 17. Canary Tests Must Traverse the Real Security Chain

### Spring MVC

A `MockMvc` test with `@SpringBootTest` and `@AutoConfigureMockMvc` must load the **real `SecurityFilterChain`**, HMAC filter/provider, and exception handling. Never use `mockUser` or `@WithMockUser` to prove signature verification.

```java
@SpringBootTest
@AutoConfigureMockMvc
class RollbackHmacMvcIntegrationTest {

    @Autowired MockMvc mvc;

    @Test
    void unsignedRequestMustNotReachHandler() throws Exception {
        mvc.perform(post("/api/partner/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"orderId\":\"lab-1001\"}"))
            .andExpect(status().isUnauthorized());

        // Complete suite must assert OrderService/DB side effects = 0
        // and observe verifier-specific reject event.
    }
}
```

This skeleton assumes protected routes require HMAC and the entry point returns `401`. **A `401` from another source or a `404`/`405` before the filter does not prove HMAC ran**; assert verifier reason probes/metrics and confirm zero handler invocations.

### Spring WebFlux

In WebFlux:

```java
webTestClient.post()
    .uri("/api/partner/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue("{\"orderId\":\"lab-1001\"}")
    .exchange()
    .expectStatus().isUnauthorized();

// Also assert zero side effects.
// Client must be bound to the real SecurityWebFilterChain.
```

`WebTestClient.bindToController(...)` alone does not execute `SecurityWebFilterChain`. The reactive verifier must never fail open via `onErrorResume`, never read `ThreadLocal SecurityContextHolder` instead of Reactor Context, and must handle `Flux<DataBuffer>` bodies with bounded replay of exact bytes.

### Real HTTP gateway tests

Even when MVC/WebFlux integration passes, rollback can break on path/Host/TLS differences. Test through public ingress with certificate verification, gateway rewrites, and multiple backend instances using an **independent** signer. Verify active/minimum policies per region; never send the same signed request across nodes in positive tests when sharing a replay store.

## 18. Metrics and Alerts During Rollback

A successful rollback proves **correct authentication behavior**, not just a higher HTTP success ratio.

| Source | Metric/aspect | Meaning |
| --- | --- | --- |
| Gateway | Offered RPS, status, upstream latency, ingress route | Are requests blocked pre-verifier or rewritten differently? |
| HMAC authentication | `accepted/rejected/error` by route, suite, reason | Shifts in authentication decisions. |
| Signature compare | `match/mismatch` | Includes only requests actually reaching MAC compare. |
| Key lifecycle | `key_not_accepted`, `key_suite_mismatch`, cache misses | Were revocations/rotations rolled back unsafely? |
| Freshness | `timestamp_expired`, `timestamp_future` | Clock, client queueing, or time contract issues. |
| Replay store | new/duplicate/error, p95/p99 RTT, eviction/key counts | Fail-open, replay spikes, or lost state? |
| Spring Security | 401/403; authorization denied | Keeps authn and authz distinct. |
| Business audit | Successful side effects vs verified decisions | Catches unverified requests creating transactions. |
| Runtime | CPU, heap/direct memory, GC, p95/p99 | Performance/regressions post-rollback. |
| Deployment | Binary/config/policy generation per node | Drift across verifiers/regions. |

Illustrative PromQL queries if the application exports counters with these names:

```promql
sum by (route, suite, outcome) (
  rate(hmac_authentication_requests_total[5m])
)
```

```promql
sum by (route, reason) (
  rate(hmac_authentication_requests_total{
    outcome="rejected"
  }[5m])
)
```

```promql
sum by (route) (
  increase(hmac_replay_store_errors_total[5m])
)
```

With an HMAC duration histogram enabled:

```promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(hmac_authentication_duration_seconds_bucket[5m])
  )
)
```

Exact metric/histogram names depend on exporter and Micrometer configuration; verify empirically rather than assuming every `Timer` emits buckets. Use only bounded server enums/route templates for `route`/`suite`/`reason`. Never place shared secrets, raw signatures, nonces, high-cardinality key IDs, raw URIs/queries, bodies, or canonical requests in metric labels.

### 18.1. Three signals you must never ignore

1. **Unexpected `401`s** on validly signed traffic with fresh nonces/timestamps: points to canonicalization, key-state, clock, or a verifier lacking suite support.
2. **Vanishing `401`s on negative canaries:** far more dangerous than legitimate errors; points to a bypassed filter, route, or identity trust boundary.
3. **Vanishing `403`s in authorization-negative tests:** indicates rollback granted overly broad post-auth authorities.

If `2xx` rises merely because bad requests no longer undergo HMAC checks, the rollback **failed security** regardless of how green performance dashboards appear.

## 19. When Rollback Splits the System Into Two Worlds

A subtle hazard arises when two verifier versions run concurrently:

- Node A supports V1/V2 and enforces new policy `minSuite=V2` for `partner-a`.
- Node B is an old V1-only binary caching config unaware of `minSuite`.
- The load balancer sends a V1 request to B, which accepts it even though A rejects it.
- One route traverses a V2-verifying gateway while another bypasses directly to B.

This is a **policy consistency failure** and a potential authentication bypass against current requirements.

### Requirements for mixed-version deployments

- Every verifier eligible to receive traffic must enforce **the same security floor**, even if it supports only a subset of algorithms.
- V2-only clients must never hit V1-only nodes and trigger fallback; a node unable to enforce current policy must fail readiness.
- Check policy store/generation on every instance and detect stale caches.
- Block direct-backend routes and authenticate edge identity assertions.
- Share the replay store and retain state across backend version switches.
- Enforce key revocation consistently across all nodes.
- Test rollback under partial-fleet states where one node lags, not only in clean end-state tests.

Never keep an insecure legacy build serving merely because "rollback is 50% complete."

## 20. Distinguishing Authentication, Credential, and Authorization Failures During Rollback

### 20.1. Signature mismatches spike

Symptom: `SIGNATURE_INVALID` rises after a gateway or canonicalizer deploy.

Check:

1. Were method, public URI/query, or signed headers/body bytes altered?
2. Which policy governs the key ID and suite? Is there a V1/V2 canonical byte version mismatch?
3. Did a body serializer or HTTP client library add whitespace, charset, or `Content-Encoding`?
4. Did a proxy rewrite `Host`/path/query so the server signs a different target than the client?
5. Do independent golden vectors produce identical expected MACs across gateway and verifier?

**Never fix by removing body/URI from signatures.** Roll back gateway config/serializer only if the prior state still meets security policy.

### 20.2. Key-not-accepted errors spike

Check credential provisioning, key ID, `ACTIVE`/`VERIFY_ONLY`/`REVOKED` state, client scope, key-cache TTL/invalidation, and rollout of new keys across all nodes. If V1 key was revoked for compromise, never roll back key state. If a V2 key simply missed provisioning to one cluster, restore provisioning/compatibility without reopening old keys.

### 20.3. Timestamp/nonce rejections spike

Check trusted clocks, freshness windows, queueing, sign-to-send delays, nonce uniqueness, and the replay store; client migrations sometimes switch timestamps from seconds to milliseconds or reuse nonces across retries. Never widen windows or shrink TTLs arbitrarily. **Never** flush the Redis nonce set to "clear `NONCE_REPLAY`."

### 20.4. `403`s spike

The MAC may be valid while authorities attached to `Authentication` changed or method-security policy shifted in the binary. Inspect server-side scope mapping and authorization rules without disabling HMAC. If rollback accidentally grants `ROLE_ADMIN`/`orders:write`, treat that as a separate security blocker.

## 21. Case Study A — Client Cut Over to V2 While Backend Rolled Back to V1-Only

### Scenario

Client `partner-a` signs `HMAC-V2` with a new key, and backend N+1 supports V2. After a memory bug, operators auto-roll back to N, which understands only V1. V2 requests begin failing `401`. Someone proposes switching all clients back to V1 to restore availability.

### Analysis

- Is V1 still in `partner-a`'s `allowedSuites`?
- Is V1's key still `ACTIVE` or `VERIFY_ONLY` within valid bounds?
- Was a V1 secret leaked, or has a sunset policy already taken effect?
- If reverting to V1, do gateway/backend and nonce namespaces preserve security invariants?
- Is rolling forward to N+2 (or restoring N+1 with a memory fix) faster and safer?

### Resolution

If the cohort pinned minimum V2 or revoked V1 keys, **never downgrade to V1**. Roll forward with the memory fix or isolate operations per policy. Only if V1 **remains officially permitted** and the client has not passed mandatory cutover may an approved cohort rollback be considered, verified for signer, key scope, freshness, and replay.

**Lesson:** "the old backend still runs" is insufficient; targets must satisfy **current client contracts and the current security floor**.

## 22. Case Study B — Redis Snapshot Rollback Loses Nonces

### Scenario

During a replay-store migration, the new cluster fails and operators restore an older snapshot. Nonces accepted between the snapshot and restore vanish from the store even though request timestamps remain valid.

### Analysis

HMAC tags still validate, allowing captured signed requests to be replayed. Having Redis return healthy after restore **does not mean anti-replay state is intact**.

### Resolution

- Treat this as **loss of replay-state integrity**, not a routine DB availability incident.
- Fail closed / isolate protected operations, or engage an alternate anti-replay control already designed and **proven** to cover the lost window.
- Audit signed requests still within the freshness window, transaction side effects, and idempotency.
- Recover state safely; verify TTL, multi-node atomicity, and time sync.
- Add regression tests for store failover/restore rather than merely checking Redis `PONG`.

**Lesson:** rolling back anti-replay data is **security state recovery**, not ordinary cache rollback.

## 23. Case Study C — Gateway Rollback Reopens Header Spoofing

### Scenario

The new gateway strips `X-Authenticated-Client` before attaching a verified assertion. The old gateway passed the client header straight through. A rollback triggered solely by latency restores the old configuration.

### Impact

The backend can trust client-forged headers, bypassing edge HMAC verification or attaching principals to unverified requests. Even though the old gateway is faster, it is **not a safe rollback target**.

### Resolution

Roll forward to fix latency in the new gateway or restore routing using a build that still strips/overwrites identity headers and enforces mTLS/service authentication between gateway and backend. Test direct-backend bypasses, policies across all ingresses, and signed method/URI/body.

**Lesson:** every rollback must preserve **trust boundaries**, not merely the signing format.

## 24. Case Study D — Switching Client Signers Before Verifiers Are Ready

### Scenario

Clients receive V2 keys and start signing immediately, while region R2 has not yet deployed the V2-capable backend. `401`s spike only when traffic routes to R2.

### Resolution

- Halt **further clients switching to V2**; never auto-send V1 on `401`.
- Assess whether rolling back the switched cohort remains valid under key/policy rules.
- Deploy verifier capability/readiness across **every region** before moving clients.
- Run V1/V2 golden vectors through each ingress/region with fresh nonces and check key scopes.
- Resume canaries only once deployment readiness and error budgets pass.

**Lesson:** distinguish "binary contains V2 code" from **the entire serving path being ready to verify V2**.

## 25. Safe HMAC Rollback Checklist

### Before starting migration

- [ ] Versioned contracts and independent golden vectors exist for every supported HMAC suite.
- [ ] Compatibility matrix covers client–gateway–backend–key–policy–replay store per cohort/region.
- [ ] Baselines captured for `401`/`403`/`5xx`, accepted RPS, p95/p99, key/replay latency, and error reasons.
- [ ] Separated reversible operations from **non-auto-rollback** actions (revoked keys, minimum suite, replay state).
- [ ] Authoritative policy store resists stale/rollback state; old binaries cannot reopen keys/suites.
- [ ] Dual-support, cutover, sunset, and V1 retirement criteria are defined.
- [ ] Verified rollback targets and roll-forward/containment triggers are documented.
- [ ] Owners, approvers, canaries, safe kill switches, and runbooks are in place.

### When triggering rollback

- [ ] Root cause triaged: signature, key, timestamp, nonce, gateway, authorization, or performance.
- [ ] Checked for security incidents/key compromise; never auto-roll back policy on bypasses.
- [ ] Rollback target enforces min-suite, revocations, signed fields, atomic nonces, and authority policies.
- [ ] Old secret/nonce snapshots are not restored to "simplify" rollback.
- [ ] Target supports active SDKs/keys/suites; every verifier node passes readiness.
- [ ] Canary runs validly signed requests with fresh nonces plus negative tests.
- [ ] All negative-canary `401`s still fire; `403` authorization denials stay intact.
- [ ] Key/replay store failures still fail closed.
- [ ] Proxies/gateways still protect `Host`/URI/body, forwarded identity, and direct-backend access.
- [ ] Clear stop conditions, rollback-of-rollback plans, and cohort metrics are active.

### After rollback

- [ ] Deployment/config/policy generations verified consistent across all nodes/regions.
- [ ] Zero revoked keys accepted, zero disallowed legacy suites reopened, zero lost nonce-guard state.
- [ ] Valid signed requests succeed and handlers receive exact body bytes.
- [ ] Tampered/replayed/expired/unknown-suite requests blocked before side effects.
- [ ] `401` authentication failures remain distinct from `403` authorization denials.
- [ ] Idempotency/reconciliation verified for retried transactions.
- [ ] Observed long enough across SLOs and traffic mixes, including p99, caches, Redis RTT/evictions, and clock health.
- [ ] Updated incident timeline, RCA, security review, and regression suite covering root cause.
- [ ] Follow-up migration plan scheduled; system not left indefinitely in dual-support/verify-only.

## 26. Self-Assessment Questions

1. Why does rolling back an application binary not equal rolling back security policy?
2. When a V1 key is leaked and revoked, what happens if it is restored to lift `2xx` rates?
3. Why might build N-1 supporting V1 but not V2 be an invalid rollback target?
4. Distinguish `implementationSupported`, `endpointAllowed`, and `credentialAllowed`.
5. Should `X-Client-Capabilities` determine server allowed suites? Why or why not?
6. When a V2 client gets `401`, why must it not automatically retry the operation using HMAC-V1?
7. Which canonical request bytes must golden vectors prove after a rollback?
8. If a test asserts only `401` on a bad request, how do you know the filter ran rather than a router returning `404`?
9. What risk arises from restoring a Redis snapshot missing still-valid nonces?
10. Why must nonce TTL account for timestamp `maxFuture` as well as `maxPast`?
11. Should a validly signed request lacking authority return `401` or `403`?
12. How can a gateway rollback reopen identity spoofing even when backend HMAC code is unchanged?
13. After a mixed-version rollback, why check `policy_generation` on every node?
14. Once suite V1 has sunset, where and how must V1 policy rollback be prevented?
15. Can a key remain `VERIFY_ONLY` indefinitely because a client hasn't upgraded?
16. When clock drift causes `401`s, is rolling back the crypto suite the right fix?
17. Why avoid rolling back client, backend, gateway, and Redis simultaneously without scoping?
18. Does a `MockMvc` canary test prove a public TLS gateway honors the contract?
19. If the HMAC verifier sits at the edge, what must the backend verify to trust principal assertions?
20. Is `NONCE_REPLAY` after a gateway retry necessarily a bug?
21. How do you distinguish a principal authority-mapping change from a signature mismatch post-migration?
22. What rollback option balances availability and security when replay-store integrity is lost?
23. Why can rising HTTP success ratios after a rollback still signal a security failure?
24. Which compatibility matrix rows must be verified before shifting traffic?
25. When is rolling forward safer than rolling back, even if it takes more work?
26. What decisions and evidence should enter the postmortem to make the next migration safer?

**Takeaway:** HMAC **migration rollback** is a **security-conditioned compatibility decision**, not an unconditional "revert to previous image." Separate **binary, traffic, gateway, client, policy, keys, and replay state**; pick rollback targets from a verified compatibility matrix; preserve signed canonical contracts, key revocations, minimum suites, atomic timestamps/nonces, and authorization. If the old build is no longer safe, **roll forward or apply fail-closed containment**. Consider a rollback successful only when valid positive requests succeed **and** every negative/security invariant still holds across the entire gateway/backend fleet.
