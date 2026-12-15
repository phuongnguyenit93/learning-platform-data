# Grace period in HMAC request authentication key rotation

## Learning Objectives

In the **Key rotation** chapter, a *grace period* is **a finite transition window during which the server continues verifying an old HMAC key after clients have been instructed to switch to a new key**, to avoid falsely rejecting requests still in transit, client instances that have not yet received new config, or valid retries. It is a **server-side credential acceptance policy decision**, not an ability to derive keys from signatures nor a mechanism to relax all authentication checks.

This lesson belongs to module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`: designing HTTP request authentication with **HMAC using a shared secret** and a **canonical request** containing method, URI, headers, or body per contract; signature verification, replay protection via timestamp/nonce, key rotation management, proxy/gateway testing, and distinguishing **authentication** from **authorization**.

After completing this lesson, learners will be able to:

- Explain the **grace period** and its relationship to planned rotation, key retirement, overlap, cutover, and emergency revocation.
- Distinguish **key grace period** from **timestamp freshness window**, **nonce TTL**, **Idempotency-Key retention**, token expiry, and retry deadlines.
- Write policy evaluated at **server time**: an old `RETIRING` key may verify before `graceUntil`, but is rejected from that exact boundary onward.
- Design **dual-key verification** alongside **single-key signing** per signed attempt; never “try every secret until a MAC matches”.
- Size the grace period from distribution latency, in-flight requests, queues, client retries, and clock uncertainty while bounding **risk exposure** while the old secret remains valid.
- Bind `keyId` into the canonical HMAC request, enforcing key status, timestamp/nonce, authorization, and idempotency across key rotation.
- Practice Java 17 with `Clock.fixed` to verify grace boundaries, expiration, key substitution, cross-key replay, and emergency revocation.
- Prepare runbooks, monitoring, and multi-node/multi-region test cases before closing a grace period.

## 1. What problem does a grace period solve?

### 1.1. The problem with instant key replacement

Suppose client `order-sync-prod` signs requests using shared secret `S_old` with `keyId=K_old`. The security service issues `S_new` and `keyId=K_new`.

If the server stops accepting `K_old` **before all clients know `K_new`**, valid requests will be rejected:

```mermaid
sequenceDiagram
    autonumber
    participant O as Credential Authority
    participant V as Verifier Fleet
    participant C as Legacy Client Instance
    O->>V: K_old REVOKED, K_new ACTIVE (immediately)
    C->>C: Has not received K_new config, still signs with S_old
    C->>V: POST + keyId=K_old + HMAC_old
    V-->>C: Authentication rejected
    Note over C,V: MAC may be valid under S_old, but key policy rejected it
```

Causes of this temporary desynchronization include phased client SDK rollouts, slow container restarts, secret manager propagation delays, message queues holding signed requests, proxy retries, or load balancers routing across regions.

### 1.2. Grace period is a bounded overlap

Instead of revoking `K_old` immediately, a planned rotation system can:

- **Issue** `K_new` with an **independent** raw secret, never derived from `S_old`.
- **Prepare verifiers** to look up `K_new` and the new credential state.
- **Activate** `K_new` before clients begin signing with it.
- **Switch signers** to `K_new`, stopping proactive creation of new `K_old` signed attempts.
- **Keep `K_old` in `RETIRING` state** until a published `graceUntil` deadline.
- **Reject `K_old`** at or after `graceUntil`, then execute revocation/cleanup per policy.

During grace, the verifier accepts requests only under **one of the explicitly permitted key IDs**, never “any signature matching a secret that ever existed”.

### 1.3. Grace does not mean the old key is safe

If an attacker already knows `S_old`, during grace they can also create **brand-new requests**, with fresh timestamps and nonces, and a valid MAC under `S_old`. Therefore:

> A grace period is a controlled trade-off between availability during **planned rotation** and how long the old key remains abusable. **Never apply grace automatically when a key shows signs of exposure.**

In an **emergency rotation** due to compromise, security policy may mandate **immediate revocation**, accepting intentional disruption to cut off anyone holding `S_old`.

## 2. Where does the grace period fit in the credential lifecycle?

### 2.1. Recommended state machine

```mermaid
stateDiagram-v2
    [*] --> ISSUED: K_new created
    ISSUED --> ACTIVE: Activated for verification
    ACTIVE --> RETIRING: Signer switches to another key
    RETIRING --> REVOKED: Reaches graceUntil
    ACTIVE --> REVOKED: Emergency revocation
    RETIRING --> REVOKED: Compromise detected
    ISSUED --> REVOKED: Unused key canceled
    REVOKED --> [*]: Never auto-revived from backups
```

This is a **design model for this lesson**, not an RFC-mandated state set for every system. Platforms may use `PENDING/ENABLED/SECONDARY/DISABLED` or custom policy fields. What matters is **separating permission to sign new requests from permission to verify incoming requests**.

| State | Client signer proactively chooses it? | Verifier may accept it? | Conditions |
| --- | --- | --- | --- |
| `ISSUED` | No | No | New key exists but is not yet activated. |
| `ACTIVE` | Yes, if configured as current signing key | Yes | Correct principal/audience, within validity window, all HMAC checks pass. |
| `RETIRING` | Should not be chosen for new signed attempts | **May** during grace | `serverNow < graceUntil` and not revoked; timestamp/nonce/MAC/authz must still pass. |
| `REVOKED` | No | **No** | Never restored to active solely from backups. |

Do not read this table as “the signer picks any `ACTIVE` key automatically”. A client may have multiple `ACTIVE` keys during overlap, yet **each attempt must explicitly select one `keyId` and its corresponding secret**.

### 2.2. Exact timeline

Notation:

- `T_issue`: new key created in registry/secret manager.
- `T_enable`: all verifiers ready; authority activates `K_new`.
- `T_switch`: signers begin choosing `K_new` as default.
- `T_graceStart`: start of verify-only policy for `K_old`.
- `T_graceEnd`: end of grace, **exclusive**.
- `T_revoke`: moment authority transitions `K_old` to `REVOKED` or `DISABLED`; must be no later than actual acceptance policy.

```text
Server time UTC -------------------------------------------------------->

T_issue          T_enable           T_switch=T_graceStart    T_graceEnd
  |                 |                        |                   |
K_new ISSUED  K_new ACTIVE              K_new ACTIVE         K_new ACTIVE
K_old ACTIVE  K_old ACTIVE              K_old RETIRING       K_old not allowed
                                            [ GRACE PERIOD )
                                   verify K_old conditionally
                                   signer defaults to K_new
```

**Grace start and signer switch do not happen at the exact same instant on every pod.** Distributed systems have rollout delays. Control authority timestamps and ensure `K_new` is widely deployed before `T_switch`.

### 2.3. Mathematical boundary rules

Illustrative policy definition:

```text
oldKeyMayVerify =
    key.status == RETIRING
    AND key.notBefore <= serverNow
    AND graceStart <= serverNow
    AND serverNow < graceUntil
    AND NOT emergencyRevoked

newKeyMayVerify =
    key.status == ACTIVE
    AND key.notBefore <= serverNow
    AND serverNow < key.verifyUntil  # if set

If serverNow == graceUntil:
    K_old is NO LONGER accepted.
```

Using an **exclusive** end bound eliminates ambiguity about whether “expires at 12:00:00” includes that exact second. All verifiers must share the same time unit (e.g., **Unix epoch seconds UTC**), identical boundary logic, and synchronized clocks.

**Never use a client-supplied timestamp to decide whether a key is still in grace.** Server time at verification, together with authoritative credential policy, governs acceptance. An attacker holding `S_old` can sign a fresh timestamp within the window; signing with `S_old` **does not grant permission to extend the deadline**.

## 3. How does grace period differ from other time windows?

### 3.1. Four independent “expirations”

| Window | Subject | Example | Question answered |
| --- | --- | --- | --- |
| **Key grace period** | Credential `K_old` | 110 seconds after switch | Is `K_old` still **verifiable** per policy? |
| **Timestamp freshness** | Signed attempt | `P=300s, F=60s` | Is the request's timestamp fresh relative to server clock? |
| **Nonce replay TTL** | Claimed nonce | At least `P+F+margin` (e.g., 370s) | Could this signed attempt be replayed after the store forgets it? |
| **Idempotency retention** | Logical operation | Possibly hours/days per API | Could valid retries create duplicate side effects? |

Grace period **must never** be reused as nonce TTL or idempotency TTL. Even after `K_old`'s grace ends, `K_new` still needs nonce protection and business idempotency; neither mechanism depends on old vs. new key names.

### 3.2. Multiple conditions must hold simultaneously

The example system accepts an HMAC request if:

```text
acceptAuthentication =
    correctRequestGrammar
    AND credentialLookupBy(audience, clientId, keyId) exists
    AND credentialPolicyPermitsVerificationAt(serverNow)
    AND timestampWithinFreshnessWindow(serverNow, signedAt)
    AND bodyHashMatchesExactBodyBytes
    AND constantTimeMacVerificationPasses
    AND atomicNonceClaimOncePasses

Then:
    authorizationFor(principal, effectiveResource, action)
    AND businessIdempotency/transactionRules (when side effects exist)
```

**Within grace but expired timestamp → reject.** Fresh timestamp but **grace ended → reject**. Valid HMAC but key `REVOKED` → reject. Controls reinforce one another; one condition must never “compensate” for another failing.

### 3.3. Example: timestamp right before grace cutoff

Suppose:

```text
T_graceEnd  = 1700000150  (fixture, not current time)
T_signed    = 1700000149
T_received  = 1700000151
P = 300, F = 60
```

At `T_received`, the timestamp is only 2 seconds old, well within the freshness window. Yet `serverNow > T_graceEnd`, so `K_old` **must not verify**.

Never pass client-supplied `T_signed` into the grace check instead of `T_received`. Allowing “any request signed before the deadline remains accepted for 5 minutes past the deadline” is **an acceptance-extension policy** that must be explicitly named and risk-assessed, never implicitly derived from the freshness window.

### 3.4. Nonce TTL must not be shortened to match grace

For timestamp policy:

```text
serverNow - P <= signedAt <= serverNow + F
P = 300s, F = 60s
```

A request with timestamp `t` can be accepted from `t-F` to `t+P`. If the nonce is claimed early at `t-F`, it must stay stored until `t+P` so it cannot be replayed after eviction. Therefore **TTL from claim time** must be at least roughly `P+F` plus an operational margin, e.g., **370 seconds** with a 10-second margin.

When both `K_old` and `K_new` exist:

```text
replayKey = (audience, authenticatedPrincipalId, nonce)
```

is preferred under contracts requiring unique nonces per principal. **Never scope solely by `keyId`**, or someone holding both keys or a misbehaving retry flow can reuse the same nonce in two separate namespaces.

At the same time, the store must perform an **atomic claim** with appropriate consistency/durability. A Redis primary running `SET NX EX` is atomic on that primary, yet async replication/failover still warrants evaluating the risk of losing an acknowledged nonce.

### 3.5. Idempotency-Key remains stable even when key ID changes

```text
Logical operation: create payout OP42

Attempt 1:
    keyId=K_old, timestamp=T1, nonce=N1, MAC1, Idempotency-Key=OP42

Attempt 2 (retry):
    keyId=K_new, timestamp=T2, nonce=N2, MAC2, Idempotency-Key=OP42
```

These are **two distinct signed attempts** for **one logical operation**. The idempotency registry should be scoped by `(audience, authenticatedPrincipal, operationId)` with a business fingerprint **excluding `keyId`, timestamp, nonce, and MAC** because those values change across rotation/retries.

If the server scopes idempotency by `keyId`, `K_new` can cause the second request to create a **new payout** after the first attempt committed with a lost response. A grace period does not fix that bug. You need atomic operation reservation, stored outcomes, and business-layer reconciliation.

## 4. Choosing grace period length based on evidence

### 4.1. Grace should not be a blind “30 days to be safe” constant

Setting grace too short causes 401s for slow-updating clients. Setting it too long dilutes rotation value because `S_old` stays capable of authenticating requests longer than needed.

Quantities to measure:

- **`D_config`:** maximum time for clients/verifiers to receive config/secret versions, including canary, rollout, and secret manager propagation.
- **`D_inflight`:** requests already created with `K_old` traversing networks, proxies, or queues.
- **`D_retry`:** retry/backoff/deadlines allowed by client SDKs; note each valid retry must **re-sign freshly**.
- **`D_clock`:** clock uncertainty across nodes and cutover timing.
- **`D_margin`:** extra margin for scheduling jitter and operational safety.
- **`R_max`:** maximum risk window security policy allows `S_old` to remain valid.

### 4.2. Reference planning formula

For sequential phases, a **conservative estimate** can be:

```text
G_required = D_config + D_inflight + D_retry + D_clock + D_margin

G_selected must satisfy:
    G_selected >= actual need to support
    G_selected <= R_max
```

Delays running concurrently should generally use **`max`** rather than blind addition; model the actual timeline. This formula is **not a cryptographic standard**, just a planning framework.

Hypothetical example:

| Component | Value |
| --- | ---: |
| Config propagation to slowest signer | 45 seconds |
| SDK retry/backoff | 35 seconds |
| In-flight/network/queue | 10 seconds |
| Clock uncertainty | 5 seconds |
| Safety margin | 15 seconds |
| **Conservative total** | **110 seconds** |

If `R_max=120s`, you may choose a **110–120 second grace** and monitor real traffic. If `R_max=60s`, you cannot “pick 110s to be safe” while ignoring the threat model: reduce `D_config`/`D_retry`, stage rollouts, change retry policy, or accept some rejected requests.

**Numbers above are examples only**, not a universal recommendation for payment APIs. Some systems choose a few minutes of overlap, others require shorter windows, and others must accommodate intermittently online devices—requiring dedicated contracts and risk assessments.

### 4.3. What timestamp does grace start from?

It need not start when `K_new` is **created**. A clean model:

```text
T0 = provision K_new (not yet verifying)
T1 = all verifiers ready; activate K_new
T2 = client signers instructed to switch to K_new
T3 = graceUntil = T2 + G
```

If `G` were measured from `T0` while deployment takes nearly all of `G`, clients would have almost **no real transition time**. In real systems, `T2` should be an event **published by the credential authority with a UTC timestamp**, not guessed individually by each client.

You can set `graceStart=T2` after confirming sufficiently broad verifier rollout. `T3` must be committed in the policy registry **with a protected revision**, rather than letting each node compute `now()+G` when it receives config (which causes nodes to accept `K_old` until different times or extend grace upon restarts).

### 4.4. Never auto-extend grace by last use

Wrong:

```text
onEachRequestSignedByOldKey:
    graceUntil = now() + 5 minutes
```

If a client or attacker keeps signing with `S_old`, grace extends **indefinitely**. This *sliding grace window* defeats the intended revocation deadline.

Better:

```text
graceUntil = fixed UTC deadline assigned by credential authority
if serverNow >= graceUntil:
    reject K_old
```

**Changing the deadline** must happen solely as an **approved, audited policy change with a new revision and new bound**, never driven by incoming requests or “old-key usage count”. If exposure is suspected, **immediate revocation** may be mandatory instead of extending the deadline.

## 5. From key identification to canonical HMAC request during grace

### 5.1. Sample signing contract `grace-period-v1`

To keep the lesson self-contained, we define an **educational contract** for `POST /v1/payouts`. This is not HTTP's default HMAC scheme or RFC 9421.

```http
POST /v1/payouts?tenant=merchant-42 HTTP/1.1
Host: payments.example.test
Content-Type: application/json
Authorization: HMAC-SHA256 clientId="payout-worker-prod", keyId="<key-id>", timestamp="<epoch-seconds>", nonce="<nonce-b64url>", signature="<mac-b64url>"
Idempotency-Key: <operation-id-b64url>
X-Content-SHA256: <sha256-body-b64url>

{"amount":120000,"currency":"VND"}
```

Strings in `<...>` are placeholders. The client sends the **public `keyId`** and HMAC signature, **never the raw shared secret**. The API accepts exactly one `Authorization` field and one unambiguous set of auth-params; reject duplicate `keyId`/`KEYID`, unknown schemes, header injection, and ambiguity.

**12-line UTF-8** canonical string, joined by LF (`\n`), **no trailing LF**:

```text
HMAC-SHA256
grace-period-v1
payments-api-prod
payout-worker-prod
<key-id>
POST
/v1/payouts?tenant=merchant-42
application/json
<sha256-exact-body-base64url>
<idempotency-key-base64url>
<timestamp-epoch-seconds>
<nonce-base64url>
```

| Line | Signed field | Meaning |
| --- | --- | --- |
| 1 | `HMAC-SHA256` | Pins contract algorithm. |
| 2 | `grace-period-v1` | Canonicalization version. |
| 3 | `payments-api-prod` | Verifier-known audience, preventing cross-service key misuse. |
| 4 | `clientId` | Client ID bound to the credential record. |
| **5** | **`keyId`** | **Explicitly binds `K_old` or `K_new` under the MAC.** |
| 6–7 | Method/raw request-target | Cannot be silently altered by proxies after signing. |
| 8–9 | Content-Type/body SHA-256 | Protects exact body bytes; never re-serialize JSON. |
| 10 | Idempotency-Key | Preserved across retries for the same logical operation. |
| 11–12 | Timestamp/nonce | Freshness and replay protection for the **signed attempt**. |

Formula:

```text
bodyHash = Base64URL_NoPadding(SHA256(exactBodyBytes))
canonical = join(LF, 12 fields)
macBytes = HMAC-SHA256(rawSecretForSelectedKeyId, UTF8(canonical))
signature = Base64URL_NoPadding(macBytes)  # 32 bytes -> 43 chars
```

`keyId` may change from `K_old` to `K_new` during retries, but the MAC must be **recomputed using the corresponding raw secret** over the canonical string **containing the new `keyId`**. Never keep the old signature and swap the ID. Even if a provisioning bug pointed two key IDs at the same secret, binding `keyId` in the MAC stops swapping IDs while keeping the signature.

### 5.2. Verifier does not pick “whichever secret matches”

Processing flow:

```mermaid
flowchart TD
    A["HTTP Request / Authorization"] --> B["Parse + validate unique keyId, clientId, MAC, timestamp, nonce"]
    B --> C["Lookup one record by audience/clientId/keyId"]
    C --> D{"Credential policy at serverNow?"}
    D -->|ISSUED / REVOKED / past grace| X["Reject authentication"]
    D -->|ACTIVE or RETIRING within grace| E["Load raw secret of exact record"]
    E --> F["Rebuild canonical from method/raw URI/headers/exact body"]
    F --> G["HMAC-SHA256, strict decode signature, MessageDigest.isEqual"]
    G -->|Mismatch| X
    G -->|Match| H{"Timestamp fresh and nonce atomic claim?"}
    H -->|No| X
    H -->|Yes| I["Authenticated principal from credential record"]
    I --> J["Authorization by tenant/resource/action"]
    J --> K["Business idempotency / transaction"]
```

If a request declares `K_old`, the server uses **exact `K_old`** to check key status and MAC. If `K_old` is past grace, never probe `K_new`, never fall back to a default secret, and never use the raw `keyId` as an HMAC secret.

### 5.3. Separating authentication and authorization

HMAC verifies the source credential and request integrity. Grace decides **whether an old credential is still permitted to authenticate**. Neither **grants** a client permission to act on tenant `merchant-99` when policy allows only `merchant-42`.

Therefore, after MAC and replay protection, the backend verifies the authenticated principal, scopes, tenant, and effective resource/action. A stored result in an idempotency cache must also never be exposed to someone merely holding a `keyId` or operation key.

## 6. Grace periods in planned vs. emergency rotation

### 6.1. Planned rotation: conditional grace

A valid flow:

```text
1. K_old ACTIVE; create K_new with independent raw secret.
2. Provision K_new and registry metadata to all verifiers.
3. Activate K_new once every ingress is ready.
4. Switch signer to K_new.
5. K_old RETIRING, graceUntil fixed in policy.
6. Monitor clients still using K_old; warn before deadline.
7. At graceUntil: K_old no longer verified.
8. Transition policy K_old REVOKED/DISABLED and invalidate caches.
```

Step 7 is **policy enforcement** and must not depend on the cache-cleanup job in step 8. Even if a scheduled revocation job runs late, the verifier must still evaluate `serverNow < graceUntil` and reject `K_old` from the deadline onward. Conversely, if the key is emergency-revoked mid-grace, `REVOKED` overrides the deadline.

### 6.2. Compromise rotation: never “just keep grace for a few minutes”

If `S_old` appears in logs/CI, a signer host is breached, or attackers show signs of forging valid MACs, an overlap extends the time attackers can sign new requests. The runbook must:

- Triage and confirm the compromise scope.
- **Revoke `K_old` per incident policy**, potentially immediately.
- Never auto-restore `K_old` to `ACTIVE` from old backups or caches.
- Issue `K_new`/`S_new` over a **clean channel**, authenticating operators/workloads independently of the exposed key.
- Constrain business impact if nonce/idempotency/authorization guarantees are uncertain.
- Audit accepted requests, transactions, and leaked secret copies.

Never label keeping an exposed key in `RETIRING` as a “safe grace” when security policy requires revocation. **Availability must not be preserved by leaving attackers with authentication power.**

### 6.3. Signer rollback once grace has ended

During planned rotation, rolling a client back from `K_new` to `K_old` **may be considered only** if:

- `K_old` has not been revoked/compromised.
- Current time is still inside the permitted verification window.
- Proper change/security approvals exist.
- `K_old` still has safely distributed raw secret material.
- Rolling back does not break business idempotency or revocation requirements.

At or after `graceUntil`, rolling back to `K_old` **is invalid**. If `K_new` fails, fix `K_new`, deploy a pre-approved standby key, or issue a new credential; never let individual verifiers extend grace on their own to “rescue traffic”.

## 7. Deploying grace across gateways, client fleets, and multiple regions

### 7.1. All verifiers must know the same deadline

A common hazard is each server computing `graceUntil = localNow + G` when receiving the retirement event:

```text
Credential authority emits "K_old RETIRING" at T0.

Verifier A receives T0 + 1s  -> graceUntilA = T0 + 1 + G
Verifier B receives T0 + 20s -> graceUntilB = T0 + 20 + G
Verifier C restarts late     -> graceUntilC = restartTime + G
```

Even with identical `G` configs, nodes **diverge in actual deadlines**; restarting C unexpectedly extends `K_old` acceptance.

Correct design:

```text
Credential authority:
    keyId=K_old
    status=RETIRING
    graceStart=1700000060  (UTC fixture)
    graceUntil=1700000150  (exclusive)
    policyRevision=47

Verifier A/B/C:
    fetch/verify revision 47
    evaluate serverNow < 1700000150
    never recompute graceUntil on restart
```

This metadata belongs to the **policy authority**, not a client-set field. If a cache loses connectivity to the registry, enforce an explicit **cache validity / revocation SLA**. For suspected leaks, serving stale policy that accepts `K_old` may violate the threat model; fail closed appropriately.

### 7.2. Clock skew must be monitored, not papered over

Suppose at true UTC 12:00:00 grace expires. Node A runs 4 seconds fast; node B runs 5 seconds slow:

```text
True UTC:       12:00:00
A server clock: 12:00:04 -> rejects K_old
B server clock: 11:59:55 -> still accepts K_old
```

Mitigations:

- Synchronize time and monitor offset/skew.
- Define timestamps/deadlines in UTC epoch seconds with **exclusive upper bounds**.
- For rollouts with fixed deadlines, publish boundaries and test with `Clock.fixed`.
- If revocation must take effect faster than clock sync allows, enforce **authority `status=REVOKED`** or a dedicated consistency mechanism rather than relying solely on local clocks.
- Never arbitrarily widen grace or freshness windows to hide clock errors.

In code, inject `java.time.Clock` for testing; in live services, maintain a consistent clock source and a policy for unhealthy clocks.

### 7.3. Does grace affect the HTTP Authorization header?

In the illustrative `HMAC-SHA256` scheme, the client passes key ID in `Authorization`. Grace changes only **the policy permitting the key ID**, not header grammar:

```http
Authorization: HMAC-SHA256 clientId="payout-worker-prod", keyId="<K_old>", timestamp="<t>", nonce="<n>", signature="<mac>"
```

Gateways/backends must:

- Accept **exactly one** `Authorization` field line and one `keyId` auth-param; never arbitrarily pick first or last.
- Never conflate origin `Authorization` with proxy `Proxy-Authorization`.
- Never allow Bearer-auth middleware to strip/replace the HMAC header while the backend still expects to verify the original HMAC.
- Preserve the **case-sensitive `keyId` value** per contract; HTTP field/auth-param names follow separate casing rules.
- Sign/verify exact raw method, URI/query, `Content-Type`, and body bytes; never rewrite post-signing without a trust-boundary strategy.
- Never allow clients to send `X-Key-Grace-Until` or ask to “extend old key” as a signed or unsigned field. Extension authority belongs solely to the authority, not the request.

A gateway automatically retrying the verbatim signed attempt with the old nonce will get rejected by the replay store even while the key is in grace. Retries require a new signer attempt and idempotency policy.

### 7.4. Canary, rollout, and observability

A planned rollout should have **measurable checkpoints**:

| Milestone | Advancement condition |
| --- | --- |
| `K_new` provisioned | Independent new secret, unique key ID, registry metadata validated. |
| Verifier ready | All ingresses/regions hold `K_new`; HMAC probes with new key pass. |
| Signer switched | SDK signer picks `K_new`; latency/auth errors within bounds. |
| Grace running | Metrics identify remaining `K_old` clients, trending downward. |
| Before `graceUntil` | No critical legitimate clients remain on `K_old`; owners confirm deadline. |
| At `graceUntil` | `K_old` rejected **even when timestamp/MAC are valid**. |
| Post-grace | Negative probes for `K_old` across endpoints/regions, refresh caches, cleanup/analysis. |

Do not attach **full key IDs** to system-wide high-cardinality metric labels; use cohorts, states, hashed IDs, or access-controlled dashboards. **Never log raw `Authorization` headers or secrets** to debug grace.

### 7.5. Grace in active-active multi-region setups

If Regions A and B hold different policy revisions:

```text
A: K_old RETIRING, graceUntil=12:00:00 UTC, revision=47
B: K_old ACTIVE from old backup, revision=43
```

A request using `S_old` could be rejected by A yet accepted by B, creating a **revocation gap**. Sensitive transactions require authority/policy replication and adequate revocation enforcement, blocking stale policies and testing failovers/network partitions. **Never** assume eventual replication suffices merely because every node computes HMAC accurately.

Likewise, the nonce store must prevent claiming the same nonce across multiple ingresses. Idempotency/ledgers must also prevent duplicate transactions across regions, even across attempts with different nonces and key IDs.

### 7.6. Grace and cached secret material

Verifiers often cache secrets in memory to reduce secret manager latency. Caching aids availability, but introduces two risks:

1. After grace ends, the old key's secret remains in cache and code ignores `graceUntil`, continuing to accept it.
2. Security revokes `K_old` mid-grace, yet the cache still holds stale `status=RETIRING` and accepts requests.

Fix by separating:

- **Key material cache**: holds versioned secrets under least privilege with appropriate TTL/eviction.
- **Credential policy status**: validity/revocation enforced per authority with revisions and bounded revocation lag.

Having the raw secret in cache **does not prove the key is still allowed**. Evicting the secret cache also **does not replace** policy-based rejection in the verifier.

## 8. Java 17: testing grace period at exact time boundaries

`GracePeriodHmacDemo.java` uses only **JDK 17+**, with no frameworks. It shows the server **verifying HMAC with the exact secret for `keyId`** while evaluating status, `graceStart/graceUntil`, and server time. `Clock.fixed` creates deterministic test timestamps.

### 8.1. Experimental scenario

Fixed **test timestamps**, not current wall time:

```text
T0 = 1_700_000_000

T0:        K_old ACTIVE, K_new ISSUED
T0 + 30:   activate K_new
T0 + 60:   switch signer; K_old RETIRING,
           graceStart = T0+60
           graceUntil = T0+150 (90 seconds)
T0 + 149:  K_old still within grace
T0 + 150:  K_old past grace (exclusive)
```

Cases:

1. `K_new` in `ISSUED` is not accepted even with the right secret.
2. After activation, both `K_old` (`RETIRING`) and `K_new` (`ACTIVE`) verify during overlap.
3. Swapping `keyId` on a `K_old` attempt to `K_new` keeping old MAC: `BAD_MAC`.
4. Replaying the exact signed attempt: `REPLAYED`.
5. Computing a new MAC with `K_new` while **reusing `K_old`'s claimed nonce**: `REPLAYED` by principal.
6. `K_old` at `T0+149` → `ACCEPTED`; exact `T0+150` → `KEY_NOT_PERMITTED`.
7. `K_new` continues working after `K_old`'s grace expires.
8. Another `RETIRING` key revoked **before its deadline** → rejected immediately.
9. Valid client MAC targeting an unauthorized tenant → `FORBIDDEN`.
10. All signed attempts preserve **one `Idempotency-Key`** for the same operation; the demo omits business side-effect execution.

### 8.2. Complete source code

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Arrays;
import java.util.Base64;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class GracePeriodHmacDemo {
    private static final String AUDIENCE = "payments-api-prod";
    private static final String CLIENT = "payout-worker-prod";
    private static final String PRINCIPAL = "payout-worker-service";
    private static final long PAST = 300L;
    private static final long FUTURE = 60L;

    private static final Pattern ID = Pattern.compile(
            "[A-Za-z0-9_-]{1,64}");
    private static final Pattern KEY_ID = Pattern.compile(
            "kid_[A-Za-z0-9_-]{22}");
    private static final Pattern TARGET = Pattern.compile(
            "/v1/payouts\\?tenant=[A-Za-z0-9_-]{1,64}");
    private static final Pattern EPOCH = Pattern.compile(
            "[1-9][0-9]{0,11}");

    private static final Base64.Encoder ENC =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder DEC =
            Base64.getUrlDecoder();

    private GracePeriodHmacDemo() {}

    enum Status { ISSUED, ACTIVE, RETIRING, REVOKED }
    enum Verdict {
        ACCEPTED, INVALID_INPUT, KEY_NOT_PERMITTED,
        OUTSIDE_WINDOW, BAD_MAC, REPLAYED, FORBIDDEN
    }

    record KeyRef(String audience, String clientId, String keyId) {}

    record Credential(
            KeyRef identity, String principalId,
            byte[] secret, Status status,
            long notBefore, long graceStart, long graceUntil) {
        Credential {
            secret = Objects.requireNonNull(secret).clone();
        }
        @Override public byte[] secret() {
            return secret.clone();
        }
        Credential withStatus(
                Status newStatus, long start, long until) {
            return new Credential(identity, principalId, secret,
                    newStatus, notBefore, start, until);
        }
    }

    record Operation(
            String method, String rawTarget, String contentType,
            byte[] body, String idempotencyKey) {
        Operation {
            body = Objects.requireNonNull(body).clone();
        }
        @Override public byte[] body() {
            return body.clone();
        }
    }

    record SignedAttempt(
            KeyRef ref, Operation operation, String timestamp,
            String nonce, String bodyHash, String signature) {}

    static final class Registry {
        private final ConcurrentMap<KeyRef, Credential> credentials =
                new ConcurrentHashMap<>();

        Credential issue(
                SecureRandom rng, String clientId,
                Status initial, long notBefore) {
            if (!ID.matcher(clientId).matches()) {
                throw new IllegalArgumentException("Invalid client");
            }
            for (int attempt = 0; attempt < 10; attempt++) {
                byte[] randomId = new byte[16];
                byte[] secret = new byte[32];
                rng.nextBytes(randomId);
                rng.nextBytes(secret); // NEVER derive from randomId.
                String id = "kid_" + ENC.encodeToString(randomId);
                KeyRef ref = new KeyRef(AUDIENCE, clientId, id);
                Credential record = new Credential(
                        ref, PRINCIPAL, secret, initial,
                        notBefore, 0L, Long.MAX_VALUE);
                Arrays.fill(randomId, (byte) 0);
                Arrays.fill(secret, (byte) 0);
                if (credentials.putIfAbsent(ref, record) == null) {
                    return record;
                }
            }
            throw new IllegalStateException("Cannot allocate keyId");
        }

        Credential lookup(KeyRef ref) {
            return credentials.get(ref);
        }

        void activate(KeyRef ref) {
            credentials.compute(ref, (ignored, old) -> {
                if (old == null || old.status() != Status.ISSUED) {
                    throw new IllegalStateException("Not ISSUED");
                }
                return old.withStatus(
                        Status.ACTIVE, 0L, Long.MAX_VALUE);
            });
        }

        void startGrace(KeyRef ref, long graceStart, long graceUntil) {
            credentials.compute(ref, (ignored, old) -> {
                if (old == null || old.status() != Status.ACTIVE
                        || graceStart < old.notBefore()
                        || graceUntil <= graceStart) {
                    throw new IllegalStateException("Invalid grace");
                }
                return old.withStatus(
                        Status.RETIRING, graceStart, graceUntil);
            });
        }

        void revoke(KeyRef ref) {
            credentials.compute(ref, (ignored, old) -> {
                if (old == null) {
                    throw new IllegalStateException("Key not found");
                }
                // Never allow transitioning from REVOKED back to ACTIVE.
                return old.withStatus(Status.REVOKED, 0L, 0L);
            });
        }
    }

    static final class DemoNonceStore {
        // Single-JVM RAM, NO TTL/persistence/cross-region.
        private final Set<String> claimed =
                ConcurrentHashMap.newKeySet();

        boolean claim(
                String audience, String principal, String nonce) {
            return claimed.add(audience + "|" + principal + "|" + nonce);
        }
    }

    static byte[] strictB64Url(
            String value, int textSize, int byteSize) {
        if (value == null || value.length() != textSize
                || !value.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Bad Base64URL text");
        }
        byte[] raw = DEC.decode(value);
        if (raw.length != byteSize
                || !ENC.encodeToString(raw).equals(value)) {
            throw new IllegalArgumentException("Noncanonical Base64URL");
        }
        return raw;
    }

    static String randomToken(SecureRandom rng) {
        byte[] b = new byte[16];
        rng.nextBytes(b);
        String text = ENC.encodeToString(b);
        Arrays.fill(b, (byte) 0);
        return text;
    }

    static boolean valid(Pattern pattern, String value) {
        return value != null && pattern.matcher(value).matches();
    }

    static void validate(SignedAttempt a) {
        if (a == null || a.ref() == null || a.operation() == null) {
            throw new IllegalArgumentException("Missing signed attempt");
        }
        KeyRef ref = a.ref();
        if (!AUDIENCE.equals(ref.audience())
                || !valid(ID, ref.clientId())
                || !valid(KEY_ID, ref.keyId())) {
            throw new IllegalArgumentException("Invalid key reference");
        }
        strictB64Url(ref.keyId().substring(4), 22, 16);

        Operation op = a.operation();
        if (!"POST".equals(op.method())
                || !valid(TARGET, op.rawTarget())
                || !"application/json".equals(op.contentType())
                || op.body().length == 0
                || op.body().length > 1_048_576) {
            throw new IllegalArgumentException("Invalid operation");
        }
        strictB64Url(op.idempotencyKey(), 22, 16);
        if (!valid(EPOCH, a.timestamp())) {
            throw new IllegalArgumentException("Invalid timestamp");
        }
        strictB64Url(a.nonce(), 22, 16);
    }

    static boolean mayVerify(Credential key, long serverNow) {
        if (key.notBefore() > serverNow) {
            return false;
        }
        return switch (key.status()) {
            case ACTIVE -> true;
            case RETIRING -> key.graceStart() <= serverNow
                    && serverNow < key.graceUntil();
            case ISSUED, REVOKED -> false;
        };
    }

    static byte[] sha256(byte[] data)
            throws GeneralSecurityException {
        return MessageDigest.getInstance("SHA-256").digest(data);
    }

    static String canonical(SignedAttempt a, String bodyHash) {
        validate(a);
        strictB64Url(bodyHash, 43, 32);
        KeyRef ref = a.ref();
        Operation op = a.operation();

        return String.join("\n",
                "HMAC-SHA256",
                "grace-period-v1",
                AUDIENCE,
                ref.clientId(),
                ref.keyId(), // Sign exact key ID.
                op.method(),
                op.rawTarget(),
                op.contentType(),
                bodyHash,
                op.idempotencyKey(),
                a.timestamp(),
                a.nonce());
        // 12 UTF-8 lines, LF, no trailing LF.
    }

    static byte[] hmac(byte[] secret, String canonicalText)
            throws GeneralSecurityException {
        Mac engine = Mac.getInstance("HmacSHA256");
        engine.init(new SecretKeySpec(secret, "HmacSHA256"));
        return engine.doFinal(
                canonicalText.getBytes(StandardCharsets.UTF_8));
    }

    // Signing helper intentionally supports RETIRING/ISSUED/REVOKED
    // so unit tests can prove the verifier MUST reject by status/deadline.
    // Production clients must select a permitted signing key from config.
    static SignedAttempt sign(
            Credential credential, Operation operation,
            Clock clock, String nonce)
            throws GeneralSecurityException {
        String now = Long.toString(
                Instant.now(clock).getEpochSecond());
        String bodyHash =
                ENC.encodeToString(sha256(operation.body()));
        SignedAttempt unsigned = new SignedAttempt(
                credential.identity(), operation, now,
                nonce, bodyHash, "");
        String signature = ENC.encodeToString(
                hmac(credential.secret(), canonical(unsigned, bodyHash)));
        return new SignedAttempt(
                credential.identity(), operation, now,
                nonce, bodyHash, signature);
    }

    static SignedAttempt signFresh(
            Credential credential, Operation operation,
            Clock clock, SecureRandom rng)
            throws GeneralSecurityException {
        return sign(credential, operation, clock, randomToken(rng));
    }

    static Verdict verify(
            SignedAttempt a, Registry registry,
            Clock serverClock, DemoNonceStore nonceStore)
            throws GeneralSecurityException {
        try {
            validate(a);
            // Untrusted clientId/keyId are only lookup hints.
            Credential key = registry.lookup(a.ref());
            if (key == null) {
                return Verdict.KEY_NOT_PERMITTED;
            }
            long now =
                    Instant.now(serverClock).getEpochSecond();
            if (!mayVerify(key, now)) {
                return Verdict.KEY_NOT_PERMITTED;
            }

            long sent = Long.parseLong(a.timestamp());
            if (sent < Math.subtractExact(now, PAST)
                    || sent > Math.addExact(now, FUTURE)) {
                return Verdict.OUTSIDE_WINDOW;
            }

            byte[] actualBodyHash = sha256(a.operation().body());
            byte[] declaredBodyHash =
                    strictB64Url(a.bodyHash(), 43, 32);
            if (!MessageDigest.isEqual(actualBodyHash, declaredBodyHash)) {
                return Verdict.BAD_MAC;
            }

            byte[] suppliedMac = strictB64Url(
                    a.signature(), 43, 32);
            byte[] expectedMac = hmac(
                    key.secret(),
                    canonical(a, ENC.encodeToString(actualBodyHash)));
            if (!MessageDigest.isEqual(expectedMac, suppliedMac)) {
                return Verdict.BAD_MAC;
            }

            // Nonce per principal stays stable across key ID changes.
            if (!nonceStore.claim(
                    AUDIENCE, key.principalId(), a.nonce())) {
                return Verdict.REPLAYED;
            }

            // Mock authorization: only merchant-42 allowed.
            if (!"/v1/payouts?tenant=merchant-42"
                    .equals(a.operation().rawTarget())) {
                return Verdict.FORBIDDEN;
            }
            return Verdict.ACCEPTED;
        } catch (IllegalArgumentException | ArithmeticException ex) {
            return Verdict.INVALID_INPUT;
        }
    }

    static Clock at(long epochSeconds) {
        return Clock.fixed(
                Instant.ofEpochSecond(epochSeconds), ZoneOffset.UTC);
    }

    static Operation target(Operation op, String rawTarget) {
        return new Operation(op.method(), rawTarget,
                op.contentType(), op.body(), op.idempotencyKey());
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        final long t0 = 1_700_000_000L; // Fixed fixture.
        SecureRandom rng = new SecureRandom();
        Registry registry = new Registry();
        DemoNonceStore nonces = new DemoNonceStore();

        Credential oldKey = registry.issue(
                rng, CLIENT, Status.ACTIVE, t0);
        Credential newKey = registry.issue(
                rng, CLIENT, Status.ISSUED, t0);

        Operation op = new Operation(
                "POST", "/v1/payouts?tenant=merchant-42",
                "application/json",
                "{\"amount\":120000,\"currency\":\"VND\"}"
                        .getBytes(StandardCharsets.UTF_8),
                randomToken(rng));

        SignedAttempt pending = signFresh(
                newKey, op, at(t0 + 20), rng);
        System.out.println("New ISSUED: "
                + verify(pending, registry, at(t0 + 20), nonces));

        registry.activate(newKey.identity());
        registry.startGrace(oldKey.identity(), t0 + 60, t0 + 150);

        SignedAttempt oldInGrace = signFresh(
                oldKey, op, at(t0 + 60), rng);
        System.out.println("Old grace begins: "
                + verify(oldInGrace, registry, at(t0 + 60), nonces));

        SignedAttempt newDuringGrace = signFresh(
                newKey, op, at(t0 + 60), rng);
        System.out.println("New key during grace: "
                + verify(newDuringGrace, registry, at(t0 + 60), nonces));

        SignedAttempt swappedKeyId = new SignedAttempt(
                newKey.identity(), op, oldInGrace.timestamp(),
                oldInGrace.nonce(), oldInGrace.bodyHash(),
                oldInGrace.signature());
        System.out.println("Changed keyId, old signature: "
                + verify(swappedKeyId, registry,
                        at(t0 + 60), nonces));

        System.out.println("Replay exact old attempt: "
                + verify(oldInGrace, registry, at(t0 + 61), nonces));

        SignedAttempt sameNonceNewKey = sign(
                newKey, op, at(t0 + 61), oldInGrace.nonce());
        System.out.println("Reused nonce across keys: "
                + verify(sameNonceNewKey, registry,
                        at(t0 + 61), nonces));

        SignedAttempt oneSecondBefore = signFresh(
                oldKey, op, at(t0 + 149), rng);
        System.out.println("Old just before grace end: "
                + verify(oneSecondBefore, registry,
                        at(t0 + 149), nonces));

        SignedAttempt atDeadline = signFresh(
                oldKey, op, at(t0 + 150), rng);
        System.out.println("Old at grace end: "
                + verify(atDeadline, registry,
                        at(t0 + 150), nonces));

        SignedAttempt newAfterDeadline = signFresh(
                newKey, op, at(t0 + 150), rng);
        System.out.println("New after grace end: "
                + verify(newAfterDeadline, registry,
                        at(t0 + 150), nonces));

        // Third key: within grace, then emergency-REVOKED.
        Credential emergencyKey = registry.issue(
                rng, CLIENT, Status.ACTIVE, t0);
        registry.startGrace(
                emergencyKey.identity(), t0 + 60, t0 + 200);
        SignedAttempt beforeRevocation = signFresh(
                emergencyKey, op, at(t0 + 65), rng);
        System.out.println("Grace key before emergency revoke: "
                + verify(beforeRevocation, registry,
                        at(t0 + 65), nonces));

        registry.revoke(emergencyKey.identity());
        SignedAttempt afterRevocation = signFresh(
                emergencyKey, op, at(t0 + 66), rng);
        System.out.println("Grace key after emergency revoke: "
                + verify(afterRevocation, registry,
                        at(t0 + 66), nonces));

        Operation forbidden = target(
                op, "/v1/payouts?tenant=merchant-99");
        SignedAttempt forbiddenSigned = signFresh(
                newKey, forbidden, at(t0 + 70), rng);
        System.out.println("MAC valid, tenant forbidden: "
                + verify(forbiddenSigned, registry,
                        at(t0 + 70), nonces));

        System.out.println("Operation ID stable across key switch: "
                + oldInGrace.operation().idempotencyKey()
                        .equals(newDuringGrace.operation().idempotencyKey()));
    }
}
```

Expected output:

```text
New ISSUED: KEY_NOT_PERMITTED
Old grace begins: ACCEPTED
New key during grace: ACCEPTED
Changed keyId, old signature: BAD_MAC
Replay exact old attempt: REPLAYED
Reused nonce across keys: REPLAYED
Old just before grace end: ACCEPTED
Old at grace end: KEY_NOT_PERMITTED
New after grace end: ACCEPTED
Grace key before emergency revoke: ACCEPTED
Grace key after emergency revoke: KEY_NOT_PERMITTED
MAC valid, tenant forbidden: FORBIDDEN
Operation ID stable across key switch: true
```

### 8.3. Notable details in the program

**Deadline is stored in the registry, not in a header.** `startGrace` sets fixed `graceStart` and `graceUntil`. `mayVerify` checks server time and state. `ISSUED`/`REVOKED` are always rejected; `RETIRING` passes only for `graceStart <= now < graceUntil`.

**Independent key generation.** `Registry.issue` generates a 16-byte opaque ID and a 32-byte raw HMAC secret via two separate `SecureRandom.nextBytes` calls, never turning the secret into the ID or using the ID as an HMAC key.

**Canonical includes `keyId`.** Line five of `grace-period-v1` is the exact `keyId`. Changing the ID on a signed request causes the MAC to fail, even when multiple `ACTIVE` keys exist.

**Timestamp freshness and grace are two separate checks.** An attempt with a valid MAC and fresh timestamp still gets `KEY_NOT_PERMITTED` at `graceUntil`. Conversely, a key still in grace cannot rescue a request whose timestamp is older than the window.

**Nonce store is scoped by principal.** A nonce claimed by `K_old` must be rejected if `K_new` later reuses it, even though the second request's HMAC signature is freshly computed with a different secret.

**MAC signatures are compared in bytes.** `strictB64Url` decodes to 32 raw MAC bytes and re-encodes to reject padding/non-canonical text; `MessageDigest.isEqual` compares MAC bytes. Never rely on `String.equals` as a timing-safe MAC comparison.

### 8.4. Intentional limitations of the demo

This code **is not a production HTTP server**:

- `Registry` and `DemoNonceStore` are single-JVM maps/sets lacking persistence, TTLs, failover, or global consistency.
- The code lacks a secret manager/KMS, approval policies, registry revisions, auditing, cache invalidation, or multi-region support.
- `sign` allows the test signer to sign with `ISSUED`/`REVOKED` keys to prove the verifier must reject them; production clients **must never** pick forbidden signing keys.
- No real HTTP parser exists: duplicate `Authorization`/`Idempotency-Key`, query normalization, `Content-Encoding`, body streaming, and header smuggling belong to the HTTP adapter.
- No business idempotency store or payout transaction exists. `ACCEPTED` only proves mock HMAC/freshness/nonce/authorization, not exactly-once payout execution.
- No real network delays, propagation delays, or clock skew exist. `Clock.fixed` only enables deterministic testing of deadline logic.

For real deployment, replace the mock registry/nonce store with appropriately consistent and durable authorities, test the gateway trust boundary, and enforce transactions/idempotency with downstream dependencies.

## 9. Grace period test matrix

Each test should observe at least four aspects: **credential status**, **server clock**, **signature/timestamp/nonce verdict**, and **business effect**. Observing an HTTP `200` or `401` alone does not prove whether the system accepted the wrong key or caused duplicate side effects.

In the table below, use these timestamps:

```text
T0           = 1700000000  (fixture, Unix seconds)
graceStart   = T0 + 60
graceUntil   = T0 + 150  (exclusive)
P            = 300 seconds
F            = 60 seconds
nonceTTL     = 370 seconds (example 10-second margin)
K_old        = RETIRING from graceStart to graceUntil
K_new        = ACTIVE when grace starts
```

| Case | Input/condition | Expected outcome |
| --- | --- | --- |
| New key not yet activated | `K_new` `ISSUED`, valid MAC | Reject credential; do not accept merely because secret exists. |
| New key active | `K_new` `ACTIVE`, valid MAC/nonce | Accept if policy/authorization pass. |
| Old key at grace start | `serverNow=graceStart` | May accept `K_old` per inclusive start policy. |
| Old key right before grace end | `serverNow=graceUntil-1` | May accept if other checks pass. |
| Old key at exact grace end | `serverNow=graceUntil` | **Reject `K_old`** regardless of valid MAC/timestamp. |
| Old key past grace | `serverNow>graceUntil` | Reject `K_old`, no fallback. |
| Old timestamp while key still in grace | `signedAt<serverNow-P` | Reject freshness. |
| Future timestamp past bound | `signedAt>serverNow+F` | Reject freshness. |
| Fresh timestamp after grace ended | `signedAt=graceUntil-1`, received post-grace | Reject per credential policy. |
| Backdated client timestamp to “stretch grace” | New request with `signedAt` before deadline, received after | Reject `K_old`. |
| Swap raw key ID post-signing | `K_old` → `K_new`, keep `MAC_old` | Reject MAC/key identity. |
| Use `S_old` while declaring `K_new` | Credential lookup selects `S_new` | Reject MAC; never try another secret. |
| Duplicate `keyId` across two clients | C1/K and C2/K have different secrets | Look up exact composite key; never cross clients. |
| Key revoked mid-grace | `status=REVOKED` at T before `graceUntil` | **Reject immediately at T**, do not wait for cutoff. |
| Old registry backup restores state | Snapshot says `ACTIVE`, authority says `REVOKED` | Reject; never roll back revocation. |
| Unapproved grace extension | Client sends `X-Grace-Extension` | Does not alter server policy; reject/ignore per contract. |
| Sliding grace anti-pattern | `K_old` called repeatedly | `graceUntil` never auto-increments. |
| Verifier cache restarts | Registry supplies same UTC deadline | Must not recompute `now()+G`. |
| Divergent region A/B deadlines | One node holds stale revision | Detect drift; fail closed for keys whose state cannot be proven. |
| Region failover post-revocation | Region B cache has not received revocation | Negative test must not accept `K_old`. |
| Clock skew across two nodes | Identical `graceUntil`, skewed local clocks | Observe inconsistency; fix clock/authority source. |
| Nonce replay with same key | Old signed request sent twice | Second attempt rejected as replay within horizon. |
| Cross-key nonce reuse | `K_old` and `K_new` share principal, both MACs valid | Second request rejected if nonce already claimed. |
| Two signed attempts, different nonces | Same logical operation, `K_old`/`K_new` | Both HMACs may pass; business idempotency handles deduplication. |
| `Idempotency-Key` changes on retry | Client accidentally generates new operation ID | Catch duplicate risk; SDK must not do this. |
| Fingerprint changes for same operation key | Amount/tenant changed | Conflict; never treat as retry of old intent. |
| Nonce store unavailable | Valid HMAC | Never skip replay check; fail closed. |
| Nonce state lost during failover | Old request still within freshness window | Never accept replay; require DR/quarantine authority. |
| Credential registry unavailable | Cannot verify key status/secret | Fail closed per policy; never use default secret. |
| Gateway strips `Authorization` | HMAC header removed | Reject or use designed trusted delegation. |
| Gateway rewrites raw URI | Signer/verifier see different targets | MAC mismatch or verify at exact trust boundary. |
| Proxy auto-retries verbatim request | Same nonce already claimed | Reject replay; signer must build fresh attempt. |
| Duplicate `keyId` auth-param | `keyId=K_old, KEYID=K_new` | Parser rejects before lookup. |
| Two `Authorization` fields | Gateway/backend might pick differently | Reject ambiguity. |
| Non-canonical MAC text | Wrong `=` padding/pad-bits vs. contract | Reject before MAC compare. |
| Key outside audience | Staging key calling prod | Reject credential/audience. |
| Old key used for unauthorized tenant | Old HMAC still in grace, principal lacks permission | Authorization rejects regardless of grace. |
| Return stored result on retry | Caller lost permission, new key MAC valid | Check current authorization; never leak result. |
| Old secret shows compromise signs | `K_old` still in planned grace | Revoke per incident policy; do not extend. |
| `K_new` not deployed to all regions | One region lacks key | Rollout fails gate; do not switch fleet signers. |
| Date/seconds overflow | Timestamp outside format bounds | Reject; never default to minutes/milliseconds. |

### 9.1. Byte-for-byte test vector verification

Beyond `Clock.fixed`, maintain a cross-language test vector suite for Java, Go, Node.js, and gateways using **dummy secrets only**:

1. Two independent public `keyId`s, two independent dummy raw secrets, principal/audience.
2. Exact method, raw request-target, `Content-Type`, UTF-8 body bytes.
3. 12-line canonical text, LF without trailing LF, raw/Base64URL body SHA-256.
4. Fixed `Idempotency-Key`, timestamp, and nonce for the sample attempt.
5. Expected HMAC-SHA256 **32 raw bytes** and 43-character unpadded Base64URL.
6. Verifier status and `graceStart/graceUntil` for each test timestamp; policy/revision version.
7. Negative vectors: wrong secret, wrong `keyId`, query rewrite, non-canonical Base64URL, nonce replay, revoked key, and forbidden tenant.

On MAC failure, trace in order: **selected raw secret → canonical bytes → body digest → HMAC algorithm → signature encoding → gateway transformations**. If the MAC succeeds yet the request is rejected at cutoff, that is **correct security behavior**, not a crypto bug.

### 9.2. Fault injection and business-effect testing

In isolated staging, intentionally:

- Block propagation of the `REVOKED` revision to one region.
- Restart a verifier mid-grace and check whether it invents a new deadline.
- Shift a node's clock offset near cutoff to measure safety margins.
- Wipe nonce state after failover and attempt replaying a still-fresh `K_old` request.
- Cut the network after business DB commit before sending the response, then retry with `K_new` and the **same `Idempotency-Key`**.
- Trigger gateway path rewrites or `Content-Encoding` transforms when the backend verifies.
- Send two requests with the same operation key and different nonces to two processes concurrently.
- Pin an old secret in cache even after registry revocation, confirming the verifier still rejects.

Observe **whether duplicate side effects happen**, not just counts of successful authentications. These tests distinguish a production-safe grace implementation from a single-JVM MAC demo.

## 10. Grace period management runbook

### 10.1. Planned rotation: actionable steps

```text
RUNBOOK: planned HMAC key rotation / grace-period-v1

PREPARE
  - Record owner, audience, principal, K_old/K_new, change ticket.
  - Confirm S_old shows no signs of compromise.
  - Measure propagation, retries, in-flight, queues, and time skew.
  - Pick graceDuration G within security risk budget with approval.
  - Publish UTC graceStart/graceUntil (exclusive), policy revision.

ISSUE + VERIFY READINESS
  - Generate K_new and S_new independently; secret manager protects S_new.
  - Register K_new as ISSUED; deliver to authorized client.
  - Deploy K_new verifiers in all regions; test HMAC through gateway.
  - ACTIVATE K_new once readiness tests pass.

CUTOVER
  - Switch signer to K_new; fresh timestamp/nonce/MAC per attempt.
  - Set K_old RETIRING + fixed graceUntil in authority.
  - Do not instruct signer to sign with K_old during grace.
  - Bind stable Idempotency-Key to logical business operation.

DURING GRACE
  - Monitor auth successes/failures by key cohort.
  - Contact clients still sending K_old; fix stale configs.
  - Check status/policy revisions across nodes; never auto-extend G.
  - If compromise detected: REVOKE immediately per incident policy.

AT/AFTER DEADLINE
  - Verifiers reject K_old from graceUntil onward, even if revoke job lags.
  - Mark REVOKED, invalidate stale caches, audit.
  - Negative-probe K_old at every ingress/region/gateway.
  - Purge old secret from deployments and backups per policy.

CLOSE
  - Record actual D_config/D_inflight/D_retry, errors, and lessons learned.
  - Confirm signers use K_new only and no unauthorized secret copies remain.
  - Never record raw secrets or Authorization headers in tickets/logs.
```

### 10.2. What if clients still use `K_old` near the deadline?

Evaluate at least four options:

| Option | When reasonable? | Security note |
| --- | --- | --- |
| Accelerate client/config rollout | Can deploy or refresh secrets safely | Preferred if deadline can be met. |
| Coordinate reducing queue/retry delays | Protocol lets timeouts/deadlines be tightened | Never sacrifice idempotency or pre-sign before queuing. |
| Accept some rejections at cutoff | Risk budget forbids long grace | Requires client error handling and incident comms. |
| **Request an approved grace extension** | `S_old` uncompromised, initial deadline genuinely too short, risk budget remains | Only authority updates policy revision with explicit audit of new cutoff; never sliding auto-extension. |

If evidence shows `S_old` was exposed, **extending grace is not a valid default option**. Follow incident response and consider disabling the old key even at the cost of reduced availability.

### 10.3. Rollback and escape hatches

Rolling a signer back to `K_old` can happen only if `K_old` is **unrevoked**, **not suspected compromised**, **still within grace**, and approved by the authority. Never assume automatic rollback is always available after cutover.

If `K_new` fails due to secret mismatch, gateway rewrite, or stale region:

1. Identify the exact failing layer: raw secret, key ID, algorithm, canonical bytes, registry revision, or policy.
2. Fix the rollout/adapter or issue a new credential via a controlled process.
3. Use `K_old` temporarily **only if** policy and security risk permit.
4. Preserve the `Idempotency-Key` for operations with unknown outcomes; never create a new transaction just to “retry”.
5. Never disable signature, nonce, status, or authorization checks to make traffic look artificially “green”.

### 10.4. Metrics, alerts, and auditing

| Metric | Intended use |
| --- | --- |
| `hmac_verify_total{key_cohort="old|new"}` | Track traffic share shifting to `K_new`. |
| `hmac_verify_failure_total{cause=...}` | Separate expired/revoked key, bad MAC, timestamp, nonce, and parser errors. |
| `credential_grace_remaining_seconds` | Alert on clients still using old key before cutoff. |
| `credential_policy_revision` per node | Catch replicas/caches lagging behind policy. |
| `credential_revocation_propagation_seconds` | Measure how long nodes still accept old key after revocation. |
| `credential_old_key_last_seen_at` | Identify remaining tail clients that have not migrated. |
| `clock_offset_seconds` | Monitor clock skew near cutoff. |
| `nonce_replay_reject_total` | Detect verbatim signed-attempt retries or replays. |
| `idempotency_hit/conflict/in_progress` | Separate business deduplication from authentication errors. |

Metric names are **suggestions**, not standard APIs. Never place full `keyId`, raw signatures, secrets, sensitive tenant IDs, or bodies in high-cardinality labels. Key rotation audits should store **who/what/when/approvedUntil/revision/outcome** per policy, never key material.

## 11. Tiered hands-on lab

Build a Java 17 application simulating `POST /v1/payouts?tenant={tenantId}` and a key rotation with a grace period.

1. **Design the credential record:** `audience, clientId, principalId, keyId, secretRef, status, notBefore, graceStart, graceUntil, policyRevision`.
2. **Generate two independent secrets:** use `SecureRandom` to issue `K_old`/`S_old` and `K_new`/`S_new`; key IDs are opaque random identifiers containing no secret.
3. **Write the canonical builder:** 12-line `grace-period-v1` with algorithm/version/audience/clientId/keyId/method/raw URI/Content-Type/body SHA-256/Idempotency-Key/timestamp/nonce.
4. **Write the signer:** pick exact key ID and raw secret, strict Base64URL text for nonce/signature, and sign with `Mac.getInstance("HmacSHA256")`.
5. **Write the verifier:** strictly parse fields/headers, look up exact registry record, check status and grace using server time, re-hash exact body, and compare MAC via `MessageDigest.isEqual`.
6. **Prepare `K_new`:** keep in `ISSUED` and verify that a valid MAC with `S_new` still cannot authenticate; activate and re-test.
7. **Start grace:** use `graceStart=T0+60`, `graceUntil=T0+150`, mark `K_old` `RETIRING`.
8. **Boundary testing:** `Clock.fixed(T0+149)` passes `K_old`, `Clock.fixed(T0+150)` must reject even with a fresh valid MAC.
9. **Signing-time testing:** `signedAt` before cutoff arriving after cutoff must reject; `signedAt` outside freshness window even while key is in grace must also reject.
10. **Key substitution:** change `keyId` from `K_old` to `K_new` in a signed request keeping `MAC_old`; reject. Test two IDs deliberately configured with the same secret to verify `keyId` is MAC-signed.
11. **Anti-replay:** 16-byte CSPRNG nonce per attempt, claimed once scoped by `audience/authenticatedPrincipal`; test reusing a nonce between `K_old` and `K_new`.
12. **Retries:** keep `Idempotency-Key` and immutable request semantics, acquire fresh timestamp/nonce/MAC after backoff; prove zero duplicate business effects with a transactional idempotency store.
13. **Emergency revoke:** revoke `K_old` mid-grace, test valid MAC under `S_old` post-revoke; must reject prior to cutoff.
14. **Proxy/gateway:** test URI/query rewrites, `Content-Type` edits, JSON body transforms, duplicate `Authorization`/`keyId`; verify proper trust boundaries.
15. **Multi-node:** intentionally leave one verifier on a stale policy revision or skewed clock; measure false accepts/rejects and design fail-closed behavior.
16. **Length analysis:** assume `D_config`, `D_inflight`, `D_retry`, `D_clock`, and risk budget; compute `G` and justify extending vs. rejecting late requests.
17. **Runbook:** simulate alerts at 60/30/5 seconds before cutoff, owner notifications, post-deadline negative tests, and rotation/revocation event audits.

**Self-assessment questions:**

- Does a grace period belong to **key state** or to the request's timestamp?
- Why can `K_old` still verify while client signers should stop proactively selecting `K_old`?
- Why must `graceUntil` be a **fixed, exclusive UTC deadline** rather than `now()+G` on each node?
- Does a fresh request timestamp allow `K_old` to be accepted after grace?
- Can a key revoked mid-grace remain usable until `graceUntil`?
- Why can shrinking nonce TTL to match grace length create a replay vulnerability?
- If `K_new` and `K_old` belong to the same principal, how should the nonce replay key be scoped?
- When retrying a POST after a lost response, nonces/MACs change, but which field stays stable?
- Which latencies are weighed when sizing `G`, and how does the risk budget bound them?
- If Region A rejects `K_old` while Region B with stale policy still accepts it, what went wrong?
- A gateway alters the raw request-target while the client signs with `K_new`; should you fix the secret or the trust boundary?
- Should you accept brief downtime to immediately revoke an `S_old` suspected of exposure? Why?

## 12. References

- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication:** role of raw shared secrets in HMAC.
- **RFC 4231 — Identifiers and Test Vectors for HMAC-SHA Algorithms:** HMAC-SHA256 vectors for signers/verifiers.
- **RFC 4648 — The Base16, Base32, and Base64 Data Encodings:** unpadded Base64URL for nonces, body digests, and signatures.
- **RFC 9110 — HTTP Semantics:** HTTP methods, `Authorization` field, why timestamps are not default HTTP auth, authentication/authorization, and request semantics.
- **RFC 9421 — HTTP Message Signatures:** a standardized protocol distinct from the custom `grace-period-v1` in this lesson; never assume compatibility between the two schemes.
- **NIST SP 800-57 Part 1 — Recommendation for Key Management:** key lifecycle, activation, cryptoperiod, retirement, and revocation.
- **OWASP Secrets Management Cheat Sheet:** rotation, secret management, provisioning, revocation, and auditing.
- **Java SE 17 API — `java.security.SecureRandom`, `java.time.Clock`, `javax.crypto.Mac`, `javax.crypto.spec.SecretKeySpec`, `java.security.MessageDigest`, `java.util.Base64`:** CSPRNG, deterministic time testing, HMAC, and MAC comparison.
- **Actual secret manager/KMS, credential registry, HTTP gateway/proxy, and datastore documentation:** defines propagation, cache consistency, revocation SLAs, failover, and operational policy.

## 13. Conclusion

A **grace period** is a **finite verify-only window for an old credential** during a **planned key rotation**—not a permanent client entitlement, not a timestamp freshness window, and not an anti-replay mechanism. Issue the new HMAC key **independently**, prepare verifiers, switch signers to the new key, set `graceUntil` as a **fixed authority-controlled UTC deadline**, and **reject the old key at or after the deadline**, even when MAC and timestamp are valid.

If the old raw secret is suspected exposed, **revoke per incident policy instead of extending grace**. At every phase, requests must still pass canonical HMAC with `keyId`, timestamp freshness, atomic nonce replay checks, authorization, and business idempotency for retries. Only by pairing these checks with gateway testing, multi-region controls, and cutover audits can a grace period protect availability **without turning the old key into a lingering authentication backdoor**.
