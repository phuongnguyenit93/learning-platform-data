# Webhook signature validation

In the **Webhooks** chapter of the **Business Logic Security** module, this lesson explains how to validate webhook signatures and bind verification results to business decisions. The goal is to prevent event spoofing, altering transaction values, replaying already-processed requests, or borrowing a valid notification to affect the wrong object.

A webhook is an HTTP request sent by one system to another when an event occurs. For example, a payment provider notifies that funds have been captured, refunded, or a transaction cancelled. A webhook receiving endpoint can trigger order status updates, revenue posting, or service entitlement grants, so incoming data must be verified before causing effects.

## 1. Learning objectives

After this lesson, learners can:

- Explain what a webhook signature proves and what additional conditions are needed to execute business logic.
- Validate the exact content bytes according to the signing contract, avoiding errors from JSON parsing or re-serialization.
- Design key selection, authentication tag comparison, time checks, and key rotation handling.
- Combine time windows, event identifiers, idempotency, and transactions to prevent replay.
- Bind verified sources to tenants, transactions, amounts, currencies, and state transitions.
- Test tampered messages, invalid signatures, wrong keys, concurrent redeliveries, and late-arriving events.

## 2. Where does the signature sit in the protection flow?

A webhook receiving flow may consist of:

```text
HTTP request
  -> check request limits and format
  -> extract exact content to verify
  -> verify signature and time conditions
  -> parse and validate schema
  -> bind source to business object
  -> deduplicate and validate state transition
  -> commit effect along with required evidence
  -> respond according to delivery contract
```

With HMAC and a shared secret, a valid authentication tag shows that the content matches a party capable of using that secret, under the mechanism's security assumptions. The receiver also holds the secret and can compute HMAC, so HMAC should not be used as non-repudiation proof between the two parties.

With asymmetric signatures, the signer uses a private key and the receiver verifies using a trusted public key. How signed data is constructed, key management, and algorithms must follow the specific contract.

A valid signature needs to be paired with subsequent conditions:

| What needs to be proven | Appropriate control |
| --- | --- |
| Content comes from a trusted source and was not altered outside the protocol | Verify signature or MAC with properly configured key |
| Request is not too old or too far in the future | Timestamp protected by signature and skew policy |
| Same event does not create duplicate effects | Inbox, unique constraints, and business obligation locks |
| Source is permitted to affect this object | Mapping of source account, tenant, and object |
| State, amount, and approvals are still valid | Business checks at the point of application |

TLS protects the transport connection and must still be used. IP addresses, an unguessable path, or a `User-Agent` string do not replace message verification per contract.

## 3. Identifying the exact signed data

This is the easiest step to get wrong. Two systems only verify the same tag if both compute over the exact same data using the exact same rules.

The contract must specify:

- Algorithm, signature encoding, and protocol version.
- Components participating in the signed data: body, timestamp, event identifier, destination, or other elements.
- Concatenation order, delimiters, character encoding, and handling of invalid values.
- How multiple signatures or multiple keys are handled during rotation periods.
- Exactly which bytes of the HTTP content are used.

Do not guess the signing formula from header names. When integrating a specific provider, use that provider's specification and corresponding test vectors.

### 3.1. Do not parse and re-serialize JSON before verification

The following two contents may represent the same data while having different bytes:

```json
{"amount":1000,"currency":"VND"}
```

```json
{ "currency": "VND", "amount": 1000 }
```

Differences can also arise from field order, Unicode characters, line breaks, whitespace, number formatting, or escape characters.

If the protocol signs the raw body, keep the raw body strictly per contract and verify before converting into business objects. Do not call `toString()` on an object, sort fields yourself, or change character encoding and hope the signature still matches.

Some protocols use their own canonical representation. In that case, both sides must follow that exact canonicalization rule; do not replace it with a framework's default JSON serialization.

### 3.2. Distinguishing body from transport framing

The raw body does not include HTTP chunked transfer framing lines. The impact of proxies, middleware, decompression, and request-reading filters must be determined.

For example, if the sender signs bytes before compression but the framework provides data after a different transformation, clarify where to obtain the exact bytes. Do not let middleware normalize text before the verifier runs.

In this lesson's illustrative protocol, the endpoint accepts only bodies without content encoding, UTF-8 JSON format, and enforces a size limit before holding content in memory. This is an example design choice, not a universal rule for all webhooks.

## 4. An illustrative HMAC protocol with an explicit contract

This section defines a custom protocol for educational purposes; the headers and formula below do not represent any specific provider.

Sender and receiver agree on:

- Algorithm: HMAC-SHA-256.
- Body: UTF-8 JSON bytes exactly as sent, without adding or removing characters.
- Signature: 32 bytes represented as 64 lowercase hex characters, prefixed with `v1=`.
- Each listed header appears strictly once.
- IDs use a restricted ASCII character set, containing no line breaks.
- Timestamp is standard decimal Unix seconds, included in the signed data.
- Integration identifier is taken from trusted endpoint configuration and matches on both sides.

Example headers:

```text
X-Hook-Key-Id: key-2026-a
X-Hook-Timestamp: <unix-seconds>
X-Hook-Event-Id: evt-731
X-Hook-Signature: v1=<64-lowercase-hex-characters>
```

Signed data:

```text
prefix = ASCII(
    "v1\n"
    + integrationId + "\n"
    + keyId + "\n"
    + timestampText + "\n"
    + eventId + "\n"
)

signedBytes = prefix || rawBodyBytes
signature = HMAC-SHA-256(secret, signedBytes)
```

Here, `\n` in the formula represents a single LF newline byte. The body starts immediately after the newline terminating the prefix; do not append an extra newline at the end of the body.

The integration identifier binds the content to the agreed logical destination. When method or path also need protection, the contract must include them in the signed data in an explicitly canonicalized form. Do not automatically feed `Host` or untrusted forwarding headers into the formula and treat that as an authenticated destination.

Restricting ID characters and timestamp format prevents ambiguous concatenation. The `v1` version also separates the current interpretation from a future protocol version.

## 5. Selecting keys from a trusted source

A `keyId` in a header is unverified data. It may be used to look up an allowlisted set of keys, but must not be used to open an arbitrary file path, fetch a key from a caller-chosen URL, or dictate the algorithm.

An appropriate key lookup model:

```text
trusted endpoint configuration
  -> integrationId
  -> allowlisted keyId
  -> key material and verification-permitted state
```

Principles to maintain:

- Keys are scoped to the appropriate integration or source account.
- Do not try every secret of every customer when one key fails to match.
- Do not infer the affected tenant solely from `tenantId` in the payload.
- Do not let a request-supplied `alg` value override the configured algorithm.
- Protect keys from logs, error messages, source code, and UIs that do not need access.

If an endpoint serves multiple accounts, selecting the verification configuration must use a controlled mapping. A routing identifier can help locate a candidate configuration, but the source's authority over the tenant and object must still be verified before taking action.

## 6. Java verification illustration

The following code illustrates the cryptographic and time-check parts of the protocol defined above, using APIs available in Java 17 and above. HTTP adapters, key stores, and application error types are omitted.

Before calling the function, the adapter must ensure each required header appears strictly once, the body is read within bounds, the content format is allowed, and no out-of-contract transformations occurred.

```java
record HookHeaders(
    String keyId,
    String timestampText,
    String eventId,
    String signature
) {}

record VerifiedWebhook(
    String integrationId,
    String eventId,
    String keyId,
    Instant signedAt,
    Instant receivedAt,
    byte[] verifiedBody
) {
    VerifiedWebhook {
        verifiedBody = verifiedBody.clone();
    }

    @Override
    public byte[] verifiedBody() {
        return verifiedBody.clone();
    }
}

VerifiedWebhook verify(
    HookHeaders headers,
    byte[] rawBody,
    WebhookConfig config,
    VerificationKeyStore keys,
    Clock clock
) throws GeneralSecurityException {
    requirePattern(headers.keyId(), "[A-Za-z0-9_-]{1,96}");
    requirePattern(headers.eventId(), "[A-Za-z0-9_-]{1,96}");
    requirePattern(headers.timestampText(), "0|[1-9][0-9]{0,11}");
    requirePattern(headers.signature(), "v1=[0-9a-f]{64}");

    // integrationId is format-checked when loading configuration.
    Instant receivedAt = clock.instant();
    VerificationKey key = keys.requireVerifyingKey(
        config.integrationId(), headers.keyId(), receivedAt
    );

    byte[] supplied = HexFormat.of().parseHex(
        headers.signature().substring(3)
    );

    String prefix = "v1\n"
        + config.integrationId() + "\n"
        + headers.keyId() + "\n"
        + headers.timestampText() + "\n"
        + headers.eventId() + "\n";

    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(key.secretKey());
    mac.update(prefix.getBytes(StandardCharsets.US_ASCII));
    byte[] expected = mac.doFinal(rawBody);

    if (!MessageDigest.isEqual(expected, supplied)) {
        throw new WebhookVerificationException("INVALID_SIGNATURE");
    }

    Instant signedAt = Instant.ofEpochSecond(
        Long.parseLong(headers.timestampText())
    );

    if (signedAt.isBefore(receivedAt.minus(config.maxAge()))
        || signedAt.isAfter(receivedAt.plus(config.maxFutureSkew()))) {
        throw new WebhookVerificationException("OUTSIDE_TIME_WINDOW");
    }

    return new VerifiedWebhook(
        config.integrationId(), headers.eventId(), headers.keyId(),
        signedAt, receivedAt, rawBody
    );
}
```

Import the corresponding classes from `java.time`, `java.security`, `javax.crypto`, `java.nio.charset`, and `java.util`.

Contracts of the omitted components:

- `requirePattern` rejects missing, null, overly long, or non-full-matching values; it does not auto-trim or alter representation.
- `WebhookConfig` holds only trusted configuration; durations are bounded non-negative values and `integrationId` belongs to the specified ASCII set.
- `requireVerifyingKey` returns only a key permitted for verification for the exact integration at reception time, per rotation and revocation policies.
- `secretKey()` provides the HMAC-SHA-256 key from a protected store.
- `WebhookVerificationException` is a verification decision error; do not include keys or sensitive data in its message.

The signature is decoded to bytes and required to have the exact length before comparison. `MessageDigest.isEqual` is suitable for comparing length-checked authentication tags, avoiding hand-rolled loops that return immediately on the first differing byte.

The verification function must operate on a body buffer stably owned by the request throughout the call. Returned data is cloned so downstream processing uses the exact verified content rather than re-reading the request or receiving a mutated array.

Configuration errors or cryptographic infrastructure errors should be handled and observed separately from invalid signatures. Do not turn internal errors into a "verification succeeded" result to continue business processing.

## 7. Timestamps and acceptance windows

A timestamp only aids replay prevention when it is part of the verified data. If a caller can alter the timestamp without invalidating the signature, the time window cannot bound the age of the request.

Distinguish:

- `signedAt`: time attached by the sender to the signing or delivery per contract.
- `receivedAt`: authoritative time of the receiver at the check point.
- `occurredAt`: time the business event occurred, if the payload contains this field.
- Time of processing and business completion on the receiver side.

An event that occurred yesterday may be redelivered today with a valid new delivery timestamp, if the protocol allows. Do not substitute event age for signature age without understanding the contract.

The acceptance window should balance delivery latency, retries, and appropriate clock skew. For example, a window of a few minutes is only an implementation choice, not a universal standard.

In the illustrative code, both boundaries are inclusive: `signedAt` not older than `receivedAt - maxAge` and not later than `receivedAt + maxFutureSkew`. A system choosing a different rule must document it clearly so boundary tests are accurate.

A timestamp within the window still allows the same request to be replayed multiple times within that window. Separate durable deduplication is needed, alongside protecting business conditions at execution time.

## 8. Replay prevention with durable state

Replay prevention has two complementary layers:

1. A time window limits the age of the signing or delivery per contract.
2. Event records and business invariants prevent the same effect from occurring multiple times.

In the illustrative protocol, on retry the sender keeps `eventId` and body unchanged, while timestamp and signature may be regenerated. Key rotation can also change `keyId`. Therefore, deduplication keys must not rely solely on signature, timestamp, or signing key.

One option for this protocol is:

```text
event identity = (trustedIntegrationId, verifiedEventId)
delivery evidence = keyId + signedAt + receivedAt + bodyDigest
```

If a source has event identifiers unique only per account, the key must add the verified and properly bound source account. Do not assume all providers share the same uniqueness scope.

Things to avoid:

- Keeping the ID set only in the memory of a single instance.
- Writing the ID into the deduplication store before verification, allowing an unauthenticated party without the key to pre-claim the real event's ID.
- Marking completed before the business effect is committed.
- Treating the same ID with different content as a normal duplicate.
- Deleting trails early and assuming a valid signature grants permission to execute again.

In the illustrative protocol, the same event must have an immutable body, so the same ID with a different body must be handled as a conflict. For protocols allowing certain delivery fields to change, separate per-delivery byte evidence from a fingerprint of contractually immutable business fields. Do not arbitrarily omit amount, recipient, or target object fields from the comparison.

Beyond event-level deduplication, lock the business obligation. Two events with different IDs may still refer to the same transaction or both request recording a single payment. An inbox alone does not guarantee a ledger or order will not be updated twice.

## 9. Transactions, inbox, and HTTP responses

For synchronous processing in a single database, one can organize:

```text
1. Verify request and parse exact verified body.
2. Determine valid source, account, and object scope.
3. Begin transaction.
4. Create or lock inbox by verified event identity.
5. Check whether event content matches prior record.
6. If already completed intact, do not create a new effect.
7. Lock target objects and verify obligation, parameters, and state.
8. Apply effect, persist receipt, audit, and required outbox.
9. Mark event processed and commit.
10. Return success response per sender's contract.
```

The inbox needs a real unique constraint in the database. Two concurrent requests must not both see "not present yet" and both execute.

If the server crashes after commit but before returning a response, the sender may retry. The redelivery must read the receipt and avoid a second effect.

If an error occurs before commit, the record must not carry a completed status. Merely saving a "seen ID" row and ignoring all subsequent attempts can permanently drop unprocessed business work.

### 9.1. Receiving first and processing asynchronously

An endpoint may respond after durably storing the event along with the processing intent. When doing so, distinguish:

- **Accepted:** the system has taken responsibility to retain and continue processing.
- **Applied:** the business effect has completed according to conditions.

Do not return success merely for putting data into an in-memory queue. When using an intake store and outbox, persisting evidence alongside the internal dispatch intent must be consistent. Once intake is acknowledged, internal mechanisms must have appropriate retries, reconciliation, and escalation.

Internal consumers must know the event was verified at intake time via a trusted record or channel. A self-declared `verified=true` field in the payload is not evidence.

The signature window applies to intake time per contract. Do not automatically re-verify against the clock hours later and drop a validly received event just because it waited in a queue. Business conditions such as approval deadlines or object state must still be evaluated at the point of application.

### 9.2. Causing effects in external systems

A database transaction does not make an external HTTP call an atomic commit. Durable intent, a receiver-side idempotency key if available, outcome confirmation, and reconciliation when unknown are required.

A valid webhook does not exempt you from the "command sent but response lost" risk. Do not create a new business command with a new ID just because the previous call timed out.

## 10. Binding signatures to accounts and business objects

Suppose a verified webhook reports a successful payment. Before marking an order paid, the system still needs to verify:

- The verified source and environment match the integration configuration, such as sandbox versus production.
- The merchant account in the event matches the account configured for the tenant.
- The external transaction matches a previously created and stored payment attempt.
- The order belongs to the right tenant and matches the relationship to the payment.
- The amount, currency, and related components satisfy the business contract.
- The event type permits the state transition under consideration.
- No receipt already records the same effect or completed obligation.

Do not simply look up the order by `orderId` in the body and set `paid = true`. A metadata value previously entered by a customer can still appear inside a validly signed webhook.

For example, a customer was allowed to enter an arbitrary reference code when initiating payment. Having the provider sign that reference code only proves the notification content was protected under the protocol; it does not turn the reference code into proof that the customer owns the order bearing that code.

Therefore, cross-check against server-stored bindings: source, account, payment ID, tenant, order, and approved values. Number types and currency units must also follow the contract; do not compare an amount in minor units against an amount interpreted in major currency units.

If additional data is needed for confirmation, call only the source's API from trusted configuration using the proper integration identity. Do not fetch a URL specified by the payload itself and treat that response as evidence.

## 11. Valid signatures and business state machines

An event can be valid in origin yet arrive late or out of order. Signature validation does not resolve business ordering.

Example:

```text
PENDING -> PAID
PENDING -> PAYMENT_FAILED
PAID -> REFUNDED
```

This is only an illustrative model. A failure event from an old payment attempt must not downgrade an order already paid by another attempt back to unpaid.

Check the payment attempt ID, provider-guaranteed version or sequence if available, and current domain state. Do not rely solely on a payload timestamp to overwrite existing values.

An already-cancelled order can still receive a real payment capture notification that occurred earlier. Do not delete or deny the captured funds just to keep order state simple. It may be necessary to record the payment fact and create an exception-handling or refund obligation under separate policy.

State transitions affecting money, prices, or entitlements must preserve their invariants:

- Do not record a single capture twice.
- Do not refund beyond the permitted amount.
- Do not grant entitlements to an out-of-scope object.
- Do not turn a completion event into approval for another action.
- Do not rewrite history to hide an event that already produced an effect.

## 12. Key rotation and revocation

A rotation policy must distinguish the key used for new signatures from keys still permitted to verify valid deliveries.

An example sequence:

1. Generate a new key in a protected store and bind it to the right integration.
2. Update the receiver to recognize the new key per agreed policy.
3. Switch the sender to sign with the new key.
4. Keep the old key for verification during a bounded transition period.
5. Stop accepting the old key according to defined deadlines and conditions.
6. Monitor deliveries still using the old key and handle backlog.

Do not keep the old key indefinitely because some retries remain. Nor assume all old deliveries use the timestamp of when the event occurred; understand the source's re-signing rules.

Revocation due to suspected key compromise is a separate scenario. A valid HMAC under a compromised key no longer carries the same trust level. The system needs a policy to stop accepting the key, reconcile affected events, and restore trust.

Prior evidence must be preserved intact for investigation. If received events need re-evaluation, follow an explicit workflow rather than silently deleting the inbox and replaying everything.

Some protocols support multiple signatures in the same request during key rollover. When implementing such a protocol, parse the list strictly, bound the count, and accept only a valid signature belonging to an allowed algorithm, version, and key. The HMAC example in this lesson intentionally requires a single signature header; do not expand its syntax while bypassing controls.

## 13. Common implementation mistakes

### 13.1. Verifying after causing an effect

If the order is updated or entitlement granted before checking the signature, rejecting afterward does not undo the prior effect. Every effect-producing decision must depend on a successful verification result.

### 13.2. Trusting self-declared fields to choose authority

Fields like `verified`, `role`, `tenantId`, `isAdmin`, or `provider` in the body do not grant authority. Only the verified source and server-side data anchor the scope.

### 13.3. Allowing signature bypass in production

A flag like `skipSignature=true`, a debug header, or a fallback branch when a secret is missing can open the door to spoofing. Production receiving configuration must validate verification requirements before serving traffic.

Test and production data must be separated by configuration, keys, and object bindings. A message validly signed with a test key must not cause real effects.

### 13.4. Falling back to weaker mechanisms on verification failure

Do not fall back from a failed signature to "accept if IP matches" or "trust because it has an order ID". Supplementary controls should not become a bypass around required signatures.

If a source has an official fallback verification mechanism, it must be configured and implemented per its own explicit conditional contract.

### 13.5. Duplicate headers or inconsistent parsing

One layer reading the first header while another reads the last header can yield different interpretations. The adapter must enforce occurrence counts strictly per contract.

Similarly, JSON with duplicate keys or wrongly typed numbers can be interpreted differently across parsers. After verification, parse with strict rules, reject ambiguous content, and use the exact parsed object for business decisions.

### 13.6. Using signature or timestamp as the deduplication key

A re-signed event can have a new signature while representing the same obligation. Event keys and effect keys must rely on identifiers stable within the guaranteed scope.

## 14. Responses, logging, and error handling

External responses should follow the integration contract and be stable enough for the sender to decide on retries. Do not return secrets, recomputed signatures, or internal object details to an unverified request.

Error categories should be separated in internal observability:

| Category | Example | Handling direction |
| --- | --- | --- |
| Invalid format | Missing header, wrong signature length, oversized body | Reject before business logic |
| Unverifiable | Disallowed key, HMAC mismatch | Reject, store appropriate minimal evidence |
| Outside time window | Timestamp too old or too far in the future | Reject delivery per policy; provide reconciliation path if needed |
| Transient infrastructure error | Intake store could not write | Do not acknowledge durable receipt when not saved |
| Event conflict | Same ID but non-matching business content | Quarantine or escalate for investigation |
| Business mismatch | Wrong account, wrong amount, disallowed state | Do not apply effect; record and handle per domain |

Do not log full authentication headers, secrets, or sensitive payloads just for debugging errors. Logs can use trusted integration identifiers, event identifiers with clear provenance, reason codes, reception timestamps, and appropriate content digests.

For unverified requests, any self-declared IDs must have bounded length and be treated as untrusted input. Do not let them forge log lines or create unbounded monitoring label cardinality.

Returning "received" does not mean "successfully applied". Internal states must reflect this so operations do not close an incident merely because the endpoint returned a success response.

## 15. End-to-end scenario: payment confirmation

Suppose the server created payment attempt `payment-842` for order `order-551` of `tenant-17`, with amount and currency stored beforehand.

1. The endpoint receives the bounded body and preserves bytes per contract. Required headers are checked for no duplicates and valid format.
2. Endpoint configuration determines the integration and allowed key set. `keyId` only selects a key within that set.
3. The verifier computes HMAC over the defined prefix and body, compares bytes, and then checks the timestamp.
4. The system parses the exact verified body, checks the schema, and maps the source account to `tenant-17`.
5. Inside a transaction, the system fetches or creates the inbox entry by event, cross-checks content, and locks the payment and related order.
6. It verifies the transaction ID, amount, currency, state, and obligation lock before recording the captured funds.
7. The outcome, audit, internal outbox event, and inbox state are committed per the chosen model.
8. The server loses connection before responding. The sender retries the same event with a new timestamp and signature. The system verifies the new delivery, recognizes the obligation is already processed, and does not credit funds again.
9. If an event with a different ID refers to the same capture, business constraints continue to prevent duplicate posting.
10. If an event has a valid signature but a mismatched amount, the system does not alter the order price to make it match. It preserves evidence and routes to exception handling or reconciliation.

Someone without the key cannot simply alter `orderId` while keeping the signature. Yet a valid signature also does not allow skipping checks on stored order, tenant, and payment relationships.

## 16. Testing signatures and abuse scenarios

Tests should have test vectors independent of the verification function. If test signature generation and verification share the same buggy canonicalization, both can be wrong while tests still pass.

For the illustrative protocol, fix the body as raw bytes, headers, test key, and expected outcome. These fixtures are solely for testing; never use production secrets.

| Scenario | Outcome to prove |
| --- | --- |
| Valid request with original bytes | Verification succeeds; proceeds to business checks |
| One byte modified in body | Fails verification |
| Whitespace or field order changed after signing raw body | Old signature fails verification |
| Body containing Unicode or trailing newline | Uses exact fixture bytes without auto-normalization |
| Missing header or forbidden duplicate header values | Rejected before causing effects |
| Wrong signature length, prefix, or encoding | Controlled rejection |
| Changed timestamp, event ID, or key ID with unchanged signature | Cannot pass verification per formula |
| Key from another integration used | Out-of-scope key cannot be selected |
| Timestamp exactly at both window boundaries | Result matches published boundary inclusivity rules |
| Timestamp too old or too far in the future | Rejected per policy |
| Verbatim replay within the window | Does not create a second effect |
| Retry of same event with new timestamp or key | Deduplication still relies on event identity and obligation |
| Two requests for same event arriving concurrently | One effect, consistent inbox and receipt |
| Same ID with different immutable content | Conflict handled instead of silent overwrite |
| Two different IDs for the same capture | No duplicate funds posted |
| Valid signature with wrong account, tenant, amount, or currency | No invariant-violating state transition |
| Late or out-of-order event | Handled per state and transaction relationships |
| Crash after commit but before response | Retry does not re-execute the effect |
| Inbox, audit, or outbox write failure in transaction | Uncommitted effect is not marked completed |
| Old key inside and outside permitted verification window | Behavior follows rotation policy |
| Key revoked due to suspected compromise | No longer accepted merely because HMAC computes correctly |
| Test key used to send events to production objects | Does not produce real effects |
| Internal consumer processes late after valid intake | Uses trusted intake evidence and checks current business state |

There is no need to write flaky runtime timing tests to prove constant-time comparison behavior. Choose appropriate cryptographic APIs, enforce lengths, and avoid early-return comparison loops.

For transactions and concurrent requests, control ordering via synchronization barriers or suitable test hooks. For timestamps, use a controllable `Clock` to test precisely before, at, and after boundaries.

## 17. Decisions needed before implementation

A sufficiently concrete webhook verification design must answer:

1. Which bytes and fields does the signing protocol cover, under which algorithm and version?
2. How does the body pass through proxies and middleware before verification?
3. Who manages keys, which endpoint may select which keys, and when does a key lose verification eligibility?
4. Is the timestamp protected, what does it mean, and what is the acceptance window?
5. What is the uniqueness scope of the event identifier, and what is the business obligation identifier?
6. Does a success response confirm acceptance or application, and what evidence is durable at that moment?
7. Which tenants, accounts, and transactions is the verified source permitted to affect?
8. What amount, currency, approval, and state checks must hold before causing an effect?
9. What mechanisms protect retries, concurrency, and out-of-order events?
10. When conflicts, key compromises, or ambiguous business outcomes occur, what are the reconciliation and escalation paths?

Signature validation establishes a trust basis for received data under a specific contract. To protect business logic, that result must be paired with source scoping, object validation, state machines, and deduplication at the point where effects are applied.
