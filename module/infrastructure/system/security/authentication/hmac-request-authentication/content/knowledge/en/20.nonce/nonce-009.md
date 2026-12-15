# Distributed Nonce in HMAC HTTP Request Authentication

## Learning Objectives

Within the **Nonce** chapter, the **Distributed Nonce** lesson focuses on one central security question: **how do multiple API gateways, HMAC verifiers, or server instances jointly detect that an HTTP request has already been used?** When systems run across multiple pods, nodes, or regions, storing nonces in a per-process `HashSet` cannot ensure a request accepted by node A is rejected at node B.

This lesson belongs to module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`: designing HTTP request authentication via HMAC with a **shared secret** and a **canonical request** spanning method, URI, headers, or body per signing contract; verifying signatures; preventing replay with timestamps/nonces; managing key rotation; testing proxies/gateways; and separating **authentication** from **authorization**.

After completing this lesson, you will be able to:

- Explain **nonces**, replay attacks, and why valid timestamps/HMACs **do not automatically exclude** a previously used, still-valid request.
- Define **nonce scopes** anchored on audience and authenticated client/principal, avoiding cross-client conflicts or gaps across key rotation.
- Design **atomic claim-once** operations with TTL, contrasting them with the broken `GET`-then-`SET` pattern.
- Calculate replay store TTL across **both past and future sides** of the timestamp window, accounting for clock skew and latency.
- Analyze failure modes: node restarts, autoscaling, cache eviction, Redis primary failover, asynchronous replication, network partitions, and multi-region setups.
- Write a **Java 17** example simulating two verifiers sharing a nonce store concurrently and proving **at most one claim succeeds**.
- Connect distributed nonces to HMAC verification, retry/re-signing, `Idempotency-Key`, key rotation, gateways, and authorization.

## 1. Why Is a Distributed Nonce Needed?

### 1.1. Timestamps and HMAC do not remember prior requests

Suppose a client signs a request:

```http
POST /v1/payouts?tenant=merchant-42 HTTP/1.1
Host: payments.example.test
Content-Type: application/json
X-Client-Id: payout-worker-prod
X-Key-Id: key-2026-11
X-Timestamp: 1700000000
X-Nonce: <22-char-base64url-nonce>
Idempotency-Key: <22-char-business-operation-id>
X-Content-SHA256: <sha256-body-base64url>
X-Signature: <hmac-sha256-base64url>

{"amount":120000,"currency":"VND"}
```

Strings in `<...>` and timestamp `1700000000` are illustrative only. Real requests need the current timestamp, a random nonce, and a MAC computed with an active shared secret.

If an attacker obtains a copy of the **exact signed request** (e.g., leaked in logs or over an insecure hop/device), resending that copy inside the time window can still yield:

```text
HMAC(SERVER_SECRET, CANONICAL_REQUEST) = sent MAC
signedTimestamp falls inside freshness window
```

That is a **replay**: the math still verifies because every signed byte was replayed verbatim. HMAC checks **integrity and the signer's possession of the secret**—it has no built-in memory of processed requests.

A **nonce** (*number used once*) is a high-entropy value, signed alongside the request, that the verifier must mark **used**. When a value in the same scope reappears while the request can still be valid, the verifier rejects it even if the MAC matches.

### 1.2. The problem with a per-pod `Set`

```text
                      Load balancer
                       /          \
                      v            v
              Verifier A        Verifier B
              seen={N1}         seen={}
                   |                |
  1st Attempt ----+                |
  2nd Replay ----------------------+
```

Node A processed `N1` and recorded it in local RAM. When the load balancer routes the old request to node B, node B has no idea `N1` was used; if B checks only HMAC and timestamp, the replay gets accepted.

Insufficient approaches:

- A separate `ConcurrentHashMap` or `HashSet` inside each JVM.
- `static synchronized` or `synchronized` on one node: synchronizes only threads **within the same process**.
- Sticky sessions by cookie/IP: clients can change IPs, nodes can restart, load balancers can fail over.
- Per-pod caches updated asynchronously via messaging without atomicity rules: two nodes can accept requests before syncing completes.

**Core requirement:** Every verifier authorized to authenticate **the same credential/audience** must share an anti-replay mechanism providing a **single, atomic, and sufficiently consistent claim decision**.

### 1.3. Security invariant

For a `replayKey` during its active horizon, we require:

```text
acceptedClaims(replayKey, validTimeHorizon) <= 1
```

This invariant governs **how many times the nonce-claim gate can pass** within the validity window. It does **not** mean only one function call, one TCP connection, or one HTTP attempt occurs: many requests may **attempt** the same nonce, yet at most one claim succeeds.

If HMAC fails or the timestamp is invalid, the system must not treat the request as a valid nonce claim. If the nonce store cannot reach a definite decision due to an outage, the system can reject per a **fail-closed** principle to uphold the invariant.

## 2. How to Generate and Sign Nonces?

### 2.1. Nonces must be unpredictable and generated fresh per signed attempt

For M2M APIs, a practical choice is **16 random bytes from a CSPRNG (128 bits)** encoded as unpadded Base64URL (**22 ASCII characters**):

```java
import java.security.SecureRandom;
import java.util.Base64;

SecureRandom secureRandom = new SecureRandom();
byte[] nonceBytes = new byte[16];
secureRandom.nextBytes(nonceBytes);

String nonce = Base64.getUrlEncoder()
        .withoutPadding().encodeToString(nonceBytes);
// Each signed attempt must generate its own nonce.
```

128 random bits span `2^128` values; birthday collision risk is tiny at normal loads, yet **not zero**. Strong random generation **does not remove** the need for server-side duplicate checks.

Avoid using:

- `System.currentTimeMillis()` as a nonce: predictable and collides when multiple requests share the same millisecond.
- Per-JVM in-RAM counters: restarts and scale-outs repeat values without partitioned uniqueness guarantees.
- `java.util.Random` for security nonces: not designed as a CSPRNG.
- Request IDs built solely from timestamps/sequences or fixed prefixes: low entropy lets attackers predict and provoke collisions.
- Reusing nonces when a client auto-retries the same request: already-claimed nonces will be rejected.

**Distinction:** An `Idempotency-Key` can stay fixed for **one logical business operation** across retries; the **nonce must be fresh** for each signed attempt. Both can use 16 CSPRNG bytes yet serve different roles.

### 2.2. Nonces must enter the canonical request

If a client sends `X-Nonce` without including it in signed data:

```text
MAC = HMAC(secret, method + rawTarget + bodyHash + timestamp)
X-Nonce: N1                  # NOT covered by MAC!
```

Anyone holding an old request copy could swap `X-Nonce: N1` for `X-Nonce: N2` and replay **with the exact same MAC**. The replay store would see a brand-new nonce even though the action and original signature never changed.

A sound contract signs the nonce too:

```text
canonical = join(LF,
    algorithm, version, audience, clientId, keyId,
    method, rawTarget, contentType, bodyHash,
    idempotencyKey, timestamp, nonce
)

MAC = HMAC-SHA256(secretBytes, UTF8(canonical))
```

Changing the nonce while keeping the old signature must cause a MAC mismatch. Legitimate clients wanting to retry must **mint a new nonce and re-sign** with an active secret.

### 2.3. Nonce syntax must be checked strictly

Illustrative contract chooses:

```text
^[A-Za-z0-9_-]{22}$
```

Once the regex passes, the server must:

1. Base64URL-decode; output must be **exactly 16 bytes**.
2. Re-encode as unpadded Base64URL; text must **match identically** to reject noncanonical forms / bad pad bits.
3. Never `trim()`, lowercase, percent-decode, or accept standard Base64 `+`/`/`/`=` outside the contract.
4. Bound header size and reject duplicate `X-Nonce`; never concatenate two nonces from multiple headers.

Checking text and length is **syntax validation**. A format-valid nonce is not proven **signed by a valid client** until HMAC verifies.

## 3. Anti-Replay Key Scope: For Whom, and Where?

### 3.1. `replayKey` must have an explicit identity scope

A sound design for this API:

```text
replayKey = (audience, authenticatedClientId, nonce)
```

Where:

- **`audience`:** target service/system, e.g., `payments-api-prod`, not an arbitrary header value trusted directly from the client.
- **`authenticatedClientId`:** principal from the credential registry after HMAC and key status are verified; not merely unverified `X-Client-Id` text.
- **`nonce`:** unique syntax-checked value covered by HMAC.

In storage, keys can take a form like:

```text
hmac:nonce:v1:payments-api-prod:payout-worker-prod:BVLOV3evw9S3Zewpz5JgYQ
```

This is purely a representation example. Production should **unambiguously encode/serialize each component**, bound length, and optionally hash/HMAC key names if metadata is sensitive. Never join fields with delimiters if fields can contain that delimiter.

### 3.2. Why not scope `nonce` globally?

Keying solely by `nonce` makes two independent clients who accidentally generate the same nonce interfere with each other, causing false rejections or DoS vectors. Scoping by authenticated client/audience isolates independent spaces.

Some systems choose API-wide global nonce uniqueness for simplicity; that can be valid when accepting its trade-offs. What matters is that scope is **published, tested, and consistent across all verifiers**.

### 3.3. Why be careful putting `keyId` into the replay key?

If using:

```text
replayKey = (audience, clientId, keyId, nonce)
```

then when a client rotates from old key to new key, the same nonce lands in a new space. Because each request carries a signed `keyId`, attackers cannot swap `keyId` freely and keep an old MAC; however, **a client holding multiple valid keys** can still reuse a nonce across multiple signed attempts, which the contract may forbid.

An easier-to-reason-about policy is **nonce uniqueness per stable principal**, not per rotation key material. For multi-tenant/multi-scope credentials, derive principal and audience from the registry to avoid unintended overlaps or splits.

If **the same client ID exists across multiple environments** (dev/staging/prod), isolate audience/environment so nonce claims in one environment cannot interfere with requests in another, and bind audience in canonical/HMAC too.

### 3.4. Nonces are not `Idempotency-Key`s

| Attribute | Anti-Replay Nonce | Business Idempotency-Key |
| --- | --- | --- |
| Scope | Authenticated signed attempt | One logical operation / business action |
| Generated when? | **Every request signing** | Once per operation, preserved across retries |
| Inside HMAC? | **Yes** | **Should be if it affects semantics** |
| Storage key | Audience + principal + nonce | Audience + principal + operation key |
| Behavior on repeat | **Reject replay** | Return prior result / `IN_PROGRESS` / conflict by fingerprint |
| Retention | Covers timestamp acceptance window | Covers **retry horizon and business requirements**, typically longer |
| Goal | Stop one signed attempt from being accepted twice | Prevent duplicate logical side effects even when attempts carry fresh nonces |

A payout POST **can** be signed twice with different timestamps/nonces and pass anti-replay both times. Only an idempotency store/transaction prevents issuing two payouts for one logical operation.

## 4. The Timestamp Window Determines Nonce Retention Duration

### 4.1. General formula

Suppose verification policy accepts timestamp `t` only if:

```text
now - P <= t <= now + F
```

Where:

- `P`: seconds allowed in the **past**.
- `F`: seconds allowed in the **future**.
- Bounds are **inclusive** per contract.
- `now`: Unix epoch seconds from a trusted verifier clock at the specified check point.

Rearranging the inequality:

```text
t - F <= now <= t + P
```

Thus a request with timestamp `t` can be accepted from `t-F` to `t+P`. If the server claims the nonce at the **earliest** instant (`t-F`), the nonce must be remembered until the **latest** instant (`t+P`).

Hence:

```text
minimumReplayHorizonSeconds = P + F
nonceTTLSeconds >= P + F + safetyMargin
```

For example, choosing `P = 300s`, `F = 60s`, `safetyMargin = 10s`:

```text
nonceTTL = 300 + 60 + 10 = 370 seconds
```

With a symmetric **±300-second** window, TTL from earliest claim should be at least:

```text
nonceTTL = 300 + 300 + 10 = 610 seconds
```

These numbers are **examples**, not mandatory standards. Safety margin must cover second-level granularity, inter-node clock skew, store TTL rounding, network delays, and queues. If a machine's clock is severely wrong, padding TTL by a few seconds **never replaces** fixing time sync.

### 4.2. Mistake: setting TTL equal only to "past" seconds

```text
Freshness window = [-300s, +300s]
Nonce store TTL = 300s   # Insufficient to block replay across the full window.
```

Suppose a request is claimed when its timestamp is **300 seconds in the future** relative to the server. After 300 seconds, the nonce expires, yet the timestamp remains valid **for nearly 300 more seconds**. Replaying the old request can pass a fresh claim once the nonce was forgotten.

Test to catch this bug: claim the nonce at `now=t-F`, then replay the **exact signed request** at `now=t+P` while the timestamp sits right on the boundary. The replay must still be rejected.

### 4.3. Dynamic TTL from timestamp expiration

Rather than always setting fixed TTL `P+F+margin` from claim time, you can compute from **when timestamp `t` ceases to be valid**:

```text
expiresAt = signedTimestamp + P + safetyMargin
ttlAtClaim = max(1, expiresAt - serverNow)
```

For instance, if a request first arrives when its timestamp is already old, remaining retention can be shorter than `P+F`. To use dynamic TTL safely:

- Compute only after **timestamp grammar/window and MAC are all valid**.
- Prevent overflow using checked math and input bounds.
- Account for skew between verifier and datastore clocks; round TTL **up**.
- Guard inclusive timestamp boundaries and claim execution across second ticks.
- Across regions with notable clock skew, an expire-at computed from one node's clock is not automatically safe for another node.

**This lesson's practical contract uses a fixed 370-second TTL**, keeping systems with monitored clock drift simple; dynamic TTL is an optional optimization requiring separate validation.

### 4.4. Ensuring TTL is genuinely enforced

Storing nonces isn't enough—entries must **expire** to avoid unbounded storage growth. At an average rate of `R` valid requests/second, live entries approximate:

```text
entriesApprox = R * TTLseconds
```

For `R=5,000 request/s` and `TTL=370s`:

```text
entriesApprox = 5000 * 370 = 1,850,000 nonce entries
```

This only estimates capacity; actual RAM depends on key length, datastore overhead, replicas, allocators, hashing, sharding, and TTL bookkeeping. Retaining nonces indefinitely or disabling TTL causes memory to grow with cumulative traffic rather than bounded window throughput.

**Never use arbitrary cache eviction policies** to free unexpired nonces: evicting a nonce before the replay horizon lets old requests be re-claimed.

## 5. Atomic Claim-Once: The Decision Point of a Distributed System

### 5.1. Why isn't `GET` then `SET` enough?

Broken pattern:

```text
Request N arrives at verifier A and verifier B at the same time.

A: GET nonceKey -> not found
B: GET nonceKey -> not found
A: SET nonceKey
B: SET nonceKey
A: accept
B: accept

=> Both requests with the same nonce pass anti-replay.
```

Checking "absent" then writing are **two operations**, leaving a race window. Java locks on A cannot lock B. Lower network latency or faster storage merely narrows the race window—it never eliminates it.

The invariant requires **one atomic operation**:

```text
claimOnce(key, ttl):
    if key does not exist:
        write key and its expiry atomically
        return CLAIMED
    else:
        return ALREADY_USED
```

Every verifier must agree that only `CLAIMED` may proceed; `ALREADY_USED` or `UNKNOWN/ERROR` must never execute sensitive operations.

### 5.2. Redis `SET ... NX EX ...` pattern

Example:

```redis
SET hmac:nonce:v1:payments-api-prod:payout-worker-prod:nonce123 1 NX EX 370
```

Semantics of this command:

- `NX`: sets only if the key **does not already exist**.
- `EX 370`: attaches a 370-second expiry in the **same set operation**.
- `OK` reply: claim succeeded.
- null/Nil reply when key already exists: request is treated as a replay.
- Timeout, connection error, cluster/role error, or indeterminate state: **never treat as OK**.

**Never** replace with:

```redis
GET key
SET key 1
EXPIRE key 370
```

Because check-then-write races, and separating `SET` and `EXPIRE` risks keys with no TTL if the process dies between them.

Java pseudocode with any Redis client:

```java
// Exact Redis client API differs; this is pseudocode.
ClaimOutcome claimOnce(String replayKey, int ttlSeconds) {
    RedisResult result = redis.set(replayKey, "1",
            options().nx().ex(ttlSeconds));
    if (result == OK) return CLAIMED;
    if (result == NOT_SET) return ALREADY_USED;
    return UNAVAILABLE; // Never treat errors as success.
}
```

### 5.3. Atomicity on one primary does not guarantee safety across failover

Redis `SET NX EX` is atomic on the primary handling the command under healthy operation. However, **asynchronous replication** and certain **failover** scenarios can lose writes just acknowledged by the primary if a replica gets promoted before receiving them.

Scenario:

```text
T1: Primary P receives SET NX EX, returns OK to verifier A.
T2: A treats nonce as claimed and processes request.
T3: P dies before the record replicates.
T4: Replica R promotes to primary without that nonce.
T5: Replay arrives at verifier B -> SET NX EX gets OK again.
```

Atomic commands **do not eliminate** replication/failover data-loss holes. If your threat model requires **strong at-most-once** even across primary crashes/network partitions, use mechanisms with explicit consistency/durability guarantees: e.g., **transactional unique constraints in a database with proper leader/quorum**, or a linearizable key-value service. Verify the datastore's actual guarantees—never assume Redis `WAIT`, replica count, or "HA cache" automatically provides **strong consistency** across every failover.

### 5.4. Databases and unique constraints

In some systems, a nonce table works well:

```sql
CREATE TABLE used_hmac_nonce (
    audience       VARCHAR(80)  NOT NULL,
    principal_id   VARCHAR(128) NOT NULL,
    nonce          VARCHAR(32)  NOT NULL,
    expires_at     TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (audience, principal_id, nonce)
);
```

Illustrative claim in a supporting SQL dialect:

```sql
INSERT INTO used_hmac_nonce
    (audience, principal_id, nonce, expires_at)
VALUES
    (:audience, :principal_id, :nonce, :expires_at)
ON CONFLICT DO NOTHING;
```

**One row inserted:** claim succeeded; **zero rows inserted because key exists:** replay. Unique constraints resolve races **within the same database/consistency domain** upon transaction commit. Catch database errors, timeouts, rollbacks, and uncertain commit states; never interpret errors as "fresh nonce".

**Expiry note:** You cannot arbitrarily delete an expired row and re-insert **inside the same replay horizon**. Cleanup workers must delete rows only once expired per policy and trusted clocks; multi-node deletes/inserts must obey consistency rules. Once a nonce truly outlives its window, purging it is safe, yet cleanup must never run prematurely.

### 5.5. Hashing replay keys and bounding stored data

Nonces should carry high entropy, while replay-key namespaces may include sensitive client IDs or audiences. You can store:

```text
storageKey = prefix + HEX(SHA256(
    lengthPrefixed(audience, authenticatedPrincipal, nonce)))
```

The goal is bounding key length to a fixed size and avoiding ambiguous string concatenation. You never send this hash back to clients. With SHA-256 over a valid composite key, hash collision risk is negligible in standard designs; still, review all key scope/collision choices against your threat model.

**Never put raw HMAC shared secrets** into Redis/database key names or logs. Nonces appear in signed headers, yet avoid logging full nonces in production without a clear operational need.

## 6. Real Risks When Deploying a Distributed Nonce Store

### 6.1. One request hitting two nodes simultaneously

```mermaid
sequenceDiagram
    autonumber
    participant A as Verifier A
    participant B as Verifier B
    participant K as Shared nonce store
    A->>A: Verify HMAC, timestamp, client credential
    B->>B: Verify HMAC, timestamp, client credential
    par Two requests with same nonce N1
        A->>K: claimOnce(scope, N1, TTL=370s)
    and
        B->>K: claimOnce(scope, N1, TTL=370s)
    end
    K-->>A: CLAIMED (example: A wins)
    K-->>B: ALREADY_USED
    A->>A: Check authorization before processing
    B-->>B: Reject replay, create no side effects
```

The objective is not that node A always wins, but that **both can never win** for a replay key within the same consistency domain and validity period. Tests must launch concurrently behind a barrier (`CountDownLatch`), not sequentially.

### 6.2. Timeout writing nonce: outcome cannot be guessed

Client/verifier calls the store:

```text
SET key 1 NX EX 370
              |
              v
        [Network timeout]
```

Possibilities:

1. Command **never** reached the store.
2. Store **claimed it**, yet the reply got lost.
3. Store failed midway with an uncertain outcome.

In all three cases, the verifier **must not infer** the claim succeeded and run the business handler. Following fail-closed policy, mark `STORE_UNAVAILABLE`/`INDETERMINATE` and reject/abort. If the caller retries the **exact same nonce**, it may hit `ALREADY_USED` because the first claim succeeded; that is an **acceptable security false-reject** under network faults, not a reason to bypass replay checks.

Client retries creating a **new signed attempt** with a fresh nonce must follow the contract and business idempotency; never silently mint a fresh nonce **at the verifier** on the client's behalf, because the original signature no longer covers it.

### 6.3. Cache eviction, restarts, and failovers

| Incident | What Can Happen | Control |
| --- | --- | --- |
| API pod restart | In-JVM nonce `Set` vanishes. | Use a shared store, never rely on pod lifetime. |
| Autoscaling / load balancing | Replayed request hits an instance that never saw the nonce. | Every verifier in the consistency domain must share the claim service. |
| Redis eviction `allkeys-lru` or memory pressure | Unexpired nonces deleted early. | Capacity planning, `maxmemory-policy` control, alerts, fail closed; never treat cache eviction as TTL. |
| Redis primary crashes before replication | ACKed writes vanish on failover. | Analyze HA guarantees; pick consistency/durability matching threat model. |
| Network partition | Both sides serve independently and both claim the same nonce. | Never let split-brain leaders both accept writes; quorum/linearizability or fail closed on partition. |
| Nonce store timeout | Indeterminate claim outcome. | Never accept request; investigate and enforce controlled client retry. |
| Store wiped / restored from old backup | Previously claimed nonces forgotten. | Protect data integrity, retention/restore, and matching consistency guarantees. |
| Severe verifier clock drift | Nonces expire early or requests expire inconsistently. | Sync clocks, monitor skew, size TTL properly. |

Evaluate every storage choice against a practical question: "Once **CLAIMED** is returned, does any supported failover scenario allow **that exact replay key to be claimed again** before the request's window closes?" If yes, the system **does not** yet guarantee strong at-most-once in that scenario.

### 6.4. Multi-region and active-active

With two independent regions:

```text
Client -> Region VN -> nonce-store-VN
Replay -> Region SG -> nonce-store-SG

Same nonce N1, two unshared claim stores:
  VN: CLAIMED
  SG: CLAIMED     <-- cross-region replay risk
```

To prevent cross-region replay, you can:

- Use **one claim store with verified consistency guarantees** (quorum/linearizable) serving all verifiers, accepting cross-region latency and cost.
- Route replay keys to a **single authoritative owner**, preserving ownership across failover; never rely on IP-based sticky sessions or caller-manipulable route URLs.
- Require all regions to claim only through the **same authority**; when the authority is unreachable, remaining regions must never spin up private local stores to "stay online" if doing so breaks the invariant.
- If business logic already enforces a transactional unique constraint by operation ID, use it as an **extra defense layer**, not as a replacement for nonce anti-replay across all endpoints.

**Make deliberate trade-offs:** Strong safety can require trading off some availability during partitions. If you prioritize availability over consistency and accept requests independently per region, acknowledge the replay risk and never claim "every nonce is accepted at most once system-wide".

### 6.5. Where to place the replay check

Some architectures verify HMAC at the API gateway, others at the backend:

```text
Client signed HTTP request
      |
      v
Gateway (alters/preserves method, raw URI, headers, body)
      |
      v
HMAC verifier [verify signature + timestamp + atomic claim]
      |
      v
Authenticated principal + immutable verified operation
      |
      v
Business authorization and side effects
```

**Verify at the gateway:** The gateway must strip internet-supplied principal headers, verify at the exact raw request boundary, claim the nonce, and pass the verified principal and operation over an authenticated/integrity-protected internal channel. The backend must never blindly trust `X-Authenticated-User` sent by external clients.

**Verify at the backend:** The gateway must preserve signed fields intact or pass originals over a tamper-proof internal channel. If the gateway rewrites paths, sorts queries, or transforms bodies before the backend builds the canonical string, expected MACs will diverge. Never "fix" this by removing URI signing or skipping nonces.

**Claim only when HMAC passes:** An adversary without the secret can guess nonce text and spam bad-MAC requests. Claiming before MAC lets them **poison the nonce store** and block legitimate requests carrying those nonces; the right order validates structure/credential/freshness, **verifies MAC**, and only then claims.

## 7. Java 17: Two Verifiers Competing for One Nonce

The following example is a **complete Java 17 program** simulating two nodes **sharing one `SharedNonceStore` instance in the same JVM**. It tests race conditions using `ConcurrentHashMap.compute` and two threads. It **does not automatically become a distributed store across two machines**; in production, swap that abstraction for Redis/DB/linearizable storage with matching guarantees.

The program demonstrates:

1. Generating a 32-byte secret, 16-byte nonce, and 16-byte `Idempotency-Key` with `SecureRandom`.
2. Signing `POST /v1/payouts?tenant=merchant-42` via HMAC-SHA256 over a **12-line** canonical request including nonce and `Idempotency-Key`.
3. Two `ServerNode` instances running concurrently; each independently verifies body hash, timestamp, and MAC.
4. Both invoke `claimOnce` with the same replay key and `370-second` TTL; **only one gets `ACCEPTED`**, the other gets `REPLAYED`.
5. Replaying the exact attempt, altering the nonce **without re-signing**, and creating a newly signed attempt keeping the same `Idempotency-Key`.
6. Simulating nonce store outage and proving the verifier **never treats errors as a successful claim**.

### 7.1. Canonical contract `nonce-cluster-v1`

Illustrative request:

```http
POST /v1/payouts?tenant=merchant-42 HTTP/1.1
Host: payments.example.test
Content-Type: application/json
X-Client-Id: payout-worker-prod
X-Key-Id: key-2026-11
Idempotency-Key: <22-char-operation-id>
X-Timestamp: <epoch-seconds>
X-Nonce: <22-char-nonce>
X-Content-SHA256: <43-char-body-hash>
X-Signature: <43-char-hmac-sha256>

{"amount":120000,"currency":"VND"}
```

The contract mandates **12 UTF-8 lines** joined with LF (`\n`), **no trailing LF**:

```text
HMAC-SHA256
nonce-cluster-v1
payments-api-prod
payout-worker-prod
key-2026-11
POST
/v1/payouts?tenant=merchant-42
application/json
<base64url-SHA256-exact-body>
<idempotency-key-22-chars>
<timestamp-epoch-seconds>
<nonce-22-chars>
```

| Line | Data | Role |
| --- | --- | --- |
| 1–3 | Algorithm, version, audience | Pins exact contract/target, preventing cross-service confusion. |
| 4–5 | Client ID, key ID | Looks up registry and binds MAC to credential. |
| 6–7 | Method, raw path/query | Binds operation and target tenant. |
| 8–9 | Content-Type and SHA-256 of body bytes | Binds representation and exact byte payload. |
| 10 | `Idempotency-Key` | Identifies **logical operation**, preserved across retries. |
| 11 | Timestamp | Blocks stale/too-early requests beyond policy. |
| 12 | Nonce | Blocks reusing the same signed attempt across any node. |

Anything outside permitted bounds is rejected: method must be `POST`, target must match `/v1/payouts?tenant=[A-Za-z0-9_-]{1,64}`, Content-Type `application/json`, Content-Encoding absent or `identity`, body at most 1 MiB, client/key IDs per allowlist, timestamp canonical decimal epoch seconds, and nonce/operation ID exact unpadded Base64URL of 16 bytes. Real HTTP adapters must check **duplicate headers** and framing before passing data into signer/verifier.

### 7.2. Complete source code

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
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class DistributedNonceHmacDemo {
    private static final long PAST_SECONDS = 300;
    private static final long FUTURE_SECONDS = 60;
    private static final long NONCE_TTL_SECONDS =
            PAST_SECONDS + FUTURE_SECONDS + 10;

    private static final String AUDIENCE = "payments-api-prod";
    private static final String CLIENT_ID = "payout-worker-prod";
    private static final String KEY_ID = "key-2026-11";

    private static final Pattern TARGET = Pattern.compile(
            "/v1/payouts\\?tenant=[A-Za-z0-9_-]{1,64}");
    private static final Pattern ID = Pattern.compile(
            "[A-Za-z0-9_-]{1,64}");
    private static final Pattern TIME = Pattern.compile(
            "[1-9][0-9]{0,11}");

    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder B64_DECODER =
            Base64.getUrlDecoder();

    private DistributedNonceHmacDemo() {}

    record Operation(
            String clientId, String keyId, String method,
            String rawTarget, String contentType, byte[] body,
            String idempotencyKey) {
        Operation {
            body = Objects.requireNonNull(body, "body").clone();
        }

        @Override public byte[] body() {
            return body.clone(); // Keep snapshot immutable for demo.
        }
    }

    record SignedAttempt(
            Operation operation, String timestamp, String nonce,
            String bodyHash, String signature) {}

    enum Verdict {
        ACCEPTED, REPLAYED, OUTSIDE_WINDOW, BAD_MAC,
        INVALID_INPUT, INVALID_CREDENTIAL, STORE_UNAVAILABLE
    }

    enum ClaimResult {
        CLAIMED, ALREADY_USED, UNAVAILABLE
    }

    static final class SharedNonceStore {
        private final ConcurrentMap<String, Long> expiration =
                new ConcurrentHashMap<>();
        private volatile boolean unavailable;

        void setUnavailable(boolean unavailable) {
            this.unavailable = unavailable;
        }

        ClaimResult claimOnce(String key, long now, long ttl) {
            if (unavailable) {
                return ClaimResult.UNAVAILABLE;
            }
            AtomicBoolean created = new AtomicBoolean(false);
            expiration.compute(key, (ignored, expiresAt) -> {
                if (expiresAt == null || expiresAt <= now) {
                    created.set(true);
                    return Math.addExact(now, ttl);
                }
                return expiresAt;
            });
            return created.get()
                    ? ClaimResult.CLAIMED
                    : ClaimResult.ALREADY_USED;
        }
        // Demo omits deleting expired entries to keep code concise.
        // Production must expire/clean up per real policy.
    }

    static byte[] strictDecode(
            String text, int textLength, int byteLength) {
        if (text == null || text.length() != textLength ||
                !text.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid Base64URL syntax");
        }
        byte[] result = B64_DECODER.decode(text);
        if (result.length != byteLength ||
                !B64.encodeToString(result).equals(text)) {
            throw new IllegalArgumentException("Noncanonical Base64URL");
        }
        return result;
    }

    static String newToken(SecureRandom random) {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return B64.encodeToString(bytes);
    }

    static void validate(SignedAttempt request) {
        if (request == null || request.operation() == null) {
            throw new IllegalArgumentException("Missing request");
        }
        Operation op = request.operation();
        if (!"POST".equals(op.method()) ||
                !"application/json".equals(op.contentType()) ||
                op.rawTarget() == null ||
                !TARGET.matcher(op.rawTarget()).matches()) {
            throw new IllegalArgumentException("Invalid method/target/type");
        }
        if (op.clientId() == null ||
                !ID.matcher(op.clientId()).matches() ||
                op.keyId() == null ||
                !ID.matcher(op.keyId()).matches()) {
            throw new IllegalArgumentException("Invalid client/key ID");
        }
        if (op.body().length == 0 || op.body().length > 1_048_576) {
            throw new IllegalArgumentException("Invalid body length");
        }
        strictDecode(op.idempotencyKey(), 22, 16);
        if (request.timestamp() == null ||
                !TIME.matcher(request.timestamp()).matches()) {
            throw new IllegalArgumentException("Invalid epoch seconds");
        }
        strictDecode(request.nonce(), 22, 16);
    }

    static byte[] sha256(byte[] body) throws GeneralSecurityException {
        return MessageDigest.getInstance("SHA-256").digest(body);
    }

    static String canonical(SignedAttempt request, String bodyHash) {
        validate(request);
        Operation op = request.operation();
        return String.join("\n",
                "HMAC-SHA256", "nonce-cluster-v1", AUDIENCE,
                op.clientId(), op.keyId(), op.method(), op.rawTarget(),
                op.contentType(), bodyHash, op.idempotencyKey(),
                request.timestamp(), request.nonce());
        // 12 lines UTF-8, LF, no trailing LF.
    }

    static byte[] hmac(byte[] secret, String canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    static SignedAttempt sign(
            Operation operation, String timestamp, String nonce,
            byte[] secret) throws GeneralSecurityException {
        String hash = B64.encodeToString(sha256(operation.body()));
        SignedAttempt unsigned = new SignedAttempt(
                operation, timestamp, nonce, hash, "");
        String mac = B64.encodeToString(
                hmac(secret, canonical(unsigned, hash)));
        return new SignedAttempt(operation, timestamp, nonce, hash, mac);
    }

    static final class ServerNode {
        private final byte[] registeredSecret;
        private final Clock serverClock;
        private final SharedNonceStore store;

        ServerNode(byte[] secret, Clock clock, SharedNonceStore store) {
            this.registeredSecret = secret.clone();
            this.serverClock = clock;
            this.store = store;
        }

        Verdict verifyAndClaim(SignedAttempt received)
                throws GeneralSecurityException {
            try {
                validate(received);
                Operation op = received.operation();

                // Simulates registry with exactly one ACTIVE key.
                if (!CLIENT_ID.equals(op.clientId()) ||
                        !KEY_ID.equals(op.keyId())) {
                    return Verdict.INVALID_CREDENTIAL;
                }

                long now =
                        Instant.now(serverClock).getEpochSecond();
                long signedTime =
                        Long.parseLong(received.timestamp());
                if (signedTime < Math.subtractExact(now, PAST_SECONDS)
                        || signedTime > Math.addExact(now, FUTURE_SECONDS)) {
                    return Verdict.OUTSIDE_WINDOW;
                }

                byte[] actualBodyHash = sha256(op.body());
                byte[] receivedBodyHash =
                        strictDecode(received.bodyHash(), 43, 32);
                if (!MessageDigest.isEqual(
                        actualBodyHash, receivedBodyHash)) {
                    return Verdict.BAD_MAC;
                }

                byte[] supplied =
                        strictDecode(received.signature(), 43, 32);
                String bodyHash = B64.encodeToString(actualBodyHash);
                byte[] expected = hmac(
                        registeredSecret, canonical(received, bodyHash));
                if (!MessageDigest.isEqual(expected, supplied)) {
                    return Verdict.BAD_MAC;
                }

                // Client principal trusted only after MAC passes.
                // Omit keyId so nonce scope stays stable across rotation.
                String key = AUDIENCE + "|" + CLIENT_ID + "|"
                        + received.nonce();
                ClaimResult result = store.claimOnce(
                        key, now, NONCE_TTL_SECONDS);
                return switch (result) {
                    case CLAIMED -> Verdict.ACCEPTED;
                    case ALREADY_USED -> Verdict.REPLAYED;
                    case UNAVAILABLE -> Verdict.STORE_UNAVAILABLE;
                };
            } catch (IllegalArgumentException | ArithmeticException ex) {
                return Verdict.INVALID_INPUT;
            }
        }
    }

    public static void main(String[] args) throws Exception {
        long fixedNow = 1_700_000_000L; // Test fixture.
        Clock clock = Clock.fixed(
                Instant.ofEpochSecond(fixedNow), ZoneOffset.UTC);
        SecureRandom random = new SecureRandom();

        byte[] secret = new byte[32];
        random.nextBytes(secret);
        Operation operation = new Operation(
                CLIENT_ID, KEY_ID, "POST",
                "/v1/payouts?tenant=merchant-42",
                "application/json",
                "{\"amount\":120000,\"currency\":\"VND\"}"
                        .getBytes(StandardCharsets.UTF_8),
                newToken(random));

        SignedAttempt first = sign(
                operation, Long.toString(fixedNow),
                newToken(random), secret);

        SharedNonceStore shared = new SharedNonceStore();
        ServerNode nodeA = new ServerNode(secret, clock, shared);
        ServerNode nodeB = new ServerNode(secret, clock, shared);

        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);
        try {
            Future<Verdict> resultA = pool.submit(() -> {
                ready.countDown();
                start.await();
                return nodeA.verifyAndClaim(first);
            });
            Future<Verdict> resultB = pool.submit(() -> {
                ready.countDown();
                start.await();
                return nodeB.verifyAndClaim(first);
            });

            ready.await(); // Both nodes ready.
            start.countDown();
            Verdict a = resultA.get();
            Verdict b = resultB.get();
            int accepted = (a == Verdict.ACCEPTED ? 1 : 0)
                    + (b == Verdict.ACCEPTED ? 1 : 0);
            int replayed = (a == Verdict.REPLAYED ? 1 : 0)
                    + (b == Verdict.REPLAYED ? 1 : 0);

            System.out.println("Concurrent accepted: " + accepted);
            System.out.println("Concurrent replay rejected: " + replayed);
        } finally {
            pool.shutdownNow();
        }

        // Resend exact signed attempt to any node -> rejected.
        System.out.println("Replay on another node: "
                + nodeB.verifyAndClaim(first));

        // Alter nonce after signing while KEEPING old signature -> bad MAC.
        String forgedNonce = newToken(random);
        SignedAttempt changedNonceWithoutSigning = new SignedAttempt(
                operation, first.timestamp(), forgedNonce,
                first.bodyHash(), first.signature());
        System.out.println("Changed nonce, old signature: "
                + nodeA.verifyAndClaim(changedNonceWithoutSigning));

        // Bad MAC must not poison nonce store. With same fresh nonce,
        // a holder of the real secret re-signing can claim it.
        SignedAttempt freshlySigned = sign(
                operation, first.timestamp(), forgedNonce, secret);
        System.out.println("Correctly re-signed attempt: "
                + nodeB.verifyAndClaim(freshlySigned));
        System.out.println("Same Idempotency-Key on retry: "
                + operation.idempotencyKey().equals(
                    freshlySigned.operation().idempotencyKey()));

        // Store unavailable => verifier MUST NOT let request pass.
        shared.setUnavailable(true);
        SignedAttempt duringOutage = sign(
                operation, first.timestamp(), newToken(random), secret);
        System.out.println("Nonce store unavailable: "
                + nodeA.verifyAndClaim(duringOutage));
        shared.setUnavailable(false);

        // Outside time window even if MAC computes validly.
        SignedAttempt tooOld = sign(
                operation, Long.toString(fixedNow - PAST_SECONDS - 1),
                newToken(random), secret);
        System.out.println("Timestamp too old: "
                + nodeA.verifyAndClaim(tooOld));

        Arrays.fill(secret, (byte) 0);
    }
}
```

Expected output (which of node A/B wins may swap):

```text
Concurrent accepted: 1
Concurrent replay rejected: 1
Replay on another node: REPLAYED
Changed nonce, old signature: BAD_MAC
Correctly re-signed attempt: ACCEPTED
Same Idempotency-Key on retry: true
Nonce store unavailable: STORE_UNAVAILABLE
Timestamp too old: OUTSIDE_WINDOW
```

### 7.3. Why is shared memory in the demo still instructive?

`ConcurrentHashMap.compute(key, ...)` performs an atomic update **per key within one specific map**, so two threads racing on the exact same key cannot both "win". `CountDownLatch` forces both threads into the race at roughly the same instant, exercising contention rather than sequential calls.

However:

- Two separate JVMs on different machines hold **two distinct maps**; `compute` in JVM A does not lock JVM B's map.
- The demo map lacks expiry/cleanup services, persistence, or failover; the method merely **allows re-claiming past expiry** when called, while entries stay in memory.
- `volatile unavailable` only simulates store failure; it does not model post-commit network timeouts, partitions, or recovery mechanics.
- `Clock.fixed` tests one fixed instant for determinism; production needs a trusted system clock with time sync.
- Both mock nodes share the raw secret. Production grants key access only to credential services or HMAC verifiers, using key rotation and a proper secret manager.

To move toward real deployment, keep the `claimOnce(scope, nonce, expiryPolicy)` interface while plugging in a suitable Redis/DB/service adapter. Then run **multi-process/multi-node integration tests**, fault injection, and failover tests against the exact storage architecture you will operate.

### 7.4. What the demo does not yet do

`Verdict.ACCEPTED` in the sample code means **HMAC + time window + nonce claim all passed**. It does **not** mean the client is authorized to execute a payout.

A real HTTP server still needs: checking duplicate headers and malformed HTTP framing, `Content-Encoding`, strict routing, registry/key/audience status checks, quotas/rate limits, **authorization by tenant and scope**, durable idempotency/transaction results, large-body streaming rules, and protection across the entire gateway–backend trust boundary. Never deploy this code directly to production as a complete payment service.

## 8. Placing Distributed Nonces into the Full Verification Flow

### 8.1. Recommended processing order

For HMAC-authenticated HTTP requests, a production verifier requires clear control stages:

```mermaid
flowchart TD
    A["Receive HTTP request at trust boundary"] --> B["Validate framing, duplicate headers, size, method, raw URI, Content-Encoding"]
    B --> C["Parse clientId, keyId, timestamp, nonce, signature per grammar"]
    C --> D["Lookup credential and contract/audience/key status"]
    D --> E["Check timestamp in freshness window"]
    E --> F["Compute SHA-256 of exact body bytes and canonical request"]
    F --> G["Strict decode X-Signature, compute expected HMAC"]
    G --> H{"MessageDigest.isEqual: MAC matches?"}
    H -- No --> X["Reject, do not claim nonce"]
    H -- Yes --> I["Atomically claim nonce in shared store"]
    I --> J{"Claim result?"}
    J -- "ALREADY_USED" --> Y["Reject replay"]
    J -- "UNAVAILABLE/UNKNOWN" --> Z["Fail closed, no business processing"]
    J -- "CLAIMED" --> K["Build authenticated principal from registry"]
    K --> L{"Authorization on tenant/action/resource?"}
    L -- No --> Q["403 or policy response"]
    L -- Yes --> M["Business idempotency and transaction"]
    M --> N["Commit side effect and return result"]
```

Invariants enforced at each stage:

1. **Framing/size/parser protection:** never accept ambiguous requests or oversized payloads before performing costly work.
2. **Credential:** `clientId`/`keyId` are only lookup hints until HMAC is verified; never trust client-supplied scopes/roles.
3. **Timestamp:** signed, checked within window against a trusted server clock. Checking early to save resources does not turn the timestamp into authenticated data.
4. **HMAC:** the server hashes the body and builds the canonical string itself, never trusting a client-supplied `X-Canonical-Request`.
5. **Nonce:** claimed only once MAC is known to match, scoped by real principal; store failures must fail closed.
6. **Authorization:** even after claiming a nonce, verify the client holds permissions for the requested tenant/resource/action.
7. **Business idempotency:** for side-effecting actions, prevent double execution across retries carrying fresh nonces; never use nonces as operation IDs.

### 8.2. Why is claiming before authorization acceptable?

A request with a valid MAC lacking permission can still **consume its nonce** before authorization returns `403`. This is usually a sound design choice: it prevents replaying that signed attempt **after the client's permissions later change**, while recording that the request reached the authentication boundary.

If a system chooses to authorize before claiming to reduce nonce store load, evaluate information-disclosure risks or divergent behavior when identical signed attempts are replayed, and guarantee zero side effects before atomic claiming. In our example, **MAC → nonce → authorization** is a fixed, easily testable policy.

### 8.3. Crash after claim yet before side effect

Scenario:

```text
1. Verifier claims nonce N -> CLAIMED.
2. Process crashes before business operation commits.
3. Client resends exact request -> REPLAYED.
```

The result is a **false reject of the old request**, not broken integrity. The client can **sign a new attempt with a fresh nonce** if the API contract permits, keeping the same `Idempotency-Key` and body/operation. To avoid ambiguous business state, the backend must record operation/idempotency state transactionally or provide a designed recovery/reconciliation flow.

Never delete the nonce right after a process crash just to "restore availability" and let the old signed request run again, because partial side effects might already have occurred and an attacker could replay it too.

### 8.4. Never auto-retry a claim whose outcome is indeterminate

If the datastore times out after possibly committing `claimOnce`, the verifier **must not** blindly call claim again as if it were an idempotent read and assume the request should run. The second call could return `ALREADY_USED` simply because the first succeeded. Depending on design, return a retryable error, never interpreting `ALREADY_USED` as `CLAIMED`.

Handling indeterminate outcomes rigorously requires **request attempt IDs** and claim-ownership tracking—a far more complex protocol where two verifiers with the same nonce must never both believe they own the claim. This lesson's minimal contract chooses **fail closed**.

## 9. Retries, Key Rotation, and Authorization in Multi-Node Systems

### 9.1. Re-signing properly on retry

```text
Logical business operation:
  Idempotency-Key = K (kept unchanged)

Signed attempt 1:
  timestamp = T1
  nonce = N1
  signature = HMAC(secretA, canonical(K, T1, N1, ...))

HTTP timeout: unknown whether server committed.

Signed attempt 2:
  timestamp = T2 (current time; may even be same second T1)
  nonce = N2 (fresh)
  signature = HMAC(secretA, canonical(K, T2, N2, ...))

Nonce store:
  N1 already used -> cannot reuse
  N2 fresh -> can be claimed

Business idempotency store:
  K already completed -> return saved result, do not issue second payout
```

Two requests with distinct nonces are **not** a replay at the MAC/nonce layer, even though they share the same business effect. Never let each retry mint a new `Idempotency-Key` if the operation could execute twice. If an API lacks idempotency support, **never blindly retry POST** after an indeterminate timeout; use a status-query API or reconciliation instead.

### 9.2. Key rotation and stable nonce scopes

```text
Attempt A: clientId=C, keyId=old, nonce=N1, MAC1
Attempt B: clientId=C, keyId=new, nonce=N2, MAC2
```

The server must verify each attempt using the **exact key ID** belonging to the client and matching audience/algorithm. During rotation:

- New keys use independent fresh secrets, not merely renamed `keyId`s.
- Finite overlap between `ACTIVE` and `RETIRING` is allowed; `REVOKED` keys must never be accepted even if the mathematical MAC matches.
- Nonce scope should use the **stable authenticated principal**, not rely solely on key ID, so policy doesn't fragment per key cycle.
- Business idempotency scope should likewise bind to principal/audience rather than only key ID, avoiding double execution on retries after rotation.
- If the principal genuinely changes, re-verify permissions; never use a nonce/`Idempotency-Key` to transfer data access across distinct identities.

A signature still verifying under an old key **does not** mean the system should keep accepting it once the key is revoked.

### 9.3. Authorization does not come from the nonce store

Distinction table:

| State | HMAC Auth | Nonce Claim | Authorization | Result |
| --- | --- | --- | --- | --- |
| Valid client, fresh nonce, allowed tenant | Pass | CLAIMED | Permitted | May proceed to business logic. |
| Valid client, fresh nonce, unauthorized tenant | Pass | CLAIMED | Denied | Action denied; typically `403`. |
| Valid client, used nonce | MAC may pass | ALREADY_USED | Skipped | Replay rejected. |
| `REVOKED` key | Invalid per registry | Not claimed | Skipped | Credential rejected. |
| Forged MAC | Fail | **Not claimed** | Skipped | Authentication rejected. |
| Shared store unavailable | MAC may pass | UNAVAILABLE | Not processed | Fail closed per contract. |

A nonce proves only that **one signed attempt had not yet been claimed successfully within trusted storage scope**. It does not prove the client has permission on `merchant-99`, does not prove the payload is free of malicious input, does not replace business validation, and does not stop SQL injection.

## 10. Capacity Planning, Telemetry, and Operations

### 10.1. Memory and throughput estimation

If a system averages `R` authenticated requests/s, each carrying a fresh nonce retained for `TTL` seconds, approximate steady-state live nonces:

```text
activeNonceCountApprox ≈ R × TTL
```

As shown earlier: `R=5000/s`, `TTL=370s` → roughly **1.85 million nonce entries** at steady state. Accounting for 4× peak spikes, size for peak, sharding, replication, network overhead, expiry backlog, and headroom—never just averages.

Keys may run tens to hundreds of bytes; real Redis/DB, index, replication, and allocator overhead far exceeds the raw 16-byte nonce size. Benchmark against **real key schemas and configs**, monitoring p99 latency and memory pressure.

If a system handles 5,000 RPS where each signed request retries 3 times, **claim attempt** traffic exceeds logical operation traffic. Account for rate limits and retry budgets in capacity planning.

### 10.2. Useful metrics

| Metric | Meaning |
| --- | --- |
| `hmac_nonce_claim_success_total` | Count of successfully claimed nonces. |
| `hmac_nonce_replay_rejected_total` | Count of attempts rejected due to existing nonce. |
| `hmac_nonce_store_unavailable_total` | Datastore errors/timeouts/partitions; must trigger alerts. |
| `hmac_nonce_claim_latency_seconds` | p50/p95/p99 latency of the claim service. |
| `hmac_nonce_store_memory_bytes` / key count | Tracks capacity, evictions, and TTL health. |
| `hmac_timestamp_rejected_total` | Tracks stale/future rejections; detects clock skew. |
| `hmac_signature_invalid_total` | Separates bad MACs from nonce replays in internal telemetry. |
| `hmac_key_revoked_rejected_total` | Detects revoked credentials still sending traffic. |
| `hmac_idempotency_conflict_total` | Same operation key with different fingerprint, preventing duplicates. |

Never expose key existence, secrets, expected MACs, or sensitive identifiers in responses. Logs should capture correlation IDs, routes, claim results, and appropriate internal error codes; never store raw secrets or full bodies to debug replays.

### 10.3. Alerts and incident runbook

Scenarios requiring operational alerts:

- **Non-zero evictions** in active nonce namespaces: investigate immediately, as replay gaps can open.
- Spikes in `STORE_UNAVAILABLE` or post-failover timeouts: never silently let requests pass.
- Unusual spikes in `REPLAYED` from a client: check for SDKs retrying verbatim signed requests, network/proxy replays, or abuse.
- Inter-node clock drift exceeding threshold: verify time sync; never tweak TTLs ad-hoc per pod.
- Cross-region routing shifts: ensure all regions hit the **same replay authority** and fault injection causes no split-brain.
- Sudden surge in live nonce counts: inspect request rate, retry storms, cleanup, quotas, and key lengths.

Incident procedure when the nonce store fails:

1. Uphold the rule **never accept requests when claim status is uncertain**.
2. Inspect datastore health, replication, clocks, evictions, memory, and network partitions.
3. Check whether ACKed claims could have been lost in failover/restore; if so, consider temporarily isolating sensitive credentials/routes.
4. Restore the store via verified procedures—never wipe all active nonces.
5. Guide clients to perform controlled retries with fresh nonces/HMACs and the **same business idempotency key** where supported.

## 11. Distributed Nonce Test Matrix

A standalone `ConcurrentHashMap` unit test is helpful, yet **insufficient** to prove real architecture. Run integration tests across **two real server processes**, a shared datastore, and fault injection.

| Test Case | Condition | Expected Result |
| --- | --- | --- |
| Valid HMAC request | Fresh nonce, valid timestamp | Claim succeeds, proceeds to authorization. |
| Resend exact request to same node | Unchanged nonce/MAC | REPLAYED. |
| Replay to different node | Node A claimed, Node B shares store | REPLAYED, no second acceptance. |
| Two nodes receive concurrently | Same `(audience, principal, nonce)` | **Exactly one CLAIMED**, the other ALREADY_USED. |
| Multiple distinct nonces | Same client, same timestamp | Claims can all succeed. |
| Different client uses same nonce | Different principal, own valid signature | Independent per scope, no cross-conflict if contract permits. |
| Same nonce, swapped key ID | Valid new key of **same principal** | Stable scope recognizes used nonce; no new claim. |
| Alter nonce after signing | Different nonce header, old MAC | BAD_MAC, nothing written to replay store. |
| Invalid MAC with guessable nonce | Forged request | Rejected prior to claim; nonce unpoisoned. |
| Timestamp too old | Outside `now-P` | Rejected; no claim. |
| Timestamp too far in future | Outside `now+F` | Rejected; no claim. |
| Claim at earliest boundary | `now=t-F` | CLAIMED; nonce must survive past `t+P`. |
| Replay at latest boundary | `now=t+P` | ALREADY_USED if claimed within window. |
| TTL equals only `P` when `F>0` | Nonce expires before window ends | Test **must catch flaw**; forbid this config. |
| Replay after timestamp window closes | Nonce may already be purged | Even without nonce, freshness rejects. |
| Redis `GET` then `SET` | Two racing claims | Test exposes race; forbid this design. |
| Redis `SET NX EX` on one authority | Two claims same key | One atomic claim, one rejected. |
| Redis primary failover before replication | ACKed nonce missing on promoted replica | Fault injection catches replay risk; storage must provide required guarantees. |
| Network partition between regions | Two independent stores | Test catches double-claim; use global authority or fail closed. |
| Store timeout after write | Indeterminate outcome | Never treat as CLAIMED; fail closed per policy. |
| Premature eviction before TTL | Store purges nonce early | Test exposes replay risk; adjust capacity/eviction policy. |
| Node restart | Same request sent post-restart | Shared store still rejects. |
| SDK retries same nonce | Replays old signed attempt | REPLAYED; client must re-sign. |
| SDK retries with fresh nonce | Same operation/`Idempotency-Key` | May claim newly; idempotency stops double side effects. |
| `REVOKED` key | Mathematically valid MAC with old secret | Rejected prior to claim. |
| Unauthorized tenant | Valid MAC/nonce | Authorization denies, zero business execution. |
| Gateway rewrites body/URI | Expected MAC mismatches | Reject; never "unsign" fields to patch around it. |

### 11.1. Testing cross-region consistency

A valuable test sends the **exact same signed attempt** concurrently to two endpoints in different regions inside an isolated test environment. If both return `CLAIMED`, the architecture lacks a globally atomic decision. Repeat under:

- Healthy baseline.
- High inter-region network latency.
- Primary datastore restart right after ACK.
- Disconnected link between a region and the nonce authority.
- Resharding/failover/restore while nonces remain live.

Never generate sensitive data or real financial transactions during tests; use isolated environments and simulated business handlers. For production, make explicit choices around consistency/availability and recovery.

## 12. Hands-On Exercise

Build an HMAC request authentication system with **two verifiers** and a shared nonce store.

1. **Define contract `nonce-cluster-v1`:** method, raw URI, `Content-Type`, exact body hash, client/key IDs, `Idempotency-Key`, timestamp, and nonce are all signed. Fix UTF-8, LF, no trailing LF.
2. **Create Java signer:** use `SecureRandom` to generate 32-byte secret, 16-byte nonce, and 16-byte operation key; `Mac.getInstance("HmacSHA256")` with `SecretKeySpec`, unpadded Base64URL signature.
3. **Write verifier:** validate HTTP framing/duplicate headers, nonce syntax, timestamp window `P=300,F=60`, body hash, and HMAC; never claim nonces before MAC passes.
4. **Run Java 17 program:** observe two competing threads yielding **1 ACCEPTED, 1 REPLAYED**. Then swap the memory store for a Redis/DB adapter and run **two real JVMs**.
5. **Design `replayKey`:** `(audience, authenticatedClientId, nonce)` with explicit namespace/encoding schema. Never scope arbitrarily from raw user headers.
6. **Choose TTL:** with `P=300,F=60` and 10s margin, retain at least `370s` for earliest-boundary claims. Write tests for `t-F` and `t+P`.
7. **Implement atomic claim:** Redis `SET key 1 NX EX 370` or unique constraint/transaction with matching guarantees. Never write `GET` then `SET`.
8. **Test races:** have two server processes send the same replay key to the store simultaneously. Assert **never two CLAIMED**.
9. **Test fail-closed:** timeouts, store errors, evictions, node restarts, primary failovers; uncertain outcomes must never execute operations.
10. **Test multi-region:** route replay requests to another region and verify the global consistency/authority mechanism blocks them.
11. **Add retry/idempotency:** first attempt response lost; sign a new attempt with fresh nonce/MAC and the same `Idempotency-Key`. Ensure the business transaction does not issue a second payout.
12. **Add rotation and authorization:** old/new keys share a principal, revoked keys are rejected; clients with valid MACs lacking tenant permission are blocked at authorization.
13. **Assess capacity:** model `R=5000 request/s`, `TTL=370s`, tabulating RAM/replicas/expiry/p99 latency; monitor eviction and failover replay gaps.

**Self-assessment questions:**

- Why isn't a per-pod `ConcurrentHashMap` sufficient against cross-node replay?
- How does Redis `SET NX EX` differ from `GET` then `SET`, and why doesn't atomicity on the primary prove replay resistance across failover?
- Given window `now-P <= t <= now+F`, why must nonce TTL account for both `P` and `F`?
- How can replaying a signed request in another region succeed if both regions run separate nonce stores?
- Why shouldn't nonces be claimed before verifying HMAC?
- When a client rotates from an old key to a new key, should nonces be scoped by key ID or principal? What are the trade-offs?
- Why must nonces be fresh on retries while `Idempotency-Key` stays constant for the same operation?
- If the store times out after possibly receiving a write, may the server let the request pass to avoid downtime?
- Does a successfully claimed nonce prove the client is allowed to write to another tenant?
- Why are fault injection and multi-process integration tests necessary rather than unit-testing a single `HashMap`?

## 13. References

- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication:** foundation of shared-secret HMAC computation.
- **RFC 4648 — The Base16, Base32, and Base64 Data Encodings:** Base64URL used for nonces, body digests, and signatures.
- **RFC 9110 — HTTP Semantics:** methods, request targets, HTTP fields, and HTTP semantics.
- **RFC 5905 — Network Time Protocol Version 4:** foundational reference on time synchronization in distributed systems.
- **Redis Commands Documentation — `SET`, `NX`, `EX`, replication/failover:** atomic TTL assignment and consistency limits to verify against real deployments.
- **PostgreSQL Documentation — Unique Constraints, `INSERT ... ON CONFLICT`, transaction isolation:** reference for claiming via unique keys and transactions.
- **Java SE API — `java.security.SecureRandom`, `java.security.MessageDigest`, `javax.crypto.Mac`, `javax.crypto.spec.SecretKeySpec`, `java.time.Clock`, `java.util.concurrent.ConcurrentHashMap`:** nonces, HMAC, and concurrency simulation in Java 17.

**Conclusion:** Nonces prevent replay only when **every verifier capable of accepting the same request shares a single atomic, sufficiently consistent claim decision**, and the nonce record stays alive **across the entire window in which the timestamp remains valid**. HMAC authenticates request bytes and the signed nonce; timestamps bound time; a distributed datastore records used nonces; idempotency avoids duplicate side effects on retry; and authorization decides whether the client may act. A secure system handles races, failovers, regions, clock skew, and store outages—rather than merely slapping `X-Nonce` into an HTTP header and calling replay solved.
