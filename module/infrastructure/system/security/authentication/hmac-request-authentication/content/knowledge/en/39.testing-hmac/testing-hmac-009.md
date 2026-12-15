# Expired timestamp test — testing expired timestamps in HMAC authentication

## 1. Objectives and context

In **HMAC HTTP request authentication**, the client and server share a secret. The client generates a signature from a **canonical request** following an agreed signing contract; the server recomputes the signature and compares them. The contract may include the HTTP method, URI (path and query), selected headers, timestamp, nonce, and body hash. A valid signature proves the request was produced by a party holding the matching secret and that signed components have not been altered.

However, a validly signed request **can still be replayed by an attacker** after being captured in transit, logs, or intermediaries. An `Expired timestamp test` verifies that the server rejects a request with an overly old timestamp, **even when the HMAC signature is completely valid**.

After this lesson, learners can:

- Clearly define the timestamp acceptance window and expiration boundary points.
- Write reproducible tests using a fixed clock without calling `sleep`.
- Distinguish expired timestamps, malformed timestamps, invalid signatures, and reused nonces.
- Design additional tests for proxies/gateways, clock skew, key rotation, and replay in distributed systems.

> **Scope:** This is an example for the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The headers and field order in the canonical request below form an **illustrative contract**. In real implementations, both endpoints must adhere to a single versioned signing contract; never modify canonicalization rules unilaterally between client and server.

## 2. What does an expired timestamp mean?

Suppose the protocol uses `X-HMAC-Timestamp` as integer **Unix epoch seconds** (UTC), each request carries its own `X-HMAC-Nonce`, and that exact timestamp value is included in the signed string.

Illustrative request:

~~~http
POST /v1/transfers?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-HMAC-Timestamp: <unix-epoch-seconds>
X-HMAC-Nonce: 8f7d2c4a9b10
X-HMAC-Signature: <64-hex-characters>

{"amount":1000}
~~~

The **simplified canonicalization contract for this lesson** joins the following lines in exact order using LF (`\n`), UTF-8 encoded:

~~~text
POST
/v1/transfers?currency=VND
<raw-X-HMAC-Timestamp>
<raw-X-HMAC-Nonce>
<lowercase-hex-SHA256-of-body-bytes>
~~~

Here method is uppercased; path/query use the agreed format; body hash is computed over the **exact bytes actually signed**. Because timestamp and nonce reside in the canonical request, modifying timestamp or nonce on an old request without recomputing the HMAC invalidates the signature.

Let:

- `now`: the current instant on the verifier side, read **once** from the server clock.
- `ts`: the timestamp parsed into an `Instant`.
- `maxAge = 300 s`: maximum allowed request age (5 minutes).
- `futureSkew = 60 s`: tolerance for client clocks running ahead of the server.

Under this example's policy, the server accepts timestamps satisfying:

\[
\boxed{now - 300s \leq ts \leq now + 60s}
\]

Hence, a timestamp is **expired** when `ts < now - 300s`. A timestamp too far in the future (`ts > now + 60s`) is also rejected, but as a distinct error rather than "expired." At the exact boundaries `now - 300s` and `now + 60s`, the request remains inside the valid window. This is the *inclusive boundary* choice of the example; systems using different comparisons must document the contract and test accordingly.

Timestamps provide a time-bound replay limit; **they do not replace nonces**. A validly signed request with a fresh timestamp can still be replayed multiple times **within the 300-second validity window**. The system must register unique nonces via an atomic operation (e.g., Redis `SET ... NX` with an appropriate TTL) after successful verification. When using `keyId`, client identifier, or tenant, the nonce key should normally be scoped to the appropriate identity; avoid nonce collisions across distinct clients.

### Why test boundary points?

Suppose the server clock is fixed at `2026-11-28T03:00:00Z`:

| Signed timestamp on request | Offset relative to `now` | Time check result |
|---|---:|---|
| `now - 301 s` | Older than 5 minutes 1 second | **REJECT: EXPIRED** |
| `now - 300 s` | Exactly 5 minutes | **ACCEPT** if other checks pass |
| `now - 299 s` | 4 minutes 59 seconds old | **ACCEPT** if other checks pass |
| `now` | Zero skew | **ACCEPT** if other checks pass |
| `now + 60 s` | 1 minute ahead | **ACCEPT** if other checks pass |
| `now + 61 s` | Excessively ahead | **REJECT: FUTURE** |

Never use real wall-clock time and wait 301 seconds to create an expired condition: such tests are slow, sensitive to CI load, and prone to flakiness at milli/microsecond boundaries. Inject `Clock.fixed(...)` or a controllable `Clock` to compute both `now` and test timestamps.

## 3. Designing test scenarios

A genuine expired test must **sign the request with an old timestamp using the right key**, then verify it on a server with a fixed current clock. Modifying only the timestamp header of an already-signed request breaks the signature; that test only proves data-tampering detection, not expiration policy enforcement.

| Code | Inputs and action | Outcome to verify |
|---|---|---|
| E01 | Valid HMAC, `ts = now - 301 s` | Rejected for `TIMESTAMP_EXPIRED`; nonce not recorded |
| E02 | Valid HMAC, `ts = now - 300 s` | Accepted at lower boundary |
| E03 | Valid HMAC, `ts = now - 299 s` | Accepted inside window |
| E04 | Valid HMAC, `ts = now + 60 s` | Accepted at upper boundary |
| E05 | Valid HMAC, `ts = now + 61 s` | Rejected for `TIMESTAMP_FUTURE` |
| E06 | Missing timestamp, contains spaces, letters, decimals, or `long` overflow | Rejected during parse/validation, never throws 500 |
| E07 | Replace old timestamp with fresh timestamp while keeping signature | Rejected for `SIGNATURE_INVALID` |
| E08 | Send an in-window, validly signed request twice with duplicate nonce | First accepted, second `NONCE_REPLAY` |
| E09 | Valid HMAC, but method, path/query, or body altered in transit | Rejected for signature mismatch |
| E10 | Expired request signed with an old key still permitted during rotation overlap | Still rejected for expiration |
| E11 | Request sent through proxy/gateway rewriting URI, query, or body | Both sides canonicalize identically; no false expired/invalid signature |

Internal outcomes in the table classify test branches. Public APIs typically return a generic authentication failure (e.g., HTTP 401 with contract-compliant error code), without disclosing secrets, expected signatures, or sensitive internals. **HTTP 403** applies when authenticated yet unauthorized, per API policy.

## 4. Reference implementation in Java 17+

The example below keeps verification compact to highlight the step order: parse timestamp → check time window → verify HMAC → register nonce. `NonceStore` is an abstraction; a real backing store must support atomic operations and TTLs across multiple instances. This example uses one key to keep the test focused; multi-key systems look up the secret by `keyId` prior to checking HMAC.

**`HmacTimestampExample.java`**

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.DateTimeException;
import java.time.Instant;
import java.util.HexFormat;
import java.util.Locale;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacTimestampExample {
    private HmacTimestampExample() {}

    public static final long MAX_AGE_SECONDS = 300;
    public static final long FUTURE_SKEW_SECONDS = 60;

    public record Request(
            String method,
            String pathAndQuery,
            String timestamp,
            String nonce,
            byte[] body,
            String signatureHex) {}

    public enum Decision {
        ACCEPTED,
        TIMESTAMP_MISSING,
        TIMESTAMP_INVALID,
        TIMESTAMP_EXPIRED,
        TIMESTAMP_FUTURE,
        SIGNATURE_INVALID,
        NONCE_REPLAY
    }

    @FunctionalInterface
    public interface NonceStore {
        // Must be atomic in production; expiresAt is when the nonce can be evicted.
        boolean registerOnce(String nonce, Instant expiresAt);
    }

    public static final class Verifier {
        private final Clock clock;
        private final byte[] secret;
        private final NonceStore nonceStore;

        public Verifier(Clock clock, byte[] secret, NonceStore nonceStore) {
            this.clock = Objects.requireNonNull(clock);
            this.secret = Objects.requireNonNull(secret).clone();
            this.nonceStore = Objects.requireNonNull(nonceStore);
        }

        public Decision verify(Request request) {
            Objects.requireNonNull(request);
            String rawTimestamp = request.timestamp();
            if (rawTimestamp == null || rawTimestamp.isBlank()) {
                return Decision.TIMESTAMP_MISSING;
            }

            // Contract: non-negative epoch seconds, decimal integer.
            if (!rawTimestamp.matches("0|[1-9][0-9]*")) {
                return Decision.TIMESTAMP_INVALID;
            }

            final Instant timestamp;
            try {
                timestamp = Instant.ofEpochSecond(Long.parseLong(rawTimestamp));
            } catch (NumberFormatException | DateTimeException ex) {
                return Decision.TIMESTAMP_INVALID;
            }

            Instant now = clock.instant(); // Capture current instant once.
            if (timestamp.isBefore(now.minusSeconds(MAX_AGE_SECONDS))) {
                return Decision.TIMESTAMP_EXPIRED;
            }
            if (timestamp.isAfter(now.plusSeconds(FUTURE_SKEW_SECONDS))) {
                return Decision.TIMESTAMP_FUTURE;
            }

            if (request.method() == null
                    || request.pathAndQuery() == null
                    || request.nonce() == null
                    || request.nonce().isBlank()
                    || request.body() == null
                    || request.signatureHex() == null) {
                return Decision.SIGNATURE_INVALID;
            }

            final byte[] suppliedSignature;
            try {
                suppliedSignature = HexFormat.of().parseHex(request.signatureHex());
            } catch (IllegalArgumentException ex) {
                return Decision.SIGNATURE_INVALID;
            }

            byte[] expectedSignature = signBytes(secret, request);
            if (suppliedSignature.length != 32
                    || !MessageDigest.isEqual(expectedSignature, suppliedSignature)) {
                return Decision.SIGNATURE_INVALID;
            }

            // Lower boundary uses <=, so retain nonce past the boundary second.
            Instant expiresAt = timestamp.plusSeconds(MAX_AGE_SECONDS + 1);
            return nonceStore.registerOnce(request.nonce(), expiresAt)
                    ? Decision.ACCEPTED
                    : Decision.NONCE_REPLAY;
        }
    }

    // Client/test signing helper using the same illustrative canonical contract.
    public static String signHex(byte[] secret, Request request) {
        return HexFormat.of().formatHex(signBytes(secret, request));
    }

    private static byte[] signBytes(byte[] secret, Request request) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            return mac.doFinal(canonicalBytes(request));
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("HMAC-SHA256 unavailable", ex);
        }
    }

    private static byte[] canonicalBytes(Request request) {
        try {
            String bodyHash = HexFormat.of().formatHex(
                    MessageDigest.getInstance("SHA-256").digest(request.body()));
            String canonical = String.join("\n",
                    request.method().toUpperCase(Locale.ROOT),
                    request.pathAndQuery(),
                    request.timestamp(),
                    request.nonce(),
                    bodyHash);
            return canonical.getBytes(StandardCharsets.UTF_8);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }
}
~~~

**Explanation of design choices in the example:**

1. `Clock` is injected so tests control `now` precisely; using `Instant` avoids confusing UTC with local timezones.
2. Format validation precedes `Long.parseLong`; oversized numbers yield `TIMESTAMP_INVALID` instead of crashing the pipeline.
3. `isBefore` / `isAfter` express the inclusive nature of both boundary points clearly.
4. `registerOnce` is never called for expired requests or invalid signatures. Recording nonces first before rejecting would let an attacker burn nonces and deny future legitimate requests.
5. `MessageDigest.isEqual` compares signature bytes; never compare signatures with `String.equals`. HMAC must use keys bound to authenticated client identities and proper key management/rotation.
6. `expiresAt = ts + 301 s` keeps the nonce past the lower allowed boundary `ts = now - 300 s` at second-level timestamp resolution. Actual nonce-store TTLs and rounding policies must be checked with integration tests.

> **Intentional limits of this learning sample:** `Request` takes a pre-canonicalized path/query string and finalized body byte array. Production implementations must strictly specify URI encoding, duplicate query parameters, duplicate headers, newline/control characters, header/body size limits, proxy canonicalization, signing contract versioning, and key lookup. Client and server should share independently generated fixed test vectors to avoid sharing a single buggy helper on both sides.

## 5. JUnit 5: reproducible expired timestamp tests

**`HmacTimestampExampleTest.java`**

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashSet;
import java.util.Set;

import org.junit.jupiter.api.Test;

class HmacTimestampExampleTest {
    private static final Clock FIXED_CLOCK = Clock.fixed(
            Instant.parse("2026-11-28T03:00:00Z"), ZoneOffset.UTC);
    private static final byte[] SECRET =
            "test-only-shared-secret".getBytes(StandardCharsets.UTF_8);

    // Unit-test-only stub: each test gets a fresh Set.
    private final Set<String> seenNonces = new HashSet<>();
    private final HmacTimestampExample.Verifier verifier =
            new HmacTimestampExample.Verifier(
                    FIXED_CLOCK, SECRET,
                    (nonce, expiresAt) -> seenNonces.add(nonce));

    private HmacTimestampExample.Request signedAt(Instant timestamp, String nonce) {
        HmacTimestampExample.Request unsigned = new HmacTimestampExample.Request(
                "POST",
                "/v1/transfers?currency=VND",
                Long.toString(timestamp.getEpochSecond()),
                nonce,
                "{\"amount\":1000}".getBytes(StandardCharsets.UTF_8),
                "");
        return new HmacTimestampExample.Request(
                unsigned.method(),
                unsigned.pathAndQuery(),
                unsigned.timestamp(),
                unsigned.nonce(),
                unsigned.body(),
                HmacTimestampExample.signHex(SECRET, unsigned));
    }

    @Test
    void validSignatureButExpiredTimestampMustBeRejected() {
        var request = signedAt(FIXED_CLOCK.instant().minusSeconds(301), "nonce-01");

        assertEquals(HmacTimestampExample.Decision.TIMESTAMP_EXPIRED,
                verifier.verify(request));
        assertTrue(seenNonces.isEmpty(), "Expired request must not consume nonce");
    }

    @Test
    void exactPastBoundaryIsStillAccepted() {
        var request = signedAt(FIXED_CLOCK.instant().minusSeconds(300), "nonce-02");

        assertEquals(HmacTimestampExample.Decision.ACCEPTED,
                verifier.verify(request));
    }

    @Test
    void timestampInsideWindowIsAccepted() {
        var request = signedAt(FIXED_CLOCK.instant().minusSeconds(299), "nonce-03");

        assertEquals(HmacTimestampExample.Decision.ACCEPTED,
                verifier.verify(request));
    }

    @Test
    void exactFutureBoundaryIsAccepted() {
        var request = signedAt(FIXED_CLOCK.instant().plusSeconds(60), "nonce-04");

        assertEquals(HmacTimestampExample.Decision.ACCEPTED,
                verifier.verify(request));
    }

    @Test
    void timestampTooFarInFutureIsRejected() {
        var request = signedAt(FIXED_CLOCK.instant().plusSeconds(61), "nonce-05");

        assertEquals(HmacTimestampExample.Decision.TIMESTAMP_FUTURE,
                verifier.verify(request));
        assertTrue(seenNonces.isEmpty());
    }

    @Test
    void changingOnlyTimestampCannotRescueExpiredSignature() {
        var expired = signedAt(FIXED_CLOCK.instant().minusSeconds(301), "nonce-06");
        var tampered = new HmacTimestampExample.Request(
                expired.method(), expired.pathAndQuery(),
                Long.toString(FIXED_CLOCK.instant().getEpochSecond()),
                expired.nonce(), expired.body(), expired.signatureHex());

        assertEquals(HmacTimestampExample.Decision.SIGNATURE_INVALID,
                verifier.verify(tampered));
    }

    @Test
    void malformedTimestampIsRejectedSafely() {
        var valid = signedAt(FIXED_CLOCK.instant(), "nonce-07");
        var malformed = new HmacTimestampExample.Request(
                valid.method(), valid.pathAndQuery(),
                "999999999999999999999999999999999",
                valid.nonce(), valid.body(), valid.signatureHex());

        assertEquals(HmacTimestampExample.Decision.TIMESTAMP_INVALID,
                verifier.verify(malformed));
    }

    @Test
    void validRequestCannotBeReplayedWithinFreshnessWindow() {
        var request = signedAt(FIXED_CLOCK.instant(), "nonce-08");

        assertEquals(HmacTimestampExample.Decision.ACCEPTED,
                verifier.verify(request));
        assertEquals(HmacTimestampExample.Decision.NONCE_REPLAY,
                verifier.verify(request));
    }
}
~~~

The critical point in the first test: `signedAt` genuinely generates a valid HMAC for a request bearing an old timestamp. Thus `TIMESTAMP_EXPIRED` cannot be confused with a tampered-timestamp signature mismatch. Asserting `seenNonces.isEmpty()` also proves expiration logic halts before registering the nonce.

The two boundary tests catch accidental changes from `<` to `<=` or `>` to `>=`. Whenever time-window policy changes, update the contract example and all boundary tests together.

## 6. Integration testing and commonly missed edge cases

### 6.1. Clocks, resolution, and timezones

Timestamps in **seconds** must be parsed as seconds, not milliseconds. A 13-digit epoch millisecond value interpreted as seconds will overflow `Instant` bounds or appear far in the future. If client and server choose milliseconds or ISO 8601, update both the signing contract and parser together.

In production, servers need proper clock synchronization (e.g., NTP). Across multiple instances, diverging clock skews can cause inconsistent accept/reject decisions for the same request. Integration tests should pass identical payloads across instances under controllable clocks, monitor clock-skew metrics, and alert operations on excessive skew. Capture a single `now` snapshot per verification call rather than re-reading the clock across boundary comparisons.

### 6.2. Proxy/gateway and canonical requests

Gateways may decode/re-encode URLs, reorder queries, alter `Host`, transform bodies, or rewrite paths before requests reach the service. That usually causes a **signature mismatch** rather than expiration; tests must pinpoint the right cause. Test end-to-end from client through gateway with an **unexpired** request first, then repeat the exact same route with a validly signed request carrying an expired timestamp. Never let the gateway substitute a fresh timestamp for the client-signed timestamp unless the protocol explicitly delegates signing and freshness responsibility.

Reject duplicate `X-HMAC-Timestamp` headers, ambiguous values, missing headers, or inconsistent canonical targets per contract. Never silently pick one of multiple timestamps and continue authentication.

### 6.3. Nonce, replay, and distributed state

A JUnit `Set` simulates state for **one test only**. With multiple pods/instances, integration tests must verify that two concurrent requests with the same nonce sent to two instances result in at most one acceptance. The nonce store needs **atomic** registration, scoping keyed properly by client/tenant, and a TTL spanning the **entire** valid timestamp window including skew allowances and chosen boundaries.

Also verify that expired requests **do not record nonces** and invalid signatures **do not record nonces**. Nonces expiring too early allow replay while the timestamp remains valid; too short a TTL is a security flaw, whereas an excessively long TTL wastes storage.

### 6.4. Key rotation and authentication limits

During rotation, the server may accept signatures from both old and new keys per policy. That **does not extend timestamp validity**: a request validly signed with an active key yet too old must still fail expiration. When `keyId` is used, key lookup tests, key-usage permissions, and nonce scoping must align consistently with client identity.

HMAC + timestamp + nonce establish that a request passes **authentication** and bounded anti-replay; they **never automatically grant permission** to transfer funds, read data, or invoke endpoints. After authentication succeeds, the system must still run **authorization** checks for the principal and resource.

### 6.5. Error observability without leaking secrets

Maintain internal outcome codes such as `timestamp_missing`, `timestamp_invalid`, `timestamp_expired`, `timestamp_future`, `signature_invalid`, and `nonce_replay` so tests and metrics distinguish causes. Logs may record error code, server time, request age, controlled `keyId`, and correlation ID; avoid logging shared secrets, full signatures, sensitive canonical requests, or full bodies. Public responses should follow the contract and anti-disclosure policy.

## 7. Checklist before finalizing tests

- [ ] Timestamp is signed alongside method, URI, and contract fields/body; timestamp cannot be modified standalone to extend validity.
- [ ] **Validly signed** requests with `ts < now - maxAge` are rejected; boundary `ts = now - maxAge` has explicit expectations.
- [ ] Far-future, missing, malformed, or overflowing timestamps are consistently rejected.
- [ ] Tests use a fixed clock without depending on `sleep`, CI runner time, or local timezone.
- [ ] Expired or bad-signature requests never consume nonces; in-window nonce replays are rejected.
- [ ] Proxy/gateway, multi-instance behavior, nonce TTL, and key rotation are tested per deployment contract.
- [ ] Passing HMAC authentication still traverses application authorization checks.

**Extended practice exercise:** Change the policy from `300 s / 60 s` to `120 s / 30 s`, update boundary tests, and verify nonce TTL; build an integration test through a gateway sending two requests with identical bodies and valid signatures, one timestamped at `now - 120 s` and one at `now - 121 s`. Confirm the second request is rejected specifically for **expired timestamp**, not canonicalization or HMAC mismatch.
