# Clock Skew in HMAC HTTP Request Authentication

## 1. What Is Clock Skew and Why Can a Validly Signed Timestamp Still Be Rejected?

In module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, client and server share a **shared secret** to sign and verify HTTP requests with HMAC. The canonical request can include HTTP method, raw URI/query, selected headers, raw body digest, **timestamp**, and **nonce**. The timestamp limits how long a signed request can be accepted; the nonce helps detect replays of the same request; key rotation governs which secrets remain valid; **authorization** still checks permissions on the actual resource after authentication.

**Clock skew** is the offset between the clocks used to generate and verify timestamps. At the exact same physical instant, a client's clock may read 25 seconds faster or 2 minutes slower than the server's. Two server replicas can also drift apart, especially when time synchronization fails or a host just booted. Consequently, a request with a **cryptographically valid HMAC** can still be rejected because its timestamp falls outside the time policy.

Example at hypothetical instant `2026-01-01T12:00:00Z`, observed by the verifier:

```text
Server wall clock:            2026-01-01T12:00:00Z
Client A clock (accurate):    2026-01-01T12:00:00Z
Client B clock (fast +25s):   2026-01-01T12:00:25Z
Client C clock (slow -120s):  2026-01-01T11:58:00Z
Client D clock (fast +90s):   2026-01-01T12:01:30Z
```

If the API allows requests **up to 300 seconds old** and timestamps **at most 30 seconds in the future**, B and C remain within the window while D is rejected—even though client D knows the right secret and generated a fresh HMAC.

Crucial takeaway: **"valid signature" and "acceptable time" are two independent conditions, both mandatory**. When time-window errors arise, never alter the canonical request, substitute the timestamp, skip HMAC verification, or widen the window arbitrarily just to "make the client work".

The lesson **"Clock skew"**, in chapter **"Timestamp"**, focuses on time-window math, wall clock vs. monotonic clock, clock synchronization policies, nonce TTL design, long upload handling, Java 17 `Clock`, multi-replica testing, and responses when clocks become untrustworthy.

### Expected Outcomes

After this lesson, you can:

1. Distinguish **clock skew**, **clock drift**, **network delay**, **request queueing**, and **replay**.
2. Precisely define **past** and **future** timestamp windows in epoch seconds, handling inclusive or exclusive boundaries.
3. Write Java 17+ timestamp validation using an injectable `Clock`, independent of machine timezone.
4. Explain why **nonce TTL must cover the entire interval a timestamp can be accepted**, including inter-replica skew.
5. Design the order verify HMAC → check timestamp → atomic nonce reserve → authorization, as well as checks that may fail early.
6. Establish fail-closed policies when NTP/clock health breaks, rather than turning a signed timestamp into an "unlimited pass".
7. Test proxies/gateways, HTTP/2, key rotation, upload delays, and asymmetric clock skew.

## 2. Distinguishing Skew, Drift, Latency, and Replay

To troubleshoot failures, first separate the **different causes** behind why a server sees a skewed timestamp.

| Term | Core meaning | Impact on HMAC authentication |
| --- | --- | --- |
| **Clock skew / offset** | Time difference between two clocks at one instant, e.g., client +25 seconds ahead | Client timestamp may appear in the future relative to the server, or too old. |
| **Clock drift** | Change in offset over time as oscillators run fast/slow | Client may start accurate, then diverge after hours/days without sync. |
| **Network latency** | Transit time from signing until server checks | Timestamp looks **older**, even when both clocks are exact. |
| **Queue / retry delay** | Request waits in client SDK, proxy, queue, or before body verification | Timestamp may expire; re-sign a new attempt if policy allows. |
| **Clock step / correction** | Wall clock jumps forward or backward via OS/NTP/operator | Batches of requests can be rejected or accepted outside policy unless clock health is monitored. |
| **Replay** | Unauthorized resending of a previously signed request | Timestamp only bounds age; **nonce** blocks reuse within the window. |

Suppose:

```text
realSigningTime = t
clientClock     = t + delta
arrivalTime     = t + delay
serverClock     = arrivalTime + serverOffset

signedTimestamp - serverNow = delta - delay - serverOffset
```

With `delta > 0`, the client clock runs fast; `delay` generally makes the timestamp look **less in the future** upon reaching the server. For a slow client clock, latency pushes the request even **further into the past**. Hence a "timestamp expired" error does not necessarily mean a broken client clock: slow HTTP uploads, SDK queueing, and gateway timeouts can cause it too.

### 2.1 Checks Should Not Rely on a Single "Skew" Number

A common yet ambiguous choice is:

```text
abs(serverNow - signedTimestamp) <= 300
```

It creates a **symmetric ±300-second** window, meaning it accepts timestamps **5 minutes into the future**. That is often unnecessary, since well-synchronized clients need only a small future allowance. An **asymmetric** configuration allows:

- Past requests up to **300 seconds**, tolerating network delay and brief retries.
- Future requests up to **30 seconds**, tolerating slightly fast client clocks.
- Rejecting both sides beyond these thresholds.

This is an **example policy**, not a mandatory standard. Large-upload APIs or infrequently synced IoT devices may need different designs; weigh replay exposure, availability, nonce storage, and clock sync effectiveness.

## 3. Precisely Defining the Freshness Window

We adopt a hypothetical policy:

```text
maxPastAge     = 300 seconds
maxFutureSkew  = 30 seconds

accept when:
    serverNow - 300 <= signedTimestamp <= serverNow + 30
```

Both endpoints **are accepted** under this lesson's contract. Written as a delta:

```text
delta = signedTimestamp - serverNow

accept if: -300 <= delta <= +30
reject if: delta < -300  or  delta > +30
```

| Fixed server time | Signed timestamp | Delta `signed − now` | Outcome |
| --- | --- | --- | --- |
| `12:00:00Z` | `11:55:00Z` | `-300s` | **Accept**, past boundary. |
| `12:00:00Z` | `11:54:59Z` | `-301s` | Reject: too old. |
| `12:00:00Z` | `12:00:00Z` | `0s` | Accept. |
| `12:00:00Z` | `12:00:30Z` | `+30s` | **Accept**, future boundary. |
| `12:00:00Z` | `12:00:31Z` | `+31s` | Reject: too far in the future. |

Some implementations use `<` instead of `<=` at the boundary, shifting outcomes by exactly 1 second. Publish **boundary inclusivity**, time unit, and server clock rounding. Java clients and Go/Node/Python servers must share common test vectors.

### 3.1 Epoch Seconds, Not Milliseconds or Local Time

This lesson's timestamp is **Unix epoch seconds**, measured in UTC from 1970-01-01T00:00:00Z, represented as a **canonical ASCII decimal string**, e.g.:

```text
2026-01-01T12:00:00Z  ->  1767268800
```

Never use:

- `System.currentTimeMillis()` directly as the timestamp (**milliseconds** unit).
- Date-time strings with local timezones, e.g., `01/01/2026 19:00`.
- Time obtained from `LocalDateTime.now()` and assumed UTC without knowing the offset.
- Floating-point seconds timestamps, scientific notation, or `+` prefixes if forbidden by contract.
- Unsigned `X-Date` in place of the HMAC timestamp.

**The timestamp must be inside the signed canonical bytes.** If an attacker can alter the timestamp without invalidating the MAC, they can extend the acceptance lifetime of an old request.

### 3.2 Strict Format Rules

Contract `CLOCK-V1` specifies:

```text
x-hmac-timestamp:(0|[1-9][0-9]{0,11})
```

Meaning: zero, or a digit 1–9 followed by up to 11 digits; no leading zeros, no plus/minus signs, no decimals, no whitespace, and no Unicode digits. This regex bounds length; the server must still parse it as an integer with error checking and compare against time.

Examples:

| Header value | Accepted format? | Why |
| --- | --- | --- |
| `1767268800` | Yes | Contract epoch seconds. |
| `01767268800` | No | Leading zero present. |
| `1767268800000` | No | 13 digits, typically milliseconds. |
| `+1767268800` | No | Plus prefix outside canonical format. |
| `1767268800.0` | No | Decimal/floating-point. |
| ` 1767268800 ` | No at core parser layer | HTTP adapter may trim OWS per **header contract**, then parser receives canonical value. |
| `١٧٦٧٢٦٨٨٠٠` | No | Non-ASCII digits. |
| Empty string or duplicate header | No | Not a single unique timestamp. |

Even a format-valid timestamp is rejected if too old, too far in the future, or server clock health fails. **Format validation results do not prove the MAC**, as the header is not yet authenticated.

## 4. Timestamp Must Bind to the Canonical Request and Shared Secret

Suppose a client sends:

```http
POST /v1/tenants/t-42/payments?mode=online HTTP/1.1
Host: payments.example.test
Content-Type: application/json
X-HMAC-Key-Id: partner-17:k3
X-HMAC-Timestamp: 1767268800
X-HMAC-Nonce: 9fc41749ac56ccfd4589b032779f6aee
X-HMAC-Signature: <base64-full-mac>

{"amountMinor":125000,"currency":"VND"}
```

The timestamp above is for **time fixture 2026-01-01T12:00:00Z**, **not** for sending requests in live production today. The signature header is a placeholder, not a precomputed signature.

Pedagogical contract `HMAC-REQUEST/CLOCK-V1` requires:

| Component | Value and rule |
| --- | --- |
| Algorithm | HMAC-SHA256, full 32-byte tag; server key metadata pins algorithm. |
| Method | `POST`, exact HTTP method executed. |
| URI | Raw origin-form request target; preserve query bytes/order per contract. |
| Audience | `payments-api/prod` from service config and server key metadata. |
| Signed headers | `Content-Type`, `X-HMAC-Key-Id`, `X-HMAC-Timestamp`, `X-HMAC-Nonce` all singletons, included in canonical. |
| Timestamp | Canonical epoch seconds, using client clock when signing and server clock to decide freshness. |
| Nonce | 16 cryptographically random bytes, encoded as 32 lowercase hex chars, distinct per attempt. |
| Body digest | SHA-256 of **raw body bytes after HTTP framing**, 64 lowercase hex characters; do not re-parse/re-serialize JSON. |
| Encoding | UTF-8, **10 lines** joined by LF `0x0A`, no trailing LF. |
| Tag transport | Header `X-HMAC-Signature` holds standard padded Base64 of **32-byte MAC** (44 chars). |
| Window | `maxPastAge=300s`, `maxFutureSkew=30s`, **inclusive at both bounds**. |

Sample canonical request (the digest line must be replaced with the actual hash before signing):

```text
HMAC-REQUEST/CLOCK-V1
HMAC-SHA256
POST
/v1/tenants/t-42/payments?mode=online
audience:payments-api/prod
content-type:application/json
x-hmac-key-id:partner-17:k3
x-hmac-timestamp:1767268800
x-hmac-nonce:9fc41749ac56ccfd4589b032779f6aee
body-sha256:<lowercase-hex-sha256-of-raw-json-bytes>
```

HMAC is computed over the **exact signed bytes**, not over timestamp values "adjusted" to current time. Freshness checking is a **policy comparison** after signature verification, not a normalization step.

### 4.1 Security Bug When Timestamp Is Not Signed

A request signed yesterday can be replayed by an attacker. If the timestamp sits solely in an unsigned header and the server trusts it, the attacker can replace the timestamp with the current time; the MAC over method/URI/body stays unchanged and still passes.

Prevention:

- Client puts the **exact** `X-HMAC-Timestamp` value into canonical.
- Server extracts exactly one timestamp header, using the validated value to construct canonical from the real request.
- HMAC checks whether that value was modified.
- Only after HMAC succeeds is the timestamp treated as **authenticated by a secret holder**, yet it must still pass the time-window and clock-health policies.

Likewise, the nonce must be signed. If the nonce is excluded from the MAC, an attacker can swap in a new nonce to bypass replay detection.

### 4.2 Signing a Timestamp Does Not Create "Trust" in the Client Clock

Anyone holding the shared secret can sign **any timestamp**, including one far from now or a future timestamp deliberately mis-set by the client. HMAC guarantees *authenticity of the value declared by the signer*, not that the value matches real time.

Only a **sufficiently trusted server clock + freshness policy** decides whether the timestamp is acceptable. Clock skew policy balances **availability and replay bounds**; it is not a proof that an event occurred at the exact time the client claimed.

## 5. Which Clocks Should Be Used in Java and Distributed Systems?

### 5.1 Wall Clock for Timestamps; Monotonic Clock for Elapsed Duration

| Mechanism | Typical Java API | Use for | Do not use for |
| --- | --- | --- | --- |
| Wall clock / UTC epoch | `Clock.instant()`, `Instant.now(clock)` | Signed HTTP timestamps, server time comparisons, audit time | Measuring internal durations if the clock might step. |
| Monotonic elapsed time | `System.nanoTime()` | Measuring timeouts/elapsed durations inside one process | Creating Unix epoch timestamps or comparing across machines. |
| Local human time | `LocalDateTime`/`ZonedDateTime` | User-facing display, local calendars | Canonical HMAC timestamps without explicit timezone/offset definitions. |

`System.nanoTime()` carries no epoch time and is unsynchronized across hosts. It only helps compute **durations** as the difference between two readings in the same runtime. Never put it in an HTTP timestamp.

Meanwhile, `Clock.systemUTC()` provides UTC wall clock time, convenient for timestamps yet subject to NTP adjustments, pause/suspend, or system clock edits. Therefore, security-critical APIs require **clock health checks** in addition to calling `Instant.now()`.

### 5.2 NTP/Time Synchronization Is an Operational Control

To minimize skew:

1. Synchronize client/server clocks via an organization-approved time service (NTP/chrony or equivalent trusted source).
2. Monitor **offset against reference source**, stability, last sync age, unsynced status, and clock jumps.
3. Ensure replicas, regions, gateways, and workers involved in security decisions share a **consistent time synchronization policy**.
4. Define clock health thresholds—e.g., if absolute offset from a trusted source exceeds limits, **do not verify requests normally**.
5. Maintain runbooks for VM/container suspend/resume, host reboots, NTP source failures, leap-second events, and environment changes.
6. Use clock skew and timestamp error metrics to identify skewed clients; **never auto-expand the window** for uncontrolled clients.

**Do not assume running in a container provides an independent accurate clock.** Containers normally share the host's wall clock; a misconfigured host clock causes every replica on it to drift together.

### 5.3 Leap Seconds, DST, and Time Zones

Unix epoch seconds and `Instant` allow protocols to avoid local-time or daylight-saving time (DST) conversions. Daylight saving changes will never make HMAC timestamps jump by an hour if UTC epoch seconds are used properly.

Time systems may apply different **leap-second handling** or **clock smearing**. For HMAC requests, the priority is not debating leap-second formatting, but ensuring managed clock sources, keeping replica skew within tolerance, and having tests/alerts for sync failures. **Never switch to `LocalDateTime`** to "fix" timezone skew bugs: the fault usually lies in parsing or clock synchronization, not in HMAC.

## 6. Java 17+: Timestamp Validation Policy Using Injected Clock

The Java code below implements policy `CLOCK-V1`: Unix epoch seconds as a canonical ASCII string; window **[-300s, +30s]** computed in **whole seconds** of the server clock; inclusive boundaries.

**Deliberately narrow design:** this class decides freshness only. It does **not** verify HMAC, reserve nonces, or authorize. The caller must integrate it into the full authentication pipeline.

### 6.1 `SignedTimestampPolicy`: No `Math.abs` or Permissive Parsing

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.regex.Pattern;

public final class SignedTimestampPolicy {
    public enum Verdict {
        ACCEPT,
        MALFORMED,
        TOO_OLD,
        TOO_FAR_IN_FUTURE
    }

    private static final Pattern EPOCH_SECONDS =
            Pattern.compile("(0|[1-9][0-9]{0,11})");

    private final Clock serverClock;
    private final Duration maxPastAge;
    private final Duration maxFutureSkew;

    public SignedTimestampPolicy(
            Clock serverClock,
            Duration maxPastAge,
            Duration maxFutureSkew) {

        this.serverClock = Objects.requireNonNull(serverClock);
        this.maxPastAge = Objects.requireNonNull(maxPastAge);
        this.maxFutureSkew = Objects.requireNonNull(maxFutureSkew);

        if (maxPastAge.isNegative() || maxFutureSkew.isNegative()
                || maxPastAge.getNano() != 0
                || maxFutureSkew.getNano() != 0) {
            throw new IllegalArgumentException(
                    "Windows must be whole nonnegative seconds");
        }
    }

    public Verdict check(String signedEpochSeconds) {
        if (signedEpochSeconds == null
                || !EPOCH_SECONDS.matcher(signedEpochSeconds).matches()) {
            return Verdict.MALFORMED;
        }

        final Instant signed;
        try {
            signed = Instant.ofEpochSecond(
                    Long.parseLong(signedEpochSeconds));
        } catch (RuntimeException invalid) {
            // Covers parse / Instant range errors.
            return Verdict.MALFORMED;
        }

        // Lock to contract's second resolution; avoid 0.7s ambiguity
        // at boundaries when client signs integer epoch seconds.
        Instant nowSecond = Instant.ofEpochSecond(
                serverClock.instant().getEpochSecond());

        Instant earliest = nowSecond.minus(maxPastAge);
        Instant latest = nowSecond.plus(maxFutureSkew);

        if (signed.isBefore(earliest)) {
            return Verdict.TOO_OLD;
        }
        if (signed.isAfter(latest)) {
            return Verdict.TOO_FAR_IN_FUTURE;
        }
        return Verdict.ACCEPT;
    }
}
```

**Why use `Instant` instead of `Math.abs(now - signed)`?**

- Subtracting `long`s can overflow on huge inputs or unvalidated negative timestamps.
- `Math.abs(Long.MIN_VALUE)` stays negative because no corresponding positive `long` exists.
- Two explicit bounds are easy to audit and support **asymmetric windows**, rather than forcing an unintended symmetric `abs`.
- Injecting `Clock` lets unit tests freeze server time with `Clock.fixed`.

**Example limitations:** In production, configured durations also need upper policy caps (never allow `Duration.ofDays(3650)`). `serverClock.instant()` does not prove the clock is healthy; add a clock-health component and **fail closed** when wall time cannot be trusted. For extreme `Instant` or huge configured durations, addition/subtraction can throw an exception; treat that as a configuration error and reject, never falling back to pass.

### 6.2 Testing Both Boundaries with `Clock.fixed`

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixed = Clock.fixed(
        Instant.parse("2026-01-01T12:00:00Z"),
        ZoneOffset.UTC);

SignedTimestampPolicy policy = new SignedTimestampPolicy(
        fixed, Duration.ofSeconds(300), Duration.ofSeconds(30));

check(policy.check("1767268800"),
        SignedTimestampPolicy.Verdict.ACCEPT);             // now
check(policy.check("1767268500"),
        SignedTimestampPolicy.Verdict.ACCEPT);             // -300s
check(policy.check("1767268499"),
        SignedTimestampPolicy.Verdict.TOO_OLD);            // -301s
check(policy.check("1767268830"),
        SignedTimestampPolicy.Verdict.ACCEPT);             // +30s
check(policy.check("1767268831"),
        SignedTimestampPolicy.Verdict.TOO_FAR_IN_FUTURE);  // +31s
check(policy.check("01767268800"),
        SignedTimestampPolicy.Verdict.MALFORMED);
check(policy.check("1767268800000"),
        SignedTimestampPolicy.Verdict.MALFORMED);

// Test helper; not a built-in JDK API.
static void check(
        SignedTimestampPolicy.Verdict actual,
        SignedTimestampPolicy.Verdict expected) {
    if (actual != expected) {
        throw new AssertionError(
                "Expected " + expected + " but got " + actual);
    }
}
```

In a real Java file, declare the `check` helper inside a test class rather than top-level script if compiling with `javac`. These numeric values are fixed fixtures, **not** timestamps you can continue sending in production.

### 6.3 Simulating Skew with `Clock.offset`

Java's `Clock.offset` helps test fast/slow clients against a server without changing the real system clock:

```java
Clock server = Clock.fixed(
        Instant.parse("2026-01-01T12:00:00Z"),
        ZoneOffset.UTC);

Clock clientAhead25s = Clock.offset(
        server, Duration.ofSeconds(25));
Clock clientAhead90s = Clock.offset(
        server, Duration.ofSeconds(90));
Clock clientBehind120s = Clock.offset(
        server, Duration.ofSeconds(-120));

SignedTimestampPolicy verifier = new SignedTimestampPolicy(
        server, Duration.ofSeconds(300), Duration.ofSeconds(30));

String ahead25 = Long.toString(
        clientAhead25s.instant().getEpochSecond());
String ahead90 = Long.toString(
        clientAhead90s.instant().getEpochSecond());
String behind120 = Long.toString(
        clientBehind120s.instant().getEpochSecond());

if (verifier.check(ahead25)
        != SignedTimestampPolicy.Verdict.ACCEPT) {
    throw new AssertionError("Allowed future skew rejected");
}
if (verifier.check(ahead90)
        != SignedTimestampPolicy.Verdict.TOO_FAR_IN_FUTURE) {
    throw new AssertionError("Excessive future skew accepted");
}
if (verifier.check(behind120)
        != SignedTimestampPolicy.Verdict.ACCEPT) {
    throw new AssertionError("Allowed past skew rejected");
}
```

This tests the **clock skew policy** cleanly without requiring real NTP. For multi-replica integration tests, supply **different mock clocks per verifier** to detect divergent outcomes when nodes fall out of sync.

## 7. Client-Side Timestamp: When to Sign?

A Java 17 client signer can generate timestamps as follows:

```java
import java.security.SecureRandom;
import java.time.Clock;
import java.util.HexFormat;

public final class HmacFreshnessFields {
    private static final SecureRandom RNG = new SecureRandom();

    private HmacFreshnessFields() {}

    public record Values(String epochSeconds, String nonceHex) {}

    public static Values newAttempt(Clock clientClock) {
        byte[] nonce = new byte[16];
        RNG.nextBytes(nonce);

        return new Values(
                Long.toString(clientClock.instant().getEpochSecond()),
                HexFormat.of().formatHex(nonce));
    }
}
```

Usage:

```java
HmacFreshnessFields.Values freshness =
        HmacFreshnessFields.newAttempt(Clock.systemUTC());

String timestampHeader = freshness.epochSeconds();
String nonceHeader = freshness.nonceHex();

// Put THESE EXACT two strings into canonical bytes before HMAC.
```

### 7.1 Generate Timestamp as Close to Send Time as Possible

Safer sequence:

```text
Serialize/freeze body bytes
    -> build raw request target + signed headers
    -> generate fresh timestamp and nonce for this attempt
    -> include timestamp, nonce in canonical request
    -> HMAC secret over canonical bytes
    -> transmit the exact signed snapshot
```

If a request sits in a queue for minutes **after signing** before transmission, the signature stays valid yet the timestamp may be stale by the time the server sees it. The SDK should cap max delay between signing and sending; if exceeded, **re-sign a new attempt** with a new nonce after verifying replay/idempotency safety for the operation.

### 7.2 Is "Client Self-Adjusting an Offset" a Solution?

A client with a skewed clock might want to adjust timestamps based on server time:

- **Prefer fixing/syncing wall clock** via trusted infrastructure.
- If an SDK uses a server-time hint, fetch it over an **authenticated HTTPS endpoint**, account for network RTT/uncertainty, bound the permitted offset, and record telemetry; never use time from a third party or an unauthenticated self-declared HTTP header.
- Never allow an attacker to inject `X-Server-Time` or spoof `Date` to trick a client into signing arbitrary timestamps.
- Never let a client send `X-Clock-Offset` asking the server to add that offset to the freshness check; anyone holding a key could widen the window without limit.
- When exceeding the time window, **do not regenerate the same signed attempt with an old nonce** without accounting for whether the server already accepted the previous attempt.

If the server returns `timestamp_out_of_window` with a server-time hint for operational support, weigh **the risk of attackers using responses to infer server time or probe key IDs**, and authenticate the channel. The server must never swap the client's timestamp inside canonical to make the signature "match".

### 7.3 Retries, Queues, and Idempotency

For side-effecting requests like payments:

1. First attempt has its own timestamp/nonce/HMAC.
2. On timeout, the server **may have already committed** even though the client lost the response.
3. A retry wanting to pass freshness/replay policies may need a **new timestamp and nonce** with a new HMAC signature.
4. To avoid duplicate transactions, use an **idempotency key** bound to principal/operation/payload; if a client-supplied header affects business behavior, sign it or apply equivalent protection.
5. **A nonce is not an idempotency key**. A nonce prevents reusing the exact signed attempt; idempotency prevents repeating business intent across **multiple valid attempts**.

## 8. Skew and Nonce TTL: Two Formulas That Must Be Designed Together

The timestamp bounds when a request is accepted. The **nonce store** prevents a signed request from being reused within that span. If the nonce TTL is too short, an old request still has a valid timestamp after the nonce record expires; an attacker can **replay a second time** despite a valid MAC.

### 8.1 Maximum Acceptance Span of a Single Timestamp

For a fixed timestamp `T` and a perfectly accurate server clock:

```text
T is valid when:
  now - maxPastAge <= T <= now + maxFutureSkew

Therefore:
  T - maxFutureSkew <= now <= T + maxPastAge

Length of span during which T can be accepted:
  maxPastAge + maxFutureSkew
```

With `maxPastAge = 300` and `maxFutureSkew = 30`:

```text
Earliest acceptable server now = T - 30s
Latest acceptable server now   = T + 300s
Max acceptance lifetime        = 330s
```

If the nonce is reserved at the earliest possible acceptance, the record must persist past the latest possible acceptance; **a 300-second TTL is insufficient** for the example window. A 360-second TTL can be chosen for a demo with a 30-second buffer **if all clock-skew and latency assumptions hold**.

### 8.2 Replica Skew Can Stretch the Replay Window

If multiple replicas have clocks skewed up to `±ε` from true time, a request can be accepted earlier on a skewed fast/slow node and later on another node. A conservative bound for the real-time lifetime of a timestamp is:

```text
requiredNonceTtl >= maxPastAge
                    + maxFutureSkew
                    + 2 * maxServerClockError
                    + operationalSafetyMargin
```

This is a **simple provisioning model** assuming each replica drifts by at most `±maxServerClockError`. Also factor in the **nonce store's** clock behavior, commit/replication delay, eventual consistency, and reservation timing policy; do not treat the formula as an exact proof for every architecture.

For example, if:

```text
maxPastAge          = 300s
maxFutureSkew       = 30s
maxServerClockError = 5s  per replica
safetyMargin        = 20s

Model minimum TTL = 300 + 30 + 2*5 + 20 = 360s
```

**Important limitation:** Time windows and TTLs are sound only when **clocks stay within permitted error bounds**. If a replica jumps backward by minutes undetected, no "normal" TTL can prevent replay acceptance. **Fail closed** on clock-unhealthy nodes rather than extending TTL infinitely.

### 8.3 Atomic Nonce Reservation

A Redis operation could be:

```redis
SET hmac:nonce:payments-api-prod:partner-17:9fc41749ac56ccfd4589b032779f6aee 1 NX EX 360
```

- `NX` writes the nonce **only if the key does not exist**, guaranteeing atomic insert across concurrent replicas.
- `EX` sets expiration in the same command, avoiding non-atomic `SET` + `EXPIRE`.
- `360` is the example TTL analyzed above, not a universal default for every API.
- The nonce namespace must match the **replay security domain**. To block reusing the same nonce across two rotating key versions, scope by **principal + audience**, not only key ID; with concurrent clients, ensure the nonce has sufficient entropy.
- If the replay store partitions, resets, restores an old snapshot, or loses atomic/consistency guarantees by design, re-evaluate replay boundaries. **Never pass** requests when reservation cannot be confirmed.

In multi-region deployments, separate unsynchronized per-region Redis instances can let the **same nonce be accepted in two places**. Use a shared nonce store with appropriate guarantees or consistent per-principal routing/partitioning, rather than independent local `SET NX` checks.

### 8.4 Why Must Nonces Be Reserved After MAC?

If nonces are stored prior to MAC verification, someone lacking the secret can flood requests containing a valid key ID and another caller's nonces, exhausting the nonce store or causing **nonce poisoning/DoS**. Common flow:

```text
validate public input
  -> lookup allowed key + calculate expected HMAC
  -> compare MAC constant-time
  -> check timestamp policy with healthy clock
  -> atomic reserve nonce
  -> establish principal and authorization
```

**Obviously invalid timestamps can be rejected early** to save CPU; before MAC, that is merely a **preflight on unauthenticated input**, so never create a principal or write a nonce. For large requests, enforce size/time/admission quotas before buffering the body, since an attacker can still consume resources without knowing the secret.

## 9. Long Uploads: Check Timestamp at Ingress or After Verification Finishes?

A request whose HMAC covers SHA-256 of the **entire body** cannot finish verification before receiving the entire body. For a 2 GiB upload or slow network, transfer can take 10 minutes or more, exceeding a 300-second past window.

Two different contract options exist:

| Timestamp reference choice | Pros | Risks and preconditions |
| --- | --- | --- |
| **Check freshness at verify-completion/EOF** | Simple, tight control over when commit is allowed | Legitimate uploads may expire mid-transfer. |
| **Record arrival timestamp at trusted ingress, check freshness against arrival** | Supports validly signed requests arriving before deadline despite slow body upload | Requires protected provenance of arrival time, upload duration deadline, replay nonces, and cross-replica anti-replay policy; never let attackers declare arrival time. |

This lesson adopts the **verify-time policy**: the timestamp must remain valid **when the server has assembled the full canonical bytes and verified HMAC**, not merely when headers arrived. An ingress preflight can still reject glaringly bad timestamps early, yet **must re-check** after EOF.

### 9.1 What Happens If Signed Before a 12-Minute Upload?

```text
t=0      Client signs and starts sending upload.
t=1s     Server sees headers: timestamp is fresh.
t=12min  Server receives full body, computes HMAC.
         Timestamp is now >300s old: server rejects.
```

This is not an `HmacSHA256` bug. It is a **mismatch between upload duration and freshness policy**. Never fix it by letting the server swap in a new timestamp while keeping the old MAC: that breaks the signature commitment.

Valid solutions:

- Enforce a max upload duration compatible with the time window.
- Split uploads into an **authenticated session initiation**, temporary object staging with expiration, and a post-verify commit under a separate protocol.
- Use **resumable/chunk-signing** with per-chunk MACs, sequence/chunk indices, session binding, and explicit anti-replay.
- Adopt an acceptance-at-ingress policy recording arrival at the trust boundary, enforcing duration caps and full anti-replay.
- If widening the freshness window for a dedicated endpoint, evaluate and raise nonce TTL/quotas accordingly; never change it silently across all APIs.

### 9.2 Side-Effect Ordering Remains Unchanged

Whether freshness is checked at ingress or EOF, **never allow an unverified body to cause side effects**. If receiving data early, spool it in isolation under size/timeout limits; only after HMAC, replay, and authorization checks succeed should you publish the object, write to DB, or enqueue messages. Proxies may forward data, yet must preserve signed bytes and enforce trust boundaries.

## 10. Java 17+: Integrating Clock Policy into an HMAC Verifier

This is a **pipeline pseudocode**, as HTTP adapters, key registries, nonce stores, and authorization depend on the specific system. `SignedTimestampPolicy` in Section 6 is a standalone compilable Java class.

```java
// PSEUDOCODE: the interfaces below belong to the application,
// not the JDK. Never let unauthenticated requests cause side effects.
ValidatedRequest req = ingress.parseAndValidate(httpRequest);

// Format/header occurrences must be checked: exactly one keyId,
// timestamp, nonce, signature; consistent URI/raw body/signed headers.
String keyId = req.requiredUniqueHeader("X-HMAC-Key-Id");
String timestamp = req.requiredUniqueHeader("X-HMAC-Timestamp");
String nonce = req.requiredUniqueHeader("X-HMAC-Nonce");

// Exact key lookup by ID without establishing principal yet.
// Server policy pins secretRef/algorithm/version/audience.
KeyMetadata key = keyRegistry.lookupExactAllowed(keyId);
if (key == null
        || !key.canVerifyNow()
        || !"CLOCK-V1".equals(key.canonicalVersion())
        || !"HmacSHA256".equals(key.algorithm())
        || !"payments-api/prod".equals(key.audience())) {
    rejectAuthenticationGeneric();
    return;
}

// Timestamp preflight only rejects early; never trusts it as identity.
if (timestampPolicy.check(timestamp)
        != SignedTimestampPolicy.Verdict.ACCEPT) {
    rejectAuthenticationGeneric();
    return;
}

// Server builds canonical from the actual HTTP request.
// For large uploads, stream/spool + hash raw body to valid EOF before verify.
byte[] canonical = canonicalizer.buildFromValidatedRequest(req, key);
SecretKey secret = secretStore.loadByTrustedReference(key.secretRef());

if (!hmacVerifier.verifyFullTagConstantTime(
        secret, canonical, req.requiredUniqueHeader("X-HMAC-Signature"))) {
    rejectAuthenticationGeneric();
    return;
}

// At final acceptance point, require healthy clock,
// fresh timestamp, and still-valid key status/revision.
if (!clockHealth.isHealthy()
        || timestampPolicy.check(timestamp)
                != SignedTimestampPolicy.Verdict.ACCEPT
        || !keyRegistry.stillCurrentAndVerifiable(key)) {
    rejectAuthenticationGeneric();
    return;
}

// Nonce store shared across all replicas; atomic reserve or fail-closed.
// Store errors differ from duplicate nonces; never turn store error into "fresh nonce".
NonceResult nonceResult = nonceStore.tryReserve(
        key.principalId(), key.audience(), nonce,
        Duration.ofSeconds(360));

if (nonceResult != NonceResult.RESERVED) {
    rejectReplayOrUnavailable(nonceResult);
    return;
}

AuthenticatedPrincipal principal =
        identities.fromVerifiedKey(key);

if (!authorization.canCreatePayment(
        principal, req.actualTenant(), req.actualResource())) {
    rejectForbidden();
    return;
}

paymentsService.createVerifiedPayment(principal, req);
```

**Note:** `createVerifiedPayment` here **does not read an unsigned `Idempotency-Key`**. Contract CLOCK-V1 specifies only core signed fields and does not authorize trusting a client-supplied idempotency header. For production operations needing safe retries, **extend the canonical contract to sign `Idempotency-Key`** (or build a securely bound server-side idempotency mechanism) before letting it control behavior. Never use an unsigned header to return another transaction's data.

### 10.1 Why Check Timestamp Twice in the Pipeline?

- **Before reading body/secret:** preliminary input check to reduce load; **does not** verify identity.
- **After HMAC before accepting:** ensures the timestamp is still valid and the clock is healthy. With large bodies, the timestamp may expire in between.

Not every implementation must check twice; the **second check** must match the published acceptance-time policy. If preflight is unreliable or leaks sensitive timing/info, delay freshness checking until after MAC, while still enforcing request size/timeout/rate limits.

### 10.2 Valid HMAC, Broken Clock—What Then?

A node failing clock health checks must never say "HMAC is valid so let it through". There are three operational options:

1. **Fail closed** immediately on the node and route traffic to healthy nodes.
2. Stop accepting timestamp-protected requests, reporting service unavailable rather than passing authentication.
3. Restore time synchronization, then re-verify both key state and replay store before reopening traffic.

Never enable an "infinite time window", skip nonce checks, or adopt client-declared timestamps as current time. For high availability, invest in redundant time sources and admission control rather than weakening anti-replay constraints.

## 11. Multi-Replica Skew and Proxies/Gateways

A client sends one signed request. Replica A has a clock +20 seconds fast, replica B -20 seconds slow:

```text
Client signed timestamp = T

Replica A sees now = realNow + 20s
Replica B sees now = realNow - 20s

At the same realNow:
   A computes the request as 20s older than reality.
   B computes the request as 20s fresher than reality.
```

Near the time boundary, the request might **pass on A and fail on B**. If the load balancer retries onto B, having the same nonce may yield inconsistent outcomes because A might have already reserved the nonce. That is why you need:

- Synchronized/monitored clocks across all replicas.
- A clock health policy alerting when offset exceeds tolerance.
- A replay store with atomic/consistency guarantees matching regional routing.
- Retry/idempotency policies that do not assume "a request failing on one node can be retried indefinitely on another".
- Concurrent boundary tests across multiple nodes using `Clock.offset`.

### 11.1 API Gateway Has a Different Clock From Backend

If the gateway verifies HMAC and anti-replay, the **gateway clock** evaluates freshness; the backend should not silently re-verify the request against a second clock and produce inconsistent outcomes without a contract. If the backend must still check authorization token/permission expiration, that is a separate control requiring a healthy backend clock.

If the gateway only forwards the request and the backend verifies it, the backend's clock decides; the gateway must never trust a client-sent `X-Verified-At` as server time. When using a trusted **arrival timestamp** from the gateway, strip/overwrite Internet-sent headers, authenticate the channel, and bind arrival time to the exact raw request/route—never let the backend trust arbitrary forwarded times.

### 11.2 Proxy Rewrites Can Also Be Mistaken for Clock Errors

A request returning `401 invalid signature` could be caused by:

- `%2F` in URI decoded to `/` by the gateway before reaching the verifier.
- Query ordering changed, or signed header trimmed differently.
- Gzip/JSON body transformed, altering SHA-256 of the body.
- Header `X-HMAC-Timestamp` normalized by proxy or duplicate dropped.
- Key ID/secret just rotated while a node still holds stale metadata.
- **Timestamp genuinely too old or too far in the future.**

Never conclude every `401` is clock skew. Classify errors internally using safe telemetry and compare byte-level golden vectors at signing/verification boundaries. Do not resolve mismatches by probing multiple canonical versions or recklessly widening the time window.

## 12. How Does the Time Window Impact Security?

### 12.1 Trade-Off Table

| Decision | Availability impact | Security/operations impact |
| --- | --- | --- |
| Very small `maxPastAge` (a few seconds) | Easily drops slow-network, queued, or skewed requests | Shrinks replay exposure yet requires tight sync; nonce storage still needed. |
| Several-minute `maxPastAge` | Suits most typical HTTP APIs | Longer nonce TTL; requires rate limiting and anti-replay. |
| Overly wide `maxFutureSkew` | Fast clients see fewer errors | Extends acceptance for a timestamp **before the instant it declares**, increasing nonce lifetime. |
| Timestamp only, no nonce | Old requests keep passing inside window | Replaying the exact signed request can cause duplicate side effects. |
| Isolated per-region nonce stores | Fast within each region | The exact same signed request can be accepted across multiple regions. |
| Disabling freshness when NTP fails | Temporarily increases availability | Accepts arbitrarily old/future requests. |
| Checking clock health and fail-closed | Can return 503 when time source fails | Preserves security bounds; requires redundancy and runbooks. |

No single threshold pair fits every API. For finance, sensitive keys, multi-region setups, or long uploads, base policy on threat model, network distribution, time sources, and SLOs. **Widening the window is never a substitute for nonces**.

### 12.2 Timestamps Do Not Prove Business Ordering

Two requests having equal timestamps, or request B having a larger timestamp than A, **does not prove B must execute after A**. Networks reorder packets; client clocks skew; a party holding the secret can put a future timestamp still inside the window.

If business logic requires ordering (e.g., balance updates, transaction state transitions), use synchronized **version/sequence/transaction constraints**, not HMAC timestamp comparisons. Nonces likewise convey no ordering; a random nonce is solely a unique attempt identifier.

### 12.3 Do Not Let the Client Choose the Time Window

Dangerous headers if trusted by the server:

```http
X-Allowed-Clock-Skew: 86400
X-Request-Accepted-At: 2026-01-01T12:00:00Z
X-HMAC-Ignore-Time: true
```

In CLOCK-V1, they **do not alter** server policy. If a product requires client-specific allowances, configure a **server-side key/endpoint profile** with limits and governance lifecycle; never allow a client to sign `skew=1day` and relax limits on its own. When changing the signed field list or timestamp semantics, publish a **new canonical format version** and golden vectors.

## 13. Clock Skew and HMAC Request Test Matrix

Use `Clock.fixed`/`Clock.offset`, test-only secrets, byte-exact body fixtures, and a mock nonce store with atomic behavior. Every integration test must verify **zero side effects occur** when authentication, freshness, replay, or authorization fails.

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| T01 | Signed timestamp equals server epoch second. | Passes freshness if HMAC, key, nonce valid. |
| T02 | `signed − now = -300s`. | **Pass**, past boundary inclusive. |
| T03 | `signed − now = -301s`. | Reject `TOO_OLD`. |
| T04 | `signed − now = +30s`. | **Pass**, future boundary inclusive. |
| T05 | `signed − now = +31s`. | Reject `TOO_FAR_IN_FUTURE`. |
| T06 | Client offset +25s, accurate server clock. | Timestamp within future tolerance. |
| T07 | Client offset +90s, accurate server clock. | Reject; do not auto-raise allowance. |
| T08 | Client offset -120s, 1s delay. | Can still pass; evaluated at server verify-time. |
| T09 | Client offset -299s and 5s network delay. | Exceeds -300s; rejected due to combined lag. |
| T10 | 13-digit milliseconds timestamp. | Format rejected; never auto-divide by 1000 outside contract. |
| T11 | Leading zero/decimal/`+`/Unicode digit timestamp. | Canonical syntax rejected. |
| T12 | Missing timestamp or two timestamp headers. | Rejected before picking either value arbitrarily. |
| T13 | Timestamp modified after client computed HMAC. | MAC fails because timestamp is signed. |
| T14 | Valid timestamp yet wrong HMAC. | Authentication fails; do not reserve nonce. |
| T15 | Valid HMAC yet timestamp too old. | Authentication fails; do not run business logic. |
| T16 | Valid HMAC yet timestamp too far in future. | Authentication fails; do not run business logic. |
| T17 | Clock health out of sync despite plausible HMAC/timestamp. | Fail-closed or temporarily unavailable. |
| T18 | Server clock steps backward 2 minutes. | Health/step detected; never silently allow extended replay. |
| T19 | Node A +20s fast, node B -20s slow. | Tests near-boundary divergence and clock health configuration. |
| T20 | Request passes on one replica, replayed to another replica. | Shared nonce store blocks subsequent attempt. |
| T21 | Two requests with same nonce verified concurrently on two replicas. | Only one atomic reserve succeeds. |
| T22 | Nonce TTL only 300s for 300+30 window. | Test exposes post-TTL replay at boundary; configuration rejected. |
| T23 | Nonce TTL >= 330s + appropriate skew/margin. | Nonce retained throughout timestamp's passable lifetime. |
| T24 | Redis/nonce store outage. | Fail-closed; do not treat nonce as fresh. |
| T25 | Separate local nonce store per region. | Test exposes cross-region replay; requires consistency design. |
| T26 | Client signs then holds in queue for 6 minutes. | Verify-time policy rejects as too old. |
| T27 | 10-minute upload; initial preflight passes, expired at EOF. | Rejected per re-check-at-verify policy. |
| T28 | Client resends exact same signature after network failure. | Nonce replay or expired; do not skip checks. |
| T29 | Client signs new attempt with new nonce for same payment intent. | Authentication may pass; idempotency blocks business duplication. |
| T30 | Gateway receives client-declared `X-Verified-At`. | Backend ignores untrusted time metadata. |
| T31 | Raw URI/query modified after client signed, timestamp still fresh. | HMAC fails; do not blame skew. |
| T32 | Body re-serialized after signing, timestamp still fresh. | Body hash/HMAC fails. |
| T33 | Key revoked mid-upload even though timestamp was signed prior to revocation. | Recheck current key state; authentication fails. |
| T34 | Key rotation k3→k4, both pinned to CLOCK-V1. | Look up exact key ID; do not blindly try old/new secrets. |
| T35 | Client header requests `X-Allowed-Clock-Skew:86400`. | Does not change server-side window; reject if policy forbids header. |
| T36 | Valid HMAC and nonce, yet principal accesses unauthorized tenant. | Authentication passes; authorization rejects. |
| T37 | Java/Go/Node use epoch fixture 1767268800. | Identical boundary verdict, canonical bytes, and HMAC. |
| T38 | OS DST/timezone changes, epoch seconds unchanged. | Freshness independent of local display hours. |
| T39 | `Math.abs(Long.MIN_VALUE)` in legacy comparator. | Test exposes overflow; use safe window comparisons. |
| T40 | Node unable to prove clock accuracy keeps serving requests. | Policy violation; switch to unhealthy/fail-closed state. |
| T41 | Signed timestamp +30s ahead, yet request arrives 35s late. | Evaluated at actual verify time; timestamp can pass on the past side. |
| T42 | Clock jumped forward 1 hour then restored. | Health alert; never retroactively grant verification or reset nonce state. |

### 13.1 What Should a Golden Vector Contain?

A fixture sufficient for two independent parties needs:

- `canonicalVersion`, HMAC algorithm, key ID, and **test secret bytes**.
- Method/raw origin-form target, signed header values, raw body bytes.
- Signed **verbatim** epoch-seconds timestamp, nonce, and header formatting.
- Exact canonical request text/bytes, UTF-8/LF with no trailing LF.
- Body SHA-256, expected 32-byte raw HMAC tag, and Base64 signature.
- Server clock fixture (e.g., `2026-01-01T12:00:00Z`), `maxPastAge`, `maxFutureSkew`, inclusive boundaries.
- Expected `ACCEPT`/`TOO_OLD`/`TOO_FAR_IN_FUTURE`/`MALFORMED` for each signed timestamp value.
- Nonce store state/TTL, key status/rotation, and separate authorization decision.

Two implementations can share the same bug if "the client uses the server's signer in tests", so maintain an independent set of **golden vectors**. Beyond testing a standalone `check` method, verify the server never reserves a nonce on invalid MAC, causes zero side effects on time-window failure, and never derives a principal from an unverified key ID.

## 14. Monitoring Clock Skew in Production

Key signals:

| Safe metric / log | Purpose |
| --- | --- |
| `hmac_timestamp_too_old_total` | Detects slow client clocks, network queues, or long uploads. |
| `hmac_timestamp_too_future_total` | Detects fast client clocks or slow server clocks. |
| `hmac_timestamp_delta_seconds` | Distribution of **serverNow − signedTimestamp** (only after data validation, preferably after MAC pass to avoid forged data). |
| `clock_offset_to_reference_seconds` | Measures server/replica drift relative to trusted time source. |
| `clock_sync_age_seconds` | Detects nodes that have not synced for too long. |
| `clock_step_event_total` | Flags forward/backward clock jumps. |
| `hmac_nonce_replay_total` | Tracks replay attempts, noting TTL and consistency. |
| `hmac_nonce_store_error_total` | Source of anti-replay fail-closed events. |
| `hmac_key_revoked_total` | Separates key-status failures from clock skew. |
| `hmac_canonical_mismatch_total` | Separates URI/header/body signing errors from time window. |
| `hmac_authz_denied_total` | Separates passed authentication lacking permission. |

Never log shared secrets, expected MACs, full signatures, or raw URLs/bodies containing tokens/PII. For timestamp deltas, **values from unauthenticated clients can be spoofed**; never feed them directly into dashboards as proof of broken client NTP. Separate **untrusted preflight timestamp** metrics from **verified-client skew**.

### Runbook When `timestamp_out_of_window` Rate Spikes

1. Confirm error classification: valid HMAC failing freshness, or canonical/key/secret mismatch?
2. Inspect replica/gateway clocks and time sync status; check for clock steps/suspends/reboots.
3. Inspect time-delta distributions by SDK version, endpoint, route, region, and authenticated clients, avoiding unbounded cardinality.
4. Inspect request queues/backoffs, retries, proxy buffering, and body streaming durations.
5. Verify the epoch-seconds contract—no milliseconds, timezones, or leading zeros.
6. Guide clients to fix time synchronization; **never** silently widen the window or drop nonces.
7. If adjusting `maxPastAge`/`maxFutureSkew` by security decision, update nonce TTL, test vectors, rollout config, and monitoring synchronously across all replicas and regions.
8. Also check key rotation, revocation propagation, clock health, and confirm zero business side effects occurred during the failure window.

### Untrustworthy Server Clock Scenario

When a system clock loses sync, two dangerous situations arise:

- **Server too fast:** valid requests appear too old, causing an availability incident.
- **Server too slow:** requests that are actually expired in real time appear valid; if the nonce store/TTL is also inconsistent, replay exposure grows.

The right response is to **fail closed and drain traffic to clock-healthy nodes** alongside operational alerts, rather than adjusting expected HMAC or trusting client header timestamps.

## 15. Case Study: 25-Second Skew, 5-Minute Nonce TTL, and Two Regions

**Scenario:** A payment API signs `POST /v1/payments` with HMAC-SHA256. Canonical request includes method/raw URI, Content-Type, key ID, timestamp, nonce, and SHA-256(raw body). A client in region A has a clock **25 seconds fast relative to true time**. Server configuration:

```text
maxPastAge     = 300s
maxFutureSkew  = 30s
nonce TTL      = 300s
Clock health   = unmonitored
Region A/B     = two independent Redis nonce stores
```

The SDK signs a request at 12:00 true time, recording timestamp `12:00:25`. The request reaches region A in 1 second, the MAC is valid, and it is processed. An attacker captures that exact signed request and immediately replays it to region B; region B has not seen the nonce. Several minutes later, the request is sent again to a replica running a slow clock.

**Question:** What can go wrong and where must fixes be made?

**Solution:**

1. **+25s skew is accepted** on the first request if the server clock is accurate and policy permits 30 seconds future skew. The timestamp lies inside the window and the MAC must still match.
2. **Cross-region replay:** If A/B use two independent nonce stores, the same signed request can be accepted in B because the nonce is absent there, even with identical HMAC and timestamp. Use a replay domain with **atomic/consistent reservation** across all eligible ingress paths.
3. **300s TTL is insufficient** for the `300+30=330s` policy. The nonce can expire while the timestamp remains acceptable, especially near future bounds. Base TTL on the **entire acceptance lifetime**, plus clock error and operational latency margins.
4. **Unmonitored clocks** undermine TTL and time-window assumptions. If a replica lags beyond tolerance, it can accept requests already expired in real time. Enforce clock health checks and fail-closed on unhealthy nodes.
5. **Constant-time HMAC comparison alone cannot solve this**: a replay of an old signed request has a valid MAC. What blocks replay is a valid timestamp **plus an unused nonce** in a properly scoped nonce store.
6. **Authorization remains independent:** Even a client holding a valid secret and fresh signed timestamp has no inherent right to operate on another merchant/tenant. The backend must verify the principal resolved from key metadata against the target resource.
7. **Payment retries:** If the client re-signs with a new timestamp/nonce after a timeout, it creates a newly authenticated request; business logic needs a signed idempotency key or equivalent control to avoid creating a second payment.
8. **Testing:** Simulate `Clock.offset(±20s)` across replicas; send two requests with the same nonce to two regions; sign at the +30s boundary; wait 300s TTL and replay before timestamp expiry; simulate time-sync outages; test key revocation; test unauthorized principals. All rejection paths must produce zero side effects.

### Self-Check Questions

1. How do clock skew and clock drift differ?
2. Why can a valid HMAC accompany a too-old or too-far-future timestamp error?
3. With window [-300s,+30s], how are timestamps skewed by -300 and +30 handled?
4. Why is `Math.abs(now - signed) <= 300` not equivalent to an asymmetric window?
5. What units distinguish `System.currentTimeMillis()` from `Instant.now(clock).getEpochSecond()`?
6. Why should `Clock.fixed` and `Clock.offset` be used in unit tests?
7. When the server clock is out of sync, is the timestamp check still trustworthy?
8. Why is using `System.nanoTime()` to generate Unix timestamps wrong?
9. Does a signed timestamp prove the client clock is accurate?
10. With `maxPastAge=300` and `maxFutureSkew=30`, why can a 300-second nonce TTL be insufficient?
11. When replicas have clock errors up to ±5 seconds, what terms must be added to the safety TTL?
12. Why must Redis `SET NX EX` be atomic, and why is a shared store or consistent partitioning needed?
13. If signed before a 10-minute upload and freshness is checked after EOF, what does this lesson's policy decide?
14. If an API wants to use the gateway's arrival timestamp, how must that timestamp source be protected?
15. When a client timestamp is too far in the future, should it be accepted anyway if the HMAC signature is valid?
16. How does an anti-replay nonce differ from business idempotency?
17. If a key is revoked mid-upload, does a timestamp signed before revocation allow the key to continue verifying?
18. At which step is a client holding a valid secret who signs a request to an unauthorized tenant blocked?
19. Why should gateway URI-rewrite bugs not be "fixed" by widening the clock skew window?
20. Which fields belong in a golden vector so Java, Go, and Node reach identical freshness verdicts?

**Key takeaway:** **Clock skew** is a clock offset between signer and verifier, not an HMAC algorithm bug. **Sign the timestamp**, standardize on epoch seconds/UTC, define past–future windows with clear boundaries, use a **health-checked server clock**, and never trust the client's timestamp as real time. Use **atomic nonce reservation** with a TTL covering the full acceptance lifetime (including replica skew), and manage uploads, queues, retries, and key rotation. After HMAC + freshness + anti-replay, **authorization** must still check the principal against the actual resource; widening the window or dropping nonces is never the fix for time-synchronization failures.
