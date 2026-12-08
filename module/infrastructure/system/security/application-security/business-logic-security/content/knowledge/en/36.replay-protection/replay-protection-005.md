# Timestamp freshness

## 1. Why do signed requests still need time checks?

In the **Replay Protection** chapter of the business logic security module, a request with a valid signature is not necessarily a fresh request. A signature helps detect tampering with signed components and proves the key holder created the message, yet that message may have been sent earlier.

Suppose a payment approval request is validly signed. A copy leaks into logs, diagnostic tools, or an intermediary system. Hours later, the copy is sent again. If the server only checks the signature, the request may still be accepted even though the business context and the caller's permissions have changed.

**Timestamp freshness** checks whether the authenticated timestamp in a message falls within the time window permitted by the receiver. It limits how long an old message can remain acceptable.

Example contract:

```text
The message must not be older than 5 minutes relative to the receiver's clock.
The message must not be more than 30 seconds ahead of the receiver's clock.
The timestamp must be bound to the content via a signature or MAC.
```

This check only creates a time bound. Within those 5 minutes, the same message can still be sent multiple times. Therefore, freshness must be combined with nonces or message identifiers, current authorization checks, idempotency, and business invariants.

After this lesson, you will be able to design freshness windows, handle clock skew, calculate anti-replay trace retention periods, and test boundary cases without confusing a timestamp with "single-use" proof.

## 2. What does freshness protect and what are its limits?

A proper freshness policy helps:

- Reject messages that are too old, even when the signature is still valid.
- Reject timestamps too far in the future, avoiding extending usage time beyond the contract.
- Bound the time window during which copies of a specific transport message must be recognized.
- Detect certain integration bugs such as wrong time units or sender clock drift.

It does not by itself guarantee:

- That the message has never been processed within the valid window.
- That the current caller still has permission to operate on the resource.
- That prices, limits, approval status, or business conditions are still valid.
- That a legitimate key holder cannot create a new message with a new timestamp.
- That a sender-provided timestamp accurately reflects when a real-world event happened.

| Protection layer | Primary question |
| --- | --- |
| Signature or MAC | Was the message tampered with, and was it created by the key holder? |
| Timestamp freshness | Does the authenticated timestamp still fall within the accepted window? |
| Nonce or message ID | Has this message already been used within the anti-replay scope? |
| Idempotency | If the same business intent is resent, does it create an additional effect? |
| Authorization | Does the principal have current permission for the action and target object? |
| Business invariant | Does the effect obey business rules even if the caller changes keys or messages? |

A refund API must still prevent refunding beyond the allowed amount, even when every request has a valid signature, a fresh timestamp, and an unused nonce.

## 3. Distinguishing timestamps

A message can carry multiple timestamps with different meanings:

| Conceptual field | Meaning | Should it be used directly for freshness? |
| --- | --- | --- |
| `signed_at` | Time when the sender signed one message delivery | Possible, if authenticated and specified by the protocol |
| `event_occurred_at` | Time when the business event happened | Not by default; an old event can be legitimately redelivered |
| `received_at` | Time when the receiving system recorded the request | Only valuable when generated and stored by the trusted receiver |
| `expires_at` | Deadline issued by an authoritative party | Must be authenticated and checked per policy, not trusting an arbitrary value |
| `authorized_at` | Time when the permission decision was made | Does not replace authorization and state checks at the effect-creation step |
| `processed_at` | Time when processing executed or completed | Serves auditing, latency tracking, and execution policy |

Webhook example: a transaction occurred yesterday, yet the provider is redelivering the notification today. `event_occurred_at` can remain from yesterday while each delivery is freshly signed with the current `signed_at`, if that is the sender's protocol.

Using the event time to check delivery freshness may cause the server to reject valid notifications. Conversely, replacing `event_occurred_at` with the current time to "refresh" the event falsifies business history.

Clearly separate **transport message age** from **the age or validity of a business decision**. A freshly signed request can still reference an expired quote or a revoked approval decision.

## 4. Acceptance window model

Let:

```text
ts  = authenticated timestamp in the request
now = current time fetched once by the trusted receiver for the check
W   = maximum accepted age
F   = tolerance for timestamps ahead of the receiver's clock
```

An illustrative policy accepts when:

```text
now - W <= ts <= now + F
```

Equivalently:

```text
age = now - ts
-F <= age <= W
```

Example using hypothetical seconds for easy calculation:

```text
now = 10000
W   = 300 seconds
F   = 30 seconds

Accepted range: [9700, 10030]
```

| Timestamp | Result under this policy |
| --- | --- |
| `9699` | Too old |
| `9700` | Accepted at lower boundary |
| `9990` | Accepted |
| `10000` | Accepted |
| `10030` | Accepted at upper boundary |
| `10031` | Too far in the future |

This lesson chooses inclusive boundaries. Another protocol may choose open boundaries; what matters is that the contract, code, nonce retention, and tests are consistent.

Do not check only:

```text
now - ts <= W
```

For timestamps far in the future, `now - ts` is negative and still less than `W`. Without a future boundary, messages can continue being accepted far longer than intended.

Do not default to `abs(now - ts) <= W`. That forces future tolerance to equal maximum age and may allow wider future skew than needed. Two separate parameters express the policy more clearly.

## 5. Timestamp must be bound to the exact request

### 5.1. An unsigned timestamp can be refreshed

Weak design:

```text
signature = MAC(secret, body)
timestamp = header not included in MAC
```

Someone holding a copy of the body and signature can change the timestamp to the current time and resend it. The signature still verifies because the timestamp was never protected.

The timestamp must be inside the signed or MACed data, along with the components needed to prevent the message from being moved to a different context.

### 5.2. Components to consider binding

Illustrative authenticated message model:

```text
protocol_version
signer_identity or verified key-mapping context
recipient or audience
permitted tenant/context
operation and HTTP method
request target per protocol rules
signed_at
nonce or delivery_id
idempotency_key or business_intent_id, if present
digest of exact body per protocol
```

This is an illustrative model, not a standard signature format to assemble arbitrarily. If building a custom protocol, the encoding must define component boundaries, be versioned, and be unambiguous. Do not concatenate unstructured strings or allow signing one representation while executing another.

Conceptual HTTP example:

```http
POST /payment-attempts/pa-27/capture
X-Signed-At: <unix-seconds>
X-Delivery-Nonce: <random-nonce>
Idempotency-Key: <business-intent-key>
X-Key-Id: <registered-key-id>
X-Signature: <authentication-tag>
Content-Type: application/json

{"amountMinor":125000,"currency":"VND"}
```

The verification key must map to a registered principal. `X-Key-Id` is a controlled lookup input, not a license for the client to pick an arbitrary tenant or algorithm.

If a gateway normalizes the path, query, or body, both sides must agree on the exact representation that is signed. Verifying the signature on one representation and forwarding a different representation to the business service can create gaps, even with a completely fresh timestamp.

### 5.3. Multiple or conflicting timestamps

If a timestamp appears in both headers and body, designate one authoritative source or require them to match. Do not verify the signature on the header while using the body to decide freshness.

Duplicate headers, malformed numbers, or a timestamp sent as seconds at one layer and milliseconds at another must be handled explicitly. Avoid silently picking "a plausible-looking value" because different layers may pick differently.

## 6. Safe time formats and arithmetic

A simple contract can use Unix time in **integer seconds** in UTC. Publish:

- Seconds or milliseconds, without guessing by digit count.
- Supported value range and length.
- Whether negative values, decimals, or scientific notation are accepted.
- Rules for missing, repeated, or unparseable fields.
- How expiration marks and window boundaries are interpreted.

Do not use local time strings without offsets such as `2026-11-22 10:00:00` for inter-system protocols. Two machines can be in different time zones or have different configurations. UTC and deterministic representations eliminate timezone ambiguity; they do not by themselves make clocks more accurate.

When handling numbers:

- Use a data type large enough for epoch time and validate bounds before conversion.
- Do not multiply seconds by `1000` in an integer type that can overflow.
- Do not take the absolute value of a difference whose range has not been bounded.
- Do not collapse parse errors into timestamp `0` or the current time.
- Do not automatically divide a large value by `1000` to "fix" a client sending the wrong unit.

The Java validation scaffold below implements only the time policy. Signatures, input parsers, nonces, and business logic are handled in separate steps.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class FreshnessPolicy {
    public enum Result {
        FRESH,
        TOO_OLD,
        TOO_FAR_IN_FUTURE
    }

    private final Clock clock;
    private final Duration maxAge;
    private final Duration futureTolerance;

    public FreshnessPolicy(
            Clock clock,
            Duration maxAge,
            Duration futureTolerance) {
        this.clock = Objects.requireNonNull(clock);
        this.maxAge = Objects.requireNonNull(maxAge);
        this.futureTolerance = Objects.requireNonNull(futureTolerance);

        if (maxAge.isNegative() || maxAge.isZero()) {
            throw new IllegalArgumentException("maxAge must be positive");
        }
        if (futureTolerance.isNegative()) {
            throw new IllegalArgumentException(
                    "futureTolerance must not be negative");
        }
    }

    public Result evaluate(Instant authenticatedSignedAt) {
        Objects.requireNonNull(authenticatedSignedAt);
        Instant now = clock.instant();

        if (authenticatedSignedAt.isBefore(now.minus(maxAge))) {
            return Result.TOO_OLD;
        }
        if (authenticatedSignedAt.isAfter(now.plus(futureTolerance))) {
            return Result.TOO_FAR_IN_FUTURE;
        }
        return Result.FRESH;
    }
}
```

Illustrative configuration example:

```java
FreshnessPolicy policy = new FreshnessPolicy(
        Clock.systemUTC(),
        Duration.ofMinutes(5),
        Duration.ofSeconds(30));
```

A timestamp whose format and range have been validated can be converted to `Instant` using `Instant.ofEpochSecond(...)`. Do not call the result `authenticatedSignedAt` until that value has been verified together with the message.

Duration configurations must also have reasonable bounds to avoid opening the window too wide or overflowing supported time ranges. This code does not imply 5 minutes is safe for every workflow.

Fetching `now` once ensures the check uses a single reference point. Injecting `Clock` allows testing boundaries precisely without waiting for real time to pass.

## 7. Choosing the window and handling clock skew

### 7.1. The window is a risk and operational decision

`W` must balance network latency, processing delay before verification, partner retry behavior, and operation sensitivity. Too short a window increases valid rejections; too long a window extends how long a captured message can be used.

`F` tolerates the sender's clock running ahead of the receiver's within allowed limits. It is not a license for the client to set an arbitrary future timestamp.

Separate policies by protocol or risk level when justified, rather than using one system-wide number for everything from webhooks to sensitive approvals. Values must be server-managed; the client must not send `allowedSkew` to widen its own window.

### 7.2. Components of skew

```text
Observed request age can be affected by:
    network latency
  + queuing delay before check
  + clock skew between sender and receiver
  + error due to timestamp resolution
```

If using second-resolution timestamps while comparing against receiver time with sub-second fractions, actual boundaries are affected by rounding. Specify this rule and account for it in operational tolerances, rather than patching with arbitrary offsets scattered across the code.

### 7.3. Clock synchronization and monitoring

Nodes need time synchronization and drift monitoring, especially after VM pauses, reboots, or region failovers.

Two noteworthy situations:

- Clock jumps forward: valid requests may be treated as too old.
- Clock jumps backward: old requests may fall back inside the freshness window.

Remaining nonce traces can block some replays when a clock jumps backward. However, if traces were pruned or clock drift exceeds design bounds, you can no longer claim the time policy maintains its guarantees.

For sensitive endpoints, define a clear policy when clock reliability drops below threshold: take the node out of rotation, reject in a controlled way, or switch to an appropriate recovery mechanism. Do not widen the window indefinitely or disable freshness checks to reduce operational errors.

### 7.4. Wall clock and monotonic clock

Timestamps between two machines require a common time scale such as UTC. A monotonic clock like `System.nanoTime()` is useful for measuring internal durations, yet its value is not epoch time and cannot be compared directly with another machine's timestamp.

You can use a monotonic clock to measure internal timeouts or wait durations, while using a monitored wall clock to evaluate `signed_at`. Do not assume using a monotonic clock automatically solves inter-system time skew.

## 8. Combining nonces and calculating trace retention

### 8.1. Fresh in time does not mean unused

```text
10:00:00  Request is signed, nonce=N.
10:00:01  Server verifies and executes effect.
10:00:02  Copy of request is resent.
```

With a 5-minute window, the copy at `10:00:02` is still fresh. You must store that nonce N has been received within the proper scope and check atomically.

Example scope of an anti-replay trace:

```text
(stable_signer_id, tenant_id, recipient_id, operation_code, nonce)
```

Dimensions must fit the protocol. Use a stable principal ID rather than defaulting to individual credential IDs if key rotation must preserve the same message namespace. The nonce must be bound in the signature and have controlled format and length.

Two concurrent requests with the same nonce must be arbitrated using a unique constraint, atomic operation, or equivalent mechanism at an authoritative store. "Check unseen then write to instance memory" is insufficient when running multiple nodes.

### 8.2. Do not delete nonces before the message loses eligibility

Under the policy:

```text
now - W <= ts <= now + F
```

A message can be accepted for the first time when its timestamp is ahead of the receiver's clock by up to `F`. Afterward, it could theoretically still be accepted until the receiver's clock passes `ts + W`.

Therefore, if calculating TTL from first observation, setting only `TTL = W` can be insufficient.

Example with stable clocks:

```text
First receipt: now = 10000
Timestamp:     ts  = 10030
W = 300, F = 30

Request is accepted at now=10000.
Request can still be accepted until now=10330.
If nonce TTL expires at now=10300, a replay window remains.
```

A conservative bound for TTL measured from first acceptance can be:

```text
TTL >= W + F + margin
```

`margin` must cover allowed drift between verification nodes, store clocks or expiration mechanisms, resolution, and boundary policies. This only holds when those drifts have designed bounds; no finite TTL can fix a clock allowed to jump backward arbitrarily.

If storing an absolute expiration timestamp based on `ts + W`, add a safety buffer matching clock skew and boundary policy. Because this lesson accepts at exact `ts + W`, do not prune the nonce right on the boundary while the validator might still accept that request.

Keeping records longer than the minimum bound is usually less dangerous than deleting too early, though quotas, data policies, and cleanup mechanisms are still required. Nonce TTL also does not have to equal business outcome retention: a payment attempt may need to be recognized for far longer.

### 8.3. What if the nonce is recorded yet processing fails?

If "nonce used" is recorded and the process crashes before writing the effect, the system may lose the ability to continue the work. If the effect is created first and the nonce is recorded in a separate step, there can be a window for duplicate effects.

For effects in the same database, message receipt markers, business state transitions, and results can be written in a single appropriate transaction. For long-running work or external services, an inbox, durable processing state, idempotency, and recovery mechanisms are needed.

Duplicate messages can be rejected or return the recorded status/outcome per contract. The core requirement is creating no additional effect and not deleting traces just to allow blind retries.

## 9. Verification order and business enforcement point

An illustrative processing flow:

```text
1. Validate request size limits and format.
2. Identify registered key and appropriate principal context.
3. Verify signature/MAC over exact timestamp and content.
4. Fetch receiver time and check freshness.
5. Check current authorization for the action and target object.
6. Claim nonce/message processing rights via an atomic mechanism.
7. Check invariants, state, and business conditions still in effect.
8. Record effect along with outcome or durable job.
9. Return response according to confirmed state.
```

You can parse and reject blatantly invalid timestamps early to save cost, without treating that field as authenticated. Do not record a nonce or create an effect based on a timestamp whose signature has not been verified; otherwise, an attacker can pre-claim or fill the trace store with forged requests.

Checking authorization before claiming processing rights avoids consuming nonces for unauthorized callers. If permissions and state can change concurrently, re-check or bind them at the state-transition step inside the transaction.

```mermaid
flowchart TD
    A[Receive request] --> B[Check structure and registered key]
    B --> C{Signature valid?}
    C -->|No| X[Reject, create no effect]
    C -->|Yes| D{Timestamp in window?}
    D -->|No| X
    D -->|Yes| E{Current authorization?}
    E -->|No| X
    E -->|Yes| F{Claim nonce processing?}
    F -->|Already exists| G[Return duplicate status per contract]
    F -->|Yes| H[Check invariants and valid conditions]
    H --> I[Record effect or durable job]
    I --> J[Persist outcome and respond]
```

Clarify at which moment freshness is checked. "Request fresh on API ingress" does not mean "effect always occurs within 5 minutes of signing". If a request queues long before an irreversible effect, there must be a policy to re-check business deadlines or execution limits.

Do not use signing timestamps to establish a unique ordering of commands. Two requests can share the same timestamp or be delivered out of order. Approval rules and state machines still need versions, sequences, or conditional state transitions where appropriate.

## 10. Retries, idempotency, and queues

### 10.1. A delivery may lose freshness while the intent still needs lookup

Suppose payment succeeded but the response was lost. After the freshness window closes, the client resends the exact old request packet.

The server may reject the old packet because the timestamp expired. That does not prove the original transaction failed. The client must query status or create a new delivery signed per protocol.

In a layered design:

```text
New delivery:
    new signed_at
    new delivery nonce
    same business intent / idempotency key
    same command content
```

The replay protection layer recognizes this as a valid new transport message. The idempotency layer recognizes the same intent and returns the finalized result after checking authorization. Changing the timestamp must not turn the same payment attempt into a second capture.

If the command is altered with the same idempotency key, the server must report a conflict per contract instead of allowing the new payload simply because the signature is newer.

### 10.2. Internal queues can lag behind the delivery window

A webhook is validly verified at ingress and placed into a durable queue. The consumer processes it ten minutes later, whereas the delivery window was only five minutes.

Separate two questions:

1. Was the external message valid when accepted by the system?
2. Is the business effect still permitted to run when the consumer processes it?

Ingress can store verification proof, a server-generated receipt time, and the job in a durable inbox. The consumer relies on that internal trust boundary while checking necessary business deadlines and invariants.

Do not accept a caller-supplied header such as `X-Already-Verified: true` and skip verification. Verification status must be created by a trusted component and protected during internal transit.

If the protocol requires freshness at execution time as well, the system must re-check or reject expired work by design. Do not silently replace the signed timestamp with the current time in the consumer.

### 10.3. Webhook redeliveries and event IDs

When the sender supports re-signing each delivery, timestamps evaluate delivery freshness. Stable event IDs prevent duplicate effects for the same event across multiple deliveries with fresh signatures.

Therefore, event-ID deduplication retention can be much longer than the freshness window. Do not delete event IDs after five minutes simply because an old delivery's signature expired: the sender may redeliver the same event with a valid new signature.

## 11. Timestamps, expiration times, and approval validity

Some messages contain both an issuance time and an expiration time:

```text
issued_at  = issuance time
expires_at = deadline allowed for use
```

Even when issued by an authoritative party and authenticated, the receiver still needs validation policies:

- Whether the relationship between `issued_at` and `expires_at` is valid.
- Whether the granted lifetime exceeds server-permitted limits.
- Whether the current time meets the expiration condition per protocol.
- Whether additional maximum age and future tolerance bounds are needed.

Do not trust a request claiming a distant `expires_at` and treat it as long-lived authority. Limits must come from the receiver's policy and the issuer's authority.

For approval workflows, an authorization artifact may need to bind additionally:

```text
approver
target object and object version
decision type
approved value or limit
execution deadline
single-use identifier
```

A freshly signed request must not use an approval decision for an old version to pay a new amount. Transport-layer freshness, decision deadline, and integrity of the approved object are separate conditions.

If a token or artifact uses expiration rules different from this lesson's illustrative window, follow that exact protocol. Do not arbitrarily copy boundary conditions across different token and request types.

## 12. Common ways freshness checks are bypassed

### 12.1. Refreshing the timestamp header while keeping the signature

The exploit condition is an unsigned timestamp or the verifier reading a different timestamp than the business layer. Bind the exact field and reject conflicting representations.

### 12.2. Picking a timestamp far in the future

If only "not too old" is checked, future-dated messages can pass. Enforce an explicit future bound and validate format and range before arithmetic.

### 12.3. Replaying multiple times inside the window

A request signed seconds ago is still fresh even after being used ten times. Nonces, an inbox, or atomic deduplication must prevent repeated effects. Rate limits can slow abuse but do not guarantee single use.

### 12.4. Sending the same request to multiple nodes or regions

If freshness is checked on every node while nonce traces live only in local memory, the same request can be accepted in multiple places.

Route the same scope to an authoritative decision point, use an anti-replay store with appropriate guarantees, or protect effects in a shared business layer. Asynchronous syncing after effects have occurred cannot automatically undo duplicate transactions.

### 12.5. Exploiting early-expiring nonce caches

A slightly future-dated request is accepted early. If the nonce is retained only for `W` from first receipt, there can be a trailing gap where the request is still fresh yet the trace is gone. Account for future tolerance and permitted clock skew.

### 12.6. Widening the window when seeing many errors

Rising `TOO_OLD` errors may come from unit mismatches, slow signers, misplaced queues, or clock drift. Raising the window from minutes to hours masks the root cause and enlarges the replay window.

Classify the cause, verify metrics, and change policy deliberately. Clients must never be instructed to edit the timestamp of an already-signed message without properly re-signing it.

### 12.7. Using a timestamp as a nonce

Two legitimate requests can share the same second-resolution timestamp. An attacker can send the same timestamp and content repeatedly. A timestamp is not a unique identifier; a dedicated nonce or message ID with proper scope and issuance rules is required.

## 13. Freshness and replay test matrix

Assuming `W=300 seconds`, `F=30 seconds`, inclusive boundaries, and timestamp covered by the signature.

| Test case | Expected observation |
| --- | --- |
| `ts = now` and valid signature | Passes freshness, proceeds to other protection steps |
| `ts = now - 300s` | Passes at lower boundary per contract |
| `ts = now - 300s - 1ns` in policy test using `Instant` | Considered too old |
| `ts = now + 30s` | Passes at upper boundary |
| `ts = now + 30s + 1ns` in policy test | Considered too far in the future |
| Missing, repeated, or unparseable timestamp | Controlled rejection, writes no nonce or effect |
| Client sends milliseconds in a field defined as seconds | Rejected, does not auto-fix unit |
| Extremely large or out-of-range timestamp | Rejected before arithmetic risking errors or overflow |
| Alter timestamp of signed request | Invalid signature |
| Alter signed body, method, recipient, or target | Fails verification |
| Fresh request but lacking object-level permission | Creates no effect |
| Fresh request but quote or approval expired | Blocked by corresponding business rule |
| Same request sent twice within window | At most one effect; duplicate response per contract |
| Same request concurrently across multiple instances | Atomic nonce claim, does not create two effects |
| Nonce kept for `W` while request accepted early by `F` | Test reproduces the gap if TTL config is wrong |
| Node clocks drift within designed bounds | Window and TTL still coordinate properly |
| One node clock drifts outside designed bounds | Node handles per loss-of-time-trust policy |
| Clock jumps backward after request processed | Freshness alone cannot permit repeated effect |
| Change OS timezone while keeping same instant | Decision unchanged when using epoch/UTC properly |
| Ingress verifies, consumer receives after window | Handled per ingress contract and business deadline, without altering timestamp |
| Re-sign same event ID or business intent | Freshness may pass; business deduplication still blocks duplicate effect |
| Retry intact old packet after window when first committed | May be rejected for freshness; old result must still be queryable per contract |
| Rotate credential while keeping same principal and intent | Does not accidentally create a new deduplication namespace violating contract |

For protocols accepting only integer seconds, parser and HTTP tests should use properly unit-aligned integer second values. The `1ns` cases are for internal `Instant` policy tests to verify boundary operators; they do not mean the API must accept nanosecond timestamps.

Fixed-time Java testing example:

```java
Instant now = Instant.parse("2026-11-22T03:00:00Z");
Clock fixedClock = Clock.fixed(now, java.time.ZoneOffset.UTC);

FreshnessPolicy policy = new FreshnessPolicy(
        fixedClock,
        Duration.ofSeconds(300),
        Duration.ofSeconds(30));

FreshnessPolicy.Result atLowerBoundary =
        policy.evaluate(now.minusSeconds(300));

FreshnessPolicy.Result beforeLowerBoundary =
        policy.evaluate(now.minusSeconds(300).minusNanos(1));
```

Do not use `sleep` to wait for boundaries. Beyond policy tests, test with signatures, concurrent nonces, and durable effects; checking a single HTTP status code does not prove business logic is protected.

## 14. Operational observability and error responses

Signals to monitor include:

- Counts of too-old requests, too-far-in-future requests, format errors, and invalid signatures.
- Age distribution of authenticated requests by signer or integration group with controlled cardinality.
- Clock skew, sync health, and unexpected clock adjustments on nodes.
- Duplicate nonces, contention conflicts when claiming processing rights, and anti-replay store latency.
- Latency from ingress to consumer, time to effect-creation point, and counts of jobs exceeding deadlines.
- Cases where invariants blocked an effect despite valid request freshness.

Request-age metrics from unauthenticated timestamps should be treated as untrusted data. Do not let attackers fabricate a "partner clock skew" distribution using forged-signature requests.

Client messages should give enough detail to distinguish clock-sync errors, signature errors, and states requiring lookup per contract. Do not return secrets, canonical strings containing sensitive data, or transaction payloads in errors.

If returning server time as a diagnostic hint, the client must receive it over an appropriately authenticated channel. That hint must not allow the client to skip server verification, raise the window itself, or edit a signed message without re-signing.

Do not log access tokens, signing keys, full signed requests, or payment data just to investigate freshness. Use request IDs, record IDs, and minimal required timing info with clear access controls and retention.

## 15. Policy template and key takeaways

An illustrative contract for sensitive effect-creating APIs:

```text
Format:
  signed_at is integer Unix seconds within the published value range.
  Duplicate headers or malformed representations are rejected.

Authentication:
  Timestamp, nonce, recipient, operation, and related content are signed.
  Key maps to a registered principal currently permitted to act.

Freshness:
  now - W <= signed_at <= now + F.
  W and F are server-configured, bounded, and clock-monitored.

Replay protection:
  Nonce is recorded atomically within the published scope.
  Retention covers the full period a request can still be accepted,
  including future tolerance, clock skew, and boundary policy.

Business logic:
  Check current authorization, state machine, and invariants where effects are created.
  A new delivery does not create a new intent if business intent has not changed.

Recovery:
  Provide a result-lookup path after timeouts or expired freshness.
  Jobs with unknown outcomes are reconciled, not blindly re-executed.

Operations:
  Detect out-of-bounds clock skew and handle untrusted nodes.
  Do not disable freshness checks or widen windows indefinitely on errors.
```

Timestamp freshness answers **"is the authenticated message still fresh enough to be accepted?"**. Nonces answer whether the message has been used; idempotency and invariants decide whether an intent may create an additional effect. Only by combining these layers properly can business rules be protected when requests are captured, delayed, or intentionally replayed.
