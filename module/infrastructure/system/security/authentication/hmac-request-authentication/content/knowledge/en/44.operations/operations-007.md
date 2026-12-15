# Handling Clock Drift in HMAC Request Authentication Operations

## 1. Problem Statement and Learning Outcomes

Within the **Operations** chapter, the topic **Handling Clock Drift** answers a core operational question: when clocks across clients, gateways, backends, or the nonce store drift out of sync, how should an HMAC system operate so it minimizes false rejections of valid requests without creating replay windows or authentication bypasses?

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. By contract, the client uses a **shared secret** to compute an HMAC over a **canonical request**, which may include method, URI, signed headers, and/or body. Timestamp and nonce must be part of the signed data so the server can validate freshness and prevent replay; key rotation, proxies/gateways, authentication, and authorization form the adjacent boundaries. A request with a valid HMAC tag **still fails authentication** if the timestamp is invalid, the nonce was already used, or the key is no longer valid.

In production, many issues cause time discrepancies: unsynchronized NTP/chrony services, VM pause/resume, hosts/containers losing reachability to time sources, backward clock steps on a node, manual time adjustments on mobile clients, timestamps generated too early inside a queue, gateway retries after timeouts, or applications confusing timezones or seconds vs milliseconds. A common symptom is a spike in `401`/`TIMESTAMP_EXPIRED` or `TIMESTAMP_TOO_FAR_IN_FUTURE` after a deploy, yet **clock drift cannot be concluded solely from HTTP status codes**.

After completing this lesson, you will be able to:

- Distinguish **wall-clock time**, **monotonic elapsed time**, **clock offset/skew**, and **clock drift**.
- Define timestamp contracts, past/future acceptance windows, boundary rules, time-source synchronization requirements, and tolerated uncertainty bounds.
- Separate real clock issues from canonicalization errors, Base64 mismatches, key rotation, tampered signed timestamps, and replays.
- Calculate and validate nonce TTLs covering the full timestamp window across multiple nodes with clock skew.
- Use Java `Clock` to decouple logic from system clocks, writing boundary and fault-injection tests.
- Monitor NTP health, server time offsets, rejection reasons, request latency, and gateway/Redis health without putting raw timestamps/nonces into metric labels.
- Build safe triage–containment–recovery runbooks when a cluster experiences clock skew or untrusted time sources.

**Core principle:** clock drift is a **time synchronization and verification policy** problem—never a reason to disable timestamps/nonces or silently widen acceptance windows indefinitely.

## 2. Concepts to Distinguish

| Term | Meaning | Relation to HMAC |
|---|---|---|
| **Wall clock** | Calendar time, such as a UTC instant. Can be adjusted or stepped. | Used to compare the signed timestamp against `now ± window`. |
| **Monotonic clock** | Process-level elapsed duration counter, unaffected by timezone changes or typical wall-clock adjustments. | Measures timeouts/latency inside one process; **cannot** directly replace client UTC timestamps. |
| **Clock offset / skew** | Difference between two clocks at the same reference instant. | Server running faster/slower than client makes timestamps look expired or too far in the future. |
| **Clock drift** | Rate at which a clock runs off-standard, causing offset to grow over time. | A node may boot accurately and gradually drift hours later. |
| **Clock step** | Sudden jump in wall-clock time. | Can reject fresh requests or instantaneously shrink/expand the freshness window. |
| **Clock slew** | Gradual clock correction by adjusting tick speed. | Avoids sudden jumps, yet offset must still be monitored during correction. |
| **Timestamp freshness window** | Permitted age range of a request relative to trusted `now`. | Bounds how old or future-dated a signed request may be accepted. |
| **Replay window** | Duration during which a validly signed request could be replayed if nonce guards fail. | Widening the freshness window requires retaining nonces proportionally longer. |
| **Clock uncertainty** | Trustworthy error bound of a time source. | When uncertainty is too high, freshness cannot be asserted safely; contain or fail closed. |

### 2.1. Simple Skew Example

Suppose client and server sit at the same true physical instant:

```text
True reference time:              12:00:00 UTC
Client clock:                     12:00:40 UTC (40 seconds fast)
Server clock:                     12:00:00 UTC
Client creates X-Timestamp:       12:00:40 UTC
```

If the server accepts timestamps **at most 30 seconds in the future**, the request fails with `TIMESTAMP_TOO_FAR_IN_FUTURE` even though the MAC is valid. This differs from an attacker modifying `X-Timestamp` after signing: when the timestamp header is part of the canonical request, altering it with the old tag yields a **MAC mismatch**, not evidence of clock drift.

Conversely, a client 400 seconds slow against a 300-second past window produces requests with valid MACs that get rejected as expired. Clock offset is relative: either the client, **the server, the gateway, or a specific backend node** may be wrong.

### 2.2. Wall Time Differs From Elapsed Time

- To evaluate request `X-Timestamp`, use the verifier's **trusted UTC wall clock**, e.g., `Instant.now(clock)`.
- To measure "how long verification took," use an elapsed/monotonic timer from your framework (Micrometer `Timer` or `System.nanoTime()` for intra-JVM durations).
- Never convert `System.nanoTime()` into a UTC instant for timestamp validation: nanosecond origins are process/runtime-arbitrary, not Unix epoch.
- Never use `LocalDateTime.now()` or local host timezones for HMAC timestamps when contracts require UTC; `Instant` represents a timezone-independent point in time.

## 3. Timestamp Contracts Must Be Exact on Format and Boundaries

An illustrative learning contract `HMAC-V1`:

- `X-Timestamp` is mandatory and **strictly single-valued**.
- Timestamp uses UTC ISO-8601 at whole-second precision (`yyyy-MM-dd'T'HH:mm:ss'Z'`), e.g., `2026-11-28T03:00:00Z`.
- Reject values missing `Z`, including fractional seconds, using offsets like `+07:00`, or using epoch milliseconds unless explicitly declared by the contract.
- Timestamp is included in the **canonical request** alongside version, method, URI, signed headers, body digest, and nonce.
- `maxPast = 300 seconds` and `maxFuture = 30 seconds` are **illustrative settings**, not universal defaults of HMAC or Spring Security.
- Against a single `now` reading from the verifier clock, a timestamp is valid when:

```text
now - maxPast <= signedTimestamp <= now + maxFuture
```

Both boundaries are **inclusive** in this example; production must explicitly specify inclusive vs exclusive behavior and test accordingly.

| Server now | Signed timestamp | Request age per server | Example outcome |
|---|---|---|---|
| `03:00:00Z` | `02:54:59Z` | 301 seconds ago | `EXPIRED` |
| `03:00:00Z` | `02:55:00Z` | 300 seconds ago | `VALID` |
| `03:00:00Z` | `03:00:00Z` | Current | `VALID` |
| `03:00:00Z` | `03:00:30Z` | 30 seconds ahead | `VALID` |
| `03:00:00Z` | `03:00:31Z` | 31 seconds ahead | `TOO_FAR_IN_FUTURE` |
| `03:00:00Z` | `03:00:00.000Z` | Invalid `HMAC-V1` demo format | `MALFORMED` |
| `03:00:00Z` | `10:00:00+07:00` | Same instant, wrong wire format | `MALFORMED` |

**Never substitute time checks for MAC verification.** Timestamp resides inside the signed payload so an attacker cannot shift request age by editing headers. If another signed field is modified, the MAC must fail; freshness and signature integrity are independent checks that must both pass.

### 3.1. Request Processing Order

You may optimize by parsing timestamps and rejecting requests **obviously malformed or outside the window** before computing HMAC to save CPU against bogus traffic. However, that outcome only proves **the wire timestamp input was invalid**, not that the credential holder signed a bad timestamp.

To reliably confirm clock drift of an **authenticated** client, evaluate the delta on **timestamps inside requests whose MAC succeeded**. Production often balances both:

```mermaid
flowchart TD
    A["HTTP request"] --> B["Size/header limits + grammar parse"]
    B --> C{"Timestamp in preliminary window?"}
    C -->|No| D["Reject freshness; no principal"]
    C -->|Yes| E["Scoped credential/key lookup"]
    E --> F["Canonicalize raw signed fields/body"]
    F --> G{"HMAC comparison valid?"}
    G -->|No| H["Reject signature; no principal"]
    G -->|Yes| I["Check freshness against trusted clock"]
    I -->|No| J["Reject timestamp; no principal"]
    I -->|Yes| K["Atomic reserve nonce with TTL"]
    K -->|Duplicate| L["Reject replay"]
    K -->|Store error| M["Fail closed: infrastructure error"]
    K -->|New| N["Authenticated principal"]
    N --> O["Separate authorization"]
```

The diagram permits a preliminary freshness filter to shed load, followed by verification at the **exact defined evaluation point and policy**. Production is not strictly forced to check freshness twice: a pipeline may equally verify MAC before freshness. What matters is that requests delayed by key stores or body hashing still use a clear, consistent evaluation instant so expired requests never produce side effects.

**Never reserve a nonce before proving valid MAC/key** if doing so allows forged requests to consume a legitimate client's nonce namespace.

## 4. Which Layers Are Affected by Clock Drift?

### 4.1. Client Clock

- Mobile/IoT devices can lose time sync, stay powered off, be manually adjusted, or boot with bad RTCs.
- SDKs may stamp `X-Timestamp` **when building the request**, then leave it queued for minutes before sending.
- Retries might resend the exact request with an old timestamp and already-used nonce; if a retry is a **new attempt**, it needs fresh signing and business idempotency.
- A client serializing local timezone without `Z` may transmit a completely unintended instant.

Remediate by checking clock sync, stamping as close to transmission as possible per trust policy, standardizing on UTC, and using reliable time libraries. Never let callers set arbitrary `X-Timestamp` values outside a format-enforcing signer.

### 4.2. Multi-Node Verifier Backends

If node A is +60 seconds fast and node B is -60 seconds slow, the exact same request gets evaluated differently. Load balancing makes errors look "random," especially near window boundaries.

Solution: every verifier node must enforce a **time-source health policy** and maximum allowed offset; drain nodes with untrusted clocks from freshness-sensitive traffic rather than widening the cluster-wide window. Use managed, topology-consistent time sources and monitor per-node telemetry.

### 4.3. Gateways and TLS Termination

A gateway may:

- Verify HMAC **before** rewriting URIs, then pass a trusted identity assertion to the backend.
- Simply terminate TLS and proxy HTTP while the backend verifies HMAC.
- Record `Date`/request times or route across regions with differing clock offsets.
- Queue/retry requests, aging the timestamp before the verifier sees it.

Establish where the **authoritative freshness check** lives. If the gateway verifies, the gateway clock must be trusted; if the backend verifies, the backend clock governs—never trust unverified proxy time headers to "correct `now`." Self-declared `Date` or `X-Server-Time` headers are not trustworthy time sources for authentication decisions.

TLS only protects the transport channel when properly configured; it **does not** replace timestamp/nonce validation or eliminate clock drift.

### 4.4. Replay Store and TTL

Once MAC and freshness pass, the nonce must be reserved atomically in a shared store. A fast or slow node affects:

- How long a nonce record must remain retained.
- Expiration timing when Redis or databases rely on wall-clock time.
- Boundary handling when multiple valid requests hit different nodes.
- Ensuring failovers/evictions/restarts do not forget nonces while requests might still be accepted.

Include freshness policy, nonce TTL, and desynchronization of **both verifiers and the replay store** in the same threat model.

## 5. Calculating Nonce TTL Safely Under Clock Skew

A common operational bug: the past acceptance window is 300 seconds, so nonces are stored with a 300-second TTL. That can be **too short**.

Suppose:

- `maxPast = 300s`;
- `maxFuture = 30s`;
- A first request arrives when its signed timestamp sits **30 seconds in the future**, which is still valid.

At initial time `T0`:

```text
serverNow(T0) = 12:00:00
signedTime    = 12:00:30  (maxFuture)
lastAllowedBySameClock = 12:05:30  (signedTime + maxPast)
minimumRemainingLifetime = 330 seconds
```

If TTL is only 300 seconds from first reservation, Redis may delete the nonce at 12:05:00 while a request carrying the exact same timestamp remains acceptable until 12:05:30. A duplicate request **could be accepted a second time** after the nonce vanished.

### Conservative Design Rule

For a two-sided window around trusted `now` with TTL starting at initial reservation:

```text
minimumTTL >= maxPast + maxFuture
              + boundOnVerifierClockDifferences
              + safetyMarginForProcessingAndStore
```

This formula is a **conservative capacity-planning rule**, not a substitute for exact per-system modeling. For instance, `300 + 30 + 10 = 340 seconds` if 10 seconds covers inter-node differences and margins. Nodes drifting beyond the margin break the invariant; restore time synchronization or fail closed.

In production, you can compute TTL relative to `signedTimestamp + maxPast` from the verifier's reservation time plus a margin. That saves memory compared to fixed worst-case TTLs, though it requires analyzing races, inter-node clock differences, and minimum TTL floors. Never shrink TTL below safe bounds merely to save Redis memory.

### 5.1. One Atomic Reserve Command

With Redis, conceptually use:

```text
SET replay:<client-scope>:<keyId>:<nonce> 1 NX PX <ttlMillis>
```

- `NX` creates the key only if absent.
- `PX` sets expiration in milliseconds in **the same atomic command**.
- `SET NX` succeeding proves the nonce is fresh in that key namespace; never run `EXISTS` followed by `SET`.
- Namespace includes identifiers bound to verified credentials—never trust unauthenticated header tenant/client values as authority.
- Never log full Redis keys if they contain sensitive nonces/IDs.
- Enforce memory bounds, eviction policies, and persistence/failover checks; if nonces are evicted early, replay protection fails regardless of mathematical TTL correctness.

**Watch out for the Redis clock:** TTL is a data-store function, not proof that verifier clocks and Redis clocks are synchronized. Redis uses system time mechanisms where wall-clock jumps can affect expiration; measure and test against your real version/topology. When time sources or replay state become untrustworthy, reject requests to preserve anti-replay.

### 5.2. Bidirectional Skew Between Nodes

Suppose node A runs 3 seconds fast and node B runs 3 seconds slow. Their **relative difference** is 6 seconds. A nonce reserved at A may still need to be remembered when hitting B, even though both lie within ±3 seconds of the reference source. Thus, the margin must cover the **maximum relative skew** between all verifying endpoints accepting requests, not just one node's individual offset.

If a node cannot prove it lies within its designed time bound, stop letting it process HMAC requests "because it usually works"; pull it from freshness-sensitive traffic or fail closed with an appropriate infrastructure error.

## 6. Time Sources: NTP/chrony, Virtualization, and Multi-Region Sync

Time synchronization is an **operational control**, not optional log housekeeping. Typical requirements:

1. Hosts run NTP/chrony or a managed platform time service.
2. Reachability to trusted time sources complies with network, authentication, and monitoring policies for the threat model.
3. Redundant reference sources when fault tolerance is required; avoid single unmonitored endpoints.
4. Track time offset, sync status, time since last update, stratum/quality, and desync alerts.
5. Enforce a **max tolerated offset**, separate from the request acceptance window.
6. New nodes or VMs resuming from pause/snapshot must pass time-health checks **before receiving protected traffic**.
7. Redis/replay stores and verifier nodes must share compatible time-sync policies—not just application pods.

Example **read-only** diagnostic commands on Linux hosts using chrony:

```bash
chronyc tracking
chronyc sources -v
timedatectl show -p NTPSynchronized -p TimeUSec
date -u
```

These are reference commands; not every image/container installs chrony or has access to host daemons. On Kubernetes, pods typically share the **host kernel's clock**, so you cannot "fix NTP inside each container" independently. Investigate node/host time sync and platform behavior first, then assess pod impact.

On Windows hosts, `w32tm /query /status` and `w32tm /query /peers` are OS-level observation examples; tooling varies by environment. Never force sudden clock-adjustment commands on live transaction servers just to experiment, as large jumps disrupt timeouts, caches, TLS, and audit records.

### 6.1. VM Resume, Snapshots, and Autoscaling

A node booted from a snapshot may carry an unsynchronized clock; a pod scheduled onto a drifted host can immediately start emitting spurious 401s. Runbooks should mandate:

- Checking host time health in verifier readiness checks.
- Providing warm-up/grace intervals for time sources to converge before serving protected traffic.
- Tagging time-sync metrics by trusted inventory `node/instance`, never from request fields.
- Avoiding infinite liveness restarts when the root cause is the host's time source.
- Separating client skew from server node drift using an independent reference source.

## 7. Java: Using `Clock` and `Instant` Instead of Scattered System Time

Testable designs **inject `Clock`** into the timestamp verifier. Avoid calling `Instant.now()` in scattered places for a single decision; sample `now` once and evaluate consistently.

### 7.1. Parsing and Freshness Rules

The following is an **application helper** for a demo contract accepting exact whole-second UTC timestamps. It does not replace an HMAC verifier or build principals.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.Objects;
import java.util.regex.Pattern;

enum FreshnessResult {
    VALID,
    MISSING_OR_MALFORMED,
    EXPIRED,
    TOO_FAR_IN_FUTURE
}

final class HmacTimestampPolicy {

    private static final Pattern UTC_SECOND =
        Pattern.compile(
            "\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}Z");

    private final Clock clock;
    private final Duration maxPast;
    private final Duration maxFuture;

    HmacTimestampPolicy(
            Clock clock, Duration maxPast, Duration maxFuture) {

        this.clock = Objects.requireNonNull(clock);
        this.maxPast = Objects.requireNonNull(maxPast);
        this.maxFuture = Objects.requireNonNull(maxFuture);

        if (maxPast.isNegative() || maxFuture.isNegative()) {
            throw new IllegalArgumentException(
                "Timestamp windows must be nonnegative");
        }
    }

    FreshnessResult check(String timestamp) {
        if (timestamp == null
                || !UTC_SECOND.matcher(timestamp).matches()) {
            return FreshnessResult.MISSING_OR_MALFORMED;
        }

        Instant signedTime;
        try {
            signedTime = Instant.parse(timestamp);
        } catch (DateTimeParseException ex) {
            return FreshnessResult.MISSING_OR_MALFORMED;
        }

        Instant now = clock.instant(); // One trusted now per decision.
        if (signedTime.isBefore(now.minus(maxPast))) {
            return FreshnessResult.EXPIRED;
        }
        if (signedTime.isAfter(now.plus(maxFuture))) {
            return FreshnessResult.TOO_FAR_IN_FUTURE;
        }

        return FreshnessResult.VALID;
    }
}
```

**Application notes:** the regex enforces wire grammar while `Instant.parse` validates calendar/clock values. If a contract allows epoch seconds or fractional seconds, implement a distinct parser/version with separate golden tests—**never** guess multiple formats to "fix" 401 errors.

Because this checks boundaries with `isBefore`/`isAfter`, **exact boundary instants are accepted**. `Clock` keeps tests independent of wall dates or machine timezones. In production, enforce HTTP header size limits and reject duplicated signed headers **before** calling this helper, avoiding arbitrary proxy/parser header selection.

### 7.2. Configuring `Clock` in Spring

Provide the UTC system clock via dependency injection:

```java
@Configuration
class TimeConfiguration {

    @Bean
    Clock utcClock() {
        return Clock.systemUTC();
    }

    @Bean
    HmacTimestampPolicy timestampPolicy(Clock utcClock) {
        return new HmacTimestampPolicy(
            utcClock,
            Duration.ofMinutes(5),
            Duration.ofSeconds(30));
    }
}
```

`Clock.systemUTC()` **does not automatically guarantee an accurate host clock**. It simply wraps the host clock in UTC; time sync, readiness gates, and health alerts remain operational requirements. Never configure a permanent `Clock.offset(...)` in production to "compensate" for client drift without explicit policy approval and governance.

### 7.3. Testing With `Clock.fixed`

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class HmacTimestampPolicyTest {

    private HmacTimestampPolicy policyAt(String nowUtc) {
        Clock clock = Clock.fixed(
            Instant.parse(nowUtc), ZoneOffset.UTC);

        return new HmacTimestampPolicy(
            clock,
            Duration.ofSeconds(300),
            Duration.ofSeconds(30));
    }

    @Test
    void acceptsInclusiveWindowBoundaries() {
        HmacTimestampPolicy p =
            policyAt("2026-11-28T03:00:00Z");

        assertEquals(FreshnessResult.VALID,
            p.check("2026-11-28T02:55:00Z"));
        assertEquals(FreshnessResult.VALID,
            p.check("2026-11-28T03:00:30Z"));
    }

    @Test
    void rejectsOldAndFutureTimestamps() {
        HmacTimestampPolicy p =
            policyAt("2026-11-28T03:00:00Z");

        assertEquals(FreshnessResult.EXPIRED,
            p.check("2026-11-28T02:54:59Z"));
        assertEquals(FreshnessResult.TOO_FAR_IN_FUTURE,
            p.check("2026-11-28T03:00:31Z"));
    }

    @Test
    void rejectsUnsupportedRepresentations() {
        HmacTimestampPolicy p =
            policyAt("2026-11-28T03:00:00Z");

        assertEquals(FreshnessResult.MISSING_OR_MALFORMED,
            p.check("2026-11-28T10:00:00+07:00"));
        assertEquals(FreshnessResult.MISSING_OR_MALFORMED,
            p.check("2026-11-28T03:00:00.000Z"));
        assertEquals(FreshnessResult.MISSING_OR_MALFORMED,
            p.check(null));
    }
}
```

These examples drop cleanly into JUnit 5 on Java 17+. They test only the **timestamp helper**, not MAC, key, nonce, or Spring Security integration. In end-to-end auth tests, construct requests with **valid MACs over the chosen test timestamps** so freshness behavior is not masked by signature mismatches.

### 7.4. Simulating Drift With `Clock.offset`

```java
Clock reference = Clock.fixed(
    Instant.parse("2026-11-28T03:00:00Z"),
    ZoneOffset.UTC);

Clock aheadFortySeconds =
    Clock.offset(reference, Duration.ofSeconds(40));

HmacTimestampPolicy driftedVerifier =
    new HmacTimestampPolicy(
        aheadFortySeconds,
        Duration.ofSeconds(300),
        Duration.ofSeconds(30));

// Server is 40s fast, so a timestamp accurate per reference
// looks 40s old, yet remains within maxPast=300s.
assertEquals(FreshnessResult.VALID,
    driftedVerifier.check("2026-11-28T03:00:00Z"));
```

This illustrates a **fixed clock offset**, not cumulative drift rate. To test step/rollback changes mid-process, use a step-controllable test `Clock` or separate `Clock.fixed` instances for independent decision instants. Never alter the system clock of CI runners.

## 8. Integrating Freshness Into HMAC Authentication in the Right Order

Suppose Spring Security uses a custom `AuthenticationProvider` or verifier service. The logic should maintain clear boundaries:

```text
HTTP request
  -> Validate header grammar, method/path, size/format
  -> Find candidate credential in client/tenant scope
  -> Verify key state and allowed signature suite
  -> Reconstruct canonical request from exact signed bytes
  -> Decode tag and compare HMAC
  -> Evaluate signed timestamp against trusted verifier Clock
  -> Atomic reserve signed nonce in shared store
  -> Create authenticated principal with server-side authorities
  -> Run authorization for required permissions
  -> Execute business handler
```

This order is clean to reason about, though pipelines may filter obviously invalid timestamps **before** MAC to prevent CPU DoS. When doing so, split telemetry by checkpoint so not every 401 gets labeled "valid-MAC client with clock skew."

### 8.1. Java Orchestration Skeleton

```java
final class HmacRequestAuthenticator {

    private final CandidateKeyRepository keys;
    private final HmacVerifier macVerifier;
    private final HmacTimestampPolicy timestampPolicy;
    private final NonceStore nonceStore;

    Authentication authenticate(SignedHttpRequest req) {
        // req already passed parser/size checks; pseudocode.
        CandidateKey key =
            keys.lookupWithinClaimedClientScope(req.keyId(),
                                                req.clientId());

        key.requireUsableFor(req.suite());
        macVerifier.requireMatchingTag(key, req);

        FreshnessResult freshness =
            timestampPolicy.check(req.signedTimestamp());

        if (freshness != FreshnessResult.VALID) {
            throw new BadCredentialsException(
                "Invalid HMAC request");
        }

        // Nonce/key/clientId/timestamp are already MAC-signed values.
        // Reserve is atomic on the shared store.
        // Store timeout => fail closed, no principal created.
        boolean reserved = nonceStore.reserveIfAbsent(
            key.replayScope(), req.signedNonce());

        if (!reserved) {
            throw new BadCredentialsException(
                "Invalid HMAC request");
        }

        return createAuthenticationFromVerifiedKey(key);
    }
}
```

These classes are **illustrative application APIs**, not built-in Java/Spring types; note `reserveIfAbsent` omits the TTL parameter for brevity—production must supply policy-derived TTLs and distinguish store timeouts from duplicate nonces. Never swallow Redis exceptions silently. `createAuthenticationFromVerifiedKey` reads identity/authorities solely from server-side metadata, **never** from unchecked headers.

### 8.2. Authentication Differs From Authorization

- Valid timestamp, invalid MAC → **unauthenticated**.
- Valid MAC, expired timestamp → **unauthenticated**.
- Valid MAC/timestamp, replayed nonce → **unauthenticated**.
- Valid MAC/timestamp/nonce/key, missing `orders:write` permission → **authenticated, authorization denied** (typically HTTP 403).
- Gateway authenticating HMAC for the backend works only when assertions cross an authenticated trust boundary and the backend verifies scopes; the backend must never trust caller-supplied `X-Authenticated-Client` headers.

Never adjust `maxPast` to work around `403` permission errors or `SIGNATURE_INVALID` errors from canonical URI mismatches.

## 9. Runbook for Identifying and Investigating Clock Drift

When dashboards show rising `TIMESTAMP_EXPIRED` or `TIMESTAMP_TOO_FAR_IN_FUTURE`, follow this sequence:

### Step 1 — Confirm the Exact Error Class

- Separate HMAC `401`s from `403` authorization, `429` gateway rate limits, `5xx` infrastructure errors, and `400` malformed timestamps.
- Inspect internal reason enums: `TIMESTAMP_EXPIRED`, `TIMESTAMP_FUTURE`, `MALFORMED_TIMESTAMP`, `SIGNATURE_INVALID`, `NONCE_REPLAY`, `KEY_NOT_ACCEPTED`.
- Verify whether the verifier read a MAC-protected timestamp or rejected early before MAC.
- Never infer clock drift solely from total HTTP 401 counts.

### Step 2 — Isolate by Node/Route/Deployment

- Is it concentrated on one node, availability zone, cluster, gateway, or client SDK version?
- Do affected nodes show `unsynchronized` time sync, large offsets, or recent resume/reschedule events?
- Did errors start after a canonicalizer deploy, proxy path/host change, key rotation, or NTP config update?
- Do requests from the same client succeed on other nodes? If so, check node clock offsets before asking the client to fix its clock.

### Step 3 — Compare Clocks Against a Trusted Reference

- Use authorized time-sync telemetry or host commands; never compare casually against personal devices or arbitrary websites.
- Record offset/uncertainty, sync status, and time since last sync across **all verification points**.
- Distinguish "server fast relative to client" from "client slow relative to server" using a third trusted time reference whenever possible.
- Check for leap/step events, VM pauses, or network partitions blocking time sources.

### Step 4 — Inspect Signing Logic and Execution Timing

- When does the client stamp the timestamp: immediately before sending, or when enqueuing a job minutes earlier?
- Do UTC format and units match the contract; did the client send epoch milliseconds instead of seconds?
- Is `X-Timestamp` included in canonical bytes? Did the gateway alter headers, `Host`, or signed paths?
- If errors began after a deploy, run golden vectors signed with a **dummy secret** through a test proxy; never turn on raw canonical request logging in production.

### Step 5 — Check Anti-Replay

- Is `NonceStore` shared across all verifiers using atomic insert-if-absent?
- Is TTL sized for `maxPast + maxFuture + margin` or remaining valid window, accounting for clock differences?
- Did Redis evictions, failovers, or store clock jumps expire nonce keys early?
- Could requests be accepted again after TTL expiry while their timestamps remain valid?

### Step 6 — Containment and Recovery

- If a verifier's time sync is untrusted, **drain that node from freshness-sensitive traffic** via safe readiness/route controls, or fail closed on affected endpoints.
- Restore time sync using platform mechanisms; never manually adjust clocks on live sensitive transaction hosts without impact analysis.
- Adjust freshness windows only via reviewed security policy changes after validating nonce TTL, Redis capacity, and all clients; never carve out unbounded exceptions for one client.
- Monitor per-node/route timestamp errors, nonce replays, body/auth latency, and acceptance rates as nodes converge.
- Run negative replay tests and positive signed tests with fresh nonces before returning nodes to full traffic.

Never drop timestamp or nonce checks to "reduce 401 errors"; without a trusted `now`, freshness cannot be enforced.

## 10. Monitoring: Observing Clock Health Without Exposing Secrets

### 10.1. Signals to Track

| Metric / Source | Meaning | Scope |
|---|---|---|
| Time synchronization offset | Node clock offset vs active sync source. | By configured host/node/instance. |
| Time sync status/quality | Sync active, sample age, uncertainty. | Verifier nodes and replay store hosts. |
| `hmac.authentication.requests{reason}` | Auth rejections for expired/future/malformed timestamps. | Route ID and finite reason enum. |
| HMAC comparison outcome | Actual `match` and `mismatch` counts. | Never conflate with all 401s. |
| Signed timestamp offset histogram | `serverNow - signedTime` for MAC-valid requests. | Finite buckets; never label with raw timestamps or client IDs. |
| `hmac.replay.reservations` | New/duplicate/error counts per route. | Diagnoses replay guard and TTL. |
| Client/gateway/HTTP latency | Whether queues, retries, or network delays age timestamps. | Per measurement point and route. |
| Key lifecycle / deployments | Rotations, revocations, change markers. | Separates time faults from credential faults. |

**Compute signed timestamp deltas only for MAC-valid requests** when inferring client signing times. For unauthenticated timestamps, attackers can inject arbitrary values and skew histograms; pre-MAC rejections can be tracked separately as input validation drops, never labeled "verified client clock."

Deltas between signed timestamps and server `now` also capture **network delay, queue delay, pre-send signing delay, and retries**; they do not isolate client clock offset alone. Use independent time sources or client telemetry before concluding drift.

### 10.2. Illustrative PromQL

Assuming counters follow these conventions:

```promql
sum by (route, reason) (
  rate(hmac_authentication_requests_total{
    reason=~"timestamp_expired|timestamp_future|timestamp_malformed"
  }[5m])
)
```

Track replay store errors:

```promql
sum by (route) (
  increase(hmac_replay_store_errors_total[5m])
)
```

If an exporter provides a time-sync metric with **illustrative** name `time_sync_offset_seconds`:

```promql
max by (instance) (
  abs(time_sync_offset_seconds)
)
```

**Note:** time-sync metric names and semantics depend on your exporter/platform; `time_sync_offset_seconds` does not exist universally by default. Verify exporter docs and live output. Alerts need sustained durations, minimum traffic floors when using ratios, and sample uncertainty awareness; never treat one transient offset reading as proof every request failed.

### 10.3. Actionable Alerts

- Verifier node **loses synchronization** with trusted time sources or offset exceeds operational tolerance well before hitting the freshness window.
- Timestamp rejection rate spikes on a node or region with **sufficient sample volume** and sustained duration.
- Signed timestamp offset histogram shifts abruptly across verified clients while node offsets remain flat.
- Nonce replays or replay store errors spike following freshness policy or time-config changes.
- A rollback/deploy widens `maxPast/maxFuture` without security policy approval.
- Replay store host time sync falls out of operational bounds, particularly after failover.

**Avoid alerting on "timestamp expired > 0"** globally: some clients legitimately send stale retries. Base alerts on baselines, traffic volume, impact on valid clients, and endpoint risk.

## 11. Time Drift and Security Logging

Fields commonly over-logged during debugging:

- `X-Signature`, expected HMAC tags, shared secrets, full canonical requests.
- `X-Nonce` and raw Redis keys containing nonces.
- Raw URIs/queries or bodies containing tokens/PII, even when just comparing timestamps.
- Arbitrary `X-Key-Id`/client IDs as Prometheus labels.
- Unvalidated `Forwarded`/`X-Original-URI` headers.

Use an allowlisted event schema:

```json
{
  "event": "hmac.authentication",
  "request_id": "lab-7f92b6c4",
  "route_id": "partner_orders_create",
  "outcome": "REJECTED",
  "reason": "TIMESTAMP_EXPIRED",
  "verifier_location": "backend",
  "clock_health": "SYNCED",
  "duration_ms": 6
}
```

`request_id` comes from trusted infrastructure; omit raw timestamps unless log policy requires them, and never dump full exception messages as reason codes. When per-client investigation is needed, use access-restricted audit stores with defined retention rather than unbounded client-ID metrics.

`clock_health` reflects infrastructure-evaluated status, not a self-declared header. Logging `TIMESTAMP_EXPIRED` without the raw value suffices for most trend analysis; to debug signer bugs, use mock fixtures in controlled environments.

## 12. Mandatory Test Scenarios

A test environment needs an injectable `Clock`, an **independent** signer, a shared test replay store, and the full Spring Security chain.

| ID | Condition | Expectation |
|---|---|---|
| `T01` | Valid MAC/key, timestamp = `now`, fresh nonce | Authentication passes; separate authorization runs. |
| `T02` | Timestamp at exact past boundary `now-300s`, valid signed MAC | Accepted per demo policy. |
| `T03` | Stale timestamp `now-301s`, valid signed MAC | `TIMESTAMP_EXPIRED`; handler does not execute. |
| `T04` | Timestamp at exact future boundary `now+30s`, valid signed MAC | Accepted; nonce TTL covers window adequately. |
| `T05` | Future timestamp `now+31s`, valid signed MAC | `TOO_FAR_IN_FUTURE`. |
| `T06` | Missing/malformed/duplicate timestamp header | Rejected at parser/grammar; no principal issued. |
| `T07` | Alter timestamp post-signing while keeping tag | HMAC mismatch; not a pure drift test. |
| `T08` | Verifier clock fast/slow within limits | Acceptance matches policy per node. |
| `T09` | Clock steps backward/forward mid-traffic | Never fails open; time-health guard/readiness triggers. |
| `T10` | Client signs early then request waits in queue past window | Rejected expired; fix signing timing and retries. |
| `T11` | Two nodes with differing offsets receive same nonce | At most one accepted; TTL does not expire prematurely. |
| `T12` | Nonce expires TTL **while** timestamp remains valid | This is a **bug**; test must fail until TTL/margin fixed. |
| `T13` | Replay store timeout/failure | Fail closed, zero side effects. |
| `T14` | Redis failover/eviction/host clock step | Anti-replay preserved; if unprovable, reject. |
| `T15` | Revoked key with valid MAC/timestamp | Reject credential; not masked by freshness. |
| `T16` | Valid HMAC lacking authority | Authorization `403`; not a timestamp failure. |
| `T17` | Gateway rewrites URI/Host/signed headers | Outcome follows canonical contract; not mislabeled "drift." |
| `T18` | Two clients with differing UTC timestamp formats | Only contract-specified format accepted; test compatibility. |
| `T19` | Client passes epoch milliseconds in seconds field | Reject format/range without arbitrary overflow. |
| `T20` | Newly booted node from snapshot with unsynced clock | Blocked from protected traffic until clock health passes. |

### 12.1. Avoid "False Green" Time Tests

**Wrong:** compute MAC with current time, edit the header to 6 minutes ago, see `401`, and conclude expiration works. Because timestamp is signed, header tampering breaks the MAC, so the `401` may come from signature failure.

**Right:** have the signer fixture sign **an already-expired timestamp from the start**, using an active test key and fresh nonce. Fix the verifier `Clock` and assert internal reason `TIMESTAMP_EXPIRED` or probe that the exact freshness branch rejected. Also assert handlers/services did not run.

### 12.2. Testing Nonce TTL With Fake Time and a Real Store

In unit tests, a fake nonce store with a controllable clock can verify TTL boundaries. To prove Redis TTL/eviction/failover behavior, run **integration tests against a production-like store**; never assume a real store is safe solely because a fake map passed.

An essential regression test:

1. Pick timestamp `T0 + maxFuture` and validly sign a request.
2. Reserve the nonce at `T0` through node A.
3. Advance test time near `T0 + maxPast + maxFuture`, or coordinate via controllable test timing to avoid long sleeps.
4. Resend the exact signed request through node B while the timestamp remains valid.
5. Assert it is still **rejected as a replay**. Once the timestamp exits the window, the request is rejected for freshness even after the nonce key expires.

When application tests use `Clock.fixed` while real Redis uses OS wall clock, **advancing Java `Clock` does not advance Redis TTL**. Test store/TTL independently with appropriate time control or run integration tests using real elapsed delays and timeouts.

## 13. Operating Spring MVC and WebFlux Under Time Anomalies

### Spring MVC / Servlet

In Spring Security MVC, the HMAC verifier may sit in a `OncePerRequestFilter` or `AuthenticationProvider`. A body-signing request needs a wrapper replaying exact bytes for `@RequestBody`; never assume `ContentCachingRequestWrapper` automatically replays an already-consumed input stream.

Regarding clock drift:

- Inject a single `Clock` used consistently across every freshness check.
- Ensure filter order and failure mapping never convert `TIMESTAMP_EXPIRED` into anonymous success.
- Separate `AuthenticationEntryPoint` (401 or contract error) from `AccessDeniedHandler` (403).
- Prevent double-registering custom filters, which reserves the nonce twice and triggers false replay rejections.
- Measure thread queuing, key lookup, and replay store latencies; requests may expire due to server-side queuing rather than clock skew.

### Spring WebFlux / Reactive

In WebFlux, asynchronous execution makes when `now` is sampled critical:

- Sample time when **actually verifying** inside the reactive subscription/lifecycle, not prematurely when assembling the `Mono`.
- Never call `block()` for key/nonce lookups on Netty event loops; slow queuing can expire timestamps.
- `ReactiveSecurityContextHolder` carries identity in the Reactor Context; never use Servlet `ThreadLocal` `SecurityContextHolder` as truth.
- When filters read `Flux<DataBuffer>` to hash bodies, cache/decorate with size bounds and release pooled buffers on success/error/cancel.
- If retries/resubscriptions re-run the verifier on the same nonce, distinguish genuine replay attempts from reactive logic bugs.
- Measure latency with completion-signal timers, not subtracting two wall-clock `Instant.now()` calls that could jump backward and yield negative durations.

Core rule: whether blocking or reactive, **never execute handlers before MAC, key status, freshness, and nonce reservation pass**. Clock drift is never a valid reason to construct a "provisional" principal.

## 14. Containment Decisions When Clients or Servers Drift

| Situation | Safe Decision | Avoid |
|---|---|---|
| One client consistently sends future timestamps while server clock is healthy | Share time-sync/SDK info, expose trusted time endpoint if architecture provides; test client signer. | Opening an unlimited future window for that client. |
| One verifier node is unsynchronized | Drain node from protected traffic or fail closed, restore time sync, then canary. | Leaving it in the load balancer because "most nodes are right." |
| High gateway queuing ages requests past expiration | Reduce queue/latency, evaluate retry and send-time stamping; policy changes only via review. | Removing timestamp from HMAC. |
| Entire region skewed due to time-source incident | Platform incident; contain based on API sensitivity, fail closed if freshness unprovable. | Bulk manual clock edits without checking transaction states. |
| NTP/chrony briefly loses upstream while current offset stays small | Monitor holdover uncertainty, readiness policy, and alerts; conditionally continue while accuracy holds. | Assuming "NTP down" means all nodes failed or blindly assuming "it's fine." |
| Replay store TTL is shorter than freshness window | Fix TTL/policy, assess existing nonces and replay risk, regression test. | Raising TTL only for new nonces and declaring past requests safe. |
| Redis eviction/clock jump drops nonces early | Contain/fail closed within affected scope; inspect capacity and state restoration. | Falling back to unsynchronized local nonce caches. |
| Key rotation just occurred, 401s spike | Inspect key state/scope, verify-only overlap, and caches; triage before touching time settings. | Widening timestamp window to mask key errors. |

**Trade-off to document:** wider windows lower false rejections from minor skew, but lengthen how long signed requests remain usable if nonce protection fails. Whenever altering window sizes, simultaneously review TTL, Redis capacity, monitoring, threat model, and deployment schedules across all verifiers.

## 15. Incident Scenario 1: One Kubernetes Node Drifts by 90 Seconds

### Symptoms

The same client signs validly; requests hitting node A succeed, while requests hitting node B fail with `TIMESTAMP_TOO_FAR_IN_FUTURE` or elevated expiration rates. Node B was scheduled onto a host with broken time synchronization.

### Investigation Steps

1. Confirm identical route/gateway, client signer, and key using **fresh requests with fresh nonces** per attempt; never reuse a nonce and mistake replay for skew.
2. Check host/node time-sync telemetry, offsets, and pod placement; confirm node B is the outlier.
3. Verify timestamp acceptance bounds and verifier trusted clock before asking clients to change their clocks.
4. Drain node B from protected traffic, fix host time synchronization, and verify readiness.
5. Run positive HMAC + negative expired/future/replay probes against node B; restore node B once offset and uncertainty return within limits.
6. Assess rejected requests during the impact window and notify affected clients if needed; never auto-replay `POST`s lacking idempotency policies.

**Lesson learned:** clock drift in Kubernetes can be a **host** issue rather than a per-pod bug. Remediate via host/pool NTP/time services—never install an ad-hoc cron job tweaking clocks inside containers.

## 16. Incident Scenario 2: Client Queue Signs Too Early

### Symptoms

The client app builds JSON, timestamp, and signature when enqueueing a job. A worker sends it 7 minutes later. The backend rejects with `TIMESTAMP_EXPIRED` even though both clocks are synchronized.

### Root Cause

The timestamp reflects **request preparation time**, not transmission time. This is a signer/retry design flaw, not clock drift.

### Remediation

- Prepare payload data ahead of time, but generate timestamp, nonce, and HMAC **close to actual transmission**.
- When a queue retries an operation, re-sign per contract and keep a **business idempotency key** to avoid duplicate transactions. A fresh nonce does not replace an idempotency key.
- If the server accepted the first request before response loss, retrying with a new nonce could duplicate side effects; business logic needs independent idempotency/reconciliation.
- Track client-side `time_from_sign_to_send` if observable; never send raw secrets or signatures in telemetry.

**Wrong:** raising `maxPast` to 15 minutes merely to hide a 7-minute queue delay without evaluating replay windows and nonce TTLs.

## 17. Incident Scenario 3: Nonce TTL Shorter Than Acceptance Window

### Symptoms

The server accepts timestamps up to 30 seconds in the future and 300 seconds in the past. The nonce store sets `EX 300` on all requests. A future-dated signed request passes initially, then passes a second time before the freshness window ends because the nonce expired.

### Remediation

1. Reproduce in lab using dummy secrets and multiple verifiers with controlled offsets.
2. Adjust policy TTL to cover `maxPast + maxFuture + margin` using atomic `SET NX PX` or equivalent.
3. Inspect Redis eviction, failover, host time sync, and key state; longer TTLs fail if the store evicts early.
4. Assess impact and potential replays of requests signed prior to the fix.
5. Run TTL boundary and multi-node concurrent replay tests on the real stack.
6. Add regression tests tying any freshness window change to the TTL invariant check.

**Note:** raising TTL for **new** nonces leaves **already-stored nonces** on the old shorter TTL. Plan a transition/containment strategy for the overlap window if your risk model requires it.

## 18. Incident Scenario 4: Gateway Retries Age Requests Out

### Symptoms

The gateway retries a slow upstream; the first attempt may have succeeded, and the retry sends the exact same signed request and nonce. Some retries return `NONCE_REPLAY`; further-delayed retries hit `TIMESTAMP_EXPIRED`.

### Diagnosis

- Did the first request reach the handler and commit?
- Is gateway retry enabled on non-idempotent methods?
- Was the nonce reserved on the first attempt, or is there genuine drift?
- Was the timestamp generated at the client and still valid during retries?
- Did the gateway rewrite the signed target or signed headers on retry?

### Handling

Define retry policies for signed requests: non-idempotent operations require idempotency/reconciliation—never bypass nonce checks for repeated requests. If the client intentionally retries as a new request, re-sign with fresh nonce/timestamp while keeping the business idempotency key per contract. If the gateway retries the exact signed request, the backend **must keep blocking replays**; this is not a reason to widen freshness windows indefinitely.

## 19. Pre-Production Operations Checklist

- [ ] Timestamp contract specifies UTC format, signed headers, units, `maxPast/maxFuture` window, and boundary inclusivity.
- [ ] Timestamp and nonce are MAC-protected so post-signing edits invalidate the tag.
- [ ] Server uses a trusted `Clock` and verifies time-sync status and offset/uncertainty on all verifier nodes.
- [ ] Hosts/containers/VMs have managed time sources; readiness gates block untrusted nodes.
- [ ] Never use `LocalDateTime`/local timezones to evaluate request `Instant`s.
- [ ] Measured network, queue, body buffering, gateway retry, and signer time-to-send delays before concluding drift.
- [ ] Distinct error reasons exist for malformed, expired, too-far-future, signature mismatch, replay, and key-state failures.
- [ ] Shared nonce store uses atomic insert-if-absent, avoids early eviction, and **fails closed** when unavailable.
- [ ] TTL covers `maxPast + maxFuture + boundOnSkew + margin` per topology or an equivalently proven remaining-lifetime formula.
- [ ] Redis/replay store and verifiers are both monitored for time-source health and failover.
- [ ] Unit tests use `Clock.fixed` and `Clock.offset` across both window boundaries.
- [ ] Integration tests compute **valid MACs on expired/future timestamps**, not merely tampering with headers post-signing.
- [ ] Tests cover nonce TTL boundaries, multi-node concurrent replay, clock step/rollback, time-source outage, and gateway retries.
- [ ] Spring MVC/WebFlux body verification and security chains are tested, never issuing principals before MAC/time/nonce pass.
- [ ] Monitoring tracks offsets, sync health, auth reason enums, and signed-timestamp-age histograms only after valid MAC.
- [ ] Logs/metrics omit shared secrets, full signatures, nonces, raw bodies, raw canonical strings, and sensitive URL queries.
- [ ] Freshness window changes undergo security review, capacity planning, and regression tests.
- [ ] Runbooks exist for unsynchronized nodes, including observation commands, containment, and recovery with canary tests.
- [ ] Valid HMAC lacking permissions still returns a distinct authorization failure (typically `403`).

## 20. Common Mistakes

| Mistake | Why It Is Dangerous / Wrong | Correct Practice |
|---|---|---|
| Treating every 401 as clock skew | 401s also stem from signature/key/nonce errors. | Classify reason codes and failure checkpoints. |
| Using `Date` header as server time | Headers can be forged; untrusted time source. | Use host trusted `Clock`/time-sync health. |
| Signing timestamps in local timezone | DST/offsets corrupt instants or violate grammar. | UTC, strict format, `Instant`. |
| Allowing ±15 minutes unreviewed | Widens usable replay window for signed requests. | Threat-model-driven window and matching TTL. |
| Nonce TTL = `maxPast` despite future skew | Nonces expire before timestamps leave acceptance window. | TTL ≥ past + future + proven margin. |
| Using Redis `EXISTS` then `SET` | Race condition lets duplicates pass on another node. | Atomic `SET NX PX`. |
| Failing open when clock/NTP untrusted | Freshness cannot be verified. | Readiness/containment or controlled rejection. |
| Editing `X-Timestamp` while keeping tag | Breaks MAC; no longer a pure drift test. | Re-sign freshly at the target test timestamp. |
| Advancing fake `Clock` expecting Redis TTL to advance | Java fake time does not advance real Redis clocks. | Test fake store and real Redis TTL separately. |
| Fixing client clocks when only one node fails | Misses drifted verifier host. | Compare independent reference and per-node time health. |
| Labeling metrics with timestamps | High cardinality, leaks data, enables metric DoS. | Finite reason enums and histogram buckets. |
| Using `nanoTime` for UTC timestamps | Lacks UTC epoch. | Wall-clock `Instant` for freshness; monotonic for elapsed. |
| Disabling nonces to fix false replays | Enables replays of valid-MAC requests. | Fix nonce uniqueness/TTL/atomicity. |
| Widening time window for `403`s | `403` is authorization, not freshness. | Inspect principal/authorities. |
| Dropping URI/headers from signing on proxy errors | Breaks integrity of routing/signed requests. | Fix canonicalization/trust boundaries across gateway. |

## 21. Self-Check Questions

1. How do clock offset/skew and clock drift differ? Can a server have a large offset with a normal drift rate?
2. Why is using `System.nanoTime()` to compare against a UTC `X-Timestamp` wrong?
3. Why does `Clock.systemUTC()` not prove the host clock is accurate?
4. With `maxPast=300s` and `maxFuture=30s`, is a timestamp at `now+30s` accepted or rejected per the demo?
5. Why must a timestamp at `now-301s` be rejected even if the HMAC tag is computed validly?
6. If you alter the timestamp header while keeping the signature, are you testing freshness or MAC integrity?
7. A client signs a request 7 minutes before sending: is that necessarily clock drift?
8. When server nodes A and B have opposite offsets, why can a boundary request be accepted on one and rejected on the other?
9. Why is a fixed 300-second nonce TTL insufficient for `maxPast=300` and `maxFuture=30`?
10. Should the TTL margin account for one node's offset or the **maximum relative difference** across verifiers?
11. Why can Redis eviction break replay protection even with a sufficiently long TTL?
12. If Redis times out, should you skip the nonce check and still create an authenticated principal?
13. Should sync health be monitored at the pod, host, or platform level? Why do Kubernetes pods generally share the host clock?
14. In what ways can backward clock steps impact expiration and replay protection?
15. How do you use `Clock.fixed` and `Clock.offset` to write boundary tests without touching CI machine clocks?
16. Why is the signed-timestamp-offset metric only reliable for client-time diagnosis after MAC verification?
17. Why does an observed timestamp offset reflect network/queue delays too, not just clock skew?
18. Does gateway TLS termination let the backend trust a client-supplied `X-Server-Time` header?
19. When gateway queues back up, which metrics help distinguish latency from host drift?
20. If a verifier node goes out of sync, what containment maintains anti-replay?
21. If a gateway retries the exact same signed request, can `nonce_replay` be the expected correct behavior?
22. Why do HMAC nonces not replace business idempotency keys?
23. When key rotation is active and `401`s climb, what must be checked before widening the timestamp window?
24. How should valid MAC/time/nonce lacking `orders:write` authority be classified?
25. What does a real Redis TTL test need beyond a fake Java `Clock` to accurately reflect production?

**Takeaway:** **Handling clock drift** is neither tweaking clocks arbitrarily nor expanding timestamp windows until `401`s vanish. Manage trusted time sources, use UTC `Instant` and testable `Clock`s, bind timestamp and nonce inside the canonical request, verify MAC/key/freshness before issuing principals, reserve nonces atomically with TTLs covering **past window, future window, and inter-node skew**, and fail closed whenever time or replay state is untrusted. Diagnose via safe telemetry, separate clock skew from queuing, key rotation, and authorization failures, and test across multiple nodes and gateways before restoring traffic.
