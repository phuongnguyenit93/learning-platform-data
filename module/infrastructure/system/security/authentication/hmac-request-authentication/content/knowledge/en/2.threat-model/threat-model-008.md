# Clock Skew: Threat Model for HMAC Request Authentication

## 1. Why Are Clocks Part of Security?

In **HMAC HTTP request authentication with a shared secret**, the client signs an agreed **canonical request**, typically comprising method, URI, selected headers, and/or a hash of the raw body. The server looks up the secret by `keyId`, reconstructs the exact signed data, and verifies the HMAC. To prevent **replay** (resending a valid request), contracts normally require two fields:

- **Timestamp**: when the client generated the signature, bounding the period during which the server accepts the request.
- **Nonce**: a random value unique per request; the server records spent nonces and rejects a second submission.

Clocks on clients, API gateways, and server replicas can **run fast, run slow, use wrong units, or jump abruptly**. Assuming clocks are always accurate can cause the system to reject waves of legitimate requests, accept expired requests, open replay holes when nonce caches expire early, or mis-time key activation/revocation.

> **Central thesis:** Timestamp is a condition of HMAC authentication, yet a timestamp by itself does not prove a request is fresh. Only by combining **valid signature + bounded time window + atomically retained nonce for long enough + trusted server clock** does a request achieve the intended replay protection.

### Scope of This Lesson

This lesson specifically analyzes the **“Clock Skew”** threat in the **Threat Model** chapter of HMAC request authentication. Canonical request design, shared secret management, key rotation, gateway/proxy testing, and separating authentication from authorization are all examined through the lens of time. Examples use an illustrative signing contract rather than assuming a single universal HMAC standard.

## 2. System Assumptions and Assets to Protect

Suppose a platform exposes `POST /v1/transfers`, receiving partner requests through an API gateway routed to multiple replicas. The partner holds a `keyId` and a secret. The signing contract requires:

```http
POST /v1/transfers HTTP/1.1
Content-Type: application/json
X-HMAC-Key-Id: partner-17:v2
X-HMAC-Timestamp: 1795838400
X-HMAC-Nonce: 2cbe36cfeb154e97b838d5b2462d96d1
X-HMAC-Signature: <base64-of-hmac>

{"to":"account-B","amount":250000}
```

In this example, the signed string follows a fixed contract: **algorithm version, method, raw request target, required headers (including timestamp/nonce/key ID), then SHA-256 of raw body bytes**. Client and server must use identical UTF-8 rules, line delimiters, header normalization, and URI representation. The HMAC-SHA256 signature is computed from the secret and that canonical string. Timestamp is transmitted as **Unix epoch seconds**, not milliseconds, timezone-formatted strings, or gateway receipt time.

Assets and security assumptions:

| Component | What Must Be Protected / Assumed |
| --- | --- |
| Shared secret | Held only by the authorized client and server; never appears in requests or logs. |
| Signature + canonical request | Protects integrity of the exact fields in the contract; `X-HMAC-Timestamp` and `X-HMAC-Nonce` **must be inside the signature**. |
| Server clock | Reflects real time within monitored skew bounds; uses trusted system time to evaluate timestamps and key state. |
| Nonce store | Shared across replicas and regions sharing replay scope; supports atomic writes, sufficient TTL, and explicit failure policy. |
| Key store and key config | Determines which keys are permitted to **verify** at the current moment; only HMAC-verified keys map to a principal. |
| Business access permissions | Separate from HMAC authentication; a principal with a valid signature can still be denied access to another transfer/tenant. |

### Trust Boundaries

```mermaid
flowchart LR
    C[Client holding shared secret<br/>Own local clock] -->|Signed HTTP request| G[API gateway / proxy<br/>May queue or rewrite]
    G --> S1[Server replica A<br/>Clock A]
    G --> S2[Server replica B<br/>Clock B]
    S1 --> N[(Shared nonce store)]
    S2 --> N
    S1 --> K[(Key store)]
    S2 --> K
    S1 --> B[Authorization and business logic]
    S2 --> B
```

Never treat incoming internet `Date`, `X-Forwarded-*`, `X-Original-*`, or request timestamps as trusted time. A timestamp in a request is **signed client-asserted data**, meaningful only when the server compares it against its own clock. Passing over TLS protects transit, yet does not make client clocks accurate or replace replay checks.

## 3. What Causes Clock Skew, and What Are the Consequences?

Clock skew is not always an active attack. Many issues stem from configuration, operations, or drift across machines. Nonetheless, an attacker can **exploit** these discrepancies by replaying captured requests or attempting to influence time-sync services if they possess suitable network/infrastructure access.

| ID | Threat Source or Scenario | Impact on HMAC Authentication | Primary Control |
| --- | --- | --- | --- |
| T1 | Client clock runs 7 minutes slow, server accurate | Validly signed requests rejected as too old; can cause widespread integration outages. | Sync client clocks, report skew in a controlled way, never auto-expand the window. |
| T2 | One server replica clock runs 6 minutes fast/slow vs. cluster | Same request succeeds on one node and fails on another; slow node accepts timestamps an accurate node considers expired. | Monitor per-node offset, pull out-of-bounds nodes from verification, sync via NTP/chrony or equivalent. |
| T3 | Attacker captures a validly signed request and resends it | If server checks only timestamp, the request can be processed repeatedly within the allowed window. | Unique nonce stored atomically in a shared store; add business idempotency. |
| T4 | Nonce TTL set to half the acceptance window | Nonce expires while timestamp remains valid, enabling replay once cache loses the record. | Size TTL for the **entire period the timestamp can remain valid**, with margin for inter-node skew. |
| T5 | NTP loses sync, clock steps backward after nonce expiry | Old timestamps can become acceptable again; TTL guarantees relying on monotonic time break. | Alert on clock steps/offsets, fail closed when clock is untrusted, use stable reference clocks. |
| T6 | Client sends epoch **milliseconds** while server reads **seconds**, or loose timestamp parsing | Signature may match yet time checks fail, break compatibility, or overflow on careless parsing. | Mandate a single unit, validate syntax/range, use 64-bit integers. |
| T7 | Proxy queues request for long; gateway and backend check at different times | Signed request ages past window mid-flight; outcome depends on verification point and timing. | Fix clear verification point, bound queue/latency, measure delay, never mutate header timestamps. |
| T8 | Clock is wrong during key rotation or expiration | A key due for revocation can stay accepted on a slow node; new clients can be rejected on a fast node. | Manage keys by status and trusted timestamps, monitor all replicas, enforce revocation across every node. |

**Attacker capabilities to distinguish:** An actor who eavesdrops/captures **one signed request** cannot alter `X-HMAC-Timestamp` or nonce if both are in the canonical request, unless they know the secret. Yet they can replay the **exact request verbatim**. An actor who obtains the secret can sign fresh timestamps and nonces; at that point HMAC no longer proves the legitimate partner—you must revoke and rotate the secret rather than relying on time checks.

## 4. Analyzing Time Windows and Replay

### 4.1 Timestamp Acceptance Condition

Let `t_req` be Unix epoch seconds in the signed header, `t_srv` be Unix epoch seconds at the verifier, and `W` be the allowed skew in seconds. The common symmetric rule is:

\[
|t_{srv}-t_{req}| \le W
\]

For example, with `W = 300` seconds (5 minutes), when the server clock reads `12:00:00`:

| Request Timestamp | Offset vs. Server | Time Check Result |
| --- | ---: | --- |
| `11:54:59` | -301 seconds | Rejected: too old. |
| `11:55:00` | -300 seconds | Accepted right at past boundary. |
| `12:00:00` | 0 seconds | Accepted. |
| `12:05:00` | +300 seconds | Accepted right at future boundary. |
| `12:05:01` | +301 seconds | Rejected: too far in the future. |

This is only the **time condition**, not approval to execute: secret, signature, nonce, key status, and permissions must still be checked. To shrink future-dated timestamp risk, a contract may choose **asymmetric bounds** (e.g., 300 seconds past, 30 seconds future); both client and server must know this rule explicitly.

### 4.2 Why a ±5-Minute Window Can Span 10 Minutes

Suppose at `12:00:00` the server receives a request timestamped `12:05:00` with a valid HMAC. This timestamp sits at the **future boundary**, so it can be accepted. Without a nonce store, the exact same request continues passing the time check until the server clock hits `12:10:00` — roughly **10 minutes** after initial acceptance.

```text
Server clock: 12:00          12:05                    12:10
                |-------------|-------------------------|
Timestamp:     [request stamped 12:05]
                ^                                      ^
       earliest valid (first)                    latest valid

With W = 300 s:
earliest_accepted_server_time = t_req - 300 s
latest_accepted_server_time   = t_req + 300 s
maximum_lifetime              = 600 s
```

Hence, a **300-second nonce TTL is insufficient** when future timestamps are accepted. If the nonce is deleted at `12:05:00` while the timestamp stays valid until `12:10:00`, the old request can slip past the nonce store a second time. Even if normal clients always sign near current time, the server must size anti-replay for the **worst case permitted by its own contract**.

### 4.3 Nonce TTL Across Multiple Replicas with Small Skew

Suppose every verifying server is monitored to keep actual clock skew within `E` seconds, plus `D` seconds margin for delay between check and nonce persistence or processing lag. An operationally sound conservative bound for a symmetric window is:

\[
TTL_{nonce} \ge 2W + 2E + D
\]

Why `2E`? A fast replica at `+E` can accept a `+W` future timestamp early; later, a slow replica at `-E` can still treat that timestamp as valid for up to `2E` additional real-time seconds. For example, with `W = 300 s`, `E = 2 s`, `D = 10 s`: at least `614 s` is needed; **`630 s`** can be configured for margin. This bound assumes **controlled invariants**; if clocks step backward significantly or store TTLs are unreliable, the guarantee breaks. The system must stop accepting requests when time integrity can no longer be confirmed.

The nonce store must support atomic writes such as:

```redis
SET hmac:nonce:partner-17:v2:2cbe36cfeb154e97b838d5b2462d96d1 1 NX EX 630
```

`NX` accepts only on first write; `EX` binds the lifetime in the same operation. The nonce namespace should bind to the **verified key ID or principal** and be shared across all servers covering the same replay scope. Avoid separate `GET` then `SET` because concurrent requests can both pass. When the nonce store is down, **fail closed**: never run business logic solely because signature and timestamp are valid.

> **Anti-replay is not idempotency:** two requests with different nonces performing the same money transfer can both pass verification. Business logic needs an idempotency key bound to principal and payload, along with transactional result tracking to prevent duplicate execution.

## 5. How Must Time Be Checked in the HMAC Flow?

```mermaid
flowchart TD
    A[HTTP request hits verification point] --> B[Limit body/headers; read raw target + raw body]
    B --> C{Required headers present and timestamp format valid?}
    C -- No --> R[Reject before business logic]
    C -- Yes --> D{Node clock healthy?}
    D -- No --> T[Pause verification / 503]
    D -- Yes --> E{Timestamp inside contract window?}
    E -- No --> R
    E -- Yes --> F[Look up key permitted to verify]
    F --> G[Rebuild canonical request, compute and compare HMAC]
    G --> H{Signature valid?}
    H -- No --> R
    H -- Yes --> I{Atomic nonce reserve succeeds?}
    I -- Duplicate --> R
    I -- Store error --> T
    I -- Fresh --> J[Attach principal to context]
    J --> K{Authorized?}
    K -- No --> U[403 Forbidden]
    K -- Yes --> L[Execute business logic with idempotency]
```

1. **Read the request at the right HTTP layer:** capture raw method/URI/headers/body per signing contract. Proxies can alter URI, headers, or body; verify at the gateway prior to rewriting or ensure the backend receives original data over a trusted channel. Do not reconstruct queries from a parsed map.
2. **Validate timestamp syntax:** require exactly one header, an unsigned decimal integer representing epoch seconds, bounded in length and safe from overflow. Reject ISO-8601 or milliseconds if the contract specifies seconds. Avoid interpreting epoch seconds through local timezones.
3. **Check clock health:** use only synchronized system time with monitored offsets. Take **one time snapshot** to evaluate the request, avoiding multiple clock reads within one decision during clock adjustments.
4. **Check the window:** reject timestamps too old or too far in the future. Never overwrite the timestamp header with `now` to “rescue” a request, as changing it invalidates signed contents.
5. **Compute and compare HMAC:** timestamp, nonce, `keyId`, and all agreed fields must enter the canonical request. Strictly decode the signature and compare bytes using timing-leak-resistant comparison. Secrets and body bytes must not be logged arbitrarily.
6. **Reserve nonce before business logic:** only after signature validation; the operation must be atomic and shared across all relevant replicas. Handle store disconnects by failing closed.
7. **Authorize separately:** HMAC authenticates the holder of the shared secret; permissions on endpoint, tenant, account, or amount must be enforced at the authorization/application layer.

### Java Example: Decoupling Clock Checks for Testability

Using `java.time.Clock` enables swapping clocks in unit tests without altering host system time. The snippet below checks timestamps only; it is **not a complete HMAC verifier**. Length and format limits are illustrative for an epoch-seconds contract; agree on exact rules with clients before deploying.

```java
import java.time.Clock;
import java.time.Instant;

enum TimeVerdict {
    OK, BAD_FORMAT, TOO_OLD, TOO_FAR_IN_FUTURE, CLOCK_UNHEALTHY
}

interface ClockHealth {
    // Tracks real time sync/offset; false when node is no longer trustworthy.
    boolean isHealthy();
}

final class HmacTimestampPolicy {
    private static final long MAX_PAST_SECONDS = 300;
    private static final long MAX_FUTURE_SECONDS = 300;

    private final Clock clock;
    private final ClockHealth clockHealth;

    HmacTimestampPolicy(Clock clock, ClockHealth clockHealth) {
        this.clock = clock;
        this.clockHealth = clockHealth;
    }

    TimeVerdict evaluate(String signedTimestamp) {
        if (!clockHealth.isHealthy()) return TimeVerdict.CLOCK_UNHEALTHY;

        // Canonical decimal epoch seconds, unsigned, no leading zeros.
        if (signedTimestamp == null
                || !signedTimestamp.matches("(0|[1-9][0-9]{0,11})")) {
            return TimeVerdict.BAD_FORMAT;
        }

        final long requestSeconds;
        try {
            requestSeconds = Long.parseLong(signedTimestamp);
        } catch (NumberFormatException ex) {
            return TimeVerdict.BAD_FORMAT;
        }

        long serverSeconds = Instant.now(clock).getEpochSecond();

        if (requestSeconds < serverSeconds - MAX_PAST_SECONDS) {
            return TimeVerdict.TOO_OLD;
        }
        if (requestSeconds > serverSeconds + MAX_FUTURE_SECONDS) {
            return TimeVerdict.TOO_FAR_IN_FUTURE;
        }
        return TimeVerdict.OK;
    }
}
```

`ClockHealth` must connect to real host/VM time synchronization telemetry with an explicit offset threshold, never returning a hardcoded `true`. `Clock.systemUTC()` prevents timezone confusion when reading timestamps, yet **does not prove the host clock is accurate**. Use **wall-clock** time for comparing timestamps; use **monotonic** clocks for timeouts, retry delays, or intra-process latency measurements. Never use `System.nanoTime()` as epoch seconds.

Example test using a fixed clock:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock serverClock = Clock.fixed(
        Instant.parse("2026-11-28T12:00:00Z"), ZoneOffset.UTC);
HmacTimestampPolicy policy = new HmacTimestampPolicy(serverClock, () -> true);

long now = serverClock.instant().getEpochSecond();
assert policy.evaluate(Long.toString(now - 300)) == TimeVerdict.OK;
assert policy.evaluate(Long.toString(now + 300)) == TimeVerdict.OK;
assert policy.evaluate(Long.toString(now - 301)) == TimeVerdict.TOO_OLD;
assert policy.evaluate(Long.toString(now + 301)) == TimeVerdict.TOO_FAR_IN_FUTURE;
```

The HTTP adapter must verify the timestamp header appears **exactly once** and the signed string retains the exact incoming value. `assert` in the example merely illustrates expectations; in test frameworks, use assertions that always execute. A real HMAC verifier must still handle secrets, canonical requests, signatures, and nonces per the full flow above.

## 6. How Does Clock Skew Impact Key Rotation and Gateways?

### 6.1 Key Rotation and Revocation

When rotating from `partner-17:v2` to `partner-17:v3`, the server may allow both keys to **verify** during a controlled transition period. If node A runs fast and node B runs slow, the cutoff for stopping `v2` can diverge: clients see flaky failures, or someone holding the old secret keeps signing requests accepted by B past the intended revocation time.

Mitigation: map `keyId` to key state and `notBefore`/`notAfter` bounds from a centralized key management source; all nodes must enforce the same policy with healthy clocks. **Never use a client-supplied timestamp to decide whether an expired key is still usable**: a newly sent request bearing a past timestamp signed with a revoked secret must still be rejected based on the key's current status. When a secret leaks, revoke immediately regardless of any remaining overlap window. Partner permission updates must also apply independently of signatures.

### 6.2 Proxies/Gateways with Queues and Request Transformations

Signing time, gateway receipt time, and backend verification time can diverge. For example, if a client signs at `12:00`, the gateway queues the request for 4 minutes, and the backend takes another 2 minutes: the backend at `12:06` rejects under a 5-minute past window even though request and secret are valid. Fix this by bounding queues, measuring real latency, and having clients retry by **re-signing with a fresh timestamp and nonce**—never silently widen the window indefinitely.

If the gateway verifies HMAC, the backend may trust only the internal principal created by the gateway over an authenticated channel, after stripping spoofed client headers. If the backend verifies HMAC, the gateway must preserve the raw request target/body or pass protected original metadata; path rewrites, `Content-Encoding` changes, and body parse/re-serialization break the canonical match. Adding an `X-Forwarded-Date` header does not solve clock skew because clients can spoof that value unless the gateway enforces dedicated trust controls.

In either design, all instances making **time decisions and signature checks** must stay consistent on UTC reference, epoch units, acceptance windows, and key configuration. Unix epoch seconds are independent of display timezones; bugs normally come from bad conversions or desynchronized clock sources, not user timezone changes.

## 7. Detection and Operational Response When Clocks Are Untrusted

### Preventive Monitoring

- **Per node/region:** offset against reference time source, NTP/chrony or equivalent sync daemon status, last successful sync, clock step events, freshly booted hosts, or snapshot restores.
- **Per authentication outcome:** counts/rates of `timestamp_too_old`, `timestamp_future`, `bad_timestamp_format`, `invalid_hmac`, `nonce_replay`, `nonce_store_error`; slice by key/tenant using controlled labels to avoid cardinality explosions.
- **Per request path:** delta between gateway receipt and verification start, queue latency, regions/replicas with outlier error rates, key rotation cutover points.

Log only the request's claimed timestamp, server receipt time, computed delta, request/correlation ID, and key ID as needed for diagnostics. Never log secrets, full signatures, raw nonces unless strictly required, or sensitive bodies. Avoid returning error details to clients that expose key state or secret config; return a generic `401` when authentication fails.

### Reference Response Runbook

1. **Scope the failure:** is it affecting one client, one replica, or the entire cluster? Check timestamp units, host offsets, and proxy delay. Do not blame “client clock skew” when only a single node is failing.
2. **Isolate unhealthy-clock nodes:** drain the node from verification traffic or switch to **fail-closed** when trusted time is unavailable. For time-infrastructure failures, returning `503 Service Unavailable` lets clients retry per policy rather than accepting unverified requests.
3. **Restore and verify:** resync clocks, inspect nonce store state and key rotation state, cross-check test vectors/clocks across replicas; return nodes to traffic only after offsets stabilize below threshold.
4. **Audit impact:** check for duplicate transactions, rejected requests, or old keys accepted unexpectedly; apply idempotency and business reconciliation if necessary.

No single `W` fits every API. Larger `W` reduces latency/skew failures yet widens the replay window if nonces are lost or disabled; smaller `W` tightens temporal safety yet makes slow requests fail more easily. Choose `W` based on allowed clock skew, real latency, business sensitivity, and nonce store reliability; measure beforehand and monitor after rollout.

## 8. Scenario-Based Threat Model Testing

| Case | How to Construct Test Condition | Security Expectation |
| --- | --- | --- |
| C01 — Window boundaries | Use `Clock.fixed` and request timestamps at `now-300`, `now+300`, `now-301`, `now+301`. | First two pass time checks; outer two are rejected. |
| C02 — Slow client clock | Simulate client clock 7 minutes behind, still computing valid HMAC. | Rejected on timestamp; no principal created, no nonce reserved, no business logic run. |
| C03 — Skewed replicas | Node A on accurate clock, node B 6 minutes slow; send same request across time window. | Discrepancy detected; node B must stop verifying once outside health threshold. |
| C04 — Short nonce TTL | Allow `±300 s`, expire nonce after 300 s, replay before `t_req+300`. | Test catches the hole; final config retains nonce across the full window. |
| C05 — Concurrent replay | Send same signed request to two replicas in the same millisecond. | At most one atomic reserve succeeds; business logic never runs twice. |
| C06 — Backward clock jump | Step node clock backward after recent verification, or mark clock health unhealthy. | Node stops accepting; does not keep relying on TTL assumptions built for steady clocks. |
| C07 — Wrong timestamp unit | Send epoch milliseconds, negative numbers, non-numeric strings, duplicate headers. | Rejected for bad format/range or out-of-window; no integer overflow. |
| C08 — Mutated signed fields | Edit timestamp or nonce without re-signing; alter path/body through proxy. | HMAC mismatch; server never uses untrusted metadata to “repair” signatures. |
| C09 — Slow gateway | Delay valid request in queue past the time window. | Rejected per contract; queue latency observed, client retries with fresh timestamp/nonce. |
| C10 — Old key and slow clock | Revoke key `v2`, send `v2`-signed request to a lagging replica. | Revoked key rejected based on current state even if timestamp sits inside window. |
| C11 — Nonce store outage | Drop connection to nonce store after HMAC validates. | Fails closed, no business execution; emits metrics/alerts. |
| C12 — Valid HMAC, missing permission | Partner validly signs request targeting another tenant's account. | HMAC verifies, yet authorization returns `403` per policy. |

For integration tests, run at least one **client → gateway → multiple replicas → shared nonce store** pipeline and deliberately vary latency/offsets in test environments. Never alter production host clocks to test cases; use clock injection, isolated sandboxes, or controlled fault injection. Test vectors must pin exact method, raw URI, headers, raw body bytes, canonical string, and expected HMAC to distinguish timing bugs from canonicalization bugs.

## 9. Scenario Exercise

**Prompt:** A partner API enforces a `±5 minute` timestamp window and a `5 minute` nonce TTL. The client signs at `14:05:00` and the server first receives it at `14:00:00`. Signature, key, and nonce are all valid. At `14:06:00`, an attacker replays that exact signed request; the nonce store purged the record at `14:05:00`.

**Analysis:** The initial request passed the time check because its timestamp sat at the **future boundary**. At `14:06:00`, the timestamp is only 1 minute behind the server clock, still inside the ±5-minute window. Because the nonce expired, the system fails to recognize the duplicate. Without idempotency, business logic can execute a second time. The fix is **sizing nonce TTL to cover the full window plus inter-node skew**, keeping reserve operations atomic, and monitoring clock health; side-effecting operations also require idempotency.

### Self-Check Questions

1. Why is a `slow clock` typically more dangerous for accepting old requests, while a `fast clock` tends to reject legitimate clients?
2. Does a signed timestamp stop verbatim replay? What stops an attacker from editing the timestamp?
3. With `W=300 s`, `E=3 s`, `D=15 s`, what is the minimum nonce TTL per the bound in this lesson?
4. Why can treating `X-Forwarded-Date` from a public request as “authoritative time” introduce a vulnerability?
5. If a node's clock is skewed yet HMAC passes, why is failing closed better than automatically widening the window?
6. Even after verifying the signature, why must the server still check `tenantId` and the principal's transfer permissions?

**Key takeaway:** Clocks directly govern HMAC signature freshness, nonce lifetime, and key rotation cutoffs. Treat clock skew as a **bounded, monitored risk**: define exact epoch seconds/acceptance windows, synchronize clocks across all verification points, size nonce TTLs for the worst case, fail closed when time guarantees break, and always enforce authorization independently after authentication.
