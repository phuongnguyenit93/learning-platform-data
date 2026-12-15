# Timestamp in HMAC Request Authentication

## 1. What Problem Does a Timestamp Solve?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, an HTTP client provisioned with a **shared secret** uses HMAC to sign a **canonical request**. The canonical request may contain the method, URI, agreed headers, and/or the hash of the raw body. The server retrieves the secret from key management, reconstructs the exact signed data, and verifies the HMAC.

HMAC protects the integrity of signed components and proves the sender knows the secret. However, **HMAC does not by itself prove that a request was just created**. If an attacker copies a signed request, they can replay the exact request. The signature remains valid because the bytes have not changed.

A **timestamp** is a request component that helps the server bound when a request is accepted. In common signing contracts, the client sends the timestamp as a header and **includes that exact value in the canonical request**. The server checks two independent conditions:

1. **Integrity of the timestamp:** it was included in the HMAC-protected data, so a party without the secret cannot arbitrarily alter it while keeping a valid signature.
2. **Freshness of the timestamp:** the time declared by the client falls within an **acceptance window** relative to a trusted server clock.

Timestamp must be combined with a **nonce** to prevent replay within the window. A request with a valid timestamp and valid signature that reuses a previously seen nonce must still be rejected.

> **Key idea to remember:** Timestamp bounds *the acceptable time window*, while nonce identifies *a request already used within that window*. Both must be inside the HMAC signing contract if replay protection is desired.

This **"Timestamp"** lesson belongs to the **Request components** chapter, focusing on format, placement, how to include timestamp in the signature, server-side checks, clock skew, and nonce lifecycle. The content also connects to key rotation, proxies/gateways, and authorization to place the timestamp component properly in an HTTP authentication architecture.

### After this lesson, you should be able to

- Choose an unambiguous timestamp representation, avoiding confusion between **epoch seconds** and milliseconds, time zones, or free-form time strings.
- Explain why the server must sign/verify the **exact original timestamp string**, avoiding transformations outside the contract.
- Design and test a **time window** aligned with security, operational, and network latency needs.
- Calculate nonce TTL accounting for the full replayable duration, including future timestamps and clock skew across replicas.
- Separate timestamp checks from HMAC, nonce, **key validity**, **authorization**, and **idempotency**.
- Handle requests delayed at a gateway, unsynchronized clocks, or forged timestamps.

## 2. Timestamp Is Client-Declared Data, Not a Trusted Clock

Example header:

```http
X-HMAC-Timestamp: 1795838400
```

In this lesson's illustrative contract, this value is **Unix epoch seconds**: the number of seconds since 1970-01-01T00:00:00Z. It does not represent local time and carries no timezone offset. The number above is only to explain the contract; when sending a real request, generate a current timestamp and compare against server time at verification.

| Representation Option | Example | Error Potential |
| --- | --- | --- |
| **Unix epoch seconds** | `1795838400` | Compact, timezone-independent; must clearly state **seconds** unit, digit format, and range bounds. |
| Unix epoch milliseconds | `1795838400000` | 1,000x larger value; if the server reads it as seconds, severe errors occur. |
| ISO-8601 UTC | `2026-11-28T12:00:00Z` | Human-readable, but requires specifying precision, timezone, separators, and canonical form. |
| Local time without offset | `28/11/2026 19:00:00` | Ambiguous timezone, locale, DST, and parser behavior; discouraged as signing input. |
| Arbitrary values | `now`, `yesterday`, `+5m` | No standard meaning between client and server; must be rejected. |

**Recommended convention for the example:** accept exactly one `X-HMAC-Timestamp` as a **canonical non-negative decimal integer string**, with no `+` or `-` sign, no whitespace, and no leading zeros (except `0` itself). Also check a reasonable time range before processing. The server may impose an upper bound, such as not exceeding 9999-12-31T23:59:59Z. Document limits explicitly in the API contract; never rely implicitly on a framework's default parser.

**Do not convert local time to UTC by adding/subtracting hours when handling epoch seconds.** Epoch seconds already represent the same instant worldwide. A server displaying a different local timezone does not change the correct epoch-seconds value.

### 2.1 Timestamp is not "when the server received it"

Distinguish three instants:

- `t_signed`: when the client created the signed request, recorded in `X-HMAC-Timestamp`.
- `t_gateway`: when the gateway received the request or enqueued it.
- `t_verify`: when the verification component performs the check.

The same request can experience network delay, queuing, retries, or handoffs between gateway and backend. If policy specifies evaluating the timestamp at the backend, compare against **backend verification time**; do not substitute a client-sent header claiming gateway time. If policy verifies at the gateway before rewriting, the gateway must protect the resulting identity when forwarding to the backend.

Never take `Date` or `X-Forwarded-Date` from a public request as "authoritative time" to widen the window. Those remain forgeable inputs unless set and protected by a trusted component.

### 2.2 Which fields must be in the signature?

Consider an illustrative request:

```http
POST /v1/payments?expand=detail HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-HMAC-Key-Id: merchant-42:v3
X-HMAC-Timestamp: 1795838400
X-HMAC-Nonce: 4b55f5b2e2fd42fb9dca65b8e6c1d902
X-HMAC-Signature: <base64-full-tag>

{"amountMinor":125000,"currency":"VND"}
```

The sample contract `HMAC-REQUEST/V1` uses **HMAC-SHA256**, UTF-8 canonical request, **8 lines separated by LF, no trailing LF**:

```text
HMAC-REQUEST/V1
POST
/v1/payments?expand=detail
content-type:application/json
x-hmac-key-id:merchant-42:v3
x-hmac-timestamp:1795838400
x-hmac-nonce:4b55f5b2e2fd42fb9dca65b8e6c1d902
body-sha256:<hex-sha256-of-raw-body>
```

The last line must be replaced by the actual hex SHA-256 of **raw body bytes**, without keeping `<...>`. Client and server must agree on raw URI/query, signed headers, trimming rules, UTF-8, and line separators; the example contract does not normalize/sort queries.

```text
rawBodyHash  = lowercase_hex(SHA256(rawBodyBytes))
canonical    = exactly_eight_lines_in_UTF8_without_trailing_LF
expectedTag  = HMAC_SHA256(sharedSecretBytes, canonical)
signature    = Base64_Standard_WithPadding(expectedTag)
```

The `x-hmac-timestamp:...` line sits in the canonical request so someone without the secret **cannot replace `1795838400` with a new time** and keep the signature valid. Likewise, `nonce` must be signed; otherwise an attacker could swap an old request's nonce for a fresh value.

**Do not put `X-HMAC-Signature` into the canonical request itself** under this contract, since the signature value exists only after computing HMAC. Other headers such as `Content-Type` and `X-HMAC-Key-Id` affect body bytes/key lookup and must follow the contract. If the system uses headers carrying tenant/audience or idempotency keys that affect security, specify how to sign them and enforce corresponding permissions as well.

## 3. Timestamp Acceptance Window

### 3.1 Basic formula

Let:

- `t_req`: timestamp sent by client, in epoch seconds.
- `t_srv`: time read by verifier from a trusted server clock.
- `P`: maximum accepted age (*maximum age*), in seconds.
- `F`: maximum accepted future offset (*future allowance*), in seconds.

A request passes **time validation** only when:

\[
t_{srv} - P \;\le\; t_{req} \;\le\; t_{srv} + F
\]

Equivalently, `-F <= t_srv - t_req <= P`. This is not yet a sufficient condition to run business logic: MAC, key status, nonce, and authorization are still required.

A simple policy is **symmetric ±300 seconds** (`P = F = 300`). In sensitive APIs, an asymmetric policy may be chosen, such as **accepting requests up to 300 seconds old and only 30 seconds into the future** (`P = 300`, `F = 30`). Actual policy must be explicitly defined based on permitted clock skew, network latency, retry mechanisms, and replay risk.

With the server at **12:00:00** and policy `P = 300 s`, `F = 30 s`:

| Timestamp in Request | Difference `t_srv − t_req` | Time Check Result |
| --- | ---: | --- |
| 11:54:59 | +301 s | **Rejected** as too old. |
| 11:55:00 | +300 s | **Accepted** at exact past boundary. |
| 12:00:00 | 0 s | **Accepted**. |
| 12:00:30 | -30 s | **Accepted** at exact future boundary. |
| 12:00:31 | -31 s | **Rejected** as too far in the future. |

### 3.2 A wider window is not necessarily better

Increasing `P` from 5 minutes to 30 minutes helps requests delayed in the network/queue pass more easily, but also widens the window during which a signed request can be replayed **if the nonce store is lost, TTL is misconfigured, or anti-replay fails**. Decreasing `P` too aggressively causes legitimate clients with slow networks, long queues, or clock drift to be rejected en masse.

Increasing `F` is not free either: a timestamp at the future boundary can **become valid early** and **remain valid longer** from the moment it is first accepted. That is why the nonce TTL formula must account for both `P` and `F`.

**Operational recommendation:** start from measured P95/P99 latency, allowed clock skew limits, and retry needs; define `P`/`F` explicitly; monitor expired/future errors and queue latency before tuning policy. Never let the client send a "skew allowance" header to widen the window.

### 3.3 Time boundaries and sub-second precision

In an epoch-seconds contract, the client writes an integer number of seconds. Java's `Clock.instant()` has nanosecond precision; if the server calls `clock.instant().getEpochSecond()`, time is truncated to whole seconds. Inclusive `<=` vs. strict `<` boundaries must be consistent in code and tests.

Take one `Instant now = clock.instant()` and use **the same snapshot** for timestamp checks and corresponding key-validity checks, avoiding reading the clock again right as a boundary is crossed or the clock is stepped. A snapshot does not make a machine's clock accurate on its own; servers still need time-sync health monitoring.

## 4. Timestamp Must Be Paired with Nonce to Prevent Replay

### 4.1 Replay attack when only timestamp is checked

Suppose a client sends a signed request at 12:00:00. An attacker captures the exact request and resends it at 12:01:00. If the server checks only HMAC and timestamp within `P = 300`, both requests can pass authentication because the signature is unchanged and the new request is only 60 seconds behind.

To block the second attempt, the client generates a **fresh nonce per request**, and the server must record used nonces using an **atomic write-if-absent** operation within the same client/principal scope. The nonce must appear in the canonical request so it cannot be altered while preserving the old signature.

For example, a nonce is **16 cryptographically random bytes**, sent as **32 hex characters**. All replicas protecting an API must share a common nonce store or consistent anti-replay mechanism across processing zones.

```redis
SET hmac:nonce:merchant-42:v3:4b55f5b2e2fd42fb9dca65b8e6c1d902 1 NX EX 360
```

`NX` makes nonce creation succeed only if it does not yet exist; `EX 360` sets a 360-second TTL atomically. This is an example for policy **`P = 300`, `F = 30`, small monitored node skew, and suitable safety margin**. Do not blindly use 360 seconds for every contract.

The server reserves the nonce **after the HMAC signature is valid and before running business logic**. If the nonce already exists, reject the request. If the nonce store is unreachable, **fail closed** per policy (e.g., return `503` for infrastructure failure); never accept a request just because the MAC is valid.

### 4.2 Computing nonce TTL over the full lifetime

A timestamp `t_req` can be accepted at the earliest when the server clock reads `t_req − F`, and at the latest when the server clock reaches `t_req + P`.

Therefore, assuming no clock skew or sudden jumps, **the maximum duration from earliest acceptance until the timestamp expires** equals:

\[
TTL_{base} \ge P + F
\]

Examples:

| Policy | `P` | `F` | Maximum Lifetime |
| --- | ---: | ---: | ---: |
| Symmetric ±5 minutes | 300 s | 300 s | **600 s** |
| Asymmetric: 5 min past, 30 s future | 300 s | 30 s | **330 s** |
| No future allowed, 2 min past | 120 s | 0 s | **120 s** |

In a multi-replica system, each node's clock may drift from real time by up to `E` seconds; nonce reservation adds processing/latency margin `D`. A conservative operational bound is:

\[
TTL_{nonce} \ge P + F + 2E + D
\]

For instance, with `P = 300 s`, `F = 30 s`, `E = 2 s`, `D = 10 s`, `TTL >= 344 s`. You can configure **360 seconds** for extra headroom. This figure is safe only under **the assumption that inter-node offsets are bounded and the nonce store honors TTL properly**. If clocks jump backward, a replica drifts excessively, or the nonce store suffers abnormal eviction, the system must detect it and stop serving authentication on untrusted nodes.

**Common mistake:** symmetric ±300-second policy with a 300-second nonce TTL. A request carrying a timestamp at the future boundary can be accepted early and still remain valid after the nonce expires. An attacker can replay the exact request and bypass the nonce store once the record vanishes.

### 4.3 Nonce and idempotency solve two different problems

- **Nonce store** blocks resending the exact same nonce within the protection scope, preventing replay of signed requests.
- **Idempotency key** safely handles requests with **different nonces but the same business intent**, e.g., a client retrying a payment after losing the response.

Two requests with different nonces and timestamps yet identical `amountMinor` and `destinationAccount` can both pass HMAC authentication and anti-replay. If business logic must prevent creating two transactions, enforce idempotency bound to principal, operation, and relevant payload.

## 5. At Which Step Does the Server Verify the Timestamp?

```mermaid
flowchart TD
    A[HTTP request arrives at verification point] --> B[Enforce size limits and single-valued headers]
    B --> C[Read raw method, URI, body, and timestamp string]
    C --> D{Verifier clock trustworthy?}
    D -- No --> Y[Fail-closed / 503]
    D -- Yes --> E{Timestamp valid format and within window?}
    E -- No --> X[Reject authentication]
    E -- Yes --> F[Look up verification-allowed key by keyId]
    F --> G[Build canonical bytes with timestamp + nonce]
    G --> H[Compute HMAC and compare tag]
    H --> I{Signature matches?}
    I -- No --> X
    I -- Yes --> J{Atomic nonce reservation succeeds?}
    J -- Infra error --> Y
    J -- Duplicate --> X
    J -- Fresh --> K[Create principal from key metadata]
    K --> L{Authorized for action and resource?}
    L -- No --> M[403/404 per policy]
    L -- Yes --> N[Execute business logic with idempotency]
```

This sequence **checks timestamp format and window early** to reject invalid requests without spending CPU on MAC computation. However, until HMAC matches, the timestamp remains client-declared input: never use it to create a principal, grant permissions, or mutate business state.

Implement the flow with these principles:

1. **Headers appear exactly once:** verify `X-HMAC-Timestamp`, `X-HMAC-Nonce`, `X-HMAC-Key-Id`, and `X-HMAC-Signature` are neither missing nor duplicated; reject merged headers or values with ambiguous CR/LF.
2. **Preserve the exact signed value:** after format validation, use **the exact timestamp string per contract** to build the canonical request. Do not parse into `Instant` and reformat as ISO text or add padding.
3. **Read time from a trusted server source:** check time-sync/clock health before accepting; avoid substituting proxy/client-declared timestamps for the server clock.
4. **Never let clients dictate policy:** `P` and `F` are server configurations; they may vary by endpoint/partner, but must be centrally controlled and contract-stable.
5. **Signature and key:** retrieve algorithm/secret by `keyId` server-side; reject revoked keys or mismatched audience; compare MACs with a timing-resistant primitive like `MessageDigest.isEqual`.
6. **Nonce and permissions:** reserve nonce only after valid signature. Create principal only after passing anti-replay, then check action/scope, tenant, resource, and business preconditions. HMAC and timestamp do not grant authorization.
7. **Error responses:** key/signature/timestamp errors may return `401` with a generic message; contract syntax errors may return `400`; clock/nonce-store infrastructure failures should fail closed, e.g., `503`. Track specific causes in internal metrics/logs without leaking secrets.

## 6. Java 17+ Example: Timestamp Policy Separated from the HMAC Verifier

Using `java.time.Clock` lets unit tests replace the real clock with a fixed clock. The snippet below **checks only the timestamp** under illustrative policy `P = 300 seconds`, `F = 30 seconds`; HMAC, key rotation, raw request parsing, nonce reservation, and authorization remain handled by other components.

### 6.1 Checking format, range, and window

```java
import java.time.Clock;
import java.time.Instant;
import java.time.DateTimeException;
import java.util.Objects;
import java.util.regex.Pattern;

enum TimestampVerdict {
    OK, BAD_FORMAT, TOO_OLD, TOO_FAR_IN_FUTURE, CLOCK_UNTRUSTED
}

interface ClockHealth {
    // Monitors real host/VM time synchronization.
    boolean isHealthy();
}

final class SignedTimestampPolicy {
    private static final long MAX_AGE_SECONDS = 300;
    private static final long MAX_FUTURE_SECONDS = 30;

    // Bounded within Unix epoch seconds up to year 9999.
    private static final long MAX_TIMESTAMP = 253402300799L;
    private static final Pattern EPOCH_SECONDS =
            Pattern.compile("(0|[1-9][0-9]{0,11})");

    private final Clock clock;
    private final ClockHealth clockHealth;

    SignedTimestampPolicy(Clock clock, ClockHealth clockHealth) {
        this.clock = Objects.requireNonNull(clock);
        this.clockHealth = Objects.requireNonNull(clockHealth);
    }

    TimestampVerdict evaluate(String signedTimestamp) {
        if (!clockHealth.isHealthy()) return TimestampVerdict.CLOCK_UNTRUSTED;
        if (signedTimestamp == null
                || !EPOCH_SECONDS.matcher(signedTimestamp).matches()) {
            return TimestampVerdict.BAD_FORMAT;
        }

        final long seconds;
        try {
            seconds = Long.parseLong(signedTimestamp);
        } catch (NumberFormatException e) {
            return TimestampVerdict.BAD_FORMAT;
        }
        if (seconds > MAX_TIMESTAMP) return TimestampVerdict.BAD_FORMAT;

        Instant requestTime = Instant.ofEpochSecond(seconds);
        Instant serverNow = clock.instant(); // Read once only

        if (requestTime.isBefore(serverNow.minusSeconds(MAX_AGE_SECONDS))) {
            return TimestampVerdict.TOO_OLD;
        }
        if (requestTime.isAfter(serverNow.plusSeconds(MAX_FUTURE_SECONDS))) {
            return TimestampVerdict.TOO_FAR_IN_FUTURE;
        }
        return TimestampVerdict.OK;
    }
}
```

In the code above:

- The regex requires the timestamp to be a **canonical decimal integer string**, with no spaces, `+`, `-`, or leading zeros. The value cap blocks strings representing absurdly far dates.
- `Instant.ofEpochSecond` interprets the value in UTC epoch; it does not read the machine's default timezone.
- `isBefore` / `isAfter` make both bounds **inclusive**: timestamps equal to `now − 300` or `now + 30` still pass.
- `ClockHealth` must reflect actual time-sync telemetry, never return a hardcoded `true` in production. `Clock.systemUTC()` does not guarantee the server clock is properly synchronized.
- Misconfigurations or untrusted clocks must **fail closed**, rather than widening the window automatically. Production adapters must also bound size and syntax of all headers immediately at the HTTP adapter.

**Critical limitation:** this code does not prove the header was HMAC-signed. The verifier must construct the canonical request with the exact original `signedTimestamp` string and check the signature; only after all authentication checks pass should an `OK` verdict allow execution to proceed.

### 6.2 Testing boundaries without changing the machine clock

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixed = Clock.fixed(
        Instant.parse("2026-11-28T12:00:00Z"), ZoneOffset.UTC);
SignedTimestampPolicy policy =
        new SignedTimestampPolicy(fixed, () -> true);

long nowSeconds = fixed.instant().getEpochSecond();

// Example uses exceptions to test even if Java assertions are disabled.
if (policy.evaluate(Long.toString(nowSeconds - 300))
        != TimestampVerdict.OK) throw new AssertionError("past boundary");
if (policy.evaluate(Long.toString(nowSeconds + 30))
        != TimestampVerdict.OK) throw new AssertionError("future boundary");
if (policy.evaluate(Long.toString(nowSeconds - 301))
        != TimestampVerdict.TOO_OLD) throw new AssertionError("too old");
if (policy.evaluate(Long.toString(nowSeconds + 31))
        != TimestampVerdict.TOO_FAR_IN_FUTURE) {
    throw new AssertionError("too far in future");
}
if (policy.evaluate(Long.toString(nowSeconds * 1000))
        != TimestampVerdict.BAD_FORMAT) {
    throw new AssertionError("milliseconds must be rejected");
}
```

**Note:** in the `SignedTimestampPolicy` snippet above, an epoch-milliseconds string (typically 13 digits) is rejected at format validation. With another policy that allows 13-digit strings, you must still validate range and time bounds to prevent unit errors. These tests illustrate only key edge cases, not a full HTTP authentication test suite.

### 6.3 Integrating timestamp into a complete request verifier

```java
// Pseudocode for an HTTP authentication pipeline:
RawSignedRequest request = adapter.readWithinLimits(httpRequest);
TimestampVerdict verdict = timestampPolicy.evaluate(
        request.getSingleHeader("X-HMAC-Timestamp"));
if (verdict == TimestampVerdict.CLOCK_UNTRUSTED) {
    rejectUnavailable(); // fail-closed
    return;
}
if (verdict != TimestampVerdict.OK) {
    rejectUnauthenticated();
    return;
}

// keyId, algorithm, secret, and state come from server-side store.
VerificationKey key = keyStore.findVerificationKey(
        request.getSingleHeader("X-HMAC-Key-Id"), clock.instant());
if (key == null || key.isRevoked()) {
    rejectUnauthenticated();
    return;
}

// Build canonical bytes from actual request, including timestamp and nonce.
byte[] canonical = canonicalizer.fromRawRequest(request);
byte[] received = signatureCodec.decodeStrict(
        request.getSingleHeader("X-HMAC-Signature"), key);
byte[] expected = hmac.compute(key, canonical);
if (!java.security.MessageDigest.isEqual(expected, received)) {
    rejectUnauthenticated();
    return;
}

// After valid signature, reserve nonce atomically with sufficient TTL.
// NonceStore error => do not execute business logic.
if (!nonceStore.reserve(
        key.id(), request.getSingleHeader("X-HMAC-Nonce"), 360)) {
    rejectReplay();
    return;
}

AuthenticatedPrincipal principal = identity.fromVerifiedKey(key);
authorize(principal, request.action(), request.resource());
executeWithIdempotency(principal, request);
```

`RawSignedRequest`, `VerificationKey`, `TimestampPolicy`, and `nonceStore` are **illustrative abstractions**, not built-in JDK APIs. Production code should pass the same `Instant now` snapshot across timestamp policy and key status checks to prevent inconsistencies at time boundaries, and distinguish duplicate nonces from nonce-store connectivity errors. Do not hardcode TTL `360` if `P`/`F` differ.

## 7. Clock Skew, NTP, and Time Handling

### 7.1 Client fast/slow relative to server

| Scenario | Typical Effect | Mitigation |
| --- | --- | --- |
| Client clock 7 min behind server, `P = 300 s` | Valid signature, but timestamp **too old**; request rejected. | Sync client clock, emit skew telemetry; do not unconditionally widen policy. |
| Client clock 2 min ahead of server, `F = 30 s` | Timestamp **too far in future**; request rejected. | Sync client clock; adjust `F` only after policy review. |
| One server replica 6 min behind | Same request may pass on this replica yet fail on others; effective replay window widens. | Monitor per-node offset, drain node when clock health fails. |
| Server clock jumps backward | Old timestamps may look valid again, exceeding TTL assumptions. | Monitor clock steps, fail-closed while time integrity cannot be guaranteed. |
| Gateway holds request in queue for 6 min | Signed data intact, but timestamp expired by the time backend verifies. | Bound queue latency; have client retry with fresh timestamp/nonce and new MAC. |
| Client clock accurate, code multiplies timestamp by 1000 | Epoch milliseconds sent as seconds, causing parse/range failure. | Document unit explicitly in contract; test both forms. |

Use a proper time synchronization service (such as NTP/chrony or managed infrastructure time sync), and monitor actual offset and last sync time. **UTC** is a time-representation convention, not an automatic guarantee of clock accuracy; two machines both displaying UTC can still be skewed relative to one another.

### 7.2 Wall-clock vs. monotonic clock

To compare epoch-second timestamps, the server needs a **wall-clock** tied to real time. In Java, using `Clock`/`Instant.now(clock)` enables injection in tests. To measure timeouts and elapsed durations within the same process, use a **monotonic clock** such as `System.nanoTime()`; it does not represent epoch seconds and cannot replace `Instant` when comparing against client timestamps.

A system can observe both:

- Wall-clock drift between each node and a reference time source.
- Monotonic elapsed time for queues/timeouts, avoiding disruption if wall-clock is adjusted.

### 7.3 Clocks and key rotation

When rotating from `merchant-42:v3` to `merchant-42:v4`, both keys may temporarily verify during a transition period. If replicas have clock skew, `notBefore`/`notAfter` boundaries can be enforced inconsistently. Key stores must therefore track key status and validity intervals **server-side**, and verification nodes must maintain healthy synchronized clocks.

**Never decide whether a key is active based solely on the client-signed timestamp.** A client could mint a new request carrying an old timestamp still inside the window; a revoked key must never be "resurrected" just because the timestamp falls before revocation. When a secret is compromised, an attacker can sign fresh timestamps and nonces: you must **revoke the secret and rotate keys**, rather than relying on timestamps.

## 8. Timestamp Across Proxies and Gateways

The timestamp is a header in the signing contract. Proxies/gateways can affect it in two main ways:

1. **Altering signed data:** a gateway may rewrite URI/query, normalize headers, change body encoding, or modify `X-HMAC-Timestamp`. If the backend builds different canonical bytes from the client, HMAC fails. Never silently overwrite the timestamp with "gateway time" so the request squeaks past the window, as that alters signed data.
2. **Delaying verification:** a gateway buffers the request in a queue or retries it, causing the timestamp to expire even though the signature remains cryptographically valid.

Two deployment models:

```text
A. Client --signed request--> Gateway verify HMAC/time/nonce
                               |
                               +-- trusted principal context --> Backend authorize

B. Client --signed request--> Gateway preserve signed data
                               |
                               +-- raw request --> Backend verify HMAC/time/nonce
                                                     |
                                                     +--> authorize
```

In model A, the gateway must strip client-sent internal identity headers and pass the principal over an authenticated internal path, such as mTLS or a trusted identity context. The backend must authorize against the **actual tenant/resource** at the business layer.

In model B, the backend needs the exact raw request target and signed body bytes or protected original request metadata; never trust Internet-sent `X-Original-URI` or `X-Forwarded-*` headers. Test cases involving `%2F`, duplicate queries, whitespace in headers, HTTP/2 → HTTP/1.1, and body compression if relevant to the contract.

The timestamp header must be preserved **in the exact canonical form of the contract**. A gateway rewriting epoch seconds to ISO-8601 or epoch milliseconds will cause an HMAC mismatch, even if the logical instant is identical.

## 9. Error Handling and Observability in Production

A secure API must distinguish **unauthenticated requests** from **inability to guarantee authentication due to time-infrastructure failure**.

| Condition | Appropriate Response |
| --- | --- |
| Timestamp header missing, multi-valued, or malformed | Reject before business logic; `400` or `401` per the API's error contract. |
| Timestamp too old or too far in future | Reject authentication; never dynamically widen the window for that request. |
| Timestamp in window, invalid HMAC | Reject authentication; do not reserve nonce. |
| Timestamp/HMAC valid, duplicate nonce | Reject replay; execute no side effects. |
| Clock health compromised, time source failing | Pause verification or pull node from traffic; fail closed, e.g., `503`. |
| Nonce store error | Fail closed; do not pass requests with valid HMAC when replay protection cannot be guaranteed. |
| Key revoked, even if timestamp is in an old window | Reject based on current key state. |
| HMAC/nonce valid, principal lacks resource permission | Authorization rejects (`403` or `404` per policy). |

Suggested metrics: `timestamp_bad_format`, `timestamp_too_old`, `timestamp_too_far_future`, `clock_offset_seconds`, `clock_unhealthy`, `nonce_replay`, `nonce_store_error`, `hmac_invalid_signature`, `verification_latency`, `gateway_queue_latency`, and error rates per key/client at controlled cardinality.

You may log **request/correlation ID**, server receive time, signed timestamp as needed, measured offset, non-sensitive key ID/version, and internal error category. Never log shared secrets, full raw signatures, sensitive body payloads, or material sufficient to replay a request within the window. In client responses, avoid leaking which keys remain active or granular MAC failure details.

### When a spike of timestamp errors occurs

1. Isolate whether errors come from **one client, one gateway, one replica, or the entire fleet**. Compare clock offset against reference time and inspect queue latency.
2. Check for seconds/milliseconds unit bugs, timestamp parsing, whitespace, duplicate headers, or automatic gateway header rewrites.
3. If a node loses time sync, remove it from verification traffic until time stabilizes; maintain fail-closed behavior.
4. Audit nonce TTL against `P + F` and real clock skew; reconcile impact on side-effecting transactions.
5. Adjust `P/F` only after evaluating operational telemetry and replay risk; never "hotfix" by accepting arbitrary timestamps.

## 10. Timestamp Test Matrix

Use a mocked clock (`Clock.fixed`), deterministic keys, and fixed canonical vectors. For system tests, exercise the full flow **client → gateway → verifier replicas → nonce store → authorization → business logic** to uncover distributed issues.

| Case | Condition | Expectation |
| --- | --- | --- |
| T01 | Timestamp `now`, valid MAC, fresh nonce, active key, sufficient permissions | Timestamp passes; request proceeds after other checks. |
| T02 | `P = 300`, `F = 30`, timestamp `now − 300` | Passes at exact past boundary. |
| T03 | Timestamp `now − 301` | Rejected as too old. |
| T04 | Timestamp `now + 30` | Passes at exact future boundary. |
| T05 | Timestamp `now + 31` | Rejected as too far in future. |
| T06 | Timestamp in epoch **milliseconds** (13 digits) | Rejected per epoch-seconds contract. |
| T07 | Timestamp contains `+`, `-`, whitespace, leading zero, or letters | Rejected at format validation; not normalized automatically. |
| T08 | Two timestamp headers or gateway merges values with comma | Rejected as ambiguous. |
| T09 | Timestamp altered while keeping original HMAC | MAC mismatch; request rejected. |
| T10 | Nonce altered while keeping original HMAC | MAC mismatch because nonce must also be signed. |
| T11 | Exact replay of signed request within window | Nonce already exists; repeat attempt blocked. |
| T12 | Two replicas concurrently reserve the same nonce | Only one atomic reservation succeeds. |
| T13 | Nonce TTL 300 s under symmetric `±300` policy | Test catches risk of nonce expiring while timestamp remains valid; fix config. |
| T14 | Client clock 7 min slow or 2 min fast under `P = 300`, `F = 30` | Rejected on respective boundary; skew logged safely. |
| T15 | One replica's clock skew exceeds clock health threshold | Node fails closed / refuses verification until synced. |
| T16 | Clock steps backward or NTP loses sync | Do not blindly accept old requests; alert and isolate node if time is untrusted. |
| T17 | Gateway queues request over 5 min before backend verifies | Rejected if outside window, even though MAC is valid. |
| T18 | Gateway modifies `X-HMAC-Timestamp` or signed raw URI/body | HMAC fails because canonical differs from client. |
| T19 | Key revoked while timestamp is still within window | Rejected due to current key state. |
| T20 | Valid HMAC, timestamp, nonce, but unauthorized tenant/resource | Authentication succeeds, authorization denies. |
| T21 | Nonce store outage | Fails closed; no business side effects. |
| T22 | Same payment intent re-signed with fresh nonce/timestamp | Anti-replay does not block duplicate intent; business idempotency protects state. |
| T23 | Raw UTF-8 body or percent-encoded query with timestamp intact | MAC passes only when all canonical bytes match contract. |
| T24 | Key rotation near expiration boundary with small skew across 2 replicas | All healthy nodes enforce key policy and timestamp window consistently. |

Time boundary tests should also verify requests created **right at second rollovers**, ensuring `now` is sampled once per decision. Nonce tests must verify atomicity across multiple replicas, not just in a local map.

## 11. Case Study Exercise

**Prompt:** API `POST /v1/transfers` uses HMAC-SHA256, symmetric `±300 seconds` policy, and a nonce store with `TTL = 300 seconds`. A client sends a request with timestamp **12:05:00**. The server clock upon initial receipt is **12:00:00**; signature is valid and nonce is unseen. An attacker replays the exact same request at **12:06:00**. Meanwhile, the nonce store expired the record at 12:05:00.

**Question:** Why can the same request pass both HMAC and timestamp checks on the replay? How must the design be fixed?

**Analysis:**

- At 12:00, timestamp 12:05 sits right at the allowed **future boundary** (`F = 300`). HMAC is valid because the entire request remains signed with the same secret.
- At 12:06, timestamp 12:05 is only 60 seconds behind, still well inside the past window (`P = 300`). Signatures do not expire cryptographically on their own.
- Because the nonce expired after 300 seconds, the server mistakes the replayed request for a first-time arrival. The bug is **a nonce TTL shorter than the full timestamp lifetime**, not a weakness in SHA-256.
- Fix by setting **TTL to at least `P + F = 600 seconds`**, plus margin for skew/latency; use atomic `SET NX EX` on a shared store; monitor clock health; enforce **idempotency** on transfers.
- If a legitimate client sends a **new** request with a different nonce for the same transaction intent, anti-replay will not block duplication; access permissions must still be checked independently per principal/tenant.

### Self-check questions

1. Does an unsigned timestamp header prevent an attacker from updating it to a fresh time?
2. Why do Unix epoch seconds not require adding the Vietnam timezone offset before server validation?
3. If `P = 300 s`, `F = 30 s`, what is the maximum timestamp lifetime assuming accurate clocks?
4. If replicas have maximum clock skew `E = 3 s` and safety margin `D = 12 s`, what is the minimum TTL using the bound in this lesson?
5. Why can checking only timestamp/HMAC still accept the same request twice?
6. When a client sends epoch milliseconds while the server expects seconds, where is the bug? How would you cover it in automated tests?
7. Why should you not replace the timestamp with gateway time and re-sign with a server secret?
8. If a key has been revoked, does an otherwise valid timestamp let the request pass authentication?
9. Why can a request with valid HMAC and nonce still receive `403 Forbidden`?
10. When a backend queue delays beyond the window, which party should generate the fresh timestamp/nonce and new MAC on retry?

**Takeaway:** The timestamp is a **request component that must be signed** and compared by the server against a **trusted clock** within an explicit acceptance window. Timestamp bounds the usage period, **atomic nonces** prevent replay within that window, key rotation governs which secrets remain allowed to verify, and **authorization** checks principal permissions. Only when canonical request, clocks, proxies/gateways, nonce TTL, and authorization policy are designed consistently does HMAC HTTP authentication achieve its security goals.
