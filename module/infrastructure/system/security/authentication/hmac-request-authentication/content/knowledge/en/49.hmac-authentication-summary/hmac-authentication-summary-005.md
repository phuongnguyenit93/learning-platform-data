# Replay Protection Checklist for HMAC HTTP Request Authentication Systems

## 1. Purpose of the End-of-Module Checklist

In the **HMAC Authentication Summary** chapter, the **Replay Protection Checklist** answers one crucial question before taking an API to production: **can an HTTP request with a valid HMAC signature be sent again, processed a second time, or routed through an alternate verification path to bypass anti-replay limits?**

This lesson belongs to module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. Systems in this scope authenticate requests using **HMAC with a shared secret**, define a **canonical request** including method, URI, signed headers, and/or body per contract, verify the MAC, prevent replay with timestamps and nonces, manage key rotation, integrate with proxies/gateways, and separate **authentication** from **authorization**.

**Core principle:** HMAC verifies integrity and proves the sender knows the shared secret under the key-secrecy assumption; HMAC itself **has no memory of previously accepted requests**. A properly signed request can be replayed verbatim and produce the exact same HMAC tag. Stopping replay requires a **freshness window**, a single-use identifier (**nonce**), and used state stored **atomically and consistently** across verification points.

This checklist does not merely ask "do we have Redis?"—it requires proving that:

- Timestamp and nonce are **signed components**, impossible to modify post-signing while keeping a valid MAC.
- The verifier uses a trusted clock, a bounded time window, and published boundary rules.
- Nonces have proper uniqueness, bind to the right credential/client scope, and cannot be re-accepted while the request remains valid.
- Every verifier node/region shares a **sufficiently consistent anti-replay decision**, avoiding check-then-set or unsynchronized local caches.
- Store timeouts, lost state, eviction, failover, and clock uncertainty are never turned into **fail-open** behavior.
- Key rotation, algorithm agility, proxy rewrites, retries, and route changes do not reopen replay paths.
- Testing evidence covers **responses, authentication decisions, and business side effects**, not just HTTP 401s.
- Monitoring, runbooks, owners, and **go/no-go gates** exist to decide whether replay protection is production-ready.

**Intended scope:** server-to-server HMAC, gateway verifiers, Spring Security MVC/WebFlux, and single-node to multi-region systems. Parameters and suites here are **illustrative contracts**, not mandatory policies for every API. Real deployments must substitute values from their own threat models and SLAs.

## 2. Distinguishing Replay, Retry, Duplicate, and Idempotency

Four concepts frequently conflated:

| Phenomenon | Nature | What Replay Protection Handles | What Else Is Needed? |
| --- | --- | --- | --- |
| **Exact replay** | Exact same signed method/URI/headers/body/timestamp/nonce/signature resent. | Used nonce must be rejected while request remains in window. | Auditing, blast-radius mitigation if first attempt succeeded. |
| **Concurrent replay** | Two identical signed requests reach two verifiers nearly simultaneously. | An **atomic** nonce reservation ensures at most one passes the guard. | Store with matching consistency/atomicity. |
| **Transport retry** | Gateway/client retries on timeout even if the prior call executed. | If resent with the **same nonce**, the guard rejects the second. | Retry policy, result lookup, business idempotency. |
| **Business duplicate** | Same order intent sent via **two newly signed requests with different nonces**. | Allowed by the nonce guard when each request is valid. | `Idempotency-Key`, unique constraints, transactions/reconciliation. |
| **Expired request** | Signed timestamp lies outside the freshness window. | Rejected even if the nonce store no longer holds the key. | Trusted clock and timestamp validation. |
| **Tampered request** | Signed body/URI/nonce modified while keeping the old signature. | Rejected by **MAC check**, not proof the nonce guard worked. | Complete canonical request and golden tests. |

**There is no end-to-end exactly-once guarantee from Redis `SET NX` alone.** The replay guard restricts a single nonce from being accepted multiple times. It does not by itself resolve committed transactions whose responses were lost, jobs enqueued twice, or two newly signed requests expressing one business action. Those require **business-layer idempotency**.

An attacker holding a valid captured request **without knowing the shared secret** can attempt an exact replay. An attacker **knowing the shared secret** can mint new requests with new timestamps and nonces; anti-replay does not replace revoking/rotating compromised keys.

## 3. Defining the Threat Model and Acceptance Boundary

### 3.1. What Needs Protection

Consider side-effecting endpoint `POST /api/partner/orders`:

1. A partner is provisioned with `clientId`/`keyId`/secret.
2. The client builds the body, UTC timestamp, and fresh nonce, then signs the canonical bytes.
3. The request traverses an HTTPS gateway to two Spring Security backends.
4. The server resolves the credential within client/key scope, verifies HMAC and freshness, and reserves the nonce in a shared store.
5. When satisfied, the server builds the principal; authorization separately decides `orders:write`.
6. The controller creates the order and may emit asynchronous events.

Assets include **secrets, authentication decisions, used-nonce state, orders/transactions, and tenant grants**. Attackers may obtain a valid signed request from misconfigured logs, compromised clients, exposed proxies, or systems observing decrypted traffic. Replaying verbatim requires no knowledge of the secret.

### 3.2. P0 Invariants

Use these IDs as **release gates**; every applicable P0 item must have matching test or operational evidence.

| ID | Mandatory Anti-Replay Invariant | Minimum Evidence |
| --- | --- | --- |
| `RP-01` | `X-Timestamp` and `X-Nonce` reside inside HMAC-protected canonical bytes. | Golden vector + mutation tests. |
| `RP-02` | Never create a principal if MAC/key/suite/timestamp/nonce is invalid. | Full-chain negative tests + no-side-effect assertions. |
| `RP-03` | Timestamp accepted only within finite bounds and a trusted clock. | `Clock.fixed` boundary tests, clock-health policy. |
| `RP-04` | Nonce enforces uniqueness, bounded grammar/size, and verified credential namespace. | Valid/duplicate/invalid-format/key-scope tests. |
| `RP-05` | Checking + marking nonce used is **one atomic operation**. | Concurrent two-verifier test, at most one reservation succeeds. |
| `RP-06` | Replay state is shared consistently across all verification points that can accept the same request. | Multi-node/region topology & consistency tests. |
| `RP-07` | TTL retains nonce **through every instant the request could still be valid**. | TTL proof + worst-case boundary tests. |
| `RP-08` | No fail-open on timeouts, unknown outcomes, evictions, failovers, or lost state. | Fault injection and recovery tests. |
| `RP-09` | No namespace rollback/wipe or revoked-key resurrection enabling replay. | Rotation/migration/restore negative tests. |
| `RP-10` | Gateways, route aliases, method variants, and direct backend paths cannot bypass the replay guard. | Real ingress, matcher, trust-boundary tests. |
| `RP-11` | HMAC authentication and authorization stay separate; nonces never replace permissions or idempotency. | 401 vs. 403, permission & duplicate business tests. |
| `RP-12` | Independent signals outside the verifier detect bypasses and support safe forensics. | Gateway/business audit correlation + canary. |

**Go/no-go:** missing evidence for an applicable P0 on an active protected path must be treated as **insufficient to claim replay safety**. If a dependency cannot satisfy an invariant, choose containment/fail closed or redesign before enabling mutating business paths.

## 4. Signing Contract Checklist: Timestamp and Nonce Must Be HMAC-Protected

### 4.1. Questions Requiring "Yes"

- [ ] Clear version/suite ID (e.g., `HMAC-V1`) and published canonical bytes rules.
- [ ] Security-relevant HTTP method and request-target are signed; proxies do not cause the verifier to interpret a different request than the handler executes.
- [ ] `X-Client-Id` and `X-Key-Id` are signed, yet prior to MAC verification are **untrusted lookup hints**.
- [ ] `X-Timestamp` is signed with strict grammar (UTC seconds or another published format).
- [ ] `X-Nonce` is signed, single-valued; modifying the nonce post-signing invalidates the tag.
- [ ] `X-Signature` header has bounded Base64/tag-length grammar, rejecting truncated MACs outside the contract.
- [ ] Body digest covers **exact entity bytes** consumed by the handler, not a re-serialized JSON object.
- [ ] Duplicate headers, CR/LF, ambiguous queries, and spoofed forwarded metadata are handled per contract.
- [ ] Golden vectors come from an independent implementation so signer and verifier cannot mask shared canonicalization bugs.
- [ ] No fallback to another suite, algorithm, key, or format to accept a failing request.

### 4.2. Example HMAC-V1 Canonical Request

In the educational contract below, HMAC-SHA256 produces a full 32-byte tag transmitted in standard padded Base64. The canonical message has **10 lines**, separated by LF `0x0A`, **no trailing LF**:

```text
HMAC-V1
POST
/api/partner/orders?source=partner
authority:api.example.test
content-type:application/json
x-client-id:partner-a
x-key-id:key-a-01
x-timestamp:2026-11-28T03:00:00Z
x-nonce:8f247364-7d4b-479e-8c36-b640f1ad39a0
body-sha256:<64 lowercase hex of SHA-256 over raw body bytes>
```

`<64 lowercase ...>` is a descriptive placeholder, **not** an executable golden vector. Real fixtures must substitute the digest computed from actual body bytes and store independently verified expected canonical hex/tags.

A verifier's execution sequence can be:

```mermaid
flowchart TD
    A["HTTP request on protected route"] --> B["Size limits, strict header/version parse"]
    B --> C["Scoped credential lookup + key state/suite policy"]
    C --> D["Rebuild canonical bytes from actual HTTP request"]
    D --> E{"HMAC tag valid?"}
    E -->|No| F["Reject; no principal"]
    E -->|Yes| G{"Signed timestamp in window?"}
    G -->|No| F
    G -->|Yes| H["Atomic reserve signed nonce + TTL"]
    H -->|Duplicate| F
    H -->|Error/unknown| I["Fail closed; infrastructure error"]
    H -->|New| J["Create verified principal"]
    J --> K["Authorization per route/authority"]
    K --> L["Business handler"]
```

Timestamps with **clearly invalid syntax** may be rejected prior to MAC to save CPU; however, concluding "a client had a valid MAC but was expired" requires the MAC to have been verified. Crucially, **never reserve a nonce before checking credential/MAC**, preventing unauthenticated callers from occupying legitimate clients' nonce namespaces.

### 4.3. Do Not Confuse MAC Mutation Tests With Replay Tests

Keeping the old signature while changing `X-Nonce` from N to M creates a **tampered request** that must be rejected by MAC verification. That tests integrity, **not replay protection**. True replay tests resend **the exact signed request with the same nonce**, or issue two validly signed requests sharing the same nonce within the same replay scope; both exercise nonce state.

## 5. Timestamp Checklist: Freshness Window, Time Source, and Clock Drift

### 5.1. Sample Timestamp Contract

Assumptions:

- `signedTimestamp` is whole-second UTC ISO-8601, e.g., `2026-11-28T03:00:00Z`.
- `maxPast = 300 s`: request cannot be older than five minutes by the verifier clock.
- `maxFuture = 30 s`: request cannot be more than 30 seconds in the future.
- This example's window is **inclusive**:

```text
now - maxPast <= signedTimestamp <= now + maxFuture
```

Do not treat 300/30 seconds as Spring Security or HMAC defaults. Choose both from your threat model, latency, time-sync capabilities, operation sensitivity, and replay store cost.

| Fixed `now` | Signed Timestamp | Expectation |
| --- | --- | --- |
| `03:00:00Z` | `02:54:59Z` | Reject expired (301 s ago). |
| `03:00:00Z` | `02:55:00Z` | Accept at past boundary. |
| `03:00:00Z` | `03:00:00Z` | Accept if other checks pass. |
| `03:00:00Z` | `03:00:30Z` | Accept at future boundary. |
| `03:00:00Z` | `03:00:31Z` | Reject future. |
| `03:00:00Z` | `10:00:00+07:00` | Reject wire grammar if contract accepts only `Z`. |
| `03:00:00Z` | `03:00:00.000Z` | Reject demo wire grammar permitting only whole seconds. |

### 5.2. Time Source Checklist

- [ ] Server verifier uses `Instant` with an injectable UTC `Clock`; compares against **one trusted `now`** at the defined decision point.
- [ ] Maximum clock offset/uncertainty bounds are defined for verifiers and the replay store across the topology.
- [ ] Every host/node runs time synchronization (NTP/chrony or equivalent platform mechanism) with dedicated monitoring.
- [ ] A node resuming from VM/snapshot or losing time sync stops serving freshness-sensitive traffic when exceeding safety bounds.
- [ ] Never use client-supplied `Date` or `X-Server-Time` instead of the trusted clock.
- [ ] Use monotonic durations for elapsed latency; **never** use `System.nanoTime()` as a UTC timestamp.
- [ ] Clients sign timestamps close to actual transmission time, not when enqueuing a job minutes earlier.
- [ ] Never widen the window when 401s rise without distinguishing clock skew, key rotation, canonical mismatch, queue delay, and nonce replay.
- [ ] Account for **relative skew across verifiers**, not just one node's offset against NTP.
- [ ] Test clock steps/rollbacks and readiness/fail-closed behavior when freshness guarantees are lost.

If a request is delayed in a queue or retry and expires, that **may be proper behavior**, not necessarily a broken clock. Never "fix" it by removing timestamps from canonical bytes.

## 6. Nonce Checklist: Format, Entropy, Uniqueness, and Scope

### 6.1. Nonce Specification

A lab choice is canonical lowercase UUID v4:

```text
8f247364-7d4b-479e-8c36-b640f1ad39a0
```

UUID v4 from a proper random source carries 122 random bits in standard form; collision odds are low when generated properly, yet **server-side replay state** is still mandatory. Nonce length or "looking random" does not prove uniqueness if an SDK reuses a seed, clones a VM with frozen PRNG state, or uses static values.

**Minimum requirements:**

- [ ] Nonce is unique per **each request signing** within the defined scope.
- [ ] Generator relies on CSPRNG/standard UUID v4 or another reviewed uniqueness mechanism; never use `System.currentTimeMillis()` alone as a nonce.
- [ ] Nonce header is MAC-protected, single-valued, length/grammar-bounded, and free of CRLF.
- [ ] Replay namespace binds to the **server-verified** credential/principal, not a self-declared `clientId`.
- [ ] Clear policy if a client reuses a nonce across **two different requests**: typically reject the second.
- [ ] Test two clients using identical key ID text under separate scopes; no cross-principal attribution.
- [ ] Test concurrent SDK signers, restarts/snapshots, retries, and multiple device instances.
- [ ] Nonces never create unbounded cardinality in metric labels or public logs.

### 6.2. Scope and Namespace

A logical key model:

```text
replay:<credential-scope>:<nonce>
```

- `credential-scope` is derived from the server-side credential record after key/MAC validation.
- If a credential can sign multiple routes, the same nonce can be forbidden across the **entire** credential scope to prevent state confusion.
- Partitioning namespaces by route/key/suite requires threat-model justification; never split namespaces just to let replays pass on another route.
- During key rotation, V1/V2 or old/new key IDs may coexist. Audit cross-credential/cross-contract replay paths, especially if the same secret is shared across suites.
- When a nonce was used under an old key, changing keys/namespaces does not invalidate existing old signed requests. Retain old state until those timestamps/policies truly expire.

**Key distinction:** A **fresh** nonce on a **newly signed** request can still express the same business intent. That calls for idempotency, not a change to the replay guard.

## 7. TTL Checklist: Proving Nonces Never Expire Too Early

### 7.1. The `TTL = maxPast` Trap

The system accepts timestamps up to 300 seconds in the past and 30 seconds in the future. A request signed at `now+30s` arrives first at `T0`. On the same clock, its timestamp stays valid until `T0+330s`.

If Redis keeps the nonce for only 300 seconds from `T0`, that exact request can be replayed between **T0+300 and T0+330** because the nonce expired while the timestamp remained valid. This is a **logic flaw**, not a random Redis glitch.

### 7.2. Design Inequality

For a fixed TTL starting at reservation time:

```text
maxPast   = 300 seconds
maxFuture =  30 seconds
maxRelativeVerifierClockSkew = 10 seconds
operationalMargin            = 20 seconds

minimumTTL >= maxPast
              + maxFuture
              + maxRelativeVerifierClockSkew
              + operationalMargin
           >= 360 seconds
```

**Note:** `10s` and `20s` here are merely **measured and accepted lab assumptions**. If the fleet cannot guarantee ≤10s relative offset or experiences larger clock steps, `360s` does not prove safety. Restore time sync, increase the reviewed margin, or fence untrusted nodes from traffic.

This is a **conservative capacity-planning rule**. An alternative design sets expiry to `signedTimestamp + maxPast` plus margin; that requires proving correctness across per-verifier clocks, store TTLs, races, and failovers. Never shorten TTLs arbitrarily to save Redis memory.

### 7.3. TTL Tests Must Exercise Real Redis Expiry

- [ ] For requests signed at the future boundary, nonces do not vanish **before** the request becomes invalid.
- [ ] With two verifiers skewed within bounds, the nonce stays rejected on the second node across the full freshness window.
- [ ] Redis TTL is applied **in the same atomic reservation command**; no `SET` window lacking expiry.
- [ ] Redis `maxmemory-policy`/eviction and capacity are verified; keys are never evicted prior to TTL.
- [ ] Across timeouts, failovers, restarts, or snapshot restores, never infer complete replay state merely because "the store responds to ping."
- [ ] Changing freshness windows triggers mandatory CI checks on TTL and memory footprint.
- [ ] Rolling back config from 360s TTL to 300s is blocked by gates if policy still accepts a 30s future window.
- [ ] Nonces created under an old TTL during migrations are accounted for; shortening/raising TTL only for new nonces may **leave an active exposure window**.

**Do not confuse fake clocks with Redis time:** Java `Clock.fixed` or `Clock.offset` does not advance real Redis TTLs. Unit tests use fake stores with simulated time; Redis TTL integration tests must coordinate real time or a store-clock-controllable test environment.

## 8. Atomicity Checklist: Check and Reserve Must Be One Action

### 8.1. A Very Common Anti-Pattern

```java
// Unsafe for two concurrent requests:
if (!redis.hasKey(replayKey)) {
    redis.opsForValue().set(replayKey, "used");
    // Both nodes can reach here simultaneously.
    accept();
}
```

A race exists between `hasKey` and `set`. When Nodes A and B both observe "key absent," both accept the request. Likewise, a local map on each Spring Boot instance provides zero cross-node replay protection.

### 8.2. Redis Atomic Reservation Pattern

```text
SET replay:<credential-scope>:<nonce> 1 NX PX <ttlMillis>
```

- `NX` creates the key only if it does not already exist.
- `PX` sets millisecond TTL in **the exact same atomic command**.
- Success only when the command explicitly confirms insertion succeeded.
- `false/nil` when key already exists → duplicate, **authentication rejected**.
- Timeout/connection error/unknown outcome → **fail closed**, never accept by guessing.
- Key namespace comes from the verified credential; never log raw nonces in logs/traces.
- This operation **does not by itself guarantee durability across Redis failovers**; audit the full topology.

### 8.3. Java / Spring Data Redis: A Clear Abstraction

```java
import java.time.Duration;

interface ReplayStore {
    /**
     * true  : fresh nonce was reserved;
     * false : nonce already exists;
     * throws ReplayStoreUnavailable : outcome untrusted.
     */
    boolean reserveOnce(
        String credentialScope,
        String signedNonce,
        Duration ttl);
}
```

```java
import java.time.Duration;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;

final class RedisReplayStore implements ReplayStore {
    private final StringRedisTemplate redis;

    RedisReplayStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    @Override
    public boolean reserveOnce(
            String scope, String nonce, Duration ttl) {

        if (ttl == null || ttl.isZero() || ttl.isNegative()) {
            throw new IllegalArgumentException(
                "Positive TTL required");
        }
        // scope and nonce already validated; scope from credential.
        String key = "hmac:replay:v1:" + scope + ":" + nonce;
        try {
            Boolean created =
                redis.opsForValue().setIfAbsent(
                    key, "1", ttl);

            if (created == null) {
                throw new ReplayStoreUnavailable(
                    "Nonce reservation outcome unknown");
            }
            return created;
        } catch (DataAccessException ex) {
            throw new ReplayStoreUnavailable(
                "Replay store unavailable", ex);
        }
    }
}
```

`ReplayStoreUnavailable` is an illustrative application exception (define it in your project). Verify your actual Spring Data Redis version, TTL precision, cluster routing, and error mapping. `Boolean.FALSE` means **duplicate**; `null` or an exception means **freshness could not be proven**, never branching into authenticated state.

**Note on Redis `SET NX` and distributed guarantees:** single-command atomicity on a primary does not guarantee acknowledged writes are durably replicated across failovers. When strict protection against replica promotion loss is required, choose a topology, durability config, recovery policy, or **a store with stronger consistency guarantees** matching your threat model. Never claim Redis replication defaults guarantee exactly-once across failovers.

## 9. Verification Order Checklist: When May a Nonce Be Recorded?

A conservative sequence suitable for this module:

1. Enforce request size limits, header grammar, and route/suite/version.
2. Look up scoped credential from `clientId/keyId` (still untrusted lookup hints).
3. Check key state, allowed suite, and credential access policy.
4. Reconstruct canonical bytes from the **actual HTTP request**, including signed timestamp and nonce.
5. Strictly decode the tag, compute HMAC, and compare bytes with an appropriate primitive.
6. Verify timestamp lies within the freshness window using trusted `now`.
7. **Atomically reserve nonce** in the verified namespace with proper TTL.
8. Only after `reserve=true`, create the authenticated principal.
9. Authorization validates route scopes/authorities; only then may the controller cause side effects.

Ensure no branch exists like:

```text
if (nonceStoreUnavailable) {
    log.warn("Redis down; allow once");
    createAuthentication();  # FAIL-OPEN: forbidden
}
```

In systems requiring brute-force/DoS triage, parsing or rejecting **clearly invalid** timestamp formats can happen before MAC verification, with input limits and generic responses. However, **never reserve a nonce before a valid MAC**: an unauthenticated attacker without a key could exhaust or poison a real client's namespace by guessing client/nonce headers.

### 9.1. Orchestration Pseudocode

```java
// Pseudocode: application-defined types.
VerifiedPrincipal verifyAndReserve(SignedHttpRequest req) {
    validateHeadersAndLimits(req);

    Credential key = credentials.lookupScoped(
        req.claimedClientId(), req.keyId());

    key.requireActiveOrVerifyOnlyFor(req.suite());
    verifyHmacAgainstCanonicalRequest(key.secret(), req);

    Instant now = trustedClock.requireTrustedInstant();
    requireTimestampInWindow(req.signedTimestamp(), now);

    boolean reserved;
    try {
        reserved = replayStore.reserveOnce(
            key.replayScope(), req.signedNonce(),
            policy.requiredNonceTtl());
    } catch (ReplayStoreUnavailable ex) {
        throw new AuthenticationInfrastructureFailure(ex);
    }

    if (!reserved) {
        throw new BadCredentialsException(
            "Invalid HMAC request");
    }

    return VerifiedPrincipal.fromVerifiedCredential(key);
}
```

`AuthenticationInfrastructureFailure` is illustrative; in Spring MVC, map errors and wire `AuthenticationEntryPoint`/failure handlers to match the filter's position, rather than assuming `ExceptionTranslationFilter` catches every custom filter exception. In WebFlux, compose asynchronously without `block()` on event loops and without `onErrorResume(... -> chain.filter(exchange))` causing fail-open behavior.

**Authentication differs from authorization:** a request with valid HMAC/MAC/freshness/nonce lacking `orders:write` typically returns 403; that is **not** a replay. If the server builds a principal from `X-Client-Id` before those checks, replay protection is no longer trustworthy.

## 10. Multi-Node / Multi-Region and Consistency Checklist

The question to answer: **do all points capable of accepting the same signed request share the same knowledge that the nonce was already used?**

- [ ] Inventory all verifier nodes, replicas, gateway instances, and regions.
- [ ] Define where verification is authoritative: gateway, backend, or both; ensure no route bypasses the replay guard.
- [ ] All verifiers use consistent replay namespaces, key scopes, and TTL policies.
- [ ] Across multiple Redis clusters, enforce a consistency mechanism meeting invariants or **never route one credential across independent domains** within the same freshness window.
- [ ] Run concurrency tests sending two identical requests to two instances and verify **at-most-one** acceptance.
- [ ] Run load-balancer/draining/canary tests during mixed-version deployments.
- [ ] Nodes missing valid policy/key/nonce-store configuration fail readiness for protected traffic.
- [ ] Nodes with unsynchronized clocks are isolated or fail closed; never widen the window to "reconcile" results.
- [ ] Redis failover, replica lag, and durability are tested against loss of acknowledged nonce writes.
- [ ] Snapshot restores / cold starts never cause active nonces to be forgotten while requests remain valid.
- [ ] If active-active multi-region lacks shared linearizable state, architecture explicitly documents **residual risk or routing constraints**; never claim cross-region replay safety.
- [ ] Maintain a runbook for when one region loses replay guarantees while others stay healthy.

### 10.1. Concurrency Sequence

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / captured request
    participant A as Verifier A
    participant B as Verifier B
    participant R as Shared replay store
    participant H as Business handler

    C->>A: Signed request R, nonce N
    C->>B: Exact replay of R, nonce N
    A->>A: MAC + freshness valid
    B->>B: MAC + freshness valid
    par Atomic insert-if-absent
        A->>R: Reserve scope:N + TTL
        B->>R: Reserve scope:N + TTL
    end
    R-->>A: true (one winner)
    R-->>B: false (duplicate)
    A->>H: Continue after authorization
    B-->>C: Authentication rejected
```

"A wins, B loses" is only one **interleaving**; in reality B may win. The invariant is **at most one** request passes nonce reservation when the store is properly atomic and retains state. Tests must also check **side effects**; a 401 returned after the handler already executed is unacceptable.

## 11. Key Rotation, Algorithm Agility, and Replay Scope Checklist

### 11.1. Key Lifecycle

- [ ] Credentials track states `PREPARED`, `ACTIVE`, `VERIFY_ONLY`, `REVOKED/EXPIRED`, or an equivalent state machine.
- [ ] Secret lookup resolves exact client/tenant/key ID, never iterating all keys to find a matching tag.
- [ ] Revoked keys are rejected **even when the MAC is valid**, even with a fresh nonce and unexpired timestamp.
- [ ] `VERIFY_ONLY` keys verify only within the policy window; overlap cutoffs are published.
- [ ] Key caches have revocation SLAs and invalidation; binary rollbacks do not resurrect revoked keys.
- [ ] Nonce namespaces/TTLs account for overlapping old/new keys; never purge old state upon key rotation while old signed requests can still be accepted.
- [ ] On shared secret exposure, **revoke/rotate** and investigate; an attacker holding the secret can mint fresh nonces, so anti-replay is not enough.

### 11.2. Suite / Canonical Contract Migration

For example, `HMAC-V1` uses HMAC-SHA256 while `HMAC-V2` uses HMAC-SHA512 with a new canonical version. Even though both support timestamps and nonces:

- Version/suite must be inside the signed data.
- Server policy per credential/endpoint/time dictates which suites are accepted.
- Unauthenticated `X-Client-Capabilities` headers must never re-enable legacy suites.
- Clients must never auto-downgrade after 401, 403, or timeouts.
- Nonce namespaces across keys/suites must be designed against cross-suite replay threats; **domain separation** does not replace the nonce guard.
- Never reset or shorten TTLs when changing Redis key formats or rolling back migrations.
- Golden vectors and negative suite/version mutation tests must run at every verification point.

**A safe rollback** returns software/traffic/config to a state **still enforcing current minimum security policy**, not re-allowing compromised keys or dropping replay state to restore 2xx rates.

## 12. Gateway, Proxy, and Routing Checklist

Backend replay protection can be airtight yet bypassed if traffic hits a path that skips the verifier. Conversely, a gateway may verify HMAC pre-rewrite and send a protected identity assertion to the backend; either model requires clear trust boundaries.

- [ ] Know where MAC and nonce are checked: gateway or backend, with **one authoritative decision**.
- [ ] Every protected HTTP method, route alias, host, and ingress traverses the mandatory checkpoint.
- [ ] No public direct-backend access bypasses the gateway verifier or security policy.
- [ ] If edge verifies, assertions to the backend travel over an authenticated channel (e.g., mTLS/service auth), and the backend verifies gateway identity/authority.
- [ ] Gateway strips/overwrites untrusted `X-Authenticated-Client` and `Forwarded`/`X-Forwarded-*`; never accept identity self-declared by clients.
- [ ] Canonical public target and `Host`/`:authority` come from trusted sources, never arbitrarily from caller-set `X-Original-URI`.
- [ ] Proxy body/`Content-Encoding` rewrites do not cause the verifier to hash one payload while the handler processes another.
- [ ] Gateway retries of the same signed POST never bypass the nonce guard under "this is just a retry."
- [ ] Test across HTTP/1.1 and HTTP/2 if supported, especially signed headers/query normalization and ambiguous framing.
- [ ] Avoid broad `permitAll` or `web.ignoring` rules that exclude a protected endpoint from the security chain.

### 12.1. Ordering HMAC Checks Within Spring Security

A `SecurityFilterChain` may support multiple authentication mechanisms. When a route specifically requires **HMAC**, generic `authenticated()` could be satisfied by a session, JWT, or Basic principal. Enforce the right assurance level or isolate chain scopes, verifying real routes with MockMvc/WebTestClient.

**Spring MVC:** `OncePerRequestFilter` must sit inside the right filter chain and never be double-registered outside Spring Security in the servlet container. Filters reading the body must pass the **exact signed bytes** to handlers within bounded memory limits.

**Spring WebFlux:** `AuthenticationWebFilter`/`WebFilter` invokes downstream only after verify/nonce-reserve `Mono` succeeds. Never use `onErrorResume(... -> chain.filter(exchange))` on Redis failures; manage bounded `DataBuffer`s and Reactor Context, avoiding `block()` on Netty event loops.

## 13. Failure Modes Checklist: Fail-Closed Must Be Tested

| Failure Condition | Expected Behavior | Never Do |
| --- | --- | --- |
| Missing/invalid signature | Reject authentication; no principal/handler. | Allow because key wasn't configured yet. |
| Expired/future/malformed timestamp | Reject per contract; zero side effects. | Disable freshness due to bad client clocks. |
| Duplicate nonce | Reject replay; no handler. | "If already used, allow retries anyway." |
| Redis connection timeout | Auth infrastructure failure, e.g., `503`; fail closed. | Return `true` or fall back to an unshared local map. |
| Unknown Redis response after reserve | Fail closed or run proven recovery protocol. | Assume nonce is fresh and continue. |
| Redis eviction / lost acknowledged write | Treat state as untrusted; containment. | Run Redis `PING` and resume traffic. |
| Redis replica failover / snapshot restore | Confirm integrity of accepted nonce history before recovery. | Restore old backup and enable replays within window. |
| Key repository unavailable | Fail closed; no default secret. | Open a shared fallback secret. |
| Key revoked or wrong tenant | Reject even if MAC matches that key. | Search across tenants or resurrect keys on rollback. |
| Clock unsynchronized beyond bound | Isolate node / fail closed on protected actions. | Widen timestamp window indefinitely. |
| Route/identity bypass | Block ingress, fix filter/trust boundary. | Rely on client-provided authenticated headers. |
| Business op times out post-nonce-reserve | Keep nonce marked used; reconcile outcome separately. | Delete nonce to resend exact signed request. |
| Valid MAC yet missing authority | Typically `403` authorization; zero side effects. | Label `403` as "replay" or trust client role headers. |

**Why not delete the nonce when the business handler errors?** When the business outcome is indeterminate, letting the exact signed request be reused can double-execute side effects. Even when a handler fails before commit, retaining the nonce and requiring **a newly signed request with a fresh nonce** plus idempotency/status checks is the safe default, adjustable only under a reviewed protocol.

## 14. HTTP Status and Error Classification Checklist

An API using custom HMAC headers may define:

| Layer | Illustrative Outcome | Meaning |
| --- | --- | --- |
| Authentication | 401 with proper challenge/docs | Invalid MAC/key/time/nonce; no principal created. |
| Authorization | 403 | Valid HMAC, insufficient authority for operation. |
| Security dependency | 503 | Cannot safely verify nonce/key state; fail closed. |
| Request size | 413 | Body exceeds policy before/during verification. |
| Rate limit | 429 | Throttle abusive load; does not replace signature/replay checks. |
| Bad request grammar | 400 (if chosen by contract) | Malformed request; does not prove valid credentials. |
| Business conflict | 409 or stored result per idempotency contract | Business operation sharing an idempotency key; distinct from nonce replay. |

HTTP 401 carries `WWW-Authenticate` expectations in HTTP semantics; with custom `X-*` headers, define the auth scheme/challenge and public error mapping accordingly. **Never** give callers an oracle revealing "key ID exists," "key was just revoked," or another tenant's nonce state.

In internal telemetry, reason enums like `SIGNATURE_INVALID`, `TIMESTAMP_EXPIRED`, `TIMESTAMP_FUTURE`, `NONCE_REPLAY`, `REPLAY_STORE_UNAVAILABLE`, and `KEY_REVOKED` aid triage; yet **the same HTTP 401** can represent multiple causes. Assign internal reasons only after pinpointing the exact stage.

## 15. Unit Test Evidence: Clock, TTL, and Nonce

### 15.1. Time Window Unit Test

Inject `Clock.fixed` so tests do not depend on CI wall-clock time.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

record FreshnessPolicy(
    Duration maxPast,
    Duration maxFuture) {

    boolean accepts(Instant signed, Clock clock) {
        Instant now = clock.instant();
        return !signed.isBefore(now.minus(maxPast))
            && !signed.isAfter(now.plus(maxFuture));
    }
}
```

```java
@Test
void freshnessBoundariesAreInclusive() {
    Clock clock = Clock.fixed(
        Instant.parse("2026-11-28T03:00:00Z"),
        ZoneOffset.UTC);

    FreshnessPolicy p = new FreshnessPolicy(
        Duration.ofSeconds(300),
        Duration.ofSeconds(30));

    assertTrue(p.accepts(
        Instant.parse("2026-11-28T02:55:00Z"), clock));
    assertFalse(p.accepts(
        Instant.parse("2026-11-28T02:54:59Z"), clock));
    assertTrue(p.accepts(
        Instant.parse("2026-11-28T03:00:30Z"), clock));
    assertFalse(p.accepts(
        Instant.parse("2026-11-28T03:00:31Z"), clock));
}
```

This helper test **does not verify HMAC**; add integration tests computing valid MACs over expired/future timestamps. Changing a timestamp header post-signing without re-signing will fail at MAC verification before reaching freshness.

### 15.2. Unique Nonce Test in One Process

```java
import java.time.Duration;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

final class FakeReplayStore implements ReplayStore {
    private final Set<String> used =
        ConcurrentHashMap.newKeySet();

    @Override
    public boolean reserveOnce(
            String scope, String nonce, Duration ttl) {
        return used.add(scope + ":" + nonce);
    }
}
```

```java
@Test
void sameNonceCannotBeReservedTwice() {
    ReplayStore s = new FakeReplayStore();
    Duration ttl = Duration.ofSeconds(360);

    assertTrue(s.reserveOnce("partner-a:key-01", "nonce-N", ttl));
    assertFalse(s.reserveOnce("partner-a:key-01", "nonce-N", ttl));
    assertTrue(s.reserveOnce("partner-a:key-01", "nonce-M", ttl));
}
```

This is strictly an **in-process unit fake**: it does not expire, support multiple processes, or simulate Redis replication or network partitions. Never treat `ConcurrentHashMap` as a production replay store.

### 15.3. Barrier-Based Race Tests

Use `CountDownLatch`/barriers or test frameworks to have two tasks reserve a nonce simultaneously. With a `ConcurrentHashMap.newKeySet`-backed fake store, test local atomicity; with a real Redis test instance, test adapter semantics; with two verifier pods, test **end-to-end** routing, HTTP responses, and side effects.

A good test **does not depend on whether A or B wins**. Required assertions:

```text
successCount == 1
duplicateCount == 1
businessSideEffectCount <= 1
noFailOpenOnStoreErrors == true
```

If both fail due to timeout, that proves **no fail-open**, not a working happy-path replay guard. Distinguish environment unavailability from genuine duplicate handling.

## 16. Integration Test Evidence: Validly Sign, Replay Verbatim

### 16.1. Happy Path + Replay Path

A Spring MVC `MockMvc` full-`SecurityFilterChain` or WebFlux `WebTestClient` full-`SecurityWebFilterChain` suite should:

1. Send signed request A with test secret, `ACTIVE` key, in-window timestamp, fresh nonce N, and proper authority → 2xx per contract, **exactly one side effect**.
2. Resend **identical request A**, preserving body, method, URI, timestamp, nonce, and tag → authentication rejected, **no new side effect**.
3. Send signed request B with fresh nonce M and valid timestamp → authentication passes unless disallowed by business idempotency.
4. Send A with an expired timestamp (no need for nonce in store) → freshness rejects, no handler.
5. Sign a valid request C with already-used nonce N but a different body → duplicate nonce rejected after MAC passes.
6. Inject a Redis error after MAC/freshness pass → fail closed, no principal created.
7. Test a revoked key with a valid MAC on a fresh nonce → rejected by key state; never reserve nonce if key is invalid.
8. Test valid HMAC lacking authority → `403`, zero business creation.

**Why is step 5 important?** Resending identical A proves only exact replay. If a client reuses a nonce across two **validly signed** requests, the server must still block the second within that scope. That is a distinct invariant from MAC integrity.

### 16.2. Conceptual Test Flow Example

```java
// Pseudocode test: signedRequest(...) is a fixture builder
// independent of the production verifier using a known test key.

SignedFixture first = signedRequest(
    "POST", "/api/partner/orders", bodyA,
    clock.instant(), "nonce-unique-N");

assertEquals(201, sendThroughSecurityChain(first).status());
assertEquals(1, orderRepository.count());

assertEquals(401, sendThroughSecurityChain(first).status());
assertEquals(1, orderRepository.count());

SignedFixture second = signedRequest(
    "POST", "/api/partner/orders", bodyB,
    clock.instant(), "nonce-unique-M");

assertEquals(201, sendThroughSecurityChain(second).status());
assertEquals(2, orderRepository.count());
```

`SignedFixture` and `sendThroughSecurityChain` are project-built test helpers; this is **not a standalone compilable Java test**. In real tests, use valid UUID v4/nonce grammar and assert verifier-specific decisions to rule out 401s from unrelated routes.

### 16.3. Avoid Self-Deceptive Green Tests

- `@WithMockUser` bypasses HMAC authentication entirely; never use it to test the replay verifier.
- Standalone `WebTestClient.bindToController(...)` may skip security filters; wire the real context/server.
- 401s from 404/405/Basic auth prove nothing about the nonce guard.
- Using the same canonicalizer for test signer and production verifier lets both share bugs; maintain **independent golden vectors**.
- Never reuse a nonce across **two different positive tests** unless testing replay itself.
- Body tests must assert the handler receives the exact signed bytes; proxies or body wrappers can cause drift.
- Never assert status codes alone; assert business repositories, queues/events, and service spies.

## 17. Fault-Injection and Redis Integration Evidence

This area is often missing from "we have nonces" checklists yet determines safety when production degrades.

| ID | Fault / Condition | Expected Invariant |
| --- | --- | --- |
| `F01` | Redis timeout **before** reserve | Fail closed; no principal/side effect. |
| `F02` | Redis writes nonce then response times out | Unknown outcome → fail closed; never auto-accept. |
| `F03` | Primary failover after acknowledged write | Must not lose replay protection; else containment/stronger store. |
| `F04` | Redis memory pressure and eviction | Never re-accept a nonce still within its freshness window. |
| `F05` | Store restored from old snapshot | Never permit protected traffic on forgotten state. |
| `F06` | Two verifiers hit different Redis clusters | Architecture/tests catch split replay namespaces. |
| `F07` | Verifier A clock fast / B slow within bounds | Nonce TTL still blocks duplicates on B. |
| `F08` | Node clock steps backward past bounds | Readiness/fail closed; never widen window indefinitely. |
| `F09` | Key cache refresh/cutover mid-reservation | Consistent key state/scope policy; never resurrect revoked keys. |
| `F10` | Suite/nonce namespace rollback | Existing valid nonce state stays protected. |
| `F11` | Gateway retries after upstream timeout | Repeated signed request causes no second side effect. |
| `F12` | Backend handler errors after reserve | Do not arbitrarily "undo" nonce; retry/idempotency per contract. |
| `F13` | Load spike with huge bodies/headers, bogus nonces | No OOM, bounded parser, rate-limited; store unpolluted before MAC. |
| `F14` | Partial request/cancel during body hashing | No auth or side effects on incomplete payloads. |

### 17.1. Never Infer Health From Redis `PING`

A store replying `PONG` proves only that a connection is alive. It does **not** prove:

- acknowledged nonce writes survived failover;
- TTLs were not cut short by clock shifts or evictions;
- two regions share a consistency domain;
- Redis cluster resharding did not orphan namespaces;
- restores preserved every active nonce.

Maintain **tests and documentation on replay-state durability/consistency** matching your protection tier. Where unprovable, state limits explicitly and choose containment/fail-closed on lost guarantees.

### 17.2. Layered Fault Injection

- Unit: stub `ReplayStore` throwing errors/returning null/false; assert no principal.
- Integration: test Redis instance testing TTL, atomicity, cancellation, and timeouts.
- System: multiple backends/gateways, node/store failovers, and routing.
- Recovery: snapshot restore, policy rollback, key rotation/cutover.
- Security: replayed requests remain blocked **before side effects** across all paths.

In production, run destructive fault injection only with formal approval, scoped blast radius, and rollback plans. Lab exercises run in isolated environments.

## 18. Observability and Audit Checklist: Detecting Real Replays

### 18.1. Minimum Telemetry

| Layer | Metric / Audit | Useful For |
| --- | --- | --- |
| Gateway | Protected route RPS, response status, retry count, route revision | Detecting paths bypassing the verifier. |
| HMAC verifier | `accepted/rejected/error`, reason enum by route/suite | Separating MAC/freshness/replay. |
| Replay store | Reserve new/duplicate/error, p95/p99 RTT, eviction/TTL signals | Detecting nonce guard failures/high load. |
| Time sync | Offset/uncertainty/synchronized state per node | Distinguishing clock drift from replay. |
| Credential lifecycle | Key state/policy changes, cache invalidation | Distinguishing revoked keys from nonce failures. |
| Authorization | `allowed/denied`, 403 | Not conflating authz with replay. |
| Business audit | Transaction IDs/side effects by trusted request ID | Detecting unauthenticated transactions. |
| Deployment | Verifier/gateway/config generation per node | Pinpointing policy/TTL drift. |

Example PromQL assuming counters match these **illustrative** names:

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

```promql
sum by (route, result) (
  rate(hmac_replay_reservations_total[5m])
)
```

Actual metrics depend on Micrometer/exporters; `route` must be a **server-side route template/enum**, never raw paths/queries. Never use nonces, timestamps, client IDs, key IDs, or arbitrary signatures as labels due to cardinality and data exposure.

### 18.2. Controlled Audit Event

```json
{
  "event": "hmac.replay_decision",
  "request_id": "trusted-req-7d2c",
  "route_id": "orders_create",
  "contract_version": "HMAC-V1",
  "decision": "REJECTED",
  "reason": "NONCE_REPLAY",
  "verification_point": "backend",
  "duration_ms": 4
}
```

- `request_id` is generated or normalized by trusted infrastructure, never taken verbatim from a client header.
- Events omit raw nonces, Redis keys, secrets, HMAC tags, expected MACs, full canonical requests, and bodies.
- When per-client audits are needed, store them in a restricted-access audit store with proper retention rather than metric labels.
- Captured signed requests contain replayable material while still in window; never paste verbatim requests into incident tickets.
- Track business successes and accepted HMAC decisions at **two independent points**. A completely bypassed filter can cause HMAC metrics themselves to vanish.

### 18.3. Meaningful Alerts

- Abnormal spikes in `NONCE_REPLAY` on active protected routes.
- Sustained `REPLAY_STORE_UNAVAILABLE` or occurrences coinciding with business successes (suggesting fail-open).
- Redis evictions/failovers, lost acks/state, or unreviewed TTL policy shifts.
- Nodes/regions recording accepted business operations lacking corresponding trusted authentication decisions.
- Synthetic negative canaries without signatures or with reused nonces being accepted.
- A node drifting in clock or running a different policy generation/namespace than the fleet.

**Do not alert on every single replay rejection:** the HMAC replay guard is built to reject retries/duplicates; some rejections are normal. Base alerts on baselines, impact, and trusted signals.

## 19. Runbook When Replay Protection Becomes Untrustworthy

### 19.1. Activation Triggers

- Identical signed requests execute multiple times and produce duplicate side effects.
- Redis timeouts/errors climb while protected operations succeed without reservation confirmations.
- Nonce keys are evicted or lost via snapshot restores while matching timestamps remain valid.
- Two regions maintain isolated nonce state while the same credential can reach both.
- After rollback/migration, a verification point skips the nonce guard or accepts old nonces.
- Host clocks or time sources drift outside bounds, invalidating TTL proofs.

### 19.2. Mitigation Steps

1. **Triage:** confirm affected HMAC endpoints, verification points, signed request/transaction IDs, timestamps, and duplicate patterns; distinguish business duplicates from exact replays.
2. **Containment:** block or pause protected mutations along paths **lacking** replay resistance; route exclusively to healthy regions only when consistency/routing proofs hold.
3. **Keep failing closed:** never enable `allowWhenRedisDown` or local nonce caches; never disable timestamps.
4. **Preserve evidence:** deployment/config IDs, Redis health/eviction/failover logs, audit decisions, transaction IDs, and key-state metadata. Never copy secrets or full signatures into tickets.
5. **Scope impact:** determine the window of lost replay state, exposed credentials/routes/tenants, duplicated side effects, and related client retries.
6. **Fix root cause:** atomicity, consistency, TTL, clock sync, routing, failover/recovery, or security-chain bypass.
7. **Regression:** run exact/concurrent replay, TTL boundary, store timeout, gateway, and no-side-effect tests.
8. **Recovery:** staged rollout or canary, confirming all verification points hold trusted policy/state before expanding traffic.
9. **Follow-up:** reconcile transactions/idempotency, review secret exposure if applicable, and assign owners and regression gates.

A replay incident **does not by itself prove a secret leaked**: valid requests can be captured or retried by gateways. Conversely, if secret compromise is confirmed, **fixing the nonce store alone is insufficient**—the attacker can sign fresh requests with fresh nonces.

### 19.3. Recovering From Lost Replay State

There is not always an instant way to "restore all lost nonces." If a store is rolled back to an old snapshot missing entries within the active freshness window, **you cannot yet guarantee** previously used requests will be rejected. Options may include:

- Temporarily rejecting protected writes until every signed request from the old window has expired, while ensuring trusted clocks and strict policies remain intact.
- Restoring history from a durable source with verified coverage and consistency.
- Restricting routing to an authoritative replay domain with intact state, **if** the affected scope is proven never to have been accepted in the state-losing domain.
- Adding business/idempotency/reconciliation guards to limit side effects, without pretending they replace nonce replay protection where required by contract.

Choose per threat model and incident commander/security owner. A successful Redis `PING` is never sufficient proof for recovery.

## 20. Case Study A: 300-Second TTL Creates a Replay Gap

**Context:** `maxPast=300s`, `maxFuture=30s`. Verifier reserves nonces with `PX 300000`. Client signs at the `+30s` future boundary; first attempt succeeds and creates an order. At 305 seconds, the request is still in window yet the nonce TTL has expired.

**Root cause:** TTL omitted the future window and margin; HMAC was not broken. **Impact:** the exact signed request can be accepted a second time once the store deletes the key.

**Fix:** pick a proven TTL, e.g., 360 seconds when skew/margin bounds hold; check Redis eviction/clock and active state; add boundary regression tests. If existing nonce keys carry the old TTL, evaluate the transition window rather than declaring everything instantly safe upon config reload.

**Completion evidence:** near-expiry replay remains rejected on another node; past freshness expiry it is rejected despite nonce expiry; zero duplicate side effects.

## 21. Case Study B: Redis Failover Forgets Acknowledged Nonce

**Context:** A request is authenticated and the Redis primary confirms the nonce reservation. Before replication finishes, the primary crashes and a replica lacking that key is promoted. The old request can be replayed even with a valid policy TTL.

**Root cause:** Falsely assuming **atomic primary write = durable globally consistent replay history**. This is a storage semantics threat, not a `SET NX` bug.

**Fix:** evaluate Redis/replication/durability architecture and acceptable RPO; address uncertainty windows via containment/fail-closed or a store/consistency model meeting requirements. Test failover under signed request load, observing accepted nonce history and side effects.

**Completion evidence:** post-fault-injection, no still-valid request is accepted twice, or verification points refuse protected traffic when guarantees are lost.

## 22. Case Study C: Multiple Instances Using Local In-Memory Sets

**Context:** Developers use `ConcurrentHashMap.newKeySet()` per JVM to track nonces. Local two-call tests against one node reject properly, but production uses a load balancer. Identical signed requests sent to A then B both pass because state is isolated.

**Root cause:** Unit tests verified **local atomicity**, not **distributed consistency**.

**Fix:** shared replay store with atomic reservations and routing/consistency policy; run concurrency tests across two real instances with identical requests asserting at-most-one business effect.

**Completion evidence:** repeated runs reversing A/B ordering yield zero dual acceptances, holding true across rolling deployments and node restarts.

## 23. Case Study D: Gateway Retries a Committed POST

**Context:** Request reaches backend, nonce is reserved, controller creates the order, then the gateway drops the response and retries the exact same request with identical signature and nonce. Backend returns 401 for replay. The client treats 401 as an error and risks creating a duplicate order with a new nonce.

**Analysis:** The second attempt's replay rejection is **correct**; the missing piece is that the client does not know the first attempt's outcome and business idempotency was not designed.

**Fix:** provide a status lookup by trusted transaction ID, or sign `Idempotency-Key` and persist business outcomes; clients retry using a newly signed request with a fresh nonce per retry contract. Never skip nonce checks for requests "marked as retries by the gateway" via unauthenticated headers.

**Completion evidence:** a business operation is recorded at most once per idempotency policy regardless of response loss; the replay guard continues blocking the old signed request.

## 24. Case Study E: Verifier Rollback Reopens a Bypass

**Context:** HMAC-V2 mandated a shared nonce store. A latency incident triggers rolling back to an older binary that checks only tags and timestamps without a replay guard; HTTP 2xx and p99 dashboards appear to recover.

**Root cause:** Rollback planning measured availability while **failing to preserve security invariants**.

**Fix:** decouple code/traffic rollbacks from security policy, enforce minimum verifier capabilities and readiness gates; if an older binary cannot enforce nonce protection, block it from receiving protected traffic, roll forward, or apply containment.

**Completion evidence:** a validly signed request is never executed twice by handlers on any live binary or route.

## 25. Comparison Table: "Having a Control" vs. "Having Proven the Control"

| Insufficient Claim | Required Evidence |
| --- | --- |
| "We have an `X-Nonce` header" | Nonce is inside canonical bytes; changing nonce keeping tag rejects; same nonce with valid MAC rejects on second attempt. |
| "We have an `X-Timestamp` header" | MAC protects timestamp; fixed-clock tests at ±boundaries and strict parsing. |
| "Redis uses `SET NX`" | Atomic reserve + TTL in one command; two-node concurrency and unknown-timeout tests. |
| "TTL is 5 minutes" | Proof covering past + future + relative skew + margin; TTL boundary test. |
| "Redis is healthy" | Evidence covering eviction, failover, durability, and accepted nonce history during recovery. |
| "MockMvc is green" | Full security chain, signed positives/negatives, verifier events, and zero side effects. |
| "We tested replay" | Exact replay + same nonce with different valid MAC + concurrent replay + post-TTL boundary. |
| "All servers share config" | Per-node/region policy generation/readiness, tested through real public ingress. |
| "Keys were rotated" | Valid MAC from revoked key rejected, nonce state retained, no downgrade. |
| "401 only on replay" | 401 comes from nonce guard at the right stage, not routing/other auth; handler uncalled. |
| "Retries handled" | Clear business idempotency and transaction outcomes; nonces never deleted arbitrarily. |
| "Monitoring is in place" | Baseline-calibrated alerts, synthetic negative canaries, and business/auth decision correlation. |

**Definition of done:** every critical control has traceable test or monitoring evidence, an assigned owner, and documented residual limits. Never mark `PASS` solely because a `RedisNonceStore` class or `X-Nonce` header exists.

## 26. Master Checklist for Release Reviews

### A. Signature & Contract — P0

- [ ] **A01** — HMAC suite/version and canonical grammar locked, backed by independent golden vectors.
- [ ] **A02** — Timestamp, nonce, client/key ID, and critical HTTP fields included in MAC.
- [ ] **A03** — Strict single-value parser for signed headers; Base64/tag length matches contract.
- [ ] **A04** — No unsigned field can alter identity, authority, or business action outside policy.
- [ ] **A05** — Body hashed by verifier matches body consumed by handler; proxy rewrites checked.
- [ ] **A06** — MAC verification uses exact key within credential scope, rejecting revoked/unsupported suites.

### B. Freshness & Nonce — P0

- [ ] **B01** — Finite `maxPast/maxFuture` with explicit bounds and UTC format.
- [ ] **B02** — Bounded trusted clock/time sync and readiness gating on clock drift.
- [ ] **B03** — Nonce entropy/uniqueness from proper source, with format/size validation.
- [ ] **B04** — Nonce signed and reserved only after MAC/key/freshness pass.
- [ ] **B05** — Namespace scoped to verified credential, never forged client headers.
- [ ] **B06** — TTL covers **past + future + relative skew + margin** with proof/tests.
- [ ] **B07** — Duplicate nonces rejected even when another request has a fresh valid MAC reusing the nonce.

### C. Shared State & Failure Safety — P0

- [ ] **C01** — Atomic insert-if-absent and TTL in the same operation.
- [ ] **C02** — All verifier nodes/regions share one consistency domain or proven routing guarantees.
- [ ] **C03** — Timeouts, null/unknown outcomes, and dependency errors **fail closed**.
- [ ] **C04** — Eviction, memory pressure, failover, and restores never drop still-valid nonces.
- [ ] **C05** — Redis/store durability and RPO evaluated against security requirements.
- [ ] **C06** — Fault injection and post-recovery canaries exist, beyond connection health checks.
- [ ] **C07** — No automatic rollback of state/namespace/key policy during migrations/incidents.

### D. Application & Gateway — P0

- [ ] **D01** — Spring Security HMAC filter/`WebFilter` guards all protected routes/methods.
- [ ] **D02** — No alternative auth/`permitAll`/direct-backend path bypasses HMAC replay protection.
- [ ] **D03** — Principal created after verify + nonce; authorization checked separately, `403` when unauthorized.
- [ ] **D04** — Gateway identity assertions/`Forwarded` trusted only across authenticated boundaries.
- [ ] **D05** — Gateway retries never pass the same signed request to handlers a second time.
- [ ] **D06** — Negative tests verify **zero side effects** upon rejection.
- [ ] **D07** — Non-idempotent business operations have dedicated idempotency/reconciliation controls.

### E. Verification & Operations — P0/P1

- [ ] **E01 [P0]** — Unit tests for strict timestamp grammar, fixed-clock windows, and duplicate nonces.
- [ ] **E02 [P0]** — Signed positive + exact replay + same-nonce/different-MAC tests.
- [ ] **E03 [P0]** — Multi-node concurrency and TTL boundary integration tests.
- [ ] **E04 [P0]** — Fault injection for Redis timeouts, unknown outcomes, and failover/lost state.
- [ ] **E05 [P0]** — Real gateway/route/Host/HTTP parser/identity spoofing tests.
- [ ] **E06 [P0]** — Revoked key, cross-tenant, suite downgrade, and authn-vs-authz tests.
- [ ] **E07 [P0]** — Observability correlates accepted HMAC vs. business side effects, replay errors, and synthetic canaries.
- [ ] **E08 [P0]** — Incident runbook defines containment/fail-closed and owners.
- [ ] **E09 [P1]** — Capacity/load tests measuring Redis key footprint, p99, and time drift.
- [ ] **E10 [P1]** — Rotation/migration schedule, audit retention, and residual risks have assigned owners.

> **Gate logic:** All P0 items in scope for the real API must **PASS or have an equivalent control approved with evidence by the security owner**. Never downgrade a P0 to P1 to evade a blocker. P1 items represent operational maturity to complete per risk level; priorities must stem from threat modeling, not intuition.

## 27. Replay Protection Sign-Off Report Template

A release sign-off record can use this template in change management:

```yaml
review_id: REPLAY-REVIEW-EXAMPLE
service: SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION
environment: staging
reviewed_routes:
  - POST /api/partner/orders
contract_version: HMAC-V1
timestamp_policy:
  format: UTC_ISO8601_SECONDS
  max_past_seconds: 300
  max_future_seconds: 30
nonce_policy:
  format: UUID_V4
  scope: VERIFIED_CREDENTIAL
  reservation: ATOMIC_INSERT_IF_ABSENT
  ttl_seconds: 360
  skew_bound_seconds: 10
  margin_seconds: 20
replay_store:
  topology: SHARED_TEST_REDIS
  fail_closed: true
evidence:
  canonical_golden_vectors: PENDING
  freshness_boundaries: PENDING
  duplicate_nonce: PENDING
  multi_node_race: PENDING
  ttl_boundary: PENDING
  failover_and_restore: PENDING
  gateway_integrity: PENDING
  no_side_effects: PENDING
review:
  security_owner: UNASSIGNED
  platform_owner: UNASSIGNED
  application_owner: UNASSIGNED
  decision: NO_GO
  residual_risk: REQUIRES_REVIEW
```

This is an **unexecuted template** currently in `NO_GO`. Never change `PENDING` to `PASS` without test runs, artifact IDs, commit hashes, topologies, reviewers, and permitted log/metric evidence. Setting `ttl_seconds=360` is valid only when the example's skew/margin bounds are genuinely proven.

Production records should include additional columns: **risk ID**, test ID, environment, verification date, artifact version, reviewer, evidence link/issue, exception expiration date, and re-review triggers.

## 28. Mistakes to Avoid Before Signing Off

| Mistake | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| "Valid MAC prevents replay." | MAC stores no request history. | Signed timestamp + nonce + shared reservation. |
| Sign timestamp without signing nonce. | Attackers can alter nonce if not MAC-protected. | Sign both in canonical request. |
| Sign nonce without bounding timestamp. | Old requests can be attempted indefinitely. | Finite freshness window + sufficient state retention. |
| Use millisecond timestamp as nonce. | Collisions under concurrency; weak entropy/uniqueness. | UUID v4/CSPRNG or proven uniqueness scheme. |
| Redis `EXISTS` then `SET`. | Race allows two nodes to accept. | Atomic insert-if-absent + TTL in one operation. |
| Per-instance local nonce cache. | Requests to other nodes miss seen nonces. | Shared consistent replay domain. |
| `TTL = maxPast` when `maxFuture > 0`. | Nonce can expire before signed timestamp. | Prove coverage of full window + skew + margin. |
| Log and accept on Redis timeout. | Unknown whether nonce is fresh or used. | Fail closed and restore dependency. |
| Use Redis `PING` to confirm recovery. | Does not prove nonce history remained intact. | Test failover/restore and state integrity. |
| Use `Clock.fixed` to test real Redis TTL. | Fake Java clock does not advance Redis TTL. | Integration tests with real/controllable store time. |
| Test replay by altering nonce keeping tag. | Tests MAC tampering, not nonce guard. | Send exact replay or valid MAC reusing nonce. |
| Label every 401 as replay. | 401 can stem from key, signature, or time. | Stage-specific internal reasons. |
| Disable nonces when p99 rises. | Trades security invariant for latency. | Capacity/load test, scale store, fail closed. |
| Retry identical signed POST on upstream timeout. | Causes duplicate side effects if state bypassed. | Idempotency contract + fresh nonce on newly signed retry. |
| Wipe nonce store after rollback. | Re-accepts still-valid old requests. | Preserve state or proven containment/recovery. |
| Log raw nonces/signatures for debugging. | Leaks replayable material/PII. | Reason enums, trusted IDs, dummy test data. |
| Trust `X-Authenticated-Client` from caller. | Bypasses verifier across trust boundary. | Authenticated, scoped gateway assertions. |
| Test with `@WithMockUser` and declare HMAC done. | Skips signature verification completely. | Full-chain signed requests and negative cases. |

## 29. Self-Assessment Questions

1. Why does a valid HMAC not inherently prevent exact replay?
2. How does replay protection differ from business idempotency?
3. If an attacker captures one signed request, what can they do when the nonce store is not shared?
4. Must timestamp and nonce reside inside canonical bytes? Why?
5. Modifying a nonce post-signing while keeping the HMAC tag tests what?
6. Why must a nonce never be reserved before verifying the credential's MAC?
7. Given `maxPast=300s` and `maxFuture=30s`, is a 300s TTL enough? Show the worst case.
8. When two verifiers have opposite clock offsets, what must the TTL margin account for?
9. Why is `SET NX PX` better than separate `EXISTS` then `SET`?
10. If Redis times out after writing a nonce, how should the server handle it?
11. Why can Redis replication/failover lose an acknowledged nonce despite atomic commands?
12. When is a stronger consistency model or containment required instead of continuing protected traffic?
13. Can one `ConcurrentHashMap` serve two Spring Boot instances?
14. If a timestamp has expired and the nonce key also expired, should the request be authenticated?
15. Which trusted values should scope a replay key?
16. If a client reuses a nonce with a different body and a valid new MAC, what should the guard do?
17. Should a revoked key with a valid MAC and fresh nonce be accepted?
18. Does key rotation automatically invalidate old nonces before their signed timestamps expire?
19. How can V1/V2 suites create replay/downgrade paths if a verifier falls back?
20. Why can a gateway POST retry cause a legitimate 401 replay even after business commit?
21. If a client re-signs with a fresh nonce after response loss, what prevents duplicate orders?
22. How do HTTP 401 from replay and HTTP 403 from missing permissions differ?
23. If Redis is down while business successes keep rising, what must you suspect?
24. Why must authentication decisions and business side effects be correlated across two layers?
25. Can a `Clock.fixed` unit test replace Redis fault injection?
26. How do you test multi-node concurrency without depending on whether node A or B wins?
27. Why does a 404/405 prior to the verifier fail to prove replay protection?
28. When the HMAC verifier sits at the gateway and the backend receives assertions, what must the backend trust and over which channel?
29. Why must binary rollbacks never restore banned legacy suites or keys?
30. When is a checklist filled with `[x]` marks still insufficient for production sign-off?

## 30. Summary: A One-Page Go/No-Go Before Production

A system **is not fully protected against replay** merely by having an HMAC tag and timestamp/nonce headers. Prove all six defense layers:

1. **Integrity:** timestamp, nonce, request identity, and business-affecting fields are signed in consistent canonical bytes.
2. **Freshness:** signed timestamps are evaluated against a trusted clock within a finite, boundary-tested window.
3. **Uniqueness:** nonces are sufficiently unique within credential scope and cannot be re-accepted while requests remain valid.
4. **Atomic, sufficiently durable state:** reservations are atomic, shared across every verification point, and meet threat-model consistency/durability guarantees.
5. **Fail-closed recovery:** dependency outages, timeouts, failovers, evictions, clock uncertainty, and rollbacks never turn unverified requests into accepted ones.
6. **System evidence:** positive/negative/concurrency/TTL/gateway/rotation tests, side-effect assertions, safe audits, and reviewed runbooks.

**GO criteria:** all applicable P0 invariants have PASS evidence and owner sign-off; residual risks are documented and formally approved. **NO-GO criteria:** any protected path can re-accept a still-valid signed request due to missing/non-atomic nonce guards, lost store state, or fail-open behavior—even if latency and 2xx rates look great.

**Key takeaway:** **Replay protection** is not one line of `SET NX` or adding `X-Nonce` to an HTTP request. It is **an end-to-end safety contract spanning client, HMAC canonicalization, trusted clocks, nonce stores, gateways, Spring Security, credential lifecycles, and business logic**. Create principals only after valid MAC/key/time/nonce checks; retain nonce state long and consistently enough; always fail closed when freshness/uniqueness cannot be verified; use business idempotency for retries; and prove everything with tests and audits before operating in production.
