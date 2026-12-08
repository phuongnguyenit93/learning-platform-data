# Timestamp, Nonce, and Replay Protection

In the **Webhooks and Callbacks** chapter of module `SECURITY_API_SECURITY`, signature verification alone only answers whether a payload was created by the party holding the secret and whether it was tampered with. It does not prove the request is fresh. An attacker can record a valid webhook and replay it multiple times to repeat operations such as crediting balances, creating orders, issuing entitlements, or transitioning transaction states.

A **replay attack** is the retransmission of a request or message that was previously accepted. To mitigate this risk, webhooks commonly combine a timestamp, a nonce, a signature binding those values, and an idempotency mechanism based on the event ID. Each mechanism addresses a distinct aspect:

- Timestamp bounds the time window during which a message can be accepted.
- Nonce identifies a specific transmission and detects replayed copies of that message within the time window.
- Signature ensures the timestamp, nonce, and content were not altered after signing by the sender.
- Event ID / idempotency safely handles legitimate redeliveries of the same business event.

None of these mechanisms should be treated as sufficient on its own. A timestamp alone still allows replays within the freshness window; an unsigned nonce can be swapped out; and idempotency does not authenticate the sender. They must be combined into a cohesive workflow.

## Replay attacks in webhooks

Suppose a payment provider sends a webhook reporting a completed payment:

```http
POST /webhooks/payment HTTP/1.1
Content-Type: application/json
X-Provider-Timestamp: 1795000000
X-Provider-Nonce: 9b2d6a4f0c8e1d7a
X-Provider-Signature: v1=...

{
  "eventId": "evt_82a1",
  "type": "payment.succeeded",
  "paymentId": "pay_123",
  "amount": "250000.00",
  "currency": "VND"
}
```

The server verifies the signature and updates the order's payment status. If an attacker obtains this request from logs, a proxy, a compromised host, or another observation point and sends it again, the server might process the same event a second time unless replay protection and idempotency are in place.

A properly signed webhook can still be replayed. The signature proves integrity and origin under the secret/public key scheme; it does not prove the request has never been processed before.

```mermaid
sequenceDiagram
    participant P as Payment provider
    participant A as Webhook API
    participant R as Replay store
    participant D as Database
    P->>A: Event + timestamp + nonce + signature
    A->>A: Check size, timestamp and signature
    A->>R: Atomic claim nonce
    alt Nonce already seen
        R-->>A: Duplicate nonce
        A->>D: Check prior accepted delivery fingerprint
        alt Same delivery already persisted
            D-->>A: Same event and body hash
            A-->>P: Acknowledge without side effect
        else Unknown or conflicting delivery
            D-->>A: No matching accepted delivery
            A-->>P: Reject replay
        end
    else New nonce
        R-->>A: Claimed
        A->>D: Insert event ID with unique constraint
        alt Event already accepted
            D-->>A: Existing event
            A-->>P: Acknowledge duplicate safely
        else New event
            D-->>A: Persist event
            A-->>P: Acknowledge receipt
        end
    end
```

## Timestamp: bounding request freshness

The timestamp indicates when the sender created or signed the message. The server compares this timestamp against its current clock and accepts the request only within an allowed range, often called the *freshness window* or *tolerance window*.

For example, if policy allows a maximum skew of 5 minutes, the timestamp must fall within:

\[
now - 5\text{ minutes} \le timestamp \le now + 5\text{ minutes}
\]

A window that is too wide increases the duration during which an attacker can replay a captured request. A window that is too narrow can reject valid webhooks due to network latency, provider queuing, or clock skew. Choose the value based on the provider's documentation, delivery characteristics, and business sensitivity; never copy a default number blindly across all integrations.

### Validating timestamps properly

- Use Unix epoch in the exact unit defined by the contract (seconds or milliseconds); never guess the unit from string length.
- Use UTC for time comparisons. Never use the server's local timezone.
- Reject malformed timestamps, numeric overflows, or values that are too old or too far in the future.
- Allow a small, explicitly bounded clock skew.
- Include the timestamp in the signed data. If the timestamp is outside the signature, an attacker can change it to refresh a previously blocked request.
- Validate the timestamp before performing any side effects.

Java timestamp validation example:

```java
static Instant validateTimestamp(String value, Clock clock)
        throws SecurityException {
    final long epochSeconds;
    try {
        epochSeconds = Long.parseLong(value);
    } catch (NumberFormatException ex) {
        throw new SecurityException("Invalid webhook timestamp");
    }

    final Instant signedAt;
    try {
        signedAt = Instant.ofEpochSecond(epochSeconds);
    } catch (DateTimeException ex) {
        throw new SecurityException("Invalid webhook timestamp");
    }

    Duration skew = Duration.between(signedAt, clock.instant()).abs();
    if (skew.compareTo(Duration.ofMinutes(5)) > 0) {
        throw new SecurityException("Webhook timestamp is outside the allowed window");
    }
    return signedAt;
}
```

Passing in `Clock` enables testing time logic without relying on the real system clock. The 5-minute value is illustrative only. If a provider specifies a different window, follow the contract and write corresponding tests.

### Clock synchronization and operations

Timestamps are only effective when host clocks are sufficiently accurate. Webhook-receiving instances should synchronize time using NTP or a trusted time service, monitor drift, and alert when thresholds are exceeded. Never use machine-local timezone time.

`Instant.now()` or `Clock` is suitable for comparing against Unix timestamps. Monotonic clocks like `System.nanoTime()` are meant for measuring elapsed durations within a single process, not for comparing external epoch timestamps.

If nodes in a cluster drift significantly out of sync, the same webhook may be accepted by one node and rejected by another. Therefore, the freshness window must account for cluster clock skew, and clock health must be monitored.

## Nonce: identifying a single transmission

A nonce (number used once) is a unique value for a single message transmission. Providers often generate a random nonce or a sufficiently unique request ID, place it in a header, and sign it along with the timestamp and body. The server records accepted nonces in a shared store to detect duplicate requests.

A nonce must meet these requirements:

- Sufficiently high entropy and unpredictability if randomly generated; for example, 128 bits from a cryptographically secure random number generator.
- Never reused within the scope enforced by the server.
- Bounded in length and format to prevent resource abuse.
- Scoped to the appropriate provider/account/endpoint or key ID to avoid collisions across independent integrations.
- Covered by the signature. Otherwise, an attacker could replace the nonce on a recorded request and bypass duplicate nonce checks.
- Persisted via an atomic operation so two instances cannot concurrently conclude the nonce has not been seen.

Do not store nonces solely in an in-memory `HashSet` or single-process memory. In a multi-instance environment, each node has separate state; a replayed request hitting a different node would be accepted. Use a shared store or database with a unique constraint and atomic writes.

### Nonce scope and retention TTL

Nonces are typically retained for as long as a request could still pass timestamp validation. If the freshness window allows timestamps skewed into both the past and the future, the TTL must be long enough for the nonce to remain stored across the entire interval during which the request could be valid, plus a margin for clock skew and inter-node latency.

For example, with a ±5-minute window, a conservative TTL could be at least around 10 minutes plus an operational margin. This is only a reference calculation; calculate based on actual timestamp policies, provider retry behavior, and clock drift.

Nonce storage keys should have an explicit scope, such as `providerAccountId + endpointId + nonce`. If the provider guarantees nonce uniqueness across the entire account, the scope can be broader per contract. Never let a nonce from one integration accidentally block requests for another integration.

Claiming the nonce must be atomic, such as Redis `SET key value NX EX ttl` or inserting into a table with a unique key. If the claim fails because the nonce already exists, reject the request as a replay. If the replay store is unavailable, do not fail open by default; for webhooks with sensitive impact, fail closed and return a transient error so the provider can retry per contract.

## Signature must bind timestamp, nonce, and raw body

The server must verify the signature over the exact byte sequence signed by the provider. For JSON, do not parse and re-serialize before verification because whitespace, field order, encoding, or escape sequences can alter the byte sequence.

General workflow:

1. Read the raw body within size limits.
2. Extract timestamp, nonce, key ID, and signature per the provider's headers/contract.
3. Validate timestamp syntax and freshness.
4. Use the secret/public key registered for the integration to verify the signature according to the provider's signing algorithm and canonicalization.
5. Ensure the signature binds timestamp, nonce, and raw body; if supported by the protocol, also bind method, path, content type, or audience to prevent cross-endpoint signature reuse.
6. Only after the signature is valid, claim the nonce in the replay store.
7. Afterward, parse the payload, validate the schema, and check business rules.

The order and format of the signing input depend on the provider. Never modify the algorithm or invent a canonicalization different from the official documentation. The example below illustrates a custom HMAC scheme, not a universal format for all webhooks:

```text
signing_input = timestamp + "." + nonce + "." + raw_body
signature = HMAC-SHA256(secret, signing_input)
```

If the provider uses RSA/ECDSA, HTTP Message Signatures, or a proprietary format, follow the provider's exact specification. Never downgrade to a weaker algorithm when verification fails.

### Illustrative Java HMAC example

The following snippet illustrates signing timestamp, nonce, and raw body, followed by a constant-time signature comparison:

```java
static boolean verifyHmac(
        byte[] secret,
        String timestamp,
        String nonce,
        byte[] rawBody,
        String suppliedSignature
) throws GeneralSecurityException, IOException {
    ByteArrayOutputStream input = new ByteArrayOutputStream();
    input.write(timestamp.getBytes(StandardCharsets.US_ASCII));
    input.write('.');
    input.write(nonce.getBytes(StandardCharsets.US_ASCII));
    input.write('.');
    input.write(rawBody);

    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(new SecretKeySpec(secret, "HmacSHA256"));
    byte[] expected = mac.doFinal(input.toByteArray());

    final byte[] supplied;
    try {
        supplied = Base64.getDecoder().decode(suppliedSignature);
    } catch (IllegalArgumentException ex) {
        return false;
    }
    return MessageDigest.isEqual(expected, supplied);
}
```

This example assumes the signature header contains only the Base64-encoded HMAC. In real integrations, header parsing, prefixes/versions, key IDs, algorithms, and signing inputs must follow provider documentation. Limit header length before decoding and select keys from trusted configuration; never fetch keys from arbitrary URLs provided by the request.

Never verify signatures using `String.equals()` or a comparison that returns early at the first differing byte. Use an appropriate constant-time function from a cryptographic library. Never log secrets, full signatures, or raw bodies in verification errors.

## Replay protection and idempotency are not the same

These two concepts are often confused:

| Mechanism | What does it detect? | Storage scope |
|---|---|---|
| Timestamp | Request is too old or too far in the future beyond limits | No per-request storage needed |
| Nonce store | The same nonce is reused within the freshness window | Short-term, shared across instances |
| Event ID / idempotency | The same business event is redelivered multiple times | Durable across retry period and business requirements |

A provider can legitimately retry a webhook on timeout or missed acknowledgement. Each retry attempt may generate a new timestamp and nonce while keeping `eventId` unchanged. In that case:

- New nonce: not rejected by the replay store.
- New timestamp: passes freshness validation.
- Old event ID: the system recognizes the same event and does not execute side effects a second time.

Conversely, if the exact same timestamp, nonce, and signature are re-sent, the request must be flagged as a replay. For this reason, never use a nonce as the sole business idempotency key.

### Persisting event IDs durably

After verifying the signature, freshness, and nonce, store the event in an inbox table or idempotency store with a unique constraint. The key should be scoped such as `provider + account + eventId` to prevent ID collisions across providers or tenants.

An event record may store:

- Provider/account and event ID.
- Event type, resource ID, and business timestamp.
- Hash of the raw body to detect cases with the same event ID but altered content.
- Status `RECEIVED`, `PROCESSING`, `PROCESSED`, or `FAILED_RETRYABLE`.
- First received time, delivery attempt count, and processed time.

If the event ID already exists with the same body hash, it is typically a legitimate redelivery; it can be acknowledged successfully without repeating side effects. If the same event ID arrives with a different body hash, do not treat it as a normal duplicate: reject per policy, log a security alert, and investigate the discrepancy.

Retain event IDs longer than nonces. Retention must at least cover the provider's retry duration and the business period requiring duplicate protection. For payments or entitlement grants, long-term idempotency records may be needed to satisfy audit policies and transaction lifecycles.

## Atomic processing and avoiding duplicate side effects

A common bug is checking whether an event ID exists and then inserting it as two separate operations:

```text
if eventId does not exist:
    process event
    save eventId
```

Two concurrent requests can both observe that the event ID does not exist and both execute the side effects. You must rely on a unique constraint or atomic operation so only one request wins the right to process.

A durable processing pattern:

1. Verify signature, timestamp, and nonce.
2. Within a transaction, insert the event into the inbox using a unique key. On unique constraint violation, read the existing record and compare the body hash.
3. Commit receipt of the event before returning an acknowledgement if business processing happens asynchronously.
4. A worker picks up eligible events using a transaction and a lock/claim mechanism to prevent multiple workers from processing concurrently.
5. Persist business outcomes and mark the event processed within the same transaction whenever possible.
6. For side effects targeting external systems beyond the database, use an outbox or idempotency key at the target service; never assume a database transaction spans a network call.

There is no general exactly-once guarantee over a network. The practical goal is at-least-once delivery combined with idempotent processing to achieve once-only business effects. If a webhook requires synchronous handling, still record the event durably before returning `2xx`.

## Recommended webhook processing flow

```mermaid
flowchart TD
    A[Receive HTTP request] --> B[Enforce body/header limits and timeout]
    B --> C[Parse timestamp, nonce, key ID]
    C --> D[Check freshness window]
    D --> E[Verify signature on raw body]
    E --> F[Atomic claim nonce]
    F --> G[Parse and validate schema]
    G --> H[Validate event and business context]
    H --> I[Insert event ID into inbox]
    I --> J{Event ID already exists?}
    J -->|Yes, same body hash| K[Acknowledge duplicate]
    J -->|Yes, different body hash| X[Reject and alert]
    J -->|Not present| L[Commit event]
    L --> M[Acknowledge receipt]
    M --> N[Worker processes idempotently]
    N --> O[Commit result / outbox]
```

Exact details may vary by provider protocol. The critical invariant is that no business logic executes before verifying origin, freshness, nonce, and payload validity, and two concurrent deliveries must never cause duplicate side effects.

## Error handling and retries

Webhook responses must align with the provider's retry policy:

- Stale timestamp or invalid signature: reject; do not ask the provider to infinitely retry a request that can never become valid.
- Nonce already seen: do not re-run business logic. If the store holds a fingerprint showing this exact delivery was already durably accepted, returning `2xx` may stop retries; if prior receipt cannot be confirmed or data conflicts, reject and investigate. The provider should issue a fresh timestamp/nonce when retrying a delivery that was not successfully accepted per contract.
- Event ID already processed with matching body hash: typically return `2xx` so the provider stops retrying.
- Event ID already exists with a different body: raise an alert and perform no side effects; return the response defined by the contract and incident procedure.
- Replay store/database temporarily unavailable: return a transient error per the retry contract; do not bypass controls to proceed.
- Event durably persisted but worker has not processed it yet: returning `2xx` after committing the inbox is acceptable, letting the worker retry internally.

Never return details about secrets, expected signatures, internal structures, or sensitive verification reasons to the caller. Internal logs can record categorized error codes and correlation IDs for investigation.

## Key rotation and multiple providers

Each integration should have its own key/secret or at least isolated scoping. If a single secret is shared across multiple endpoints, one weak endpoint can compromise all integrations.

When rotating keys:

- Use a key ID to look up keys from registered configuration.
- Allow both old and new keys during a controlled transition window if supported by the provider.
- Never accept an arbitrary key ID pointing to an untrusted URL or key source.
- Record the verified key version to support auditing without logging the secret.
- Revoke the old key on schedule and alert if requests continue using an expiring key.

The replay store must be scoped by provider/account/key or endpoint as defined by the contract. During key rotation, account for the possibility of the same nonce value appearing across two different keys; the scoping policy must prevent unintended collisions while still detecting replays within the proper trust domain.

## Testing replay protection

Tests must cover valid requests, replayed requests, and legitimate retries:

| Scenario | Expected outcome |
|---|---|
| Timestamp within freshness window, valid signature, new nonce | Accepted and event persisted |
| Timestamp too old or too far in the future | Rejected before any side effect |
| Attacker alters timestamp while keeping old signature | Invalid signature |
| Attacker swaps nonce while keeping old signature | Invalid signature |
| Same nonce and signature sent again | Replay detected |
| Same nonce hits two instances concurrently | Only one instance claims successfully |
| Replay store unavailable | Fails closed per policy; no business processing |
| Same event ID, new timestamp/nonce, identical body | Duplicate acknowledged, no repeated side effect |
| Same event ID with different body | Rejected and alert raised |
| Two requests with same event ID arrive concurrently | Unique constraint allows only one event receipt |
| Provider retries after timeout | Processed idempotently and response matches contract |
| One node's clock drifts | Detected via monitoring; no inconsistent policy decisions |
| Invalid or revoked secret/key ID | Verification rejected |
| Raw body has differing whitespace/encoding | Signature verified on exact raw bytes without parse-reserialize first |

Test race conditions using concurrent requests rather than strictly sequential calls. Inspect side effects in the database, message broker, email system, or payment service to verify that an event executes no more than once.

## Monitoring and auditing

Track the following metrics:

- Count of webhooks rejected due to stale/future timestamps.
- Count of invalid signatures by provider and key ID.
- Count of duplicate nonces, duplicate event IDs, and event IDs with mismatched body hashes.
- Latency between signing timestamp and receipt time.
- Retry rate, inbox processing time, and backlog depth.
- Clock skew across instances and replay store health.

Do not write raw bodies, secrets, tokens, or full signatures into standard logs. Use event IDs, correlation IDs, provider/account IDs, error codes, and appropriate hashes for tracing. Restrict access to the replay store and inbox; they hold sensitive operational data capable of revealing transaction flows and customer identifiers.

## Implementation checklist

- [ ] Timestamps use UTC/epoch per contract with an explicit freshness window.
- [ ] Server clocks are synchronized and monitored for clock skew.
- [ ] Timestamp and nonce are bound inside the signature alongside the raw body.
- [ ] Signatures are verified using the provider's exact algorithm and canonicalization.
- [ ] Signatures are compared in constant time and keys are loaded from trusted configuration.
- [ ] Nonces have adequate entropy/format, explicit scoping, and atomic claiming in a shared store.
- [ ] Nonce TTL covers the entire duration a request remains valid.
- [ ] Event IDs are durably persisted with a unique constraint and body hash.
- [ ] Legitimate retries are processed idempotently; duplicates never repeat side effects.
- [ ] Events are durably persisted prior to acknowledgement if processed asynchronously.
- [ ] Replay store or database failures never bypass replay protection.
- [ ] Tests cover stale/future timestamps, nonce replays, race conditions, duplicate events, and key rotation.
- [ ] Logs and metrics never expose secrets, tokens, or sensitive raw payloads.

Timestamps limit how long a webhook can be accepted; nonces detect reuse of the same transmission; signatures bind these values to the content; and event IDs allow the system to handle retries without repeating side effects. Combining these layers with atomic storage, clock synchronization, and concurrency testing makes webhooks resilient against replay attacks and duplicate delivery failures.
