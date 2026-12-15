# Replay Store Failure

> **Chapter:** Threat Model  
> **Scope:** HTTP request authentication using HMAC with a shared secret and a canonical request covering contract components: method, URI, headers, and/or body. This lesson focuses on the risk of an **anti-replay nonce store (replay store) failing**, and how to design fail-closed rejection, operational testing, and retry handling.

## 1. Why Is the Replay Store a Security Component?

Suppose a client sends a transfer creation command to an API:

```http
POST /v1/transfers HTTP/1.1
Host: payments.example.vn
Content-Type: application/json
X-Client-Id: billing-service
X-Key-Id: key-2026-11
X-Timestamp: 1795800000
X-Nonce: az9Ty3KZn6_m5GbW7RLGnQ
X-Signature: <hmac-sha256-base64url>

{"transactionId":"tx-5271","toAccount":"A-900","amount":1000000}
```

The HMAC signature validates because the client signed the canonical request with a valid shared secret. However, if someone resends this request **verbatim**, the HMAC will still verify successfully: neither the data nor the signature changed. Checking only the signature cannot tell whether the request was already used earlier.

A typical design uses three layers:

1. **HMAC:** verifies integrity of method, URI, significant headers, and body hash per the signing contract; binds the signature to client, key ID, and target service.
2. **Timestamp:** accepts only requests within an allowed time window, e.g., at most 5 minutes skew. The timestamp must also be inside the signed data.
3. **Single-use nonce:** checks and records an unused random identifier in a replay store shared across all instances. The nonce must also be inside the signed data.

When the replay store is unavailable, the system **loses the ability to assert that a nonce is fresh**. That is an *indeterminate* condition, not proof that the nonce has never appeared. A valid HMAC does not mean the request is safe to execute business logic.

**Safety objective:** Whenever the system cannot atomically validate and store the nonce, the API must reject the request before producing business side effects. The system may suffer temporary loss of *availability*, yet must never silently degrade anti-replay *integrity*.

## 2. Threat Model: Assets, Adversary, and Failure Points

### 2.1 Assets to Protect

| Asset | Security Invariant |
| --- | --- |
| Sensitive business operations | A replayed request must not execute again due to anti-replay failure |
| Nonce exclusivity | At most one request can claim a nonce while it remains acceptable |
| Nonce store | Atomic writes, shared state, and sufficient retention; no lost records after failover |
| Shared secret and key IDs | Unexposed, isolated per client/environment, supporting rotation and revocation |
| Signed data | Timestamp, nonce, client, audience, method, URI, and required headers/body bound into one canonical contract |
| Failure observability | Internally distinguish duplicates, store failures, bad MACs, and bad timestamps without leaking secrets into logs |

### 2.2 What Can the Attacker Do?

Consider an attacker who obtained a valid request still within its timestamp window—for instance, via a controlled intermediary, leaked logs, or a compromised client app. They can:

- Replay the signed request **without knowing the shared secret**.
- Dispatch concurrent copies to different instances to probe race conditions.
- Time attacks around cache restarts, failovers, network partitions, or overload to exploit anti-replay bugs.
- Send load targeting the replay store to push the system onto an unsafe fallback path.
- Probe across deployment regions if each region uses a separate nonce store or asynchronous replication.

With properly configured and verified TLS, external network attackers generally cannot read or alter HTTPS traffic. The model must still consider requests leaked at clients, logging systems, gateways, TLS termination points, or authorized integrators. If an attacker also learns the shared secret, they can craft new requests with fresh nonces: the replay store **cannot solve** key compromise; key revocation and incident investigation are required.

### 2.3 Trust Boundary Diagram

```mermaid
flowchart LR
    C["Client signs request"] --> G["TLS / Gateway"]
    G --> V["HMAC Verifier"]
    V -->|"Valid MAC + timestamp"| R["Replay store: claim nonce"]
    R -->|"CLAIMED"| A["Authorization"]
    A --> B["Business logic"]
    R -. "EXISTS: reject replay" .-> X["Return error"]
    R -. "UNAVAILABLE / UNKNOWN: fail closed" .-> X
    T["Attacker holding old request"] -. "Resends signed request" .-> G
```

The replay store sits **on the security-critical decision path**. Letting execution continue simply because this store failed to respond is a severe design flaw.

## 3. Replay Store Failure Modes and Consequences

Distinguish access failures, data loss failures, and consistency failures. Not every failure causes immediate replay, yet any of them can break the proof that “this nonce has never been used.”

| Scenario | Specific Risk | Handling |
| --- | --- | --- |
| Connection timeout / store unresponsive | Unknown whether nonce is fresh, spent, or the write succeeded | **Reject**, do not run business logic; log internal error |
| Store returns auth, config, or permission error | Unable to persist nonce | **Reject**, alert operations; never switch to bypass |
| Store reports duplicate | Nonce was already stored or claimed earlier | **Reject replay**, do not run business logic |
| Race between two requests | Both requests read “absent” if read and write are separate | Use a single **atomic** claim command |
| Store restarts and loses memory | Recorded nonces vanish; old requests appear fresh | Configure appropriate durability; treat state loss as a security incident to assess |
| Redis primary fails over to lagging replica | Acknowledged claim may disappear | Evaluate durability and consistency guarantees; require stronger guarantees for high-value actions |
| Multiple regions use separate stores | Same nonce can be accepted once per **region** | Use a shared source of truth with proper guarantees, or deterministic routing and region-bound signatures |
| Too-short TTL, eviction, or accidental key deletion | Nonce vanishes before timestamp expires; old request becomes valid again | Size TTL to window; isolate store, monitor evictions; restrict deletions |
| Store overloaded | Timeouts spike, legitimate requests rejected | Load shedding, capacity planning, fail-closed circuit breaker |
| Fallback to local memory | Two instances share no state; restarts wipe nonces | **Never use** as a fallback for a multi-instance audience |
| Large inter-node clock skew | Requests may be accepted later than planned TTL | Sync clocks and add margin; reject when skew exceeds threshold |

**Distinction:** a request whose nonce is claimed and then rejected at authorization still consumes that nonce. That usability trade-off is acceptable because single-use nonces are an anti-replay control. Systems should not refund nonces on business errors via simple deletes, as doing so lets old requests be reused.

## 4. Decision Rule: Fail Closed Under Uncertainty

Use an explicit outcome model:

- **`CLAIMED`**: nonce recorded successfully via one atomic operation; only then proceed to authorization and business logic.
- **`ALREADY_USED`**: store confirms nonce already exists; block as a replay.
- **`UNAVAILABLE`**: store cannot confirm outcome due to timeout, dropped connection, failover, or internal error; block before business logic.

Never use ambiguous booleans where §false§/§null§ blurs duplicates with store errors, or §catch (Exception) { return true; }§. A timeout **after the server wrote the nonce yet before the client received ACK** must still be treated as indeterminate. Never assume a claim succeeded just because success probability is high.

| HMAC | Timestamp | Nonce Claim | Decision |
| --- | --- | --- | --- |
| Invalid | Any | Do not call | Reject authentication |
| Valid | Expired / too far future | Do not call | Reject |
| Valid | Valid | `CLAIMED` | Proceed to **authorization**, then business logic |
| Valid | Valid | `ALREADY_USED` | Reject replay |
| Valid | Valid | `UNAVAILABLE` / timeout / unknown | Reject temporarily, do not run business logic |

Sequence flow:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant V as HMAC verifier
    participant R as Replay store
    participant P as Business service
    C->>V: Request + timestamp + nonce + HMAC
    V->>V: Validate format, key, HMAC, timestamp
    alt Invalid HMAC or timestamp
        V-->>C: Reject
    else Valid
        V->>R: Atomic nonce claim + TTL
        alt CLAIMED
            R-->>V: Claim succeeded
            V->>P: Check permissions, execute business logic
            P-->>C: Result
        else ALREADY_USED
            R-->>V: Nonce already exists
            V-->>C: Reject replay
        else UNAVAILABLE / timeout
            R--xV: Error / indeterminate result
            V-->>C: 503 or temporary error
            Note over V,P: Do not forward request to business logic
        end
    end
```

You may return HTTP `503 Service Unavailable` with `Retry-After` for transient store errors; public responses must never leak Redis topology, key states, or secrets. Duplicate nonce errors can map to an authentication/replay error per the API contract; internally keep distinct reason codes for observability.

**Trade-off:** Failing closed can temporarily block legitimate traffic during store outages. That is the right choice whenever the security contract requires anti-replay. For low-sensitivity endpoints, product teams should consider degraded modes only after an **explicit risk assessment**, pre-designed per endpoint under change control; never improvise a “temporarily skip nonce checks” toggle mid-incident.

## 5. Designing Atomic Nonce Claims and TTL

### 5.1 Storage Contract

Replay keys must have a clear namespace aligned with the signing contract, for example:

```text
hmac-replay:v1:{audience}:{clientId}:{nonceDigest}
```

Where:

- `audience` is the target API/environment bound in the canonical request, e.g., `payments-api-prod`; signatures from other environments are rejected.
- `clientId` is bound to the shared secret being verified, **never taken blindly** from an unverified header.
- `nonceDigest` may be the SHA-256 of the nonce in a fixed encoding, avoiding storing raw nonces in key names.
- Omit `keyId` from the nonce namespace if the same client **must not reuse a nonce** simply by switching keys during rotation. Key ID must still be verified and included in the canonical request per contract.

Fully specify `X-Nonce` validity: sufficient randomness from a CSPRNG (e.g., at least 128 bits), fixed encoding, length bounds, rejection of duplicate/CRLF headers, and no silent normalization differences between client and gateway. A verifier trusts only fields bound by HMAC and validated by the key resolver.

### 5.2 Redis Example (Single Authoritative Primary)

```redis
SET hmac-replay:v1:<audience>:<clientId>:<nonceDigest> "1" NX EX 660
```

Semantics on a single Redis instance executing the command: write **only if key does not exist**, simultaneously setting TTL. Return `OK` means claimed; nil with `NX` means already exists; errors/timeouts must map to `UNAVAILABLE`. Avoid `GET` then `SET` because concurrent requests can both observe an empty key.

Do not confuse **single-primary atomicity** with zero data loss across failovers: Redis can replicate asynchronously, so an acknowledged claim can vanish if the primary fails before the replica receives it. Even synchronous multi-replica setups or persistence configurations require checking actual durability boundaries. For financial or irreversible operations, consider storage with **unique constraints and durable transactions** (or an equivalent proven design), paired with business-layer idempotency.

### 5.3 Choosing TTL to Cover the Entire Acceptance Window

Suppose the verifier accepts:

```text
abs(now_epoch_seconds - signed_timestamp) <= 300
```

That gives a maximum skew window of ±300 seconds. A request timestamped **300 seconds in the future** can be accepted right now, and remain acceptable up to **600 seconds later** relative to its timestamp. If TTL is only 300 seconds from first claim, the nonce can expire while the signature remains inside the acceptance window.

Therefore, in this model, a fixed TTL must cover at least `2 × 300 = 600` seconds plus margin for inter-node clock skew, latency, and operations—for instance choosing **660 seconds** once margins are verified adequate. Dynamic TTLs can be computed from the timestamp's final expiry time, provided every node uses identical rules, includes margin, and never sets TTL to 0 or negative.

A 5-minute window is purely illustrative, not mandatory. In multi-cluster or multi-region systems, clock drift and failover state loss often matter far more than a few dozen seconds of TTL.

### 5.4 Durability, Consistency, and Load Resilience

- **Shared source of decision across all instances:** if A and B use independent caches, each can claim the same nonce. Sticky routing lowers collisions yet provides no guarantee when routes shift or instances restart.
- **Write ordering:** verify MAC and syntax before writing the nonce. Writing beforehand lets attackers occupy nonces or exhaust memory with invalid-signature traffic.
- **No eviction before security expiry:** replay caches must not evict keys whose TTL has not elapsed. Monitor capacity, key count, rejected writes, and memory pressure.
- **Load limits:** enforce request size limits, validation, rate limits, and bounded timeouts so attackers cannot trigger resource amplification.
- **Failover:** run drills where an ACKed claim is followed by failover; the system must recognize and handle state-loss risk rather than assuming records survive.
- **Multi-region:** in active-active setups, ensure uniqueness checks span all regions sharing a namespace, or bind audience/region explicitly in signatures and routing; eventual replication alone does not give global uniqueness.

## 6. Java 17 Example: Representing Store Errors Explicitly

The example below illustrates the **anti-replay step after HMAC validation succeeds**, not a full HTTP filter. `VerifiedRequest` must be produced solely by the verification pipeline after checking key, HMAC over canonical request, signed timestamp/nonce, and field formatting. Authorization runs after `CONTINUE`.

```java
import java.time.Clock;
import java.time.Duration;

public final class ReplayGate {
    private ReplayGate() {}

    private static final long WINDOW_SECONDS = 300L;
    private static final Duration NONCE_TTL = Duration.ofSeconds(660L);

    public record VerifiedRequest(
            String audience,
            String clientId,
            String nonce,
            long signedAtEpochSeconds) {
    }

    public record ReplayKey(
            String audience,
            String clientId,
            String nonce) {
    }

    public enum ClaimResult {
        CLAIMED,
        ALREADY_USED
    }

    public enum Decision {
        CONTINUE,
        REJECT_TIMESTAMP,
        REJECT_REPLAY,
        REJECT_STORE_UNAVAILABLE
    }

    // All claims must be atomic, shared, and TTL-backed.
    // Never silently return CLAIMED when the store loses connectivity.
    public interface ReplayStore {
        ClaimResult claimOnce(
                ReplayKey key, Duration ttl)
                throws ReplayStoreUnavailableException;
    }

    public static final class ReplayStoreUnavailableException
            extends Exception {
        public ReplayStoreUnavailableException(String message) {
            super(message);
        }
    }

    public static Decision checkAndReserve(
            VerifiedRequest request,
            ReplayStore store,
            Clock clock) {

        // In production, request must come internally from
        // the HMAC verifier and input validation pipeline.
        if (request == null || request.audience() == null
                || request.clientId() == null
                || request.nonce() == null
                || request.nonce().isBlank()) {
            return Decision.REJECT_TIMESTAMP;
        }

        long now = clock.instant().getEpochSecond();
        long signedAt = request.signedAtEpochSeconds();

        // Timestamp is MAC-protected; used only after signature matches.
        if (signedAt < now - WINDOW_SECONDS
                || signedAt > now + WINDOW_SECONDS) {
            return Decision.REJECT_TIMESTAMP;
        }

        ReplayKey key = new ReplayKey(
                request.audience(), request.clientId(), request.nonce());

        try {
            ClaimResult result = store.claimOnce(key, NONCE_TTL);
            if (result == ClaimResult.CLAIMED) {
                return Decision.CONTINUE;
            }
            if (result == ClaimResult.ALREADY_USED) {
                return Decision.REJECT_REPLAY;
            }
            // Null or unknown outcomes must also fail closed.
            return Decision.REJECT_STORE_UNAVAILABLE;
        } catch (ReplayStoreUnavailableException ex) {
            return Decision.REJECT_STORE_UNAVAILABLE;
        }
    }
}
```

A Redis adapter can map `SET key "1" NX EX 660` to the outcomes above. Configure sensible timeouts, govern connection pools, and ensure errors never turn into `CLAIMED` inside the adapter. Unexpected exceptions must cause the global exception handler to **reject the request**, never bypass the filter and invoke the business handler.

**Scope of the example:** this code omits HMAC-SHA256 verification, audience/key ID binding, path/query/header/body canonicalization, and real Redis operations. Those must be tested consistently from client through proxy/gateway to verifier. For endpoints requiring atomicity between replay claim and business side effect, design dedicated transaction/idempotency logic; claiming a nonce in an independent store **does not create an exactly-once distributed transaction**.

## 7. When the Store Fails, How Should the Client Retry?

A dangerous misconception is “if the store times out, let the request through because HMAC is valid.” The problem is being unable to know whether the request was already received. Another bug is deleting the nonce record when business logic fails, giving old request copies a chance to pass again.

Distinct scenarios to handle:

| Server-Side State | What the Client Sees | Proper Recovery |
| --- | --- | --- |
| Store never received claim request | `503` or timeout | Retry after recovery; generate new timestamp/nonce/signature if old request expired |
| Store wrote nonce yet ACK was lost | `503` or timeout | Retrying with the same nonce may be rejected as replay even though business logic **never ran**; use status/idempotency info to decide |
| Store claim succeeded, business logic had not started before server crash | Timeout | Nonce is spent, action may not have run; client needs a retry flow keyed by business ID |
| Store claim succeeded, business logic completed yet response was lost | Timeout | Must not create a second transaction; query status by operation ID/idempotency key |
| Store lost nonce record during failover | Possibly no visible error | Risk of re-running request; require durable storage and business idempotency |

For transfer creation commands, also sign an **`Idempotency-Key`** or transaction ID in the canonical request contract and persist business state under that key in a suitable durable datastore. On retry, a client can generate a fresh nonce/timestamp/HMAC while keeping the same idempotency key for the **same transaction**, allowing the business layer to return the existing outcome or block duplicate execution. Never reuse one idempotency key across two different payloads; the server must validate the key's binding to client and payload digest.

**Nonce and idempotency solve two different problems:**

- Nonce protects the authentication window against **replaying the exact same signed message**.
- Idempotency protects **business effects** against multiple requests intending the same action, even when freshly re-signed with new nonces.

Never treat a `503` as proof that business logic definitely did not execute unless the system holds a proven end-to-end contract; provide a status query endpoint or transaction reconciliation flow. When a request stops prior to authorization/business logic due to a store error, the server knows *that* attempt never ran business logic, yet the client may have had an **earlier attempt** succeed with a lost response.

## 8. Key Rotation, Gateways, and Multiple Instances

### Key Rotation

The key resolver must check that `X-Key-Id` belongs to `X-Client-Id`, the key is active, and HMAC binds both fields per contract. During rotation, old and new keys may be accepted concurrently within a controlled transition window. Rotating keys **must not wipe the replay store** or open a fresh replay window for the same client. If the nonce namespace is `audience + clientId + nonce`, spent nonces stay blocked even if the client re-signs with another key ID. Anti-replay does not replace revoking compromised secrets.

### Reverse Proxy / Gateway

Align canonicalization before requests reach the replay gate:

- Verify the exact signed data: method, URI/query, business-impacting headers, body hash, timestamp, nonce, client, key ID, and audience.
- A gateway may alter paths, query encoding, authority, headers, or compress/decompress bodies; verification placement must match the signing contract. Never accept caller-supplied `X-Original-URI` or `X-Forwarded-*` unless the gateway strips and regenerates them from trusted sources.
- The gateway must not bypass the HMAC/replay gate via alternate routes; health-check paths must not masquerade as business endpoints.
- When the gateway verifies and the backend processes, authenticated identity must traverse a trusted internal channel; the backend ignores external `X-Authenticated-Client` headers.
- If nonces are claimed at the gateway, every gateway instance must share the same state store with appropriate guarantees; per-gateway local caches create vulnerabilities.

### Authorization Remains Mandatory

A request with a valid HMAC, valid timestamp, and fresh nonce is **not sufficient to access a resource**. Post-authentication, check whether the client has permission for the specific tenant, account, and action. Never equate “signer holds a shared secret” with “signer is allowed to execute any command.”

## 9. Monitoring and Incident Response

Because failing closed impacts availability when the store errors, detection and recovery must be fast enough without ever turning off anti-replay.

**Signals to monitor:**

| Signal | Operational Question to Answer |
| --- | --- |
| Rates of `CLAIMED` / `ALREADY_USED` / `UNAVAILABLE` | Is there a replay spike or a failing store? |
| P95/P99 latency and claim timeouts | Is the store nearing saturation or dropping connections? |
| Evictions, memory usage, TTL, and key count | Are nonces being evicted prior to window expiry? |
| Redis failover / replication lag / restarts | Is there risk of losing ACKed claims? |
| Inter-node clock skew | Are TTLs and timestamp windows still consistent? |
| Rate of requests blocked before business logic | How severely are customers impacted? |
| Count of business ops hitting duplicate idempotency keys | Are retries occurring after passing HMAC/replay checks? |

Log internal reason codes, client ID, key ID, audience, correlation ID, region/node, and check latency; consider hashing nonces if correlation is needed. Never log raw shared secrets, full Authorization headers, full requests with sensitive data, or reusable signatures. High-cardinality metrics require bounded labels; client ID typically belongs in controlled logs/traces rather than unbounded metric tags.

**Runbook when the replay store fails:**

1. Fire `UNAVAILABLE` alerts; verify all paths fail closed and no bypass exists across gateway/backend.
2. Inspect network, permissions, connection pools, capacity, timeouts, TTL/eviction settings, and replication/failover health.
3. Restore the store or fail over to a backup system **explicitly designed with matching guarantees**. Never enable local-cache fallback or skip nonce checks without an approved design.
4. If loss of claimed nonces is suspected, bound the affected window/region and audit business logs and idempotency records; revoke potentially exposed keys if needed.
5. Run multi-instance/multi-region replay verification tests before closing the incident; document root cause and preventive actions.

Enabling a circuit breaker during store outages should only fail requests fast and cleanly to shed load; **never** flip a circuit breaker into “bypass authentication” mode.

## 10. Test Suite for Replay Store Failure Scenarios

Run simulated tests at both the service level and through the actual gateway. Unit tests can use a fake store; failover, persistence, and routing tests require realistic integration environments.

| Test | Stimulus | Mandatory Result |
| --- | --- | --- |
| First request | Valid HMAC, in-window timestamp, fresh nonce | One claim succeeds; authorization runs, then business logic |
| Resend exact request | Same nonce and signature | Rejected; business logic does not execute a second time |
| Two concurrent requests | Same nonce hits two instances | Exactly one claim succeeds |
| Store disconnected | Drop connection before claim | No business logic runs, temporary error returned |
| Timeout after write | Drop ACK from store | Treated as `UNAVAILABLE`, never assumed claimed |
| Store returns null / exception | Adapter encounters indeterminate state | Fails closed |
| Redis restart / failover | After claiming a nonce | Old request must not pass while inside window; if durability fails to guarantee this, record architectural gap |
| Eviction / bad TTL | Delete replay key early and resend | Test catches exposure; fix config so replays cannot succeed |
| Node clock skew | Two nodes skewed by several seconds | Timestamp/TTL controlled; excessive skew detected |
| Multi-region | Send same nonce to two regions | At most one request accepted within shared audience scope |
| Key rotation | Re-sign same nonce with another active key | Nonce still treated as already spent |
| Invalid MAC | Fresh nonce yet invalid signature | Blocked prior to claim; does not burn replay key |
| Idempotent retry | Fresh signature/nonce, same transaction ID | Does not create duplicate business side effects |
| Store recovered | Replay request recorded prior to outage | Still rejected if inside window |
| Missing permission | Valid HMAC and fresh nonce yet unauthorized client | Authorization rejects; business logic does not run |

### Mini Lab Exercise

**Setup:** Two API instances `api-a` and `api-b` share Redis. Max clock skew 2 seconds, timestamp window ±300 seconds, nonce TTL 660 seconds. Client sends a valid transaction-creation request, then resends it to the other instance.

1. Run baseline, confirm one instance succeeds and the repeated request is rejected.
2. Replace atomic claim with `GET` then `SET` in the test environment; fire two concurrent requests and observe both passing.
3. Restore atomic claim and simulate a Redis timeout; verify **zero** business side effects occur.
4. Simulate a lost ACK after Redis wrote the key, then retry with the same nonce; discuss why the client can receive an error even if business logic did not run.
5. Resend with a fresh nonce/timestamp yet the same idempotency key, confirming no duplicate transaction is created.
6. Test failing over to a replica missing the recorded claim; assess whether current storage meets expected safety or requires more durable storage.

**Pass criteria:** every situation where the store cannot confirm uniqueness blocks the business flow; concurrency never accepts the same nonce twice; retries stay safe on business effects via idempotency; monitoring distinguishes genuine replays, store outages, and misconfigurations.

## 11. Self-Check Questions

1. Why is a valid HMAC signature insufficient to prevent someone from replaying a payment command?
2. When Redis times out right after `SET NX EX`, why must the nonce not be treated as “fresh” or “successfully claimed”?
3. What risk arises when two API instances use separate local in-memory sets, even if both verify HMAC properly?
4. Why is a nonce TTL of exactly 300 seconds insufficient when timestamps are accepted within ±300 seconds?
5. Why does atomic `SET NX EX` on one primary not automatically guarantee safety if failover can drop ACKed claims?
6. How do HMAC, nonces, and idempotency keys protect different properties?
7. How should key rotation affect spent-nonce state? Once HMAC and nonce validate, what else must be checked before business logic?

**Key takeaway:** the replay store is part of the HMAC authentication boundary. When nonce state is uncertain, the safe choice is **rejecting before executing business logic**. For true anti-replay, claims must be atomic, shared across instances, retained long enough, and backed by adequate durability/consistency; alongside this, enforce business idempotency, error monitoring, and full end-to-end gateway testing.
