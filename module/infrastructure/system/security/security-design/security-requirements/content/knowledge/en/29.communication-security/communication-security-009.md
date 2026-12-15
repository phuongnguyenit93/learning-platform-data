# Webhook timestamp — Timestamp requirements specification for freshness and replay control

## 1. What role do timestamps play in webhook security?

A webhook is a notification sent by one system to another system's endpoint, typically over HTTP. The recipient must verify origin, content integrity, delivery freshness, and permission to execute the corresponding business operation.

Timestamps help bound how long a valid message is accepted. Without an appropriate bound, a captured webhook could be re-sent much later and still pass signature verification.

However, a timestamp has security value only when bound to authenticated content and compared against a trustworthy time source. A self-declared time header outside the protected scope does not prove a webhook is fresh.

In the `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS` module, this lesson turns the goal "do not accept stale or unauthorized replayed webhooks" into concrete requirements:

- Which timestamp is used to evaluate freshness?
- Is that timestamp covered by the signature or authentication mechanism?
- How much past delay is accepted and how far ahead of the receiver's clock is allowed?
- When a webhook retries, is the timestamp regenerated or kept unchanged?
- Is freshness evaluated at the ingress gate or later at a processing worker?
- How do we prevent a still-fresh webhook from causing duplicate side effects?
- How do clock failures, key changes, or system recovery affect decisions?

Thresholds and header names in this lesson form an illustrative contract. When integrating in practice, follow the sender's actual protocol and capabilities; never impose one universal signing format across all providers.

## 2. Distinguishing time milestones

| Milestone | Meaning | What must NOT be inferred |
|---|---|---|
| `event_occurred_at` | When the business event was recorded at source | That this is always the signing time of every delivery |
| `signed_at` or delivery timestamp | Timestamp used by the signing contract for this send or authenticated object | Guaranteed accurate to wall-clock time solely from a signature |
| `received_at` | When the receiver recorded the request at a trusted boundary | That it can be taken from an arbitrary client-supplied header |
| `verified_at` | When verification completed | That this is the sole suitable milestone for all queue models |
| `processed_at` | When business execution occurs | That a message must be rejected just for waiting in a queue after valid acceptance |
| Business `expires_at` | Expiration deadline of a decision or operation | Same meaning as the webhook-gate anti-replay window |

An event that occurred an hour ago may still be validly redelivered in a fresh send if the sender's contract allows it and generates fresh timing proof.

Conversely, a fresh delivery timestamp does not make an already-expired business operation valid again. Channel intake freshness and business validity must be checked separately.

### 2.1. Signatures do not prove absolute time

A valid signature indicates an authorized signer protected the timestamp value under the chosen mechanism. If the signer's clock is wrong, the timestamp can still be wrong despite a valid signature.

Therefore, requirements need cryptographic binding, clock quality, and an acceptance window. If the signing key is compromised, the key holder can mint new timestamps; time checks do not replace key management and sender-authority revocation.

### 2.2. Do not use event time as delivery time by default

A business field such as payment timestamp is not implicitly the anti-replay field. Misusing it can reject every retry of an older event or let old commands slip through via an unprotected field.

Specify the exact field/header, units, format, and semantics per integration contract.

## 3. Threat model and invariants

| Scenario | Risk | Requirement direction |
|---|---|---|
| Replaying a captured valid webhook | Causes effects outside permitted timeframe | Freshness window and business deduplication |
| Altering timestamp to current time | Refreshes an old message | Timestamp must lie inside authenticated data |
| Timestamp too far in the future | Extends replayability or breaks time handling | Dedicated future bound |
| Confusing seconds with milliseconds | Wrongly accepts or rejects | Parse exact units; never auto-guess/convert |
| Two timestamps appear together | Proxy and app interpret differently | Explicit source and count rules for timestamps |
| Receiver clock skew | Drops valid webhooks or accepts overly stale ones | Monitor clocks and define behavior when time lacks trust |
| Internal queue lags | Drops validly admitted events | Decouple ingress checks from business execution time |
| Retries reuse the old signature | Falls outside window despite legitimate retry | Evaluate compatibility with sender retry policy |
| Fresh webhook sent multiple times | Duplicate effects within the same window | Deduplication and idempotency independent of timestamps |
| Restore loses processed markers | Re-admits old events as new | Preserve or reconcile deduplication state |
| Client-supplied receive-time header | Skews receiver comparison point | `received_at` must be minted by trusted boundary |
| Request stretched out to hold old point | Extends validity unintentionally | Bound receive duration and define exact receipt point |

A core invariant:

> No webhook creates a new business effect merely by self-declaring a fresh timestamp, bypassing time windows via unprotected fields, or exploiting lost deduplication state.

A validly signed webhook within the window is still not implicitly authorized to perform every operation. Consumers must still verify origin, tenant, event type, and business state.

### 3.1. Assets, actors, and trust boundaries

Protected assets are business-state correctness, sender authority, signing-key confidentiality, intake evidence, and deduplication state. For payment webhooks, the harm to prevent is crediting or fulfilling multiple times, even when every delivery carries a valid signature.

Assume the adversary can call the public endpoint, choose body/headers, send concurrent copies, delay, or replay previously exposed requests. The adversary lacks the legitimate source's signing key and does not control the receiver. If the key or receiver is compromised, timestamps no longer suffice to prove origin or send time; separate revocation, investigation, and recovery are needed.

```text
Registered sender
  [sender clock + signing authority]
             |
             | HTTP over TLS; external requests untrusted
             v
Receiver ingress
  [receive limits + receipt milestone + clock-health evidence]
             |
             v
Verifier
  [signing contract + allowed keys + window + origin scope]
             |
             | crosses business intake boundary on pass
             v
Durable inbox + outbox in single transaction
             |
             | producer identity and queue read/write permissions controlled
             v
Worker + business-operation idempotency constraints
```

An internal network or dedicated queue does not by itself prove a message was verified. The receiver must control who can enqueue messages, which metadata ingress creates, and which body that metadata binds to. TLS protects connections per deployment configuration; signatures protect message parts per contract. Timestamps do not encrypt payloads, authenticate recipients, or replace TLS.

### 3.2. Distinguishing freshness, replay, and uniqueness

- **Freshness:** the delivery falls within the allowed window relative to a trusted receipt point.
- **Replay:** re-submitting an existing message to influence receiver decisions.
- **Deduplication:** recognizing the same event/delivery within an identifier scope.
- **Idempotency:** repeating the same business intent creates no extra effects outside contract.

Timestamps narrow how long replays can pass freshness checks, yet do not block replays inside the window. Even random nonces prevent reuse only when the receiver stores and checks them in the right scope with atomic operations and sufficient retention. Nonce unpredictability does not by itself enforce uniqueness at processing time.

With example thresholds, if a timestamp is 30 seconds ahead of the receiver, that signature can still pass freshness for the next 330 seconds on a stable receiver clock: from `delta = -30` to `delta = 300`. Thus `W_past = 300` does not mean any message can be replayed for at most 300 seconds after first receipt. Anti-duplication invariants must be designed independently.

## 4. Timestamp and signature contract

### 4.1. Illustrative contract

Suppose an endpoint registered with a known sender uses:

```http
X-Example-Webhook-Time: 1800000000
X-Example-Webhook-Key-Id: key-02
X-Example-Webhook-Signature: <signature-by-contract>
```

In this example:

- Timestamp is a decimal integer representing seconds from the contract-defined epoch.
- Each request carries one timestamp value matching the published grammar.
- Key ID selects strictly from allowed keys for that registered sender and endpoint.
- Signature covers the timestamp and the exact specified application content.
- Signing, encoding, and verification rules come from the contract, never altered unilaterally by the receiver.

If a protocol uses milliseconds, text formats, or multiple signatures during rotation, specify those exact rules. Requiring one timestamp does not mean every protocol permits only one signature.

### 4.2. Signed data must bind the right semantics

A conceptual model:

```text
signed_input = ContractEncode(
    delivery_timestamp,
    endpoint_or_audience_binding_if_required,
    delivery_identity_if_part_of_contract,
    exact_application_body_bytes
)

signature_valid = VerifyUsingApprovedProtocol(
    allowed_key,
    signed_input,
    received_signature
)
```

This is a responsibility model, not a proposal for a new signing algorithm or format. Inputs must encode unambiguously per protocol, and the receiver must use an approved verification mechanism.

If the timestamp lies outside the authenticated portion, a replayer can change it to "now" without touching old content. Verifying the body signature and separately checking an independent time header fails this objective.

### 4.3. Preserve exact bytes for verification

Parsing and re-serializing JSON can alter field order, whitespace, or number formatting. A signature over contract bytes may no longer match even though JSON meaning looks identical.

Identify raw body at the exact application layer per signing protocol. That is not necessarily all raw HTTP wire bytes. Proxies, content encodings, and middleware can transform content before the application verifies it.

Test with real deployment configurations and valid variants. Never normalize bodies or timestamps differently from the contract to "fix" signature errors.

### 4.4. Strict time parsing

Specifications must state:

- Name and source of the value used.
- Grammar, units, value domain, and rounding rules.
- Handling of missing, duplicate, or conflicting values.
- Length limits and overflow protection.
- Cases where multiple values/signatures are permitted per protocol.
- Behavior for invalid values.

Never guess a long number is milliseconds and divide by 1,000 when the contract specifies seconds. Never use floating-point types when an integer domain must be represented accurately.

HTTP headers can be handled differently across intermediaries. Tests must exercise how the real deployment merges, rejects, or forwards duplicate values rather than testing only one clean request.

## 5. Specifying the acceptance window

### 5.1. Use two bounds with distinct meanings

Notation:

```text
t_signed   = timestamp authenticated by signature
t_received = receipt point minted by receiver at trusted boundary
W_past     = maximum allowed past delay
W_future   = maximum allowed lead ahead of receiver clock

delta = t_received - t_signed

Freshness valid when:
    -W_future <= delta <= W_past
```

In the example:

```text
W_past   = 300 seconds
W_future = 30 seconds
```

The past bound addresses delivery latency and replay risk. The future bound addresses clock skew and extending validity with timestamps far in the future.

Never default to `abs(delta) <= 300` if policy allows only 30 seconds ahead. Symmetric checks widen future tolerance beyond design intent.

### 5.2. Boundary examples

Suppose the synthetic receipt time in a test is `1800000000` seconds, and signature, origin, and other conditions are valid:

| `t_signed` | `delta` | Freshness check result |
|---|---|---|
| 1800000000 | 0 seconds | Pass |
| 1799999700 | 300 seconds | Pass at past boundary |
| 1799999699 | 301 seconds | Fail: too old |
| 1800000030 | -30 seconds | Pass at future boundary |
| 1800000031 | -31 seconds | Fail: too far in the future |

These timestamps are synthetic values to verify arithmetic, unrelated to any real drill date.

The table uses integer seconds. If the receiver measures finer resolution, the contract must define conversion and boundary checks. Never let UI rounding conceal that an actual value exceeded the limit.

### 5.3. Choose thresholds from budgets and risk

Windows should reflect acceptable delivery latency, two-sided clock skew, request receive duration, retry behavior, and replay risk.

If each side has a 2-second skew bound relative to reference, the difference between the two clocks can reach 4 seconds. Never treat one machine's bound as the pair's combined skew bound.

Conceptual relationship:

```text
observed_delta
    = real_time_delivery_age
      + receiver_skew
      - sender_skew
```

The 300/30-second thresholds in the example are policy decisions requiring justification. They do not follow automatically from an NTP value or HTTP timeouts.

Widening the window reduces false rejections yet increases how long valid messages can be replayed. When surviving long outages is required, look to retry policies and authenticated reconciliation channels rather than opening windows indefinitely.

### 5.4. Budgeting example and exact boundary arithmetic

Suppose an internal contract targets delivery age upon full-body receipt of at most 240 seconds, 2-second skew bound per side, and 56 seconds operational margin. Total past budget is 240 + 2 + 2 + 56 = 300 seconds. This explains an illustrative choice; measure real latency and evaluate out-of-target conditions before adopting.

Under the same assumptions, pure clock divergence is at most 4 seconds. If `W_future = 30 seconds` is still chosen, the remaining 26 seconds is policy tolerance needing rationale rather than proven clock skew. Never add another clock-skew allowance in code when the budget already includes it.

When signed timestamps are in seconds while the receiver has fractional precision, this example compares exact time without truncating subseconds before checking:

```text
t_signed = 1799999700 seconds
received_at = 1800000000.000000000 -> delta = 300 seconds: passes boundary
received_at = 1800000000.000000001 -> delta > 300 seconds: too old

t_signed = 1800000030 seconds
received_at = 1800000000.000000000 -> delta = -30 seconds: passes boundary
received_at = 1799999999.999999999 -> delta < -30 seconds: too far in future
```

Another protocol may define different conversion rules, yet sender, receiver, and test suites must apply the exact published rule. Never guess units by digit count, never use 32-bit types for timestamps, and never take the absolute value of a subtraction that could overflow.

## 6. Establishing the receipt milestone at a trusted boundary

### 6.1. Do not take `received_at` from the sender

If clients supply "when the receiver received it", they can distort the comparison. The receipt milestone must be minted by a trusted receiver component.

In the example, `t_received` is recorded when the full request body requiring verification has arrived at ingress. Requests have contract-defined size and receive-duration bounds.

This prevents recording time at the first byte and letting a client trickle the body slowly to keep an old timestamp fresh. If an architecture picks a different milestone, prove it does not open an unintended extra window.

Time headers created by a trusted proxy may be used only with an authenticated boundary and mechanisms preventing clients from injecting/overwriting them. Never assume every header named "received" is trustworthy.

### 6.2. Receipt milestone differs from worker execution time

An architecture may work as follows:

```text
Full request received
    -> record trusted t_received
    -> verify signature and window
    -> durably persist alongside deduplication state
    -> return intake ACK
    -> worker processes later
```

If the worker starts 20 minutes later, do not necessarily re-apply the 300-second window against current time to drop a validly admitted message. Rely on protected intake evidence under the internal contract.

That evidence must be protected: right source, endpoint, content bytes or identifier, verified timestamp, receipt milestone, and check outcomes. Workers must never trust an externally injected `verified=true` field in the queue.

Workers must still check business validity at the point policy requires. An admitted request does not mean the operation remains valid forever.

### 6.3. State clearly which layer checks

If webhooks are verified only in a worker behind an untrusted queue, account for queue latency and protection in design. Do not advertise a 5-minute intake threshold while taking hours before verifying without corresponding mechanisms.

A successful intake response must tie to the chosen durability condition. Never ACK and place work in volatile memory if the contract forbids losing events.

## 7. Clock quality and degraded-mode handling

### 7.1. Receiver clock is a security dependency

Receiver skew can make stale webhooks look fresh or cause mass rejection of valid webhooks. Monitor offset, uncertainty, and synchronization-sample freshness by design.

For example, a project may define healthy time as receiver skew bound at most 2 seconds and measurement sample no older than 60 seconds. Values must be achievable and align with the approved window.

A running sync daemon alone does not prove accurate time. UTC is merely a representation, not proof of clock accuracy.

### 7.2. Do not widen windows when clocks fail

When time health lacks sufficient trust, specify clear policy:

- Temporarily reject and let the sender retry per contract.
- Or store in a safe holding area without creating business effects, then verify via an approved workflow.
- Use an authenticated reconciliation channel if redelivery cannot occur within normal bounds.

Never replace `t_signed` with "now", skip signature checks, or bump `W_past`/`W_future` to clear errors.

Exception workflows need scope, approver, expiration, and audit. Never turn a clock incident into an indefinite path accepting stale webhooks.

### 7.3. Wall-clock time vs. durations

Cross-system timestamp comparisons require wall-clock time per contract. Measuring body-receive duration, timeouts, or internal retries needs an appropriate platform clock—typically a monotonic clock when corresponding guarantees apply.

Never compare a local monotonic value directly against a sender's wall-clock timestamp. When testing forward/backward clock jumps, evaluate both freshness decisions and request timeouts.

### 7.4. Capture time evidence at receipt and bound holding areas

Clock health must attach to the exact moment `received_at` is minted. A clock that becomes healthy again by `verified_at` does not prove the clock was accurate when the request arrived. Ingress must snapshot both receipt time and corresponding quality evidence—such as measurement sample age and platform-guaranteed error bound. Using a monotonic clock to measure sample age avoids wall-clock jumps making stale samples look fresh.

Lacking trusted evidence at receipt, never keep the old timestamp and later label it "freshness verified at ingress". A holding area stores only data not yet eligible for processing. Upon recovery, re-verify against current trustworthy time if the message still lies inside the window; if already too old, require a valid fresh delivery or pass through an authenticated reconciliation channel and exception process. Never back-calculate `received_at` from sender-declared times.

Example holding area caps total storage, per-source message count, and maximum retention at 1 hour, encrypted and access-controlled per data sensitivity. Upon expiration, purge/reconcile per policy; 1-hour holding retention does not turn the freshness window into 1 hour. Never return a business-intake ACK when merely placing into a holding area unless the contract defines that distinct state and redelivery responsibility.

## 8. Retry, replay, and anti-duplicate effects

### 8.1. Legitimate retries depend on sender contract

Two models often need distinguishing:

| Model | Design implication |
|---|---|
| Each delivery has a fresh timestamp/time proof | Old events can be redelivered in fresh sends, yet still need duplicate-effect prevention |
| Original message timestamp/signature stays unchanged | Retries past a short window may fail freshness checks |

The receiver cannot edit headers to current time to force compatibility. Without signing rights, that breaks authentication; skipping checks breaks security requirements.

Before locking windows, verify actual retry behavior. When incompatible, change the contract, choose a sender-supported option, or use an authenticated query/reconciliation channel.

### 8.2. Time does not replace idempotency

Within 300 seconds, a valid webhook can be re-sent repeatedly. Concurrent copies can both pass signature and timestamp checks.

Require an event/command identity and an atomic processing-decision mechanism. Scope may cover authenticated source, endpoint or tenant per contract, and event/business operation ID.

Never use a bare global event ID if sources can collide in namespaces. Never trust payload tenant to claim another tenant's markers.

### 8.3. Markers and durable intake

Marking processed before persisting required work risks losing events on crash. Creating effects before recording markers in a separate step risks duplication on crash.

Define a consistent boundary for intake state, processing intent, and outcomes per chosen model. For external effects, stable identifiers and reconciliation remain necessary; a fresh timestamp does not guarantee once-only execution.

### 8.4. ACK for duplicates and out-of-window webhooks

A duplicate still valid in origin and time may receive an ACK per contract without creating new effects. Verify permissions and linked content before returning responses containing sensitive info.

In the default example, out-of-window webhooks create no new business intake. They follow error contracts or reconciliation workflows, never accepted merely because event ID matches a known value.

If an integration must ACK an old delivery validly admitted earlier, specify separate authentication, origin/content reconciliation, and safeguards against reviving effects. Never build a "seen event ID, skip all checks" shortcut.

### 8.5. Retention, multiple replicas, and ID reuse with different content

Markers must be shared or consistently coordinated across all replicas capable of receiving the same event. Per-instance local caches fail to stop two instances from both admitting a first arrival. Claiming should rely on a unique constraint effective across the processing scope, rather than an unprotected "read absent -> write" sequence.

Distinguish two horizons:

1. **Per-delivery** markers block replays of that specific delivery. To block all copies still able to pass freshness, retention must cover remaining window, future tolerance, and corresponding clock assumptions.
2. **Business-operation** invariants must persist as long as operations can be re-sent, re-signed, recovered, or reconciled. This typically outlives the timestamp window and can be enforced via unique constraints in the business ledger.

For example, if the source retries for 24 hours and operations allow manual catch-up for 7 days, keeping markers for 5 minutes is insufficient. An 8-day inbox may be chosen under approved budgets while "a payment transaction is credited only once" persists in the business ledger throughout the required lifecycle. Inbox retention does not replace data retention and personal-data protection rules.

When the same event ID appears with different content, never treat it as a harmless duplicate. Verify origin, reconcile versions and business data per contract, then reject conflicts or apply specified update rules. Byte hashes detect differences, yet two valid JSON serializations of the same meaning can hash differently; never infer a new authorized transaction solely from byte differences.

## 9. Verification flow and decision ordering

A conceptual flow:

```text
handle_webhook(request):
    enforce_request_size_and_receive_deadline(request)
    raw_body = receive_exact_body_by_contract(request)
    receipt = capture_receipt_time_and_clock_health_at_body_completion()
    received_at = receipt.received_at

    endpoint = resolve_registered_endpoint_context(request)
    timestamp = parse_timestamp_strictly_by_contract(request)
    key = resolve_allowed_key(endpoint, request.key_id)

    verify_signature_by_contract(
        key,
        timestamp,
        raw_body,
        request.signature
    )

    require_receiver_time_health_at_receipt(receipt.time_health)
    require(-W_future <= received_at - timestamp <= W_past)

    event = parse_and_validate_authenticated_event(raw_body)
    validate_source_scope_tenant_and_event_policy(endpoint, event)

    outcome = atomically_record_or_find_existing_operation(
        verified_event = event,
        verified_timestamp = timestamp,
        trusted_received_at = received_at,
        receipt_time_health = receipt.time_health,
        content_binding = authenticated_content_reference
    )

    return documented_ack_or_error(outcome)
```

This is pseudocode, not instructions for calling a specific SDK. Calculations must prevent overflow and out-of-domain values.

The flow may perform cheap pre-checks to shed load before cryptography, yet must never treat unverified data as proof a legitimate source sent a stale webhook. Audits and metrics must distinguish unverified requests from verified-but-out-of-window events.

Never execute business side effects before signature, freshness, and required conditions pass. Parsing to determine type must not call services or update state based on untrusted payloads.

### 9.1. HTTP adapters, processing states, and responses

The adapter ahead of the verifier must obtain exactly one timestamp and one signature in the example contract; duplicate headers—even with identical values—are rejected. If a proxy folds values with commas, that value must be rejected by the example parser. Test through the real proxy and web framework to verify duplicates do not silently pick first or last.

The endpoint resolves origin, environment, expected audience, and Key ID catalog from receiver config. Request-supplied Key ID is merely a bounded lookup hint inside that catalog, not proof of origin. Never let clients pick algorithms, swap expected audience, or load keys from arbitrary URLs. With shared-secret MACs, every key holder can generate MACs; never treat MACs as non-repudiation between parties sharing the key.

Distinguish states: `REJECTED`, `UNVERIFIED_HOLD`, `ACCEPTED_PENDING`, and `PROCESSED`. Only `ACCEPTED_PENDING` with durable intake enters normal business processing. A `FRESH` result from a helper function is not yet `ACCEPTED_PENDING`.

| Result | Illustrative response | Permitted effect/recording |
|---|---|---|
| Malformed header/body, over limit | 400 or 413 per error type | No business work added; audit error with bounded data |
| Disallowed origin/key, invalid signature | 401 with generic external message | Not processed; reveal no existing keys or secret content |
| Valid signature yet too old / too far in future | 400 per example contract | No new intake; require valid redelivery/reconciliation per contract |
| Insufficient clock trust or internal verifier fault | 503 | No effects; retry per sender budget and contract |
| Inbox/outbox persistence failure or unknown commit | 503 or connection close as appropriate | Never claim accepted; retry reconciles durable state |
| Verification passed, inbox/outbox committed | 202 | Durably accepted, worker processes later |
| Valid duplicate, same already-accepted intent | 200 or 204 | No extra corresponding business effect/command |
| Same identity, content conflicts with immutable contract | 409 per example contract | Never silently overwrite or create new effect; store conflict evidence |

These are example choices, not a mandatory status-code table across all providers. Before finalizing, confirm which codes trigger sender retries, retry limits, and reconciliation ownership. Never classify transient infrastructure failures as success merely to stop retries.

### 9.2. A complete illustrative signing contract for internal integration

To turn conceptual signed input into an implementation example, suppose two internal services agree on the profile below. Never use this profile in place of an external provider's own documented signing protocol.

| Component | Illustrative profile rule |
|---|---|
| Version and algorithm | `v1`, fixed HMAC-SHA-256; requests cannot select algorithms |
| Timestamp | ASCII matching `[1-9][0-9]{0,9}`, Unix seconds; no sign, fraction, leading zeros, or application whitespace |
| Headers | Exactly one `X-Example-Webhook-Time`, one `X-Example-Webhook-Key-Id`, and one `X-Example-Webhook-Signature` |
| Audience | Configured receiver string, e.g., `payment-events/prod`; matches `[a-z0-9/_-]{1,80}` |
| Key ID | Matches `[A-Za-z0-9_-]{1,64}`; looked up in currently eligible keys for that source/endpoint/environment |
| Body | Exact delivered UTF-8 application bytes; profile disallows body-transforming content encodings; max 1 MiB, received fully within 10 seconds |
| Signed input | ASCII of `v1`, raw timestamp, audience, and Key ID, each terminated by LF; followed by all body bytes |
| Signature on HTTP | Lowercase hex, exactly 64 characters; MAC compared via appropriate library function rather than normal string equality |
| Clock and window | Full-body receipt milestone with receipt-time health evidence; `-30 <= delta <= 300` seconds, inclusive both ends, no truncation of receiver subseconds |
| Retries | Each new delivery re-signed with sender's current timestamp; event ID and business intent remain stable |

Fields preceding the body are grammar-restricted to exclude LF; the body comes last, requiring no parsing to locate prior field boundaries. Sender and receiver must use single-byte LF `0A`, not OS default line endings. HTTP optional-whitespace stripping across hops must be consistent; applications must not arbitrarily trim/reformat timestamps prior to verification.

Signed bodies must not be parsed/re-serialized. Audience and Key ID also sit inside the MAC: a request signed for `payment-events/staging` does not become valid on `payment-events/prod` by swapping endpoints. Even so, still separate keys and permissions across environments rather than relying solely on audience strings.

### 9.3. Java example verifying MAC and freshness

The example uses standard JDK 17 APIs. The function accepts raw body, Key ID resolved in receiver config, and the corresponding permitted key. `Receipt` must be created by trusted ingress with receipt-time health evidence; never build this record from client-declared headers/payloads.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Duration;
import java.time.Instant;
import java.util.HexFormat;
import java.util.Objects;
import javax.crypto.KeyGenerator;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class WebhookTimestampExample {
    public enum Decision {
        MALFORMED, BAD_SIGNATURE, CLOCK_UNTRUSTED,
        TOO_OLD, TOO_FAR_IN_FUTURE, FRESH
    }

    public record Receipt(Instant receivedAt, boolean clockTrustedAtReceipt) {
        public Receipt {
            Objects.requireNonNull(receivedAt);
        }
    }

    private static final Duration MAX_AGE = Duration.ofSeconds(300);
    private static final Duration MAX_FUTURE = Duration.ofSeconds(30);
    private static final int MAX_BODY_BYTES = 1024 * 1024;

    public static Decision verify(
            String timestampValue, String signatureHex, byte[] rawBody,
            String expectedAudience, String allowedKeyId, SecretKey allowedKey,
            Receipt receipt) throws GeneralSecurityException {
        Objects.requireNonNull(receipt);
        Objects.requireNonNull(allowedKey);
        if (expectedAudience == null
                || !expectedAudience.matches("[a-z0-9/_-]{1,80}")
                || allowedKeyId == null
                || !allowedKeyId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid receiver configuration");
        }
        if (timestampValue == null
                || !timestampValue.matches("[1-9][0-9]{0,9}")
                || signatureHex == null
                || !signatureHex.matches("[0-9a-f]{64}")
                || rawBody == null || rawBody.length > MAX_BODY_BYTES) {
            return Decision.MALFORMED;
        }

        byte[] supplied = HexFormat.of().parseHex(signatureHex);
        byte[] expected = authenticate(
                allowedKey, timestampValue, expectedAudience, allowedKeyId, rawBody);
        if (!MessageDigest.isEqual(expected, supplied)) {
            return Decision.BAD_SIGNATURE;
        }
        if (!receipt.clockTrustedAtReceipt()) {
            return Decision.CLOCK_UNTRUSTED;
        }

        // Grammar bounds the number to 1..9_999_999_999 seconds.
        Instant signedAt = Instant.ofEpochSecond(Long.parseLong(timestampValue));
        Duration delta = Duration.between(signedAt, receipt.receivedAt());
        if (delta.compareTo(MAX_AGE) > 0) {
            return Decision.TOO_OLD;
        }
        if (delta.compareTo(MAX_FUTURE.negated()) < 0) {
            return Decision.TOO_FAR_IN_FUTURE;
        }
        return Decision.FRESH;
    }

    private static byte[] authenticate(
            SecretKey key, String timestamp, String audience, String keyId,
            byte[] body) throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(key);
        String prefix = "v1\n" + timestamp + "\n" + audience + "\n" + keyId + "\n";
        mac.update(prefix.getBytes(StandardCharsets.US_ASCII));
        return mac.doFinal(body);
    }

    public static void main(String[] args) throws GeneralSecurityException {
        // Ephemeral test key; never a production credential.
        KeyGenerator generator = KeyGenerator.getInstance("HmacSHA256");
        generator.init(256);
        SecretKey key = generator.generateKey();
        String audience = "payment-events/prod";
        String keyId = "test-key-02";
        String timestamp = "1799999700";
        byte[] body = "{\"event_id\":\"evt-demo-1\"}"
                .getBytes(StandardCharsets.UTF_8);
        String signature = HexFormat.of().formatHex(
                authenticate(key, timestamp, audience, keyId, body));
        Instant received = Instant.ofEpochSecond(1800000000L);

        expect(Decision.FRESH, verify(timestamp, signature, body, audience,
                keyId, key, new Receipt(received, true)));
        expect(Decision.TOO_OLD, verify(timestamp, signature, body, audience,
                keyId, key, new Receipt(received.plusNanos(1), true)));
        expect(Decision.BAD_SIGNATURE, verify("1800000000", signature, body,
                audience, keyId, key, new Receipt(received, true)));
        expect(Decision.CLOCK_UNTRUSTED, verify(timestamp, signature, body,
                audience, keyId, key, new Receipt(received, false)));
        expect(Decision.MALFORMED, verify("1800000000000", signature, body,
                audience, keyId, key, new Receipt(received, true)));
        String futureTimestamp = "1800000030";
        String futureSignature = HexFormat.of().formatHex(
                authenticate(key, futureTimestamp, audience, keyId, body));
        expect(Decision.FRESH, verify(futureTimestamp, futureSignature, body,
                audience, keyId, key, new Receipt(received, true)));
        expect(Decision.TOO_FAR_IN_FUTURE, verify(futureTimestamp,
                futureSignature, body, audience, keyId, key,
                new Receipt(received.minusNanos(1), true)));
        byte[] changedBody = "{\"event_id\":\"evt-demo-2\"}"
                .getBytes(StandardCharsets.UTF_8);
        expect(Decision.BAD_SIGNATURE, verify(timestamp, signature, changedBody,
                audience, keyId, key, new Receipt(received, true)));
        expect(Decision.BAD_SIGNATURE, verify(timestamp, signature, body,
                "payment-events/staging", keyId, key, new Receipt(received, true)));
        System.out.println("Nine timestamp verifier examples passed");
    }

    private static void expect(Decision wanted, Decision actual) {
        if (wanted != actual) {
            throw new IllegalStateException("Expected " + wanted + ", got " + actual);
        }
    }
}
```

`Duration` preserves fractional `receivedAt`, so 300 seconds plus 1 nanosecond is not truncated to 300 seconds. Grammar bounds the value before `Long.parseLong`; never try parsing an arbitrary-length string first and handle overflow afterward. A valid signature must be confirmed before logging "authenticated source sent stale timestamp". Cryptographic library or key-config errors must route to infrastructure failure handling, never caught and turned into `FRESH`.

This function illustrates only the verification layer; it does not implement the HTTP adapter, deadline-bounded body read, clock-health evaluation, business authorization, inbox/outbox, or idempotency. Complete those layers before turning `FRESH` into business admission. `main` builds synthetic fixtures and exercises nine cases; sample run output does not replace testing through proxies, multiple replicas, and real databases.

### 9.4. Running example: payment webhook and retry

Suppose endpoint `payment-events/prod` receives event `evt-demo-1` for operation `credit/pay-demo-1`. `event_occurred_at = 1799990000`, delivery timestamp `1799999990`, and trusted receipt time `1800000000`; `delta = 10` seconds. The business event is much older, yet this delivery passes freshness. The receiver must also verify the payment exists, source/tenant are authorized, and payment state permits crediting.

The receiver records an inbox entry scoped to `(authenticated_source, registered_endpoint, authorized_tenant, event_id)` linked to the stable business operation. When absent, it creates inbox and outbox intent in one transaction; only after commit does it return 202. When present, it reconciles content/version per contract and returns a duplicate ACK without re-creating the intent. Under two competing requests, the DB unique constraint decides who creates the first record.

| Attempt | Inputs | Decision and evidence to observe |
|---|---|---|
| A | First received at 1800000000, `signed_at = 1799999990` | Delta 10; once all guards pass, one inbox and one outbox intent commit |
| B | Verbatim replay at 1800000030 | Delta 40 still passes freshness; duplicate adds no intent or credit |
| C | Verbatim replay at 1800000330 | Delta 340; rejected for new intake per out-of-window policy, even though event ID is known |
| D | Sender re-signs same event with `signed_at = 1800000360`, received at 1800000363 | Delta 3; auth/freshness pass, yet event/operation guard blocks duplicate effect |
| E | Replayer changes timestamp to 1800000360, keeping A's signature | Bad MAC; never treated as a valid new delivery |
| F | A's worker starts at 1800001200 | Uses valid intake evidence from A; checks current business state rather than dropping due to 20-minute queue wait |

The worker uses a stable business key for `credit/pay-demo-1`. If crediting inside the same DB, unique constraints and state updates sit within the proper transaction. When calling an external system, use destination-supported idempotency and reconcile on unknown outcomes; committing inbox/outbox does not by itself guarantee once-only external effects.

A crash after commit but before ACK triggers sender retry; retry must find the stored intake record. A crash before commit must never leave an intake ACK. A crash after external side effects occurred yet before saving results must route through query/reconciliation or retry with the same idempotency key rather than minting a new operation ID.

## 10. Logging, alerting, keys, and recovery

### 10.1. Data to observe

Record or aggregate:

- Registered source/endpoint and authentication result.
- Non-secret Key ID, if appropriate under policy.
- Received timestamp, trusted receipt time, and delta within permitted bounds.
- Rejection reasons: malformed, bad signature, too old, too far in future, or untrusted receiver clock.
- Event/operation reference, duplicates, and intake outcomes.
- Clock health, ingress latency, and internal queue latency.

Never log signing secrets, reusable signatures alongside full payloads, or sensitive bodies in routine logs. Bound metric cardinality; never use every event ID as its own label.

### 10.2. Distinguishing fault causes

Spikes in stale webhooks can stem from network incidents, incompatible retries, sender clock skew, or replay. Do not jump to assuming all are attacks.

Future timestamps can stem from fast sender clocks, slow receiver clocks, or forged requests. Cross-check authentication, time health, and configuration.

Alerts need thresholds, deadlines, and owners. Never alter windows unilaterally to reduce errors without re-evaluating risk.

### 10.3. Key rotation and revocation

An in-window timestamp does not make an expired key valid again. Receivers must use only key sets and acceptance conditions per integration policy.

If multiple signatures appear during rotation, support the exact specified count and selection rules while bounding verification work. Never load keys from arbitrary paths or URLs specified by Key ID.

Rules for long-stored events and old keys must be stated explicitly. Never use sender-declared time as sole proof that a message was signed before key revocation.

### 10.4. Restores and deduplication markers

After a restore, verify clocks, window configs, key sets, endpoint states, and markers before reopening intake or resuming queues.

Do not rely solely on the 300-second window to prevent duplicate effects: an old event can be re-signed by the sender with a fresh timestamp. Business invariants and processed state must still be preserved or reconciled.

## 11. Illustrative security requirement set

The following requirements apply to a small event-receiving endpoint under the described contract. Values of 300 seconds past, 30 seconds future, clock budgets, and request limits require approval before live use.

| ID | Verifiable requirement | Owner | Acceptance evidence |
|---|---|---|---|
| WHT-01 | Contract must specify time field/header, semantics, units, grammar, signing mechanism, retry behavior, and endpoint/sender scope. | Integration/Service Owner | Integration docs and verified sample requests; never infer metadata from similarly named fields. |
| WHT-02 | Freshness timestamp must lie within authenticated data alongside content per exact protocol; altering time or body invalidates verification. | Security/Application | Alter timestamp, body, and contract-bound context; signature no longer accepted. |
| WHT-03 | Parsing enforces exact units, domains, and duplicate rules; malformed/overflow inputs or conflicting timestamps never auto-coerce to valid. | API Owner | Tests for sec/ms, overly long numbers, missing/duplicate values, and proxy/middleware handling. |
| WHT-04 | In the example, freshness passes only when `-30 <= received_at - signed_at <= 300` seconds; boundary and rounding rules are consistent. | Application/Security | Tests at, inside, and outside both boundaries; invalid signatures remain blocked even inside window. |
| WHT-05 | `received_at` is minted by trusted boundary on full body receipt; example endpoint caps body at 1 MiB and receive time at 10 seconds at the specified gate. | Platform/API Owner | Client cannot overwrite point; over-budget requests handled properly without extending freshness via slow trickle. |
| WHT-06 | Receiver evaluates time health; in the example, skew bound is at most 2 seconds and sample age at most 60 seconds. Insufficient trust never widens windows or skips checks. | Platform/Security | Inject clock skew, missing samples, and clock jumps; switch to approved degraded behavior without blind effects. |
| WHT-07 | Windows align with real retry behavior; receiver never alters timestamps or re-authenticates a delivery by refreshing external messages itself. | Integration | Re-signed retries and fixed-signature retries distinguished; out-of-window cases follow error/reconciliation flows. |
| WHT-08 | If verified at ingress and processed later, intake evidence and linked content must be durable and protected; queues reject externally asserted verified flags. | Application/Platform | Delay worker, tamper internal metadata, and inject forged messages; ignore self-declared verified flags and avoid false queue drops. |
| WHT-09 | Fresh yet duplicate webhooks obey idempotency and business constraints; claims/markers/intents enforce suitable consistency. | Application/Data | Concurrent sends, swapped delivery IDs for same operation, and write-point crashes lose no work and create no forbidden effects. |
| WHT-10 | Key sets, Key IDs, rotation, and revocation are controlled; valid timestamps never reinstate disallowed keys. | Security/Integration | Test out-of-scope keys, retired keys, contract-compliant multi-signatures, and uncataloged Key IDs. |
| WHT-11 | No new business intake or sensitive effects occur before origin, signature, freshness, and required guards pass; ACKs reflect actual durability. | Service Owner | Fail each check in turn; inspect DB, queues, responses, and real effects, not just HTTP codes. |
| WHT-12 | Audits/metrics distinguish syntax, auth, too-old, future, and receiver-clock failures; never log secrets or reusable data out of policy. | Operations/Security | Logs/traces correlate cleanly without leaks; unverified requests never logged as proved legitimate sources. |
| WHT-13 | Thresholds, alert deadlines, and owners exist for clock faults, freshness anomalies, backlogs, and lost observability; overload never lowers checks. | Operations/Platform | Fault and over-budget load injection; timely alerts, requests never enter unprotected fallback. |
| WHT-14 | Changing windows, signing format, middleware, keys, retries, or restoring requires re-verifying contracts, clocks, endpoints, and deduplication state before reopening. | Service Owner | Post-change regression and reconciliation evidence; no blind replay or reopening revoked sources/keys. |

The supplemental requirements below clarify deployment and recovery boundaries; they trace to extended tests in Section 12.4.

| ID | Verifiable requirement | Owner | Acceptance evidence |
|---|---|---|---|
| WHT-15 | Requests bind to exact authorized source/endpoint/environment and tenant. Under profile 9.2, both audience and Key ID sit inside the MAC, with expected audience from receiver config. | Integration/Security | Move valid request to another endpoint/env, swap audience or Key ID; no out-of-scope intake even while fresh. |
| WHT-16 | Markers have consistent scope and claims across replicas; docs state delivery-dedup horizon and business-invariant horizon. Same ID with different content has explicit conflict handling. | Application/Data | 100 concurrent requests across at least two replicas create one intake for same event; clearing local caches preserves constraints; re-signed fixture past TTL causes no duplicate business work. |
| WHT-17 | Time-health evidence applies at `received_at` creation, persists bound to content, and never comes from requests. Post-incident clock recovery never validates untrusted past receipt points. | Platform/Application | Spoof time/health headers, alter evidence, or recover clock before worker runs; no false valid-intake conclusions. |
| WHT-18 | If using an unverified holding area: e.g., max 1 GiB and 10,000 messages per integration, max wait 1 hour. Expired items never enter business logic; expired data purged within 60 seconds per evidence-retention policy. Never widen windows or edit timestamps to drain holding areas. | Platform/Operations | Storage/count/time limits enforced; over-quota requests follow overload flow; expired data never executes and clears on time. |

For WHT-13, an illustrative configuration evaluates time health every 30 seconds and alerts within 2 minutes of detecting unhealthy conditions. This does not permit continuing to create effects during those 2 minutes when decisions lack trusted evidence.

Alerting and blocking at enforcement points are two distinct requirements. Timely alerting does not turn an out-of-policy accepted webhook into a pass.

### 11.1. Detailed specification template for time windows

```text
ID: WHT-04
Objective: bound re-acceptance of an authenticated delivery
Risk: R-WEBHOOK-02 — stale or overly far-future messages reused
Scope: registered event-receiving endpoint under seconds timestamp contract
signed_at source: timestamp inside signature-protected portion
received_at source: minted by receiver upon full body receipt at trusted ingress
Conditions:
  - Signature and origin pass
  - Receiver clock sufficiently trusted
  - -30 <= received_at - signed_at <= 300 seconds
  - Overflow-free parsing/arithmetic and defined rounding rules
On failure:
  - Do not create new business intake on normal flow
  - Respond/reconcile per integration contract
  - Record categorized reason without exposing sensitive data
Owners: application team, in coordination with security and integration teams
Tests: T-WHT-01, T-WHT-02, T-WHT-03, T-WHT-06
Evidence: signed fixture, receipt time, delta, decision, and effects
```

This template specifies only delivery freshness. Which events a source may emit and whether the operation remains valid in business state are additional requirements.

## 12. Acceptance testing matrix

Use controlled environments, test keys, and synthetic payloads. Suites must control signing timestamps, receiver clocks, and receipt points while recording evidence of actual side effects.

| Test ID | Test condition | Expected result | Traceability |
|---|---|---|---|
| T-WHT-01 | Sign a valid request then alter timestamp, body, or protocol-bound field. | Prior verification invalid; altered content never processed. | WHT-01, 02 |
| T-WHT-02 | With valid signature and fixed `received_at`, test deltas 299, 300, and 301 seconds. | Passes at 299/300, fails at 301 per example contract; rounding never skews boundary. | WHT-04 |
| T-WHT-03 | Test deltas -29, -30, and -31 seconds, plus delta 0 with bad signature. | Freshness passes at -29/-30; -31 blocked; bad signature blocked even at delta 0. | WHT-02, 04 |
| T-WHT-04 | Missing timestamp, duplicate/conflicting timestamps, millisecond confusion, overly long numbers, out-of-grammar values, and proxy variants. | Rejected or handled per protocol; never auto-guesses units or accepts differing values across layers. | WHT-03 |
| T-WHT-05 | Semantically identical JSON with differing bytes, middleware altering encoding/body, and valid protocol variants. | Verifies exact contract bytes/format; never re-serializes to accidentally mis-accept or mis-reject. | WHT-01, 02, 14 |
| T-WHT-06 | Receiver skewed forward/back, uncertainty bound exceeded, sync sample too stale or missing. | Stops deciding on untrusted time; never widens `W_past`/`W_future`. | WHT-04, 06 |
| T-WHT-07 | Spoof `received_at` in headers, trickle body delivery, and send payload > 1 MiB per fixture. | Trusted milestone cannot be overwritten; receive limits enforce, slow trickle cannot keep webhook fresh. | WHT-05 |
| T-WHT-08 | Retry an old event with valid fresh timestamp/signature; in another run keep out-of-window signature. | Distinguishes event time from send time; fresh send still hits idempotency/guards, stale send is not refreshed. | WHT-07, 09 |
| T-WHT-09 | Valid intake followed by 20-minute worker delay; attempt injecting queue message with fake verified flag. | Valid ingress evidence honored; self-declared message untrusted; business validity checked separately. | WHT-08, 11 |
| T-WHT-10 | Concurrent fresh identical webhooks, differing delivery IDs for same operation, and colliding event IDs across sources. | Scope and atomic claims hold; no duplicate effects or cross-source/tenant marker hijacking. | WHT-09 |
| T-WHT-11 | Crashes before/after marker write, queue intent, ACK, and commit across turns. | Never ACKs past durability; no lost work or duplicate effects from partial states. | WHT-08, 09, 11 |
| T-WHT-12 | Key rotation, wrong-source/endpoint keys, revoked keys, and contract-compliant multi-signatures. | Uses only permitted key sets/conditions; fresh timestamp never rescues out-of-policy keys. | WHT-10 |
| T-WHT-13 | Spike too-old/future errors, break time observability, and flood invalid requests. | Accurate categorization, timely alerts, no secret leaks or dropped checks to shed load. | WHT-12, 13 |
| T-WHT-14 | Restore configs, keys, markers, and queues; re-send already-processed event with valid fresh signature. | Does not rely solely on window for anti-duplication; reconciliation keeps exact outcomes and current origin/keys. | WHT-09, 14 |

### 12.1. Retry tests must match actual integration behavior

Do not simulate a sender always re-signing if it actually keeps the old signature. Nor force every re-signing sender's retries to keep the initial event timestamp.

Acceptance tests must document assumptions about retry schedules, what gets re-signed, and what stays fixed. Without sufficient information, you cannot conclude the window covers all valid deliveries.

### 12.2. Reconcile both decisions and side effects

HTTP 2xx may only mean admitted, while 4xx/5xx does not by itself prove nothing changed if processing ran before erroring.

Inspect DB, queues, markers, audits, and external effects in scope. A webhook logged as "stale" yet still enqueued for business processing is a violation regardless of error status code.

### 12.3. Evidence to retain

Reports should include application version, signing contract, window configs, middleware, time sources, fixtures, timestamps, receipt milestones, deltas, and actual outcomes.

Test keys and test messages must be managed so they never become production credentials. Never put live secrets or payloads in reports merely to illustrate arithmetic.

### 12.4. Extended tests for profile and intake states

| Test ID | Fixture/condition | Pass criteria and traceability |
|---|---|---|
| T-WHT-15 | Sign properly; check deltas at 300s, 300s + 1 ns, -30s, and -30s - 1 ns. | Only the two exact boundary values pass; no truncation of receiver subseconds or wrong inequality. WHT-03, 04. |
| T-WHT-16 | Keep body/time/signature, switch expected audience to staging; in another run target source/endpoint lacking that key or alter Key ID. | No out-of-scope intake; MAC fails on other audience per profile, Key ID never widens lookups outside catalog. WHT-02, 10, 15. |
| T-WHT-17 | Send 100 valid copies of same event across at least two replicas; then restart one replica and resend inside window. | One corresponding inbox/business intent created; duplicates create zero extra effects. Proved via DB and target system, not just 2xx counts. WHT-09, 11, 16. |
| T-WHT-18 | Same ID with different business data and valid new MAC; another run uses new delivery/event ID for already-completed operation. | Conflict classified per contract without silent overwrite; same operation creates zero forbidden extra effects. WHT-09, 16. |
| T-WHT-19 | Send request when receiver clock-health evidence fails; recover clock before processing. Try altering `received_at` or clock-health metadata in message. | Untrusted receipt never labeled verified at ingress; spoofed metadata blocked; proceeds only via permitted verification/reconciliation. WHT-06, 08, 17. |
| T-WHT-20 | Test timestamps with leading zeros, `+` signs, application whitespace, decimals, Unicode homoglyph digits, 13-digit ms; try CRLF instead of LF in signed input. | Profile rejects invalid grammar; changing signed-input bytes invalidates MAC; input never coerced to pass. WHT-01, 02, 03. |
| T-WHT-21 | Fill holding area to each quota; try reading messages after 1 hour and observe cleanup within next 60 seconds. | No business execution path for expired messages, quotas respected, timely purge; retaining audit evidence does not revive execution rights. WHT-13, 18. |
| T-WHT-22 | Fixture with valid MAC/time yet tenant disallowed for source/endpoint; another run faults inbox store or crypto library. | Wrong tenant never processed; dependency faults never turn into `FRESH`/success ACK; audits classify accurately. WHT-10, 11, 12, 15. |

Test T-WHT-16 must separate its variants. Using a valid test key with swapped audience checks cryptographic binding; using an out-of-scope key/Key ID checks lookup authorization. Being blocked at the first layer does not prove all subsequent layers work properly.

### 12.5. Acceptance criteria in Given–When–Then form

**AC-01 — Past boundary and no premature side effects.** Given a registered endpoint, permitted test key, valid body, and valid MAC for `signed_at = 1799999700`; healthy receiver clock at `received_at = 1800000000`. When the receiver receives and verifies. Then freshness passes right at the boundary; only after business guards pass and inbox/outbox commit does it return 202. Before the worker runs, the fixture has one inbox row, one outbox intent, and no credit yet. If changing only `received_at` to `1800000000` plus 1 ns, Then reject as too old with no new business inbox/outbox created.

**AC-02 — Future boundary.** Given valid MAC for `signed_at = 1800000030`. When the receiver records `1800000000` with passing clock health. Then freshness passes. When receipt time is `1799999999.999999999` in an independent fixture. Then reject as too far in the future; never round to pass.

**AC-03 — Time tampering and fast replay.** Given delivery A from Example 9.4. When altering timestamp while keeping MAC. Then reject authentication and create no effects. When replaying verbatim while delta remains inside window. Then freshness may pass yet deduplication allows only one business intent; worker and target must prove outcomes by operation key, not delivery count.

**AC-04 — Slow queue and business expiration.** Given durable intake with valid ingress evidence in A. When the worker runs 20 minutes late. Then do not reject merely because recomputed age exceeds 300 seconds. If the operation already expired under business policy, Then do not execute that effect; record business failure distinct from delivery auth/freshness errors.

**AC-05 — Clock fault and recovery.** Given stale sync sample or failing skew bound at receipt. When a request has valid MAC and seemingly close timestamp. Then do not admit to normal business intake. If using a holding area, state remains unverified with quotas/expiry. When time is healthy again yet the delivery no longer fits the window. Then do not alter timestamp, widen windows, or mark the stale item validly received; require fresh delivery or authorized reconciliation.

**AC-06 — Crash, re-signed retry, and business invariant.** Given a payment intent already admitted or credited. When crashes are injected before/after commit, before ACK, or after external side effect, and the sender retries with a fresh MAC/timestamp. Then lose no ACKed intent and never create a forbidden second credit. For unknown external outcomes, record a reconciliation item or query by idempotency key rather than reporting success from timestamp alone.

Each AC needs a versioned fixture, before/after DB states, responses, reason codes, receipt milestones, and target-outcome evidence. Mark compliant only when both decision and effect satisfy requirements; a log line saying "blocked replay" is insufficient. Thresholds, quotas, and retry schedules in this lesson are illustrative acceptance assumptions requiring service-owner approval for specific integrations.

## 13. Traceability across the development lifecycle

Minimum traceability chain:

```text
Objective to prevent re-acceptance outside allowed conditions
    -> Time-tampering, replay, clock-skew, or incompatible-retry scenarios
    -> Requirements WHT-xx
    -> Signing contract, time sources, and ingress boundaries
    -> Tests T-WHT-xx
    -> Metrics, audits, reconciliation, and recovery procedures
```

| Objective | Risk | Requirements | Design/verification |
|---|---|---|---|
| Prevent refreshing webhooks via time edits | Timestamp outside signature | WHT-02 | Bind exact signed input; T-WHT-01 |
| Block overly stale and excessive future | Symmetric window or wrong units | WHT-03, 04 | Grammar and two distinct bounds; T-WHT-02, 03, 04 |
| Never trust faulty clocks | Skewed receiver or lost evidence | WHT-06 | Time health and degraded handling; T-WHT-06 |
| Valid retries without duplicate effects | Same event re-signed anew | WHT-07, 09 | Delivery contract and idempotency; T-WHT-08, 10 |
| Prevent false drops from internal queues | Worker re-verifies with wrong milestone | WHT-08 | Protected ingress evidence; T-WHT-09 |
| No duplication after recovery | Markers lost while sender re-signs | WHT-14 | Restore/state reconciliation; T-WHT-14 |

Changing webhook providers, signature formats, proxies, body readers, windows, time-sync systems, or marker retention can alter guarantees.

Exceptions must define source/endpoint, data scope, duration, residual risk, compensating controls, and approver. Never disable freshness checks across all sources to accommodate one integration with unusual retries.

## 14. Common specification mistakes

| Phrasing or implementation | Why it is insufficient | Improvement |
|---|---|---|
| "Having a timestamp prevents replay." | Value may be unauthenticated | Bind timestamp to content and origin |
| "Body is signed, so time header is trusted." | Header may sit outside signature | Verify exact protocol scope |
| "Use event time for every delivery." | Real retries can deliver very old events | Separate business time from delivery time |
| "Allow +/- 5 minutes absolute skew." | Can open unintended future tolerance | Specify `W_past` and `W_future` separately |
| "Long number must be milliseconds." | Guessing units causes ambiguity | Parse per contract, reject invalid formats |
| "Receiver uses UTC so time is accurate." | UTC does not prove clock accuracy | Monitor offset, uncertainty, and freshness |
| "Slow queue, so widen window indefinitely." | Expands replay window | Verify at right boundary and protect evidence |
| "If inside window, process every time." | Fast replays still pass time checks | Idempotency and business guards |
| "Seen event ID, skip signature." | Self-declared field misleads decisions or leaks info | Authenticate and check per duplicate contract |
| "Clock failed, replace timestamp with now." | Breaks freshness and origin meaning | Approved degraded/reconciliation behavior |
| "Old key signing with old time is always valid." | Self-declared time proves nothing about real signing time | Appropriate key policy and time evidence |
| "Short window means restore needs no markers." | Source can re-sign old event with new time | Retain or reconcile deduplication invariants |

## 15. Practice exercise

A payment-webhook intake gateway checks body signatures without signing the timestamp header. The app checks `abs(now - timestamp) <= 600`. Webhooks are enqueued before verification, and workers can wait 30 minutes. On timeout, the sender retries for 24 hours, yet the dev team has not confirmed whether retries re-sign new timestamps.

Complete the following:

1. List at least six risk scenarios involving timestamps, signatures, replay, and queues.
2. Identify milestones for event occurrence, signing, request receipt, and business processing.
3. Propose a `W_past`/`W_future` contract explaining budget and risk.
4. State what retry behavior must be confirmed before locking windows.
5. Write six requirements with ID, scope, pass criteria, owner, and evidence.
6. Design tests for past/future boundaries, wrong units, altered body, and receiver clock faults.
7. Propose durable intake boundaries and internal evidence so workers never trust forged verified flags.
8. Explain why valid timestamps do not replace deduplication when the same event is re-signed.
9. Describe handling and reconciliation after marker restore or when redelivery cannot occur within normal windows.

A strong solution ties every comparison to the exact milestone and trusted source while proving no new effect arises merely from a webhook self-declaring freshness.

## 16. Requirements acceptance checklist

- Does the contract distinguish event time from delivery time?
- Does the freshness timestamp lie within the authenticated portion?
- Are bodies and signed fields preserved in exact protocol representation?
- Are units, grammar, duplicates, rounding, and overflow specified?
- Are `W_past` and `W_future` separate, bounded, and justified?
- Is `received_at` minted by a trusted boundary at a clear milestone?
- Do request size and receive timeouts prevent unintended window extension?
- Does the receiver clock have health criteria and untrusted-time behavior?
- Are actual retries compatible with windows and re-signing behavior?
- Is ingress evidence protected across queues/workers?
- Does idempotency prevent duplicate effects both within window and after re-signing?
- Are keys, rotation, and revocation tested independently of freshness?
- Do ACKs reflect actual durable receipt?
- Do audits/alerts classify errors and avoid leaking reusable data?
- Do restores retain or reconcile markers, endpoints, keys, and time configs?

Webhook timestamps hold security value when authenticated alongside the message, compared at a trusted boundary using meaningful windows, and paired with deduplication and business checks throughout the entire intake lifecycle.
