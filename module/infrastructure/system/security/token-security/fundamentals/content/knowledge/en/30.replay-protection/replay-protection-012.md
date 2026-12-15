# Trade-offs Between Replay Protection and Distribution

An authentication system running on a single machine can prevent *replay* with a simple data structure: upon receiving a proof with `jti=J1`, check whether `J1` has already been seen; if not, mark it "seen" and process the request. However, when the API scales out to 30 pods across two geographic regions, two copies of the same proof can reach **two different machines at the exact same moment**. Neither machine has seen `J1` in its local memory, and both allow the request.

The issue is not that **the token's signature is invalid**. The signature can be completely valid. The problem is that the system must make a **"has this value already been used?"** decision consistently enough across machines while meeting latency, availability, and network-fault requirements.

**Replay protection in distributed systems** is therefore both a protocol-design **and** state-coordination problem: guaranteeing uniqueness, time windows, request binding, consistency, durability, load tolerance, and fail-closed behavior. In exchange for stronger anti-replay guarantees, a system usually pays in **network round trips, shared storage, coordination, resources, and operational overhead**.

This lesson belongs to the **Replay protection** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The module focuses on trust models and token lifecycles, distinguishing JWT/opaque tokens and access/refresh tokens in OAuth 2.0/OIDC, while clarifying issuance, claims/scope/audience verification, storage, revocation, and preventing token theft or replay.

> **Guiding principle:** replay protection requires **a definition of "what may only be used once,"** **the scope over which that rule must hold,** and **how long it must be remembered**. Without defining these three factors first, picking Redis, Kafka, or SQL upfront merely creates a state store that looks secure without necessarily stopping attacks.

## 1. What Is Replay and Why Does "Distribution" Make It Harder?

### 1.1. Replay Does Not Mean Every Reuse of an Access Token Is Wrong

A replay attack occurs when an unauthorized party **re-presents an existing credential or security message** to gain access, re-trigger a transaction, or bypass a single-use rule. However:

- **Bearer access tokens** are normally used **multiple times** by legitimate clients until expiration/revocation. The same token appearing in two GET requests does not by itself prove an attack.
- **DPoP proof JWTs** are created **per HTTP request**; replaying the exact proof with the same `jti` within the acceptance window is something the RS must detect and handle per RFC 9449.
- **Refresh token rotation** consumes the old token upon issuing a successor; re-presenting the old token is a reuse signal the AS must handle.
- **Authorization codes** are short-lived credentials exchanged for tokens only once.
- **One-time links/tokens** such as password-reset tokens must be consumed atomically.
- **Payments/commands** require separate idempotency: legitimate client retries must not create two transactions.

**Never turn a JWT access token `jti` into a system-wide "one-time" key** if the access token is designed to be reused. That rule will cause the second legitimate request to be rejected.

### 1.2. With Only One Instance

A verifier can use in-process memory:

```text
Request proof (sender K, jti J1)
       |
       v
  Local used-set
       |
       +-- absent -> insert J1 -> process
       |
       +-- present -> reject replay
```

This solution spans only **one process and one process lifetime**. If the process restarts or a load balancer routes the request to another node, local state disappears or falls out of sync. Furthermore, if "check then insert" consists of two non-atomic steps, **two threads even on the same node** can both pass.

### 1.3. With Multiple Pods and Multiple Regions

```mermaid
sequenceDiagram
    participant X as Attacker / duplicated request
    participant LB as Load Balancer
    participant A as RS Pod A
    participant B as RS Pod B
    participant LA as Local Cache A
    participant LB2 as Local Cache B

    X->>LB: Proof P1, jti=J1 (copy 1)
    X->>LB: Proof P1, jti=J1 (copy 2)
    par Request to Pod A
        LB->>A: Copy 1
        A->>LA: J1 already used?
        LA-->>A: Not yet
        A->>LA: Store J1
    and Request to Pod B
        LB->>B: Copy 2
        B->>LB2: J1 already used?
        LB2-->>B: Not yet
        B->>LB2: Store J1
    end
    Note over A,B: Both can process the same proof — anti-replay failure
```

The question to solve is not "does every machine have a cache?" but **whether two competing requests sharing the same identifier can both pass through the system's decision point**.

### 1.4. Two+ Layers of Uniqueness

An anti-replay requirement often spans **two or more layers**:

| Layer | Object that must be unique | Example | Typically enforced at |
| --- | --- | --- | --- |
| **Protocol proof uniqueness** | DPoP proof `jti` within replay window | Same proof JWT cannot be processed twice | RS/AS and replay store |
| **One-time credential consumption** | Authorization code, rotated refresh token | Code K cannot issue two tokens; R1 cannot create two successors | AS transactional state |
| **Business operation uniqueness** | Payment command per request key/intent | Do not create two payments for one payment intent | Business DB/ledger |
| **Event processing uniqueness** | Event ID or command ID | A webhook does not trigger side effects twice | Consumer inbox/dedup store |
| **Session revocation monotonicity** | Session ID after logout | A revoked session cannot resurrect on another node | Shared session store/version |

**Having only a replay cache at the gateway** does not automatically guarantee that a business command executes once. **Having only a unique constraint in the payment DB** does not replace checking the DPoP signature, nonce, audience, and sender binding.

## 2. Trust Model and Involved Token Types

In OAuth 2.0/OIDC, issuers and verifiers hold distinct responsibilities:

| Component | Primary security responsibility | Anti-replay state it may hold |
| --- | --- | --- |
| **Authorization Server (AS)** | Issue tokens/grants, client authentication, code exchange, refresh rotation, revocation | Used authorization codes, refresh families, DPoP proof `jti` at token endpoint |
| **OpenID Provider (OP)** | Authentication, OIDC ID tokens, and sessions | Nonce/authorization transactions per profile, logout event state |
| **OAuth client / RP / BFF** | Hold credentials, protect callbacks, PKCE/state/nonce, avoid reusing old tokens | Authorization transactions, single-flight refresh, login/session state |
| **Resource Server (RS)** | Verify issuer/audience/type/expiry/scope and resource permissions | DPoP `jti` replay store, revocation state/caches, business idempotency |
| **Gateway / service mesh** | TLS/mTLS termination, auth propagation across trusted boundaries | Admission/replay store if gateway is the official verifier |
| **Database/event system** | Ensure atomic state transitions and durability | Unique IDs, transactional inbox/outbox, token family state |

### 2.1. JWT vs. Opaque in a Distributed Context

A **JWT access token** lets the RS verify its signature and claims **offline**. The benefit is avoiding a round trip to the AS on every request, but:

- A JWT **contains no state saying "which RS has already seen it"** unless the verifier maintains external state.
- An issued JWT does not update its own `exp` or flip to `active=false` when revoked.
- Multi-region RS instances must distribute denylists/epochs or perform online checks if the business demands near-real-time revocation.

An **opaque access token** requires a trusted authority such as **RFC 7662 introspection** to retrieve status/metadata. The benefit is centralized control over revocation/active state at the AS, but:

- Introspection adds network latency and dependency.
- Caching `active=true` reduces load but creates a **staleness window after revocation**.
- An opaque bearer token **can still be reused by an attacker** while active if not sender-constrained.

**Replacing JWT with opaque does not automatically fix replay**; replacing opaque with JWT does not automatically solve consistency either, because issued tokens can represent stale state at the RS.

### 2.2. Scope, Audience, and Sender Binding Shrink the Blast Radius Without Replacing Uniqueness

```text
Verified JWT/opaque access token
    AND correct issuer?
    AND correct RS audience?
    AND correct token type/profile?
    AND valid exp/nbf/lifetime?
    AND valid scope for operation?
    AND valid sender proof/cert if token-bound?
    AND subject/tenant/owner has resource permission?
    AND proof one-time/replay-window check succeeds if required?
    AND business operation uniqueness guaranteed if side effects exist?
```

**`aud` restricts where a token is accepted**, `scope` limits permission types, `exp` bounds the attack window, and DPoP/mTLS reduce the usefulness of a raw copied token string. However, **none of those claims automatically make a DB transaction or DPoP proof "once-only" across pods**.

### 2.3. Separating Three Different `jti`s

| Identifier | What does it identify? | Should it be marked one-time? |
| --- | --- | --- |
| JWT **access token** `jti` | Token issued by the AS | **No** if the token serves multiple requests; use for audit/denylist |
| **DPoP proof** `jti` | A per-request proof JWT | **Yes** within the verifier's replay scope/window |
| **Logout Token** `jti` | A security event from the OP | Use **deduplication/idempotency** when re-receiving the event |

Mixing these three is an anti-pattern. One shared `seenJti` cache for all JWTs can produce both false positives (rejecting the second use of an access token) and false negatives (if a `jti` collides between namespaces).

## 3. Trade-Off Dimensions to Measure Rather Than Saying "Fast or Secure"

A distributed replay-protection mechanism typically must satisfy several goals simultaneously:

| Goal | What must be guaranteed | Traded against |
| --- | --- | --- |
| **Safety** | Two requests with the same one-time proof/credential cannot both be approved | Atomic coordination, consistency |
| **Availability** | Legitimate requests still succeed when a node/store fails | Redundancy, degraded-mode policy, cost |
| **Latency** | Replay check fits within the API deadline | Locality, caching, indexes, network hops |
| **Revocation freshness** | Revoked credentials are blocked within SLA | Online checks/invalidation, shorter cache TTL |
| **Scalability** | Handle many token/proof IDs without exhausting RAM/IOPS | Sharding/partitioning, quotas, TTL |
| **Correctness under retry** | Legitimate client retries do not incur duplicate side effects | Idempotency, transactional state machines |
| **Durability** | Node restarts/failovers do not forget in-window proofs | Persistent/replicated state |
| **Privacy/operations** | No token leaks, minimized correlation and sensitive logs | Keyed fingerprints, retention, RBAC |

### 3.1. Safety vs. Availability During a Network Partition

Suppose two regions A and B lose connectivity with each other:

```text
Region A                        Region B
  RS-A                             RS-B
  Store-A   <--- PARTITION --->    Store-B

Same proof P1 arrives at A and B.
```

If both regions **independently decide** "haven't seen P1" and both approve, safety is violated. If policy requires **only one request across the entire system to be processed**, you need a strongly consistent decision source or you must prevent partitioned regions from approving independently.

This is a practical manifestation of the consistency/availability trade-off **during a network partition**:

- **Prioritize consistency/safety:** a region unable to obtain an atomic decision from the authority will **reject or return a dependency error**.
- **Prioritize availability:** a region may tentatively approve from local state but **risks duplicates**; unsuitable when strict one-time security is required.

**Do not oversimplify CAP into "using Redis means CP."** Actual behavior depends on topology, replication mode, quorum, failover, command semantics, and failure conditions. A system can still use local caches to accelerate **requests that do not require one-time guarantees**, but must not advertise that as globally replay-safe.

### 3.2. Latency vs. Consistency

A local in-memory replay check is very fast but blind to state on other nodes. A check via a DB leader/consensus store or transactional unique index costs extra round trips/IO, in exchange for a **linearization point** that two competing requests cannot both cross.

### 3.3. Clock Freshness vs. Memory

Accepting proofs that are too old expands the replay window; **shrinking** the acceptance window reduces how long `jti`s must be stored. However, an overly tight window can reject legitimate requests from clock-skewed devices. Synchronize clocks, measure network delays, and prevent attackers from manipulating `iat`/nonces to stretch validity indefinitely.

### 3.4. Security vs. User Experience on Legitimate Retries

A client sends proof P1; the verifier reserves `jti`, but the request returns `503` because the business DB failed. Retrying with **the exact same P1** must be treated as proof replay; the client should mint **a new P2**. Yet both P1 and P2 can carry **the same payment intent and idempotency key** so the server does not double-charge.

Thus, a safe retry needs **a fresh proof at the security layer** but **the old business identity at the idempotency layer**.

## 4. Defining the Replay Key: With the Wrong Key, Even a Shared Database Is Unsafe

An illustrative logical key for a **DPoP proof**:

```text
ReplayKey = HMAC(
    replayKeySecret,
    unambiguousEncode(
        verifierTrustDomain,
        acceptedIssuerOrAuthorizationContext,
        senderJwkThumbprint,
        proofJti
    )
)
```

**This is an illustrative implementation model**, not a key string format mandated by RFC 9449. The key point is that it must distinguish enough context to prevent collisions across clients/senders/issuers/trust domains, **while ensuring every verifier where the same proof could arrive shares the same deduplication namespace**.

### 4.1. Choosing the Deduplication Scope

If the same proof can arrive at **Pod A and Pod B** of an RS, both must share **the same replay namespace and consistent state**. If two independent API resources have different route/proof scopes, evaluate whether they need a shared replay store based on `htu`/`htm` and the actual API gateway verifier.

### 4.2. Do Not Make the Key Too Broad

```text
key = jti
```

can cause unnecessary collisions across independent issuers/senders and let an attacker trigger false positives using someone else's predictable `jti`. DPoP `jti`s are generated uniquely by clients per the protocol, yet **uniqueness scope must be explicitly defined**; avoid an un-policed global namespace without quotas across all users/tenants.

### 4.3. Do Not Make the Key Too Narrow

```text
key = (podId, jkt, jti)
```

makes the same proof arriving at two pods produce two different keys and both pass. Likewise, if the key includes **a fresh request ID generated by the gateway on each hop**, an attacker replaying the proof receives a new key and bypasses deduplication.

### 4.4. Protecting the Cache Key

A replay entry only needs a keyed fingerprint, arrival time, and TTL. There is no need to store raw access tokens, DPoP proof JWTs, refresh tokens, or user PII in keys/logs. When using HMAC:

- Keep the secret key in trusted key management; plan rotation around the replay window.
- Use unambiguous encoding (length-prefixed/canonical serialization) rather than concatenating plain strings and risking structural collisions.
- Never return keys/fingerprints in public responses.
- Align retention and auditing with data policies.

**Plain token hashing does not replace credential protection** everywhere; for low-entropy tokens or public logs, fingerprints can become correlation oracles.

## 5. Atomicity: "Check Then Write" Must Be a Single Decision

Here is the minimal race condition:

```text
Pod A                         Pod B
if (!exists(J1))              if (!exists(J1))
       TRUE                         TRUE
insert(J1)                    insert(J1)
process request               process request
```

**Separate reads and writes do not guarantee one-time semantics**, even when all pods share a single Redis or DB.

### 5.1. Linearization Point

The system needs an operation where, for the same replay key `K`, **only one request can win**:

```text
Result = ReserveOnce(K, expiry)

FIRST_USE     -> permitted to proceed to next verification/processing step
DUPLICATE     -> reject reused proof/credential
UNAVAILABLE   -> uniqueness unverified, decide fail-closed
```

Primitive examples:

- Redis `SET key value NX PX <ttl-ms>` **on a primary with atomic semantics**.
- SQL `INSERT` into a table with a **UNIQUE** constraint, checked via transaction commit outcome.
- Transactional conditional update `status=ACTIVE -> CONSUMED` for authorization codes/refresh tokens.
- A consensus-backed KV store with suitable atomic compare-and-swap.

**This is necessary but not sufficient for system-wide guarantees:** replication/failover can still **lose an acknowledged write** or produce split authorities during a partition under weak topologies/policies.

### 5.2. Redis Example: An Atomic Command Does Not Mean Multi-Region Durability

```text
SET replay:<fingerprint> 1 NX PX 90000
```

If it returns `OK`, the key did not exist at the primary when the command ran. If it returns nil, the key already existed. If a **timeout/connection reset happens after sending the command**, the client does not know whether the write succeeded.

In particular, a Redis primary can ACK a write and then crash before a replica receives the state. Failing over to a replica missing that key allows the same proof to be accepted a second time. **Asynchronous replication does not automatically guarantee at-most-once across failovers.**

Redis `WAIT` can increase replicated acknowledgments, but **does not turn every topology into an unconditionally durable transactional/consensus system**. To claim "no replay state lost across any failover," you must choose and test the appropriate architecture and failure model.

### 5.3. SQL Unique Constraint Example

```sql
CREATE TABLE proof_replay_seen (
    verifier_namespace VARCHAR(120) NOT NULL,
    proof_key_hash BYTEA NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (verifier_namespace, proof_key_hash)
);

-- PostgreSQL pseudocode: one insert wins.
INSERT INTO proof_replay_seen (
    verifier_namespace, proof_key_hash, first_seen_at, expires_at
) VALUES (
    :namespace, :proof_key_hash, now(), :expires_at
)
ON CONFLICT DO NOTHING;
```

The application must check **the inserted row count after commit**: `1` = first use, `0` = duplicate, SQL errors/timeouts = indeterminate. If a key expires while its row has not yet been cleaned up, it could reject a fresh valid proof with the same key; thus TTL/expiry and cleanup strategies must be clearly defined. However, with sufficiently high-entropy `jti` generation, accidental legitimate collisions should be extraordinarily rare.

**Never process business logic before the reservation has durably committed**; if the transaction rolls back after a side effect, the proof could be reused.

### 5.4. Compare-and-Swap for Refresh Rotation

For refresh token R1:

```text
status(R1): ACTIVE -> CONSUMED
```

Only one transaction may transition `ACTIVE` to `CONSUMED` while generating successor R2 per grant/family policy. Another request must see the **already consumed** state and must not create another successor.

Conditional transaction example:

```sql
UPDATE refresh_token
   SET status = 'CONSUMED',
       consumed_at = now()
 WHERE token_id_hash = :token_hash
   AND status = 'ACTIVE';

-- Require row_count == 1 before issuing successor,
-- in the same transaction as persisting successor/grant updates.
```

Even an atomic `UPDATE` on a single DB leader may still need **serializable isolation / row locks / CAS** to enforce token family, grant revocation state, and generation invariants. Never separate "consume R1" from "insert R2" and let a crash leave an ambiguous state.

## 6. Distributed Design Patterns and Anti-Replay Capabilities

### 6.1. Local Memory per Node

```text
RS-A -> local set A
RS-B -> local set B
RS-C -> local set C
```

**Pros:** low latency, zero external dependencies. **Cons:** replays across other nodes, state lost on restarts, autoscaling fragments state. Sticky sessions can reduce some cross-node routing, but **are not a reliable security boundary**:

- Load balancers can switch nodes during scaling/failover.
- Attackers can deliberately open multiple connections/routes.
- Clients traversing a different gateway can land on another node.
- If replay spans both AS and RS, node stickiness at the RS is insufficient.

**Use local cache as the sole guarantee only if the one-time requirement is genuinely confined to a single isolated verifier and that condition is proven.** For public multi-node APIs, that usually fails.

### 6.2. Shared Redis Primary

```mermaid
flowchart LR
    A["API Pod A"] --> R["Redis primary SET NX"]
    B["API Pod B"] --> R
    C["API Pod C"] --> R
    R -. "async replication" .-> RP["Redis replica"]
```

All pods sharing one atomic `SET NX` can guarantee **no two requests receive `FIRST_USE` at the active primary** for the same key. However:

1. A primary crash before replication can **lose an ACKed record**.
2. Failing over to a replica missing state can **reopen the replay window**.
3. On a post-write timeout, the caller does not know whether the reservation exists; it must not assume it won.
4. Key eviction under memory pressure can erase history before the promised TTL.
5. If a multi-region architecture uses **two independent Redis primaries** with async replication, both regions can grant `FIRST_USE` concurrently.

**Conclusion:** Redis fits when its failure model and risk window are acceptable; "`SET NX`" by itself is not an end-to-end at-most-once proof across every split-brain or failover.

### 6.3. SQL Transactional Unique Index

A relational DB with unique constraints and durable transaction commits can offer a stronger decision point, especially when **the business side effect lives in the same database/transaction**.

**Pros:** clear consistency, transactional guarantees, auditing, easy to combine with revocation state or payment uniqueness. **Cons:** extra IO/latency, contention/index growth, cleanup, and heavy load if every DPoP request writes a row.

If an API handles thousands of requests per second, inserting every proof `jti` into the same durable table can become a bottleneck. The system should separate:

- **Short-lived proof replay store:** high throughput, short TTL; appropriate guarantee model.
- **Longer-lived business idempotency / financial ledger:** high durability and auditability, strict transactions, longer retention.
- **Refresh family / authorization code state:** AS-owned, transactional, distinct one-time semantics.

**Do not force a single store onto every use case solely for technology uniformity.**

### 6.4. Consensus-Backed KV

A properly configured quorum/consensus distributed KV store can guarantee compare-and-swap per key even if some nodes fail. Trade-offs:

- Cross-region quorum incurs **higher latency** than local memory.
- When a network partition loses quorum, some regions **cannot write** and typically must fail closed.
- Higher capacity/throughput demands, leader hot spots, and operational cost.

**Actual guarantees depend on configuration mode** (linearizable reads/writes, durability, quorum settings), not merely having "distributed" in the product name.

### 6.5. Active-Active Multi-Region with Eventual Replication

```mermaid
sequenceDiagram
    participant X as Attacker
    participant A as Region A (local replay DB)
    participant B as Region B (local replay DB)

    X->>A: Proof J1
    X->>B: Proof J1
    par Region A decides
        A->>A: J1 not seen -> ACCEPT
    and Region B decides
        B->>B: J1 not seen -> ACCEPT
    end
    A-->>B: Replicate J1 (arrives later)
    B-->>A: Replicate J1 (arrives later)
    Note over A,B: Replication is too late to prevent two side effects
```

**Eventually consistent duplicate detection after the fact does not equal pre-execution replay prevention.** It can help with anomaly detection/compensation, but cannot guarantee exactly-once authorization.

### 6.6. Home-Region / Owner-Shard Routing

An approach to reduce cross-region coordination:

1. Compute the owner shard/region from **sender thumbprint / subject / family ID** via a configured stable hash.
2. **Route** every request requiring `ReserveOnce(K)` to the right authority for key K.
3. The authority applies atomic state/transactions.
4. API pods in other regions query the authority or proxy the request before proceeding.

Pros: **a single decision point**, optimal latency when clients sit near their home region, clean sharding. Cons: remote-region requests pay cross-region calls, home-region outages impact availability for those keys, and re-sharding/failover requires **fencing/epochs** so two owners never approve concurrently.

**Never leave two home owners active while failover is incomplete.** A new region may accept writes only once a leader epoch/fencing guarantees the old region can no longer decide.

### 6.7. Architecture Selection Matrix

| Architecture | Typical latency | Consistency within key scope | Key failure concerns | Best fit |
| --- | --- | --- | --- | --- |
| Local in-memory set | Very low | Single process, if locally atomic | Restarts, cross-node replays | Dev/test or truly single-node trust domains |
| Sticky sessions + local set | Low | Not guaranteed cross-node | Migration/failover/attacker routing | UX optimization, **never as the sole defense** |
| Single Redis primary `SET NX` | Low to moderate | Atomic at primary | Async replication losing writes, eviction | Large-scale APIs with controlled risk models |
| SQL unique index | Moderate to high | Strong per transaction/DB authority | IO hot spots, cleanup, DB failover | Authorization codes, refresh tokens, business uniqueness |
| Consensus KV / quorum | Moderate to high | Linearizable if configured | Quorum unavailability, cross-region RTT | Strict multi-node one-time safety |
| Active-active eventual replication | Low per region | Eventual only | Double acceptance during partition | Analytics/detection, not sole one-time guard |
| Owner/home shard | Depends on client region | Strong per authority + fencing | Owner failover / routing skew | Large scale requiring consistent routing |

**There is no "best" choice independent of workload.** Specify the proof acceptance window, safety requirements, latency SLOs, deployment regions, and acceptable downtime boundaries.

## 7. Trade-Offs in TTL, Clock Skew, Retention, and Capacity

A DPoP proof carries `iat` and `jti`; the verifier should only accept proofs within the window specified by RFC 9449 and policy. The replay store must remember a proof **at least as long as a duplicate could still be time-accepted**.

### 7.1. Qualitative Design Formula

```text
ProofAcceptable(p, now) =
    signature and binding valid
    AND htm/htu/ath valid
    AND iat within configured acceptance window
    AND nonce accepted if required

StoreRetention(K) >= timeUntilNoVerifierCouldAcceptSameProof(K)
```

If a replay entry is deleted **earlier** than the acceptance window, an attacker can hold onto proof P1, wait for cache eviction while `iat` stays valid, and replay P1.

### 7.2. Incorrect TTL Example

```text
DPoP accepted proof age:  120 seconds (example)
Replay store TTL:          30 seconds (example)

t0   P1 accepted, jti=J1 stored until t0+30s
t45  Key J1 has disappeared
t45  Proof P1 is still fresh under the 120s policy
     -> P1 can be accepted a second time!
```

**Numbers are illustrative only.** Actual TTL depends on how the verifier bounds past/future `iat`, clock skew, nonce validity, system policy, and when entry TTL begins counting.

### 7.3. Distributed Clocks

Two RS nodes have skewed clocks:

```text
Pod A now = 12:00:00
Pod B now = 12:00:20
DPoP proof iat = 11:59:30
```

If windows/clock skew are configured differently across nodes, Pod A may accept while Pod B rejects, or vice versa. Worse, a node allowing `iat` too far into the future extends how long a proof remains replayable.

Mitigations:

- Synchronize host clocks, monitor clock drift, define max clock skew.
- Use a **trusted wall clock** for validating `iat`/`exp`; never let users control server time.
- Use **monotonic time** for in-process timeouts/budgets; do not substitute it for Unix timestamp claims.
- Size replay-store retention to cover **the full acceptance range** of all verifiers that could receive the same proof.
- Do not try to "fix" clock skew by stretching acceptance windows indefinitely.

### 7.4. Store Sizing and Throughput

A simple sizing model:

```text
EstimatedEntries ≈ AcceptedUniqueProofsPerSecond
                 × ReplayRecordRetentionSeconds

EstimatedMemory ≈ EstimatedEntries
                × (key bytes + metadata bytes + store overhead)
```

For example, each valid proof request requires one entry; doubling TTL tends to double active entries under steady traffic. Also account for:

- Burst rates, retry storms, and attacker proof floods with random `jti`s.
- Redis index/hash/bucket memory overhead.
- Replication, snapshots, and failover recovery.
- Lock contention / DB indexes / cleanup overhead.
- Number of tenants, issuers, and resource domains.

This is a **capacity-planning estimate**, not a substitute for real load testing. Many systems need per-sender/client/issuer quotas and rate limiting **before** expensive replay-store operations whenever possible.

### 7.5. Eviction Must Not Silently Break Safety Guarantees

If an in-memory cache starts LRU-evicting `jti` keys **before TTL expires**, the verifier can forget proofs still inside the replay window. When security is strict:

- Budget capacity and set early alerts.
- Use a `no-eviction`/deny-on-capacity policy for critical replay keys or use storage with appropriate guarantees.
- When the store is full, **fail closed / degrade deliberately** instead of silently letting requests through.
- Measure actual retention under load, not merely the configured TTL.

### 7.6. Should You Use Bloom Filters or Cuckoo Filters?

Probabilistic data structures can reduce memory/cost, but note their semantics:

- **False positives** can mark a brand-new proof as already used, rejecting legitimate requests.
- Depending on the structure and implementation, deletion, TTL support, and distributed consistency vary.
- If a filter is used only to answer "not seen," you must prove **zero false negatives** under your chosen failure model; state loss or mis-sharding can still create practical false negatives.

A safe usage is **filter as an optimization layer**: fast-path clearly unseen cases per model while querying the authoritative store on "maybe seen"—or using a filter under a policy that explicitly accepts its false-positive rate. **Never let a local filter replace atomic global uniqueness just to save RAM.**

## 8. Network Partitions, Crashes, Retries, and "Unknown Whether Written"

### 8.1. Three Outcomes of `ReserveOnce`

```text
FIRST_USE:
    store confirms unique reservation committed per policy

DUPLICATE:
    store confirms key was already reserved/consumed

UNKNOWN:
    timeout, connection reset, leader changed,
    failover in progress, or ambiguous write result
```

**`UNKNOWN` is not `FIRST_USE`.** A request may have written the replay key and then lost the response. If you retry the command against the same authoritative store and get `DUPLICATE`, the server must not conclude "I definitely won earlier, proceed with business" without a **bound operation/idempotency identity and transaction state check**.

### 8.2. Crash After Reservation Before Business Action

```mermaid
sequenceDiagram
    participant C as Client
    participant RS as RS Pod
    participant ST as Replay Store
    participant DB as Business DB

    C->>RS: Request with DPoP proof P1
    RS->>ST: ReserveOnce(jti=J1)
    ST-->>RS: FIRST_USE
    Note over RS: Pod crashes before writing business state
    C->>RS: Retry with P1 (incorrect)
    RS->>ST: ReserveOnce(J1)
    ST-->>RS: DUPLICATE
    RS-->>C: Reject P1 replay
    Note over C: Client needs new proof P2 + same business idempotency key
```

This is a deliberate safety trade-off:

- **Reserve before business:** prevents reusing an old proof twice, though the first request might fail and require the client to mint a fresh proof.
- **Business before reserve:** risks executing the action and crashing before writing the replay key, allowing a replay to cause a second side effect.

Therefore, **do not delete a replay reservation merely because the HTTP handler returned 500**. Use a proper retry contract and business-layer idempotency.

### 8.3. "Exactly Once" Has More Than One Meaning

Distinguish carefully:

1. **At-most-one proof acceptance:** one DPoP proof `jti` is accepted at most once within its replay domain.
2. **At-most-one token issuance:** one authorization code / refresh rotation issues a valid successor per its state machine.
3. **Exactly-once business effect:** one payment/command does not create duplicate side effects.

A distributed queue usually delivers events **at least once**, while DB unique constraints / inbox / outbox let consumers process **idempotently**. Never promise "end-to-end exactly once" merely because Kafka or a queue has a transaction flag—external HTTP calls, payment providers, emails, and separate DBs each have their own failure boundaries.

### 8.4. Fencing and Stale Leaders

When an owner shard moves, two nodes can simultaneously believe they are leader without fencing. Use a **monotonic leader epoch / fencing token** verified at the authoritative state/side-effect sink:

```text
Leader A epoch=41
Failover -> Leader B epoch=42

A tries to write with epoch=41
Authoritative store rejects stale epoch
B is allowed to write with epoch=42
```

**Leader election alone is insufficient** if an old leader can still perform side effects after losing its lease. The business DB/sink needs fencing checks when strict consistency is required.

### 8.5. Multi-Region Availability Must Be Stated Against a Failure Model

A design may guarantee at-most-once when a single pod dies, **but not** when an entire region goes offline; or survive one region failing, but not split-brain across two regions. Document in an ADR:

- Assumed failure modes (process crash, network partition, AZ loss, region isolation).
- Which keys/domains have consistency guarantees.
- Recovery time and data-loss bounds after failover.
- Which endpoints **refuse requests** when no authoritative replay decision is available.

Never claim "100% distributed anti-replay" when only the happy path has been tested.

## 9. DPoP in a Distributed RS: Valid Signatures Still Need Anti-Replay State

**DPoP (RFC 9449)** is a sender-constrained access token mechanism based on proof JWTs, commonly used at the AS token endpoint and RS. The client holds a private key and signs a fresh proof per HTTP request. The token carries or binds to the confirmation/thumbprint of that public key, e.g., `cnf.jkt`.

### 9.1. Illustrative HTTP Request

```http
POST /payments HTTP/1.1
Host: api.example.test
Authorization: DPoP <dpop-bound-access-token>
DPoP: <signed-dpop-proof>
Idempotency-Key: order-42-pay-once
Content-Type: application/json

{"orderId":"order-42","amount":250000,"currency":"VND"}
```

This is an illustrative layout. Access token, proof, and idempotency key are **three values with different roles**. Never put raw tokens in URLs/logs or use a business idempotency key as a proof `jti`.

A DPoP proof payload may contain:

```json
{
  "jti": "proof-5d83f98e",
  "htm": "POST",
  "htu": "https://api.example.test/payments",
  "iat": 1893456000,
  "ath": "<base64url-sha256-access-token>",
  "nonce": "<server-nonce-if-requested>"
}
```

This is not a real signed token. When a request brings an access token to the RS, verify `ath` equals the SHA-256 of the token per RFC 9449. `htu` matches the target HTTP URI per DPoP rules and **does not automatically bind the request body or query**; payments must enforce separate transaction-level checks.

### 9.2. Non-Negotiable Checks

| Check | Purpose |
| --- | --- |
| JOSE `typ=dpop+jwt`, allowed asymmetric algorithm, proof signature | Accept only valid proofs of the proper type |
| Public JWK and access-token confirmation `cnf.jkt` | Reject keys fabricated by an attacker for a stolen token |
| `htm` and `htu` | Bind proof to the intended target method/URI |
| `iat` and `nonce` if required | Limit lifetime/pre-computation, block old proofs |
| `ath` at RS | Bind proof to the exact access token presented |
| `jti` uniqueness at verifier | Detect replay of the same proof |
| Access token `iss`, `aud`, `typ`/profile, `exp`, `scope` | Verify issuer, target RS, lifetime, and granted permissions |
| Owner/tenant/object policy | Token/proof holder must still be authorized for the resource |

For opaque tokens, the RS can obtain confirmation metadata via trusted introspection. A DPoP proof **does not replace** verifying that the token is active per policy, audience/scope, or revocation state.

### 9.3. DPoP Nonce: Shrinks Proof Lifetime Without Automatically Making It One-Time

A server can require a DPoP nonce so clients cannot pre-mint batches of proofs with arbitrary `iat`s. However:

- An active nonce can be used by multiple proofs during its validity window if designed that way.
- If the server skips checking `jti`, **the same proof can still be resent** while the nonce remains valid.
- If nonces are designed as **single-use**, consuming a nonce requires **atomic shared state**—the exact same problem as replay keys.
- A client-supplied nonce is not server attestation.

**Nonces or timestamps only bound the attack window; uniqueness within that window still requires an RFC/profile-compliant mechanism.**

### 9.4. URIs Behind a Reverse Proxy Must Be Trusted

```text
Public request:
    https://api.example.test/payments

Backend request:
    http://payments-pod:8080/payments
```

The verifier needs **the real external URI that the client signed**, not an `htu` constructed from `X-Forwarded-Host` spoofable by Internet callers. The gateway must strip/overwrite untrusted forwarded headers and pass trusted context to the RS. If the RS checks at the gateway and the backend trusts a verified principal, isolate internal routes so attackers cannot bypass the gateway or forge headers.

### 9.5. mTLS-Bound Tokens Solve a Different Problem

Under **RFC 8705**, the AS can issue an access token bound to a TLS client certificate, e.g., `cnf.x5t#S256`. The RS or trusted gateway verifies the actual certificate during the mTLS handshake and matches the token binding.

**Pros:** a copied token string alone cannot be replayed without the certificate's private key. **Cons:** mitigates token *string theft*, **does not stop a legitimate client from sending the same transaction twice**; if the certificate key is also compromised, an attacker can still make requests.

DPoP `jti` prevents replaying **the same proof**; mTLS proves certificate possession at the connection layer. Both still require authorization and business idempotency.

## 10. Java Pseudocode: Distributed RS Verifier Without Fail-Open

The APIs below are **responsibility-illustrating pseudocode**, not ready-made Spring Security classes. Production requires battle-tested OAuth/JOSE/DPoP libraries, accurate HTTP request normalization, trusted issuer/JWKS metadata, and framework-native exception handling.

### 10.1. Replay Store Outcome Must Be Three-State

```java
enum ReservationOutcome {
    FIRST_USE,
    DUPLICATE,
    UNAVAILABLE
}

interface DistributedReplayStore {
    ReservationOutcome reserveOnce(
        ReplayNamespace namespace,
        KeyedFingerprint key,
        Instant notBeforeSafeToDelete,
        Deadline deadline
    );
}
```

There is no `ALLOW_BY_DEFAULT`. `UNAVAILABLE` means **uniqueness has not been reliably established**, never `FIRST_USE`.

### 10.2. Per-Request DPoP Verifier

```java
VerifiedPrincipal verifyDpopApiRequest(
    HttpRequest request,
    TrustedRouteContext trustedContext,
    Deadline deadline
) {
    // Trusted context is determined by router/issuer registration.
    String rawAccessToken =
        request.requireAuthorizationScheme("DPoP");

    // JWT: verify signature/issuer/audience/typ/exp/claims.
    // Opaque: introspection active + sufficient metadata for RS policy.
    VerifiedAccessToken token = accessTokenVerifier.verify(
        rawAccessToken,
        trustedContext.expectedIssuer(),
        trustedContext.requiredAudience()
    );
    token.requireDpopBound();

    String rawProof = request.requireSingleHeader("DPoP");
    SignedJwt proof = strictJose.parseSignedJwt(rawProof);
    dpopProfile.requireAllowedTypeAndAlgorithm(proof.header());

    PublicJwk publicKey = dpopProfile.requirePublicJwk(
        proof.header()
    );
    signatureVerifier.requireValid(proof, publicKey);

    String proofJkt = jwkThumbprint.sha256Base64Url(publicKey);
    crypto.requireConstantTimeEqual(
        proofJkt, token.confirmationJwkThumbprint()
    );

    DpopClaims c = dpopClaims.parseStrictly(proof.claims());
    dpopClaims.requireMethod(c, request.method());
    dpopClaims.requireUri(
        c, trustedContext.externallyVisibleTargetWithoutQueryAndFragment()
    );
    dpopClaims.requireProofIssuedAtWithinPolicy(
        c, clock.instant(), trustedContext.acceptanceWindow()
    );
    dpopClaims.requireServerNonceIfConfigured(
        c, trustedContext.noncePolicy()
    );
    dpopClaims.requireAccessTokenHash(
        c, crypto.sha256Base64UrlAscii(rawAccessToken)
    );

    KeyedFingerprint replayKey = replayKeyService.fingerprint(
        trustedContext.replayNamespace(),
        trustedContext.expectedIssuer(),
        proofJkt,
        c.jti()
    );

    // Reservation must be atomic at the authoritative store.
    ReservationOutcome outcome = replayStore.reserveOnce(
        trustedContext.replayNamespace(),
        replayKey,
        replayWindow.retentionDeadline(c, trustedContext),
        deadline
    );

    switch (outcome) {
        case FIRST_USE:
            break;
        case DUPLICATE:
            throw invalidDpopProof("proof_replay_detected");
        case UNAVAILABLE:
            throw dependencyUnavailable("replay_state_unavailable");
    }

    // Proof being first-use does not replace permission checks.
    tokenPolicy.requireScope(token, request.requiredScope());
    senderPolicy.requireTokenActiveAccordingToPolicy(token);
    return VerifiedPrincipal.from(token);
}
```

**Important:**

1. `replayWindow.retentionDeadline` must cover **the full interval during which a verifier could accept the proof**, including clock tolerance; never accept arbitrary client-supplied TTLs.
2. The replay store might **have written the key yet returned a timeout**. The server must not assume `FIRST_USE`; return `UNAVAILABLE`/fail closed.
3. A reserved proof may still be rejected at later scope/authorization checks; **do not clear the reservation** to let the proof be reused.
4. You may optimize order to check scope/token before reserving, provided no side effect occurs and each proof is still consumed per policy.
5. Never accept attacker-supplied `jku`/`x5u`/issuer URLs to fetch keys or perform introspection against arbitrary hosts.
6. **Do not log** raw access tokens, DPoP proofs, or public JWK fingerprints as public tracking IDs without a privacy policy.

### 10.3. Business Backend Still Needs Idempotency

```java
PaymentResult createPayment(
    VerifiedPrincipal principal,
    PaymentCommand command,
    String idempotencyKey
) {
    resourcePolicy.requireUserCanPay(
        principal.subject(), principal.tenant(), command.orderId()
    );

    // Business dedup key is not the DPoP proof jti.
    PaymentKey key = PaymentKey.of(
        principal.subject(),
        principal.tenant(),
        "create-payment",
        idempotencyKey
    );

    return paymentTx.executeIdempotently(
        key,
        fingerprintCanonicalPayload(command),
        () -> paymentLedger.createExactlyOnceWithinItsTransaction(command)
    );
}
```

If an external payment provider offers only an at-least-once HTTP API, **business `exactly once` must be understood in terms of idempotency keys/transaction state across the whole system**, not merely assuming a local ledger unique constraint suffices.

### 10.4. Fail-Closed Interface and API Response

When the replay store is unavailable, return an appropriate dependency error such as `503 Service Unavailable` **with no business side effect**. When the proof genuinely duplicates, reject per the endpoint's DPoP/Bearer error semantics. **Never return the full `jti`, key, or internal state** to callers to avoid leaking correlation metadata.

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 2

{
  "type": "https://api.example.test/problems/authorization-dependency",
  "title": "Security verification temporarily unavailable",
  "status": 503
}
```

`Retry-After: 2` is an example, not a standard value. Clients should retry **with a fresh proof**, **keeping the same business idempotency key**, using backoff and attempt caps.

## 11. Refresh Token Rotation Across Multiple AS Pods

**Refresh token rotation** is a more durable state problem than the DPoP replay window. The AS issues `R2` while consuming `R1`; if `R1` is re-presented, the AS detects reuse and may revoke the entire token family per policy.

### 11.1. Never Let Each AS Instance Hold Its Own Token Family State

```mermaid
sequenceDiagram
    participant C as Client
    participant A as AS Pod A
    participant B as AS Pod B
    participant DB as Shared Grant DB

    C->>A: refresh R1
    C->>B: refresh R1 (another request)
    par Pod A
        A->>DB: Lock family + CAS R1 ACTIVE->CONSUMED
        DB-->>A: 1 row updated
        A->>DB: Persist successor R2 in transaction
    and Pod B
        B->>DB: Lock family + CAS R1 ACTIVE->CONSUMED
        DB-->>B: R1 already CONSUMED / no update
    end
    A-->>C: R2 + access token
    B-->>C: invalid_grant / reuse policy
```

If A and B read from two independent eventually consistent grant DBs, both can issue successors. **An AS cluster must have a sufficiently consistent authority for a token family**, or refuse refreshes when authority is lost.

### 11.2. State Machine

```mermaid
stateDiagram-v2
    [*] --> Active: Issue R1
    Active --> Consumed: Successfully exchange R1, issue R2
    Active --> Expired: Expired
    Active --> Revoked: Admin/user revoke
    Consumed --> ReuseDetected: R1 appears again
    ReuseDetected --> FamilyRevoked: Policy revokes family
    FamilyRevoked --> [*]
    Expired --> [*]
    Revoked --> [*]
```

**There is no way from a single reuse request to be sure which requester is the attacker.** Re-presenting R1 can stem from an attacker, a client retrying after timeout, or two workers racing on refresh. The AS response must follow security policy; never let UX convenience allow infinite reuse of R1.

### 11.3. Java Pseudocode: Transaction and Reuse Decision

```java
RefreshOutcome refreshWithRotation(
    String rawRefreshToken,
    AuthenticatedClient client,
    SenderProof optionalSenderProof
) {
    String tokenHash = secureTokenLookup.hash(rawRefreshToken);

    RefreshDecision decision = db.serializableTransaction(() -> {
        RefreshTokenRow current =
            refreshTokens.findForUpdate(tokenHash).orElse(null);
        if (current == null) return RefreshDecision.invalid();

        RefreshFamily family =
            refreshFamilies.findForUpdate(current.familyId());

        clientBinding.requireMatchingClient(client, current, family);
        senderBinding.requireProofIfConfigured(
            optionalSenderProof, current, family
        );
        grantPolicy.requireNotRevokedAndNotExpired(family);

        if (current.status() == CONSUMED) {
            family.markCompromisedAndRevokeAccordingToPolicy();
            auditOutbox.appendReuseEvent(family.id(), current.tokenId());
            // Return a decision instead of throwing in the transaction;
            // keep security state updates committed before invalid_grant.
            return RefreshDecision.reuseDetected();
        }
        if (current.status() != ACTIVE) {
            return RefreshDecision.invalid();
        }

        current.markConsumed();
        RefreshValue r2 = secureTokens.randomRefreshToken();
        refreshTokens.insertSuccessor(
            family.id(), current.generation() + 1,
            secureTokenLookup.hash(r2)
        );
        AccessTokenValue access =
            accessTokenIssuer.issueWithinGrant(family, client);
        return RefreshDecision.issued(access, r2);
    });

    if (!decision.issued()) throw invalidGrant();
    return decision.tokenResponse();
}
```

This is **pseudocode** and cannot be copied verbatim to build a secure OAuth AS. A real system needs:

- Client authentication for confidential clients; public client IDs are not secrets.
- Sender/client/grant/subject binding and scope checks; never escalate scopes on refresh.
- Absolute/idle expiry, revocation, reuse detection, and token family lineage.
- Token hash/HMAC lookup and encryption/storage that never expose refresh tokens.
- Proper transaction commit handling; never **throw an exception that rolls back the revocation state updates**.
- Clear failure semantics between token responses and transaction durability; never promise exactly-once HTTP response delivery.
- If the refresh token family was just revoked in another transaction, the R2 issuance transaction must never read a stale snapshot and resurrect the grant.

### 11.4. Trade-Off Between Client Single-Flight and Strict AS Rotation

With a multi-pod BFF, **the client must also serialize refreshes** for a token family:

```text
RP Pod A sees access token expiring -> refresh R1
RP Pod B sees access token expiring -> refresh R1
```

If the AS enforces strict single-use, one request will fail/trigger reuse. **The best solution** is single-flight refresh over shared session state, reliable locks/leases, and **CAS before storing the successor token**. Never "fix" this by widening the AS reuse window indefinitely.

If an AS provides a grace/idempotent-retry window under a provider-specific policy, clients may use it per contract; that is not a default guarantee of RFC 6749/9700.

### 11.5. Logout and Refresh Race

```text
t0  Refresh R1 starts
t1  User logs out -> session/grant revoked
t2  Response R2 returns to BFF
```

The BFF must check the session version/epoch **after receiving the response, before storing R2**; the AS must check grant state at issuance time. Never let a late-arriving refresh response recreate a logged-out session or resurrect a refresh family.

## 12. Authorization Code, OIDC Nonce, and One-Time Callbacks in Multi-Pod Clients

### 12.1. Authorization Code Consumed by the AS

An Authorization Code Flow code K must:

- Have a short TTL and single use.
- Bind `client_id`, `redirect_uri`, and PKCE `code_challenge`.
- Be exchanged at the token endpoint with the matching `code_verifier`, plus client authentication when applicable.
- Track single-use state so two successful token responses cannot be issued from the same K.

In an AS cluster, K's consumed status must be **shared and atomic**. If only Pod A knows K was used, an attacker can try K at Pod B. A transactional/conditional DB consume on K fits far better than a local cache.

### 12.2. OIDC `state` and `nonce` Serve Different Correlations

`state` binds the authorization response to the browser/RP transaction, mitigating login CSRF and mix-up. `nonce` binds the ID token to the Authentication Request when sent; the RP must compare the `nonce` in the verified ID token with the transaction.

In a multi-pod RP:

- The transaction store must be shared or use a sufficiently secure self-contained state mechanism.
- `state`/`nonce`/PKCE verifier must have TTLs, one-time consumption, and session binding.
- Callbacks hitting Pod B after starting on Pod A must still validate properly.
- Never read an old ID token from the browser and "re-accept" it just because its signature is valid.
- Never confuse OIDC `nonce` with DPoP nonce; they belong to different protocols, roles, and trust boundaries.

### 12.3. Callback Timeout After Consumption

If the RP consumes `state`/the authorization transaction, calls the AS token endpoint, and hits a timeout, retrying the exact callback may be rejected by the RP itself (`state` already used), while code K may already be consumed at the AS. This is **anti-replay-first behavior**, not proof of a broken client implementation. Provide a clean restart-authorization flow or explicit recovery contract rather than reviving an old callback as active.

### 12.4. Device Authorization Grant Is Not One-Time at Every Step

Under **RFC 8628**, clients **poll repeatedly using `device_code` while authorization is pending**, respecting `interval` and `slow_down`. Marking the device code consumed on the first poll breaks the flow. However, **once tokens have been issued successfully**, the same device code must not mint additional tokens against policy.

**Each credential has its own state machine.** Do not apply the "one-time DPoP proof `jti`" rule blindly to pending `device_code`s, bearer access tokens, or session cookies.

## 13. Differences Between Replay Protection, Token Revocation, and Business Idempotency

These three requirements often appear in the same API yet answer different questions:

| Layer | Question | State/operation | Risk if confused |
| --- | --- | --- | --- |
| **Replay protection** | Has this one-time proof/code/token already been used? | Atomic `ReserveOnce`/consume | Two requests both treated as first-use |
| **Token validation/revocation** | Is the credential currently active and valid for RS/issuer/scope? | JWT verify / introspection / denylist / grant state | Accepting revoked or wrong-audience tokens |
| **Business idempotency** | Has this payment intent/business command already committed? | Unique idempotency key + transaction ledger | Double-charging / double-ordering |

An active access token **does not prove a DPoP proof is unused**. A fresh DPoP proof **does not prove a payment was not already created**. A valid idempotency key **does not authenticate the caller**.

### 13.1. Business Layer Needs Its Own Unique Key

```http
POST /payments HTTP/1.1
Host: api.example.test
Authorization: DPoP <bound-access-token>
DPoP: <new-dpop-proof-P2>
Idempotency-Key: pay-order-42-attempt-1
Content-Type: application/json

{"orderId":"order-42","amount":250000,"currency":"VND"}
```

Valid client retry after HTTP timeout:

```text
Access token T:      may remain the same
DPoP proof:          must mint new P3, new jti
Payment intent/key:  keep "pay-order-42-attempt-1"
Business payload:    keep semantically identical
```

The RS still validates token/proof/owner/tenant/amount on every request. The business service uses a key such as:

```text
BusinessKey = (
    authenticatedSubjectOrServicePrincipal,
    tenantId,
    operationType,
    idempotencyKey
)
```

and stores a **payload fingerprint** to catch the same key reused with a different body/amount/recipient. A client-chosen key not scoped to subject/tenant can cause collisions/IDOR or let user A read user B's response.

### 13.2. Atomic Transaction with the Ledger

```sql
CREATE TABLE payment_intent (
    payment_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    payload_digest BYTEA NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    UNIQUE (tenant_id, actor_id, idempotency_key)
);
```

**Verify permissions before letting a user read the response of an existing idempotency key.** Using a unique constraint in the same transaction ensures the system creates at most one payment intent for the key, while an external payment provider still needs **provider idempotency tokens or outbox/reconciliation**.

### 13.3. Inbox/Outbox Pattern for Replayed Events

An event consumer may receive the same `event_id` multiple times from a queue. To avoid duplicate processing:

1. Transactionally read/insert `event_id` into a durable inbox under a unique key.
2. Apply business state changes in the same transaction when possible.
3. Write the outbox event/side-effect intent in the same transaction.
4. Worker dispatches to downstream with a stable idempotency key, receives ACK, and marks delivered.
5. Retries are normal; downstream consumers must also deduplicate under at-least-once delivery.

```mermaid
sequenceDiagram
    participant Q as Event Queue
    participant C as Consumer
    participant DB as Business DB + Inbox/Outbox
    participant D as Downstream Provider

    Q->>C: Event E1
    C->>DB: Transaction: INSERT inbox(E1) + update state + outbox
    DB-->>C: Committed
    C-->>Q: ACK
    Q->>C: E1 again via retry/duplicate
    C->>DB: INSERT inbox(E1)
    DB-->>C: Unique conflict/already processed
    C-->>Q: ACK idempotently
    DB->>D: Outbox delivery with stable idempotency key
    D-->>DB: ACK / safe retry
```

**Never label an at-least-once queue as "exactly-once processing" if downstream side effects can still happen twice.** Exactly-once business outcomes must be designed and tested across all necessary boundaries.

## 14. Choosing Fail-Closed Policy, Degraded Mode, and Availability

### 14.1. Default: Fail Closed at Security Decision Points

For an API requiring DPoP proof uniqueness, when the authoritative replay store is unavailable, the verifier **cannot establish that this proof is first-seen**. Safe rule:

```text
ReplayStoreOutcome = UNAVAILABLE
    -> Do not execute protected endpoint
    -> Return dependency error/503 per API contract
    -> Alert, throttle/backoff, do not write fake "seen" state
```

**Never catch an exception and return `true`.** Failing open turns a replay-store outage into an open window for attackers to replay proofs.

### 14.2. Does Every Request Have to Stop?

**No.** Classify workloads:

| Workload type | Required replay guarantee | Behavior without store/quorum |
| --- | --- | --- |
| Public status/docs requiring no token | No token proof applied | Continue serving public parts independently |
| Reading public data | No private authorization required | Can continue without protected sessions |
| Reading personal profile | Needs token/sender validation and fresh policy | Fail closed by default; cached evidence only if trusted per design |
| Editing profile | Must protect resources and block dangerous duplicates | Fail closed or queue uncommitted commands per contract |
| Payments/refunds | One-time/transaction authorization and idempotency | Fail closed; create no side effects |
| Granting roles / admin / rotating keys | Safety takes priority | Fail closed; require authoritative authorization |
| Analytics events with no financial side effect | Deduplication may be eventual if business accepts it | Can quarantine/reconcile; do not call it strict anti-replay |

**Never use the HTTP method as the sole gauge.** A `GET` downloading sensitive medical/financial records can be more dangerous than a `POST` changing a UI preference.

### 14.3. Degraded Mode Should **Reduce Functionality**, Not "Skip Authentication"

For example, a dashboard with public and private sections:

- When the replay verifier/AS is unreachable, the server may serve the **public** parts unrelated to tokens.
- Never serve private data from another user's cache or accept unverified bearer tokens.
- Business-state mutations must be blocked/queued per contract.
- Service status must be reported clearly as **authorization dependency degraded**, not falsely as `invalid_token`.

### 14.4. "Availability-First" Exceptions Require Explicit Risk Sign-Off

A product might accept processing low-sensitivity analytics events with **eventual deduplication** during a partition and run reconciliation later to drop duplicates. That is a **business decision** accepting duplicates, not proof of complete replay protection.

If granting an exception for a private API path requiring replay protection, require explicit approval from the security risk owner covering:

- Which request types are permitted in degraded mode and which privileges are stripped?
- Which security proofs must still be verified in full?
- Maximum duration, request count, and acceptable loss threshold?
- Post-incident detection, rollback, and compensation mechanisms?
- Automatic fallback to fail-closed once limits are exceeded?

**Never cite "low risk" as a blanket excuse to accept unverified tokens.** Relaxing one-time guarantees is permissible only when explicit policy allows it and it does not conflict with the endpoint's protocol/security requirements.

### 14.5. Incident Decision Table

| State | What is known from store/AS? | May protected action proceed? |
| --- | --- | --- |
| `FIRST_USE` after trusted commit | Fresh proof per replay policy | Only after all token/sender/authorization/business checks pass |
| Verified `DUPLICATE` | Proof/one-time token already used | Do not process again |
| `UNAVAILABLE` | Unknown whether key was written | **No** for strict one-time APIs |
| `ACTIVE` from token introspection | Token active per AS/metadata | Insufficient alone: DPoP proof and resource auth are separate |
| `INACTIVE` | AS confirms token is inactive | Reject |
| `JWT local valid` | Signature/claims valid, revocation state uncertain | Only per accepted offline policy; does not prove proof is one-time |

## 15. Latency Budgets, Circuit Breakers, and Protecting the Replay Store from DoS

### 15.1. Illustrative Latency Budget

An API with a 500 ms deadline might allocate its budget as follows:

```text
API overall request deadline:          500 ms
JWT/DPoP signature+claims validation:  15 ms  (example)
Replay store reservation budget:       80 ms  (example)
Business DB/transaction budget:       300 ms  (example)
Serialization/transport reserve:      105 ms  (example)
```

**These numbers are illustrative only**, not RFC values or universal SLO recommendations. Measure p50/p95/p99 histograms, cross-region latencies, retry costs, and clock skew.

**The overall deadline always overrides retries.** If the replay store times out after 70 ms, do not automatically fire three 80 ms retries and blow past 500 ms. Timeouts must cover connection pools, DNS/connect/TLS/reads, and the whole operation.

### 15.2. Never Blindly Retry an Ambiguous Atomic Reservation

If `ReserveOnce(J1)` times out, the first attempt may have written the key. A retry could return `DUPLICATE`; do not interpret `DUPLICATE` as "the first attempt must have been mine, continue" when another worker or attacker might have sent a request.

To recover safely, you need an independent **durable operation identity/transaction state** with verifiable binding; in many simpler designs, the RS returns `UNAVAILABLE` and the client sends **a fresh proof with the old business idempotency key**.

### 15.3. Circuit Breakers for Security Dependencies

When the replay store or introspection endpoint experiences an outage:

- An OPEN circuit breaker prevents unbounded request queuing/flooding.
- Responses fail faster, yet must **fail closed** for protected actions.
- Half-open probes must be bounded and jittered to avoid thundering herds on recovery.
- **Never** treat `DUPLICATE` or `active=false` as infrastructure failures that trip the circuit breaker: attackers could send junk tokens/proofs to trigger a denial-of-service.

### 15.4. Bulkheads and Quotas

Bound:

- In-flight replay-store calls.
- Connection-pool acquisition timeouts.
- Queue depth and pending futures.
- Proof parser/body size, JOSE header size, and allowed algorithms.
- Rates per client/sender/tenant and untrusted sources per policy.
- Number of retained replay entries per time window.

Do not let attackers mint millions of proofs with random `jti`s just to fill Redis and trigger eviction of valid keys. At the gateway, cheap checks (token format, content length, rate limits) should run before expensive crypto/store lookups, **but** never equate surviving early checks with sufficient proof to allow access.

### 15.5. Auth Dependencies Must Not Be Unmanaged Single Points of Failure

A store with a leader primary can still be designed for HA, replicated durability, and backups, yet **failover policy matters more than replica count**:

1. When the primary dies, is ACKed replay state recovered?
2. Could a newly promoted replica be stale?
3. Can two leaders accept writes during a network split?
4. Can a region/endpoint be fenced off to preserve safety?
5. Do pods pick up new configs / leader epochs consistently enough?

**True HA** preserves security semantics across assumed failures, not merely keeping a TCP port open.

## 16. Three Real-World Trade-Off Case Studies

### 16.1. Case A: Active-Active Dual-Region DPoP

Architecture:

```text
Client:         finance-web
AS:             https://login.example.test
RS:             payments-api
Regions:        asia-east, eu-west
Access token:   DPoP-bound, audience payments-api
Replay key:     (issuer, jkt, proof jti) within RS verifier domain
```

**Initial design:** each region runs a local Redis, replicating asynchronously every few seconds. The legitimate client sends proof P1 to Asia; an attacker with a copy of P1 sends it simultaneously to Europe. Both regions read "J1 not in local cache" and both allow the request.

**Mistake:** assuming "active-active + Redis replication = globally one-time." Synchronization arriving **after** the decision cannot undo two already-executed actions.

**Fixed design:** route authoritative replay decisions by sender shard or use a quorum/consensus store with fitting semantics; regions unable to reach the authority **refuse protected POSTs**. Meanwhile, the payment ledger enforces unique idempotency keys/transaction intents as a second layer.

**Trade-off:** cross-region requests see higher latency; when the authority is unavailable, availability for protected payments drops. In exchange, one proof P1 cannot be accepted in both regions under the committed failure model.

### 16.2. Case B: Refresh Token Family Across an AS Cluster

```text
AS Pods A and B both serve /token
BFF client holds refresh R1
Requests R1 #1 and #2 arrive together because two workers refresh independently
```

If each AS pod reads R1 state from a lagging replica:

```text
A sees R1=ACTIVE -> issues R2
B sees R1=ACTIVE -> issues R3
```

Two coexisting successors are a severe atomicity bug. **Fix:** route families to a consistent authority, lock/CAS/transactionally consume + issue, and enforce client single-flight refresh. When the AS sees an already-consumed R1 again, handle reuse/risk per policy.

**Trade-off:** DB locks/contention and false-positive reuse if clients retry after lost responses; you need retry guidance, session recovery, and monitoring. **Never abandon rotation just to avoid making users re-authenticate** if refresh-token theft risk is significant.

### 16.3. Case C: Payment Retry After DPoP `jti` Consumption

```text
t0 Client sends P1, jti=J1, payment key=K1
t1 RS reserves J1 -> FIRST_USE
t2 Business DB finishes, but network response is lost
t3 Client does not know whether payment was created
```

**Proper client retry:** mint a new proof P2 (`jti=J2`), keep business key K1 and the same payload/identity. The RS verifies the token/proof P2 and queries the business idempotency ledger: K1 already has a result, returning the cached result or in-progress status per contract.

**Wrong client retry:** resending P1 because "the HTTP payload is identical"; the RS must treat that as proof replay and reject it. **Wrong server retry handling:** deleting J1 from the replay store on HTTP 500, letting an attacker replay the copied P1 within the replay window.

**Trade-off:** clients must understand two identity domains (proof vs. business operation). This complexity is the cost of simultaneously stopping proof replays and supporting safe business retries.

## 17. Fault-Injection Testing: Attack the Exact Failure Model

A trivial test verifying `reserveOnce(J1)` returns `true` first and `false` second **does not prove distributed anti-replay**. You must test concurrency, crashes, network partitions, evictions, clock drift, and business retries.

### 17.1. Protocol and Token Test Matrix

| Test case | Scenario | Expected outcome |
| --- | --- | --- |
| Access token across multiple GETs | Legitimate client uses same bearer T twice | Both allowed; do not make access token `jti` one-time |
| Invalid JWT signature | Tampered payload | RS rejects |
| Wrong JWT issuer | Token from AS-B sent to RS trusting AS-A | RS rejects |
| Wrong JWT audience | `orders-api` token sent to `payments-api` | RS rejects |
| Expired JWT `exp` | Clock past expiry | RS rejects, even if key remains in replay cache |
| Valid JWT missing scope | `payments:read` calls `payments:create` | RS rejects |
| Valid scope but wrong tenant | User A token calls tenant B object | Business authorization rejects |
| Inactive opaque token | AS returns `active=false` | RS rejects |
| Opaque introspection timeout | AS unresponsive | Fail closed or valid cached policy evidence, never accept-all |
| ID token used as API access token | `aud=client_id` presented to RS | Token type/audience validation rejects |
| Valid DPoP proof | Valid signature/binding/method/URI/hash/iat/jti | `FIRST_USE`, then check business auth |
| Invalid DPoP signature | Tampered JWT bytes | Reject |
| Wrong DPoP sender key | Token `cnf.jkt=K1`, proof signed with K2 | Reject even if K2 signature is valid |
| Wrong DPoP `htm` | GET proof sent on POST | Reject |
| Wrong DPoP `htu` | Proof for a different endpoint | Reject |
| Wrong DPoP `ath` | Proof for token T1 sent with T2 | Reject |
| Stale DPoP `iat` | Outside acceptance window | Reject |
| Missing DPoP nonce | Server requires nonce | Challenge/reject per profile |
| Wrong DPoP nonce | Proof uses unaccepted nonce | Reject |
| Duplicate DPoP `jti` | Same proof P1 sent twice | Only first-use may proceed |
| Same DPoP access-token `jti` across requests | Valid token T with separate P1/P2 | Do not treat access token T as one-time |
| DPoP trusted external URI | Gateway TLS termination | Verifier uses trusted public URI, ignores forged headers |
| mTLS token cert mismatch | Only token stolen, no cert private key | RS rejects |
| Forged gateway cert header | Client sends `X-Client-Cert` | Backend does not treat as mTLS proof |
| First refresh with R1 | R1 ACTIVE, valid client/binding | Consume R1, issue R2 once |
| Reused refresh with R1 | R1 CONSUMED | Reuse policy, issue no new successor |
| Refresh R1 from wrong client | Credential belongs to client A, caller B | AS rejects |
| Refresh scope escalation | R1 grant only allows read, requests write | Do not expand grant |
| Authorization code K used twice | Already-consumed code | Token endpoint rejects `invalid_grant` |
| Wrong authorization code PKCE | Verifier does not match challenge | AS rejects |
| Wrong OIDC callback `state` | Flow started in another session | RP rejects |
| Wrong OIDC ID token `nonce` | Old ID token injected into new flow | RP rejects when nonce is required |
| Pending device code | Valid polling per RFC 8628 | Allow polling to continue, do not consume prematurely |
| Device code after success | Polling again after tokens issued | Issue no extra tokens against policy |

### 17.2. Consistency and Race Test Matrix

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| Two threads on one pod | Same `jti=J1` concurrently | Only one `FIRST_USE`, atomic |
| Two pods sharing Redis primary | Same J1 | Only one `SET NX` succeeds |
| `contains` then `put` | Inject scheduling delay between steps | Test catches race; disallow implementation |
| Two regions with eventual replication | Same J1 sent concurrently | Proves double-accept can occur; do not claim "globally protected" |
| Network partition losing quorum | RS cannot reserve | `UNAVAILABLE`/fail closed for strict protected APIs |
| Redis primary crash after ACK | Replica missing J1 | Fault test exposes post-failover replay risk |
| Redis timeout after write | Client misses ACK | Never treat timeout as first-use |
| Leader failover with two owners | Old and new regions both active | Fencing/epoch blocks stale owner |
| Node restart | Replay key still within window | Durable/shared store does not forget |
| Pod autoscale | Replay proof hits new pod | Key namespace does not depend on pod ID |
| Store premature eviction | J1 evicted before `iat` window expires | Test catches replay bug; fail closed on overload |
| Replay key TTL too short | J1 expires while proof still valid | Must not re-accept P1 |
| Clock drift across pods | One pod skewed 20 seconds | Acceptance window and TTL consistent per policy |
| `jti` collision across senders | Same JTI text, different JWKs | Properly scoped key, no false positives |
| Key includes request ID | Same proof across two requests with different IDs | Test catches dedup false negative |
| Replay store connection pool full | High concurrency | Bounded wait/unavailable, never bypass |
| Circuit breaker OPEN | Store outage | Protected requests fail closed fast |
| Circuit tripped by duplicate flood | Attacker spams P1 | Do not count duplicates as dependency errors |
| Per-sender/tenant quota | Flood of random `jti`s | Does not exhaust shared store |
| Encryption/HMAC key rotation | Store holds un-expired replay keys | Does not forget keys before replay window ends |
| Namespace config drift between pods | Pods A/B on different versions | Test detects cross-version duplicate acceptance |
| Shared replay store cross-tenant misuse | Cross-tenant request | No key reuse/squatting across trust domains |

### 17.3. Business and Recovery Test Matrix

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| P1 reserved, handler crashes | J1 already recorded | Resending P1 rejected; client uses fresh proof |
| P1 reserved then DB rollback | No payment created | Do not delete J1 to allow P1 replay |
| Payment retry with fresh proof P2 | Preserves idempotency K1 | Returns K1 result, no double-charge |
| Old payment key with different payload | Same K1, altered amount | Reject conflict, never return another user's response |
| Same payment key across tenants | K1 reused in another tenant | Tenant-isolated key namespace, proper authorization |
| Payment provider timeout after receipt | Unknown business state | Reconciliation/provider idempotency, no blind creation |
| Queue delivers E1 twice | At-least-once delivery | Idempotent inbox/outbox |
| Crash after business commit before queue ACK | E1 redelivered | No repeated side effect |
| Two AS pods refreshing R1 | Two concurrent refresh requests | Only one valid successor |
| AS revokes family on reuse but tx rolls back | Exception thrown too early | Test catches bug; commit revocation/outbox before failing |
| Client refresh response arrives after logout | Session version revoked | Do not store R2 into active session |
| Redis/DNS/TLS outage | Authentication dependency unavailable | Never fall back to HTTP/another host or accept-all |
| Health probes during AS outage | RS still serves public routes | Avoid cluster-wide crash-loop from dependency failures |
| Metrics privacy | Debug/traces enabled | No raw access/refresh tokens, private keys, or proofs logged |

### 17.4. How to Run Meaningful Tests

**Unit tests** should use fake clocks, deterministic concurrency schedulers, fake stores with atomic semantics, and step-level fault injection. **Integration tests** need:

- Multiple pods truly running in parallel, not sequential calls.
- Real AS test signers/JOSE verifiers; verify JWT keys/algorithms/token types.
- Production-like Redis primary/replica failover or SQL leader failover.
- Network faults: packet delay/loss, post-write TCP resets, DNS/TLS timeouts, cross-region partitions.
- Process kills **after reservation and before business commit**, and after commit before the HTTP response.
- Measuring **zero double-accepts** within promised guarantee boundaries, not merely average error rates.
- Measuring **false positives** from drift/eviction/collisions and their impact on legitimate users.

Not every unit test needs all of these scenarios; however, before claiming strict replay protection in production, prove the system withstands the failure modes in its threat model.

## 18. Observability, Alerting, and Operational Costs

### 18.1. Essential Metrics

| Metric | Meaning | Alerting |
| --- | --- | --- |
| `proof_replay_reserve_total{result}` | FIRST_USE/DUPLICATE/UNAVAILABLE | Duplicate spike, unavailable > SLO |
| `proof_replay_store_latency_seconds` | Reservation p50/p95/p99 | Store slowness, cross-region path |
| `proof_replay_store_pool_wait_seconds` | Waiting for connection slot | Saturation/bulkhead pressure |
| `proof_replay_cache_entry_count` | Key count per shard/namespace | Abnormal capacity growth |
| `proof_replay_evicted_before_expiry_total` | Keys evicted early | **Security incident** if strict window |
| `proof_replay_clock_skew_rejection_total` | Proofs rejected for `iat`/nonce | Device/network drift or abuse |
| `proof_replay_failover_recovery_lag_seconds` | Post-failover state recovery | Risk of lost replay history |
| `proof_replay_partition_unavailable_total` | Requests rejected lacking quorum | Availability vs. safety impact |
| `refresh_token_reuse_detected_total` | Consumed token reappeared | Compromise or client race |
| `authorization_code_reuse_total` | Code reused | Code theft, duplicate callback, network ambiguity |
| `idempotency_conflict_total` | Same key with differing payload | Bug/abuse |
| `business_duplicate_side_effect_total` | Unintended duplicate transaction | High-priority investigation |
| `token_revoke_propagation_lag_seconds` | Time from revocation to RS denial | Freshness SLA miss |

**Do not log** raw bearer tokens, refresh tokens, DPoP proofs/private keys, client secrets, or full authorization headers. For correlation, use request trace IDs and keyed fingerprints in access-controlled logs with bounded retention.

### 18.2. Alert on Security Semantics, Not Just HTTP Uptime

A Redis cluster with 99.99% uptime can still **lose replay entries on failover**. Monitor:

- After promotion, are recovery markers/epochs and state continuity trustworthy?
- Was any proof accepted twice during fault injection?
- Did any outage cause an endpoint to fail open?
- Was any key evicted before its replay acceptance window expired?
- Did any refresh family issue two successors under concurrent requests?

**"Service healthy" does not prove "the anti-replay invariant held."**

### 18.3. Runbook When the Replay Store Fails

1. Switch protected endpoints to **fail-closed / degraded-public** per agreed policy; never disable replay checks silently.
2. Diagnose whether the fault is DNS/network, primary failover, lost quorum, capacity, eviction, or clock drift.
3. Prevent retry storms with circuit breakers, rate limiting, backoff, and bulkheads.
4. Verify post-failover state continuity, leader epochs, and potential lost acknowledgments.
5. If historical replay state cannot be verified, consider **pausing** strict one-time endpoints until old proof windows expire or authoritative recovery completes.
6. Quantify business impact and potential duplicate acceptances during the outage; investigate via transaction/audit logs.
7. Re-enable protected traffic only after the replay invariant/failure mode is restored, approved, and documented.

### 18.4. Runbook When Refresh-Token Reuse Is Detected

1. Inspect current family state without exposing raw tokens.
2. Revoke the token family/grant per policy while avoiding transaction rollbacks.
3. Check issued access tokens and RS revocation freshness; apply denylist/online checks if needed.
4. Distinguish client concurrency bugs from token theft via audit/client telemetry, **but do not re-allow the old token**.
5. Force re-authentication/key rotation if compromise is confirmed or policy mandates.
6. Remediate the leak vector (logs, XSS, storage, malware) and client single-flight refresh.

## 19. Anti-Patterns in Distributed Replay Protection

| Anti-pattern | Why is it dangerous? | Proper design |
| --- | --- | --- |
| Per-pod `seenJti` cache | Replays across other pods | Shared authoritative state per verifier domain |
| Sticky sessions as sole defense | Failover/routes change | Atomic decision independent of LB affinity |
| `contains` then `put` | TOCTOU race even inside one pod | Atomic reserve / conditional insert |
| Treating Redis `SET NX` as strictly durable across all failovers | Async replication can lose ACKed writes | Verify failure model, durability/quorum |
| Two async-replicated Redis primaries | Double-accept possible in partition | Single authority/key, fencing, or strict quorum |
| Store timeout -> accept proof | Fail-open during outages | `UNAVAILABLE`, fail closed |
| Store timeout -> definitively mark duplicate | Guessing an unknown state | Distinguish unknown from duplicate |
| Retrying `ReserveOnce` and treating duplicate as own success | Another request may have won | Proper business identity / recovery flow |
| Still accepting despite early Redis eviction | Forgets valid proofs | Capacity/TTL/no-eviction policy |
| TTL shorter than `iat` acceptance window | Replays after entry expiry | Retention covers every verifier |
| Infinite clock-skew tolerance | Old proofs stay valid too long | Clock sync and bounded acceptance window |
| Key scoped by pod ID | Every node treats proof as new | Shared verifier namespace |
| Key scoped by fresh request ID | Same proof gets different keys | Key from stable proof/sender/trust domain |
| Global `jti` key without context | False positives / correlation | Proper issuer/sender/resource namespace |
| Treating access-token `jti` as one-time proof | Breaks second valid API request | Separate JWT access `jti` from DPoP proof `jti` |
| Assuming valid DPoP signature suffices | Attacker can sign with own key | Verify `cnf.jkt` and token/`ath` |
| Skipping `htm`/`htu`/`ath` | Proof used on wrong method/target/token | Full DPoP validation |
| Trusting Internet `X-Forwarded-Host` | URI spoofing | Trusted proxy normalization |
| Trusting caller-supplied `X-Client-Cert` | mTLS spoofing | Verified TLS peer / trusted propagation |
| Switching JWT to opaque solves replay | Opaque bearer can still be copied | Sender constraint / revocation / storage |
| Assuming offline JWT revokes immediately | Old token stays valid until `exp` | Denylist/online check/TTL per SLA |
| Per-AS-pod refresh family state | Two successors issued | Transactional consume/issue at authority |
| Throwing on reuse detection and rolling back DB revoke | Family remains active | Commit security state/outbox before error |
| Multi-pod BFF concurrently refreshing R1 | False reuse / rotation race | Shared single-flight, CAS session generation |
| Local-only authorization code storage | Code reused across AS nodes | Atomic one-time consume |
| Applying one-time rule to pending `device_code` | Breaks RFC 8628 polling | Flow-specific state machine |
| Using DPoP `jti` as payment idempotency | Retries break semantics | Fresh proof, fixed business key |
| Side effects before replay reservation | Crash creates double effect | Security admission before business |
| Deleting replay key on HTTP 500 | Old proof becomes replayable | Keep key, retry with fresh proof |
| Relying on "exactly-once" queue instead of DB uniqueness | External side effects still repeat | Transactional inbox/outbox/idempotency |
| Treating multi-region eventual dedup as prevention | Detects only after acceptance | Strict authority or explicit risk acceptance |
| Tripping circuit breaker on duplicate counts | Attackers cause outages via replay spam | Trip only on real dependency failures |
| Logging raw tokens/proofs for debugging | Credential/PII leaks | Redaction, controlled keyed fingerprints |

## 20. Architecture and Production Decision Checklist

1. **Semantics:** Defined which tokens/proofs/commands are reusable vs. one-time, who consumes them, and when?
2. **Domain:** Do replay keys use the proper issuer/RS/sender/`jti` namespace without pod IDs or per-request IDs?
3. **Atomicity:** Do competing requests for the same key pass through a reliable linearization point / unique reservation?
4. **Durability:** Evaluated whether failover/replication can lose ACKed writes and how that impacts the replay invariant?
5. **Network partitions:** Do regions without quorum/authority fail closed on protected operations?
6. **Ownership/fencing:** If using home shards, is there fencing to block stale leaders after failover?
7. **TTL:** Do replay records outlive **the entire time a proof could be accepted**, including clock skew?
8. **Capacity:** Do rate/burst/quota controls and eviction rules ensure keys are not evicted prematurely?
9. **Timeouts:** Does reservation enforce an overall deadline, distinguish `FIRST_USE`/`DUPLICATE`/`UNAVAILABLE`, and avoid retry storms?
10. **Client retries:** Fresh proof for new requests, unchanged business idempotency key for the same intent?
11. **DPoP:** Are proof `typ`/signature/JWK/`jkt`/`htm`/`htu`/`iat`/`ath`/nonce/`jti` checked per RFC 9449?
12. **mTLS:** Is token `cnf` verified against the actual certificate rather than client-supplied headers?
13. **Access tokens:** Are JWT/opaque `iss`/`aud`/`exp`/`scope`/type checked without turning access-token `jti` into one-time?
14. **Revocation:** Do offline JWTs and opaque introspection caches specify revocation freshness SLAs rather than promising instant revocation?
15. **Refresh tokens:** Does the AS enforce rotation/sender constraints, family state, atomic consume, reuse detection, and prevent race-condition grant resurrection?
16. **Authorization code/OIDC:** One-time codes, PKCE/client bindings, and cross-pod `state`/`nonce`/issuer transaction correlation?
17. **Business:** Subject/tenant/action-scoped unique idempotency keys, payload binding, transactional ledger/inbox/outbox?
18. **Degraded mode:** Can public routes stay up while private/payment/admin endpoints fail closed when security evidence is missing?
19. **Observability:** Measured duplicate/unavailable rates, p99 reservation latency, evictions, clock skew, failover loss, and business duplicates?
20. **Privacy:** Kept raw tokens, refresh secrets, and JWK private keys out of cache keys, logs, traces, and event payloads?
21. **Fault testing:** Tested multi-pod/multi-region races, partitions, post-ACK primary crashes, clock drift, full stores, DB rollbacks, and lost responses?
22. **SLO/ADR:** Documented safety, latency, availability, RTO/RPO, revocation lag, and explicit risk-exception sign-offs?

## 21. Architecture Decision Record (ADR) Template for Replay Protection

A concise ADR should directly answer these questions instead of merely writing "Use Redis for anti-replay":

```yaml
decision: "DPoP proof replay protection for payments-api"
credential_semantics: "DPoP proof is one-use; access token is reusable"
verifier_domain: "all payments-api instances in both regions"
replay_identity: "trusted issuer + sender jkt + proof jti"
acceptance_window: "bounded by DPoP policy and measured clock skew"
authoritative_store: "single-owner/quorum-backed atomic reservation"
failure_policy:
  duplicate: "reject proof"
  unavailable: "fail closed; no payment side effect"
  stale_or_evicted_state: "do not silently accept; investigate/recover"
retry_contract: "new DPoP proof, same business idempotency key"
revocation_dependency: "access-token validation separately enforced"
observability:
  - "duplicate and unavailable counters"
  - "p99 reserve latency"
  - "eviction and failover state continuity alerts"
tests:
  - "same proof concurrent across two regions"
  - "leader failover after write acknowledgement"
  - "timeout after reservation but before business commit"
```

This is **illustrative YAML for this lesson**, not a built-in framework/library config. The actual `authoritative_store` and guarantees must be verified against real architecture; putting `"quorum-backed"` in a string does not create quorum guarantees.

## Summary

**Trade-offs between replay protection and distribution** emerge when guaranteeing "a proof/code/refresh generation is accepted only once within its scope" must hold across **multiple nodes, multiple regions, crashes, retries, and network partitions**. JWT signatures, DPoP sender binding, TLS, and `exp`/`aud`/`scope` are essential, yet do not by themselves establish **atomic shared knowledge** that a one-time credential has already been spent.

Three choices always sit side by side:

1. **Safety/consistency:** a single authority, atomic reservation, fencing, durability, and fail-closed behavior when uniqueness cannot be established.
2. **Availability/latency:** shared coordination and replication incur cost; active-active eventual state can let both regions approve the same proof during a partition.
3. **User/business correctness:** spent proofs must not be resent, yet a business intent can retry safely with **a fresh proof and the old idempotency key**.

**Never collapse the layers:** DPoP proof `jti` carries replay state; bearer access-token `jti` is usually not one-time; refresh token rotation needs consume/family state at the AS; authorization codes need atomic exchange; business payments need transactional idempotency. Clearly separating semantics, trust boundaries, and failure models is how you build systems that genuinely prevent replays while keeping latency and availability under control.

**References:** RFC 9449 (OAuth 2.0 Demonstrating Proof of Possession — DPoP); RFC 8705 (OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens); RFC 9700 (Best Current Practice for OAuth 2.0 Security); RFC 6749 (OAuth 2.0 Authorization Framework); RFC 7636 (PKCE); RFC 6750 (Bearer Token Usage); RFC 7662 (Token Introspection); RFC 7009 (Token Revocation); RFC 7519 (JWT); RFC 8725 (JWT Best Current Practices); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 8628 (Device Authorization Grant); RFC 8693 (Token Exchange); OpenID Connect Core 1.0 (Authentication Request, state, and nonce).
