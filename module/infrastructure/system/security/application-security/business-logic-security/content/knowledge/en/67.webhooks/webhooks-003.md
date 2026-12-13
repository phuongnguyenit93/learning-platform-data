# Webhook event freshness — Controlling the freshness of webhook events

## 1. A valid webhook is not necessarily still eligible to cause an effect

Webhooks typically report that a payment has been recorded, a refund has completed, or access permissions have changed. The receiver needs to know whether the sender is legitimate, whether the content was tampered with, and whether the message is still permitted to affect the current state.

A request with a valid signature can be:

- A fresh delivery of a newly occurred event.
- A legitimate retry of an event that happened long ago.
- A copy of a request replayed within the valid window.
- A historical fact never previously recorded by the system.
- An event that was once valid but is no longer sufficient to authorize a new action.

**Webhook event freshness** is how the timing and usage conditions of a webhook are evaluated so that stale data or replayed requests are not turned into unauthorized new business effects.

In business logic security, three layers must be protected simultaneously:

1. **Delivery authentication:** the request is signed by an authorized source and received within the accepted time window.
2. **Event identification:** whether the event has already been received or applied previously.
3. **Business decision:** what changes the fact in the event allows in the current state.

Do not use a single timestamp comparison to replace all three layers.

### End-to-end scenario

An e-commerce platform receives webhooks from a payment gateway. An order may already have been cancelled before the `PaymentCaptured` webhook arrives.

Example rules:

- Webhooks must be authenticated using trusted endpoint configuration.
- Timestamps used to bound replay must be inside data protected by the signature.
- The same event must not credit funds or open fulfillment tasks multiple times.
- Late-arriving payments still need to be recorded and reconciled.
- Having captured funds does not automatically allow reopening a cancelled order.
- Whether to fulfill or refund after reconciliation is a separate conditional business decision.

Time values in this lesson are design examples, not universal defaults across webhook providers.

## 2. Separating timestamps before checking freshness

### 2.1. Timestamps with different meanings

| Timestamp | Meaning | Provided by whom? | Can it be used directly against replay? |
| --- | --- | --- | --- |
| `occurredAt` | When the business fact happened | Source system | Insufficient; an event can be validly redelivered much later |
| `signedAt` | When the delivery was signed | Sender per signature contract | Possible, if actually signed and carrying appropriate semantics |
| `receivedAt` | When the receiver observed the request | Receiver infrastructure | A comparison baseline; does not authenticate source by itself |
| `verifiedAt` | When the receiver completed verification | Receiver | Verification evidence; does not replace intake time |
| `processedAt` | When the worker applied the result | Receiver | Serves processing lag tracking and business condition checks |
| `validUntil` | Expiry of an authorization or command | Business-authoritative source | Meaningful only if authenticated and matching message type |

Field names are examples. Different providers may use the same timestamp field name with different semantics; rely on the actual protocol contract, not inferences from names.

### 2.2. A new delivery can carry an old event

Suppose:

~~~text
10:00  Payment is recorded at the source.
10:01  Source attempts to send webhook but fails to reach the app.
10:30  Source retries and signs a new delivery.
10:30  Application receives the webhook.
~~~

If the signature timestamp represents the 10:30 delivery, the request can be fresh enough even though `occurredAt` is 10:00.

If a provider retains the old signature and timestamp across retries, applying a short window yields a different result. Do not assume all sources re-sign every attempt; policy must fit protocol capabilities.

### 2.3. Freshness at intake differs from freshness at processing

A webhook arriving on time may sit in an internal queue for minutes or hours. The worker should not re-check the original signature against the current clock and reject a validly received request as a replay.

Instead, store verified evidence at ingress: intake time, check result, key version, content digest, and source identity. The worker relies on the protected intake record while checking business conditions at the time the effect is applied.

Processing latency still needs monitoring. Verification at ingress is not permission to ignore a command's expiration or the object's current state.

## 3. Time window for signed deliveries

### 3.1. The timestamp must be in protected data

If the signature covers only the body while the timestamp sits in an unsigned header, someone holding a copy of the request can replace the header with the current time. The freshness check then fails to protect the request from replay.

The timestamp may live in the body or header, but it must be bound to the message per the source's authentication mechanism. Event ID, source account, and endpoint context must also be properly linked to prevent out-of-scope reuse of a valid request.

Do not redesign the signing string for a service that already specifies a protocol. When implementing, use the source's authentication contract and supported libraries.

### 3.2. Comparing against past and future limits

An illustrative policy:

~~~text
age = receivedAt - signedAt

Accepted in time when:
    -futureSkew <= age <= maxDeliveryAge
~~~

Where:

- `maxDeliveryAge`: maximum accepted age of a delivery.
- `futureSkew`: tolerated future clock skew.
- `receivedAt`: timestamp recorded by the receiver at the defined ingress boundary.
- `signedAt`: timestamp verified per the signature contract.

Example `maxDeliveryAge = 300 seconds`, `futureSkew = 30 seconds`:

| Delivery age | Example timing result | Meaning |
| --- | --- | --- |
| 20 seconds | Within window | Still requires deduplication and business checks |
| 300 seconds | Within window, if inclusive boundaries chosen | Boundary handling must be consistent |
| 301 seconds | Outside window | Does not enter the normal new-application flow directly |
| -10 seconds | Within future tolerance | May be due to bounded clock skew |
| -31 seconds | Outside tolerance | Must be handled as a time or protocol error |

Do not use only a "timestamp not too old" check while forgetting the future limit. A request bearing a timestamp far in the future must not remain valid arbitrarily long.

### 3.3. Checking format and units

The server must unambiguously determine whether seconds, milliseconds, or another time format is used by the protocol; check type, value range, overflow potential, and precision.

Do not guess multiple units and pick whichever interpretation makes the request pass. Do not accept arbitrary floating-point timestamps or conflicting multi-value inputs if disallowed by the contract.

Duplicate headers, missing signatures, and unsupported protocol versions must follow deterministic rules. Unverified timestamps are raw input data, not trusted evidence.

### 3.4. Choosing the window according to system characteristics

An overly wide window enables prolonged replay. An overly narrow window can drop legitimate deliveries due to network latency, proxies, signing mechanisms, or clock drift.

Consider latency from signing to ingress, the source's retry policy, clock synchronization health, and transit time through intermediaries. Measure post-intake queue latency separately; do not use it as a reason to automatically widen the signature window.

Do not blindly increase global tolerance whenever rejections rise. First identify which clock drifted, what retry mechanism is active, and which source is affected.

## 4. Business invariants to maintain

### 4.1. Newly applied requests must carry verified evidence

~~~text
WebhookApplied
    => TrustedEndpointBinding
       AND VerifiedMessageIntegrity
       AND AcceptedDeliveryTimePolicy
       AND DurableIntakeRecord
       AND AuthorizedBusinessTransition
~~~

This rule applies to the direct intake path with freshness checks enabled. An event requiring recovery outside the window can be processed via a separate reconciliation flow with proper evidence and authorization; do not mark it as if it had passed the original window.

### 4.2. Being within the window does not mean appearing only once

A valid request can be replayed many times within 300 seconds. Signature and timestamp remain valid, yet the effect must not multiply.

Event-level deduplication locks and effect-level business locks are required. Freshness only bounds one class of replay over time.

### 4.3. Do not pick an authorized tenant from unverified data

An endpoint has configuration mapping it to an authorized source, account, and tenant scope. A non-secret endpoint identifier may be used to look up a candidate configuration, but processing authority must be verified afterward.

Do not read `tenantId` or `merchantAccount` from the body and automatically select the corresponding tenant, signing key, or payment account without checking trusted bindings.

### 4.4. Late-arriving facts must not manufacture current authority

`PaymentCaptured` may need to be posted to the ledger even if the order was cancelled. It does not automatically allow transitioning the order to shipped.

Transaction value, currency, source account, payee, and relationship to the order must be verified. When additional verification is needed, use authorized source APIs and configuration.

### 4.5. Do not forge timestamps to make an event look fresh

Retries or reconciliation must not overwrite `occurredAt` with the current time. Keep event occurrence time, intake time, and recovery time separate so the audit reflects the real timeline.

## 5. Webhook verification and intake flow

### 5.1. Control ordering at ingress

A flow may be structured as follows:

~~~text
Receive request and record receivedAt at trust boundary
    → Enforce input size and format limits
    → Look up server-managed endpoint configuration
    → Verify signature per exact protocol
    → Check verified signedAt
    → Parse and validate event schema
    → Cross-check account, environment, and scope
    → Persist intake + deduplication + outbox
    → Return intake result per HTTP contract
~~~

Do not perform monetary effects or arbitrary requests to a URL inside the payload prior to authentication.

Preserve the exact bytes required by the protocol when checking the signature. Parsing and re-serializing JSON can alter whitespace, field order, or data representation. Body transformations, decoding, and headers through proxies must also conform to the verification contract.

If compression, signature versioning, or special encodings exist, handle them per the explicit protocol—do not try multiple ways until one matches.

### 5.2. Pseudocode for the intake boundary

The following is Java-style pseudocode. Helpers represent control responsibilities, not a specific provider's API.

~~~java
IntakeReceipt receiveWebhook(HttpRequest request) {
    EndpointConfig endpoint = endpointRegistry.resolve(request.endpointId());

    byte[] rawBody = request.readBodyWithin(
        endpoint.maxBodyBytes(), endpoint.bodyReadTimeout()
    );
    Instant receivedAt = ingress.trustedCompletedRequestAt(request);

    VerifiedDelivery delivery = providerVerifier.verify(
        endpoint, request.headers(), rawBody
    );
    freshness.requireAccepted(
        delivery.signedAt(),
        receivedAt,
        endpoint.maxDeliveryAge(),
        endpoint.futureSkew()
    );

    VerifiedEvent event = eventDecoder.decodeAndValidate(delivery, rawBody);
    bindings.requireExpectedSourceAccountAndEnvironment(endpoint, event);

    return transaction.execute(() -> {
        // Lock by source business event, not by delivery attempt.
        InboxResult result = webhookInbox.receiveOrLoad(
            endpoint.consumerPurpose(),
            event.providerId(),
            event.providerAccountId(),
            event.eventId(),
            event.immutableContentFingerprint()
        );

        result.requireConsistentEventIdentity();

        webhookDeliveries.record(
            result.eventRecordId(),
            receivedAt,
            delivery.signedAt(),
            delivery.keyVersion(),
            delivery.rawBodyDigest()
        );

        if (result.isNewEvent()) {
            webhookInbox.storeVerifiedEventAndProof(
                result, event, delivery, receivedAt
            );
            outbox.append(WebhookAccepted.from(result.eventRecordId()));
        }

        return IntakeReceipt.durablyReceived(result.eventRecordId());
    });
}
~~~

`trustedCompletedRequestAt` must not blindly read an externally supplied header. If a gateway-stamped timestamp is used, establish a clear trust boundary, strip spoofable external values, and protect the internal channel.

The verify function must use authorized configuration and keys, verify integrity per protocol, and forbid the request from choosing a weaker algorithm. If authentication values must be compared, use an appropriate library comparison mechanism rather than writing a leaky custom loop.

The transaction must protect the unique constraint, inbox state, and outbox. If two requests for the same event arrive concurrently, two jobs producing the same effect must not be created. Only one branch may create a new intake event.

### 5.3. HTTP responses reflect intake

An acceptance response should generally be returned after the event and processing responsibility have been durably saved. Do not return success merely because data was placed in process memory.

The source receiving a success response does not mean the order is paid across all systems or all post-processing is finished. It may mean only that the receiver has accepted responsibility.

Response codes and retry behavior must follow the source's contract. Do not impose the same error codes or retry rules on every provider.

For requests failing freshness, do not pass them into the application flow as an accepted event. If policy permits saving for reconciliation or acknowledging quarantine to avoid pointless retries, that responsibility must be durably persisted and clearly distinguished from successful business processing.

### 5.4. Verification failures must not leak data

Do not return transaction details or order status merely because a request mentions a valid event ID. Requests missing or failing authentication must not use the deduplication branch to probe which events already exist.

External error details should suffice for the integration contract. Key details, tenants, and sensitive data for investigation belong in role-restricted logs.

## 6. Freshness, replay prevention, and idempotency complement each other

### 6.1. Distinguishing event ID and delivery ID

An event may be sent multiple times:

~~~text
eventId = evt_capture_781
    delivery A: signedAt 10:00, attempt 1
    delivery B: signedAt 10:05, attempt 2
    delivery C: signedAt 10:30, attempt 3
~~~

If the source re-signs each delivery, all three may be valid in time upon arrival. However, they still represent the same event.

A deduplication key can be:

~~~text
(consumerPurpose, providerId, providerAccountId, eventId)
~~~

`consumerPurpose` is server-determined if multiple consumers have distinct processing obligations. Do not take an arbitrary value from the request to create a new deduplication namespace.

Delivery ID assists with tracing deliveries and replays of the same request. It does not replace the event ID or effect lock.

### 6.2. One fact can appear in multiple events

A source may emit different events relating to the same capture, or a replay tool may use its own identifiers. Event-level deduplication is insufficient to prove only one ledger posting occurs.

A business lock for the effect is needed, for example:

~~~text
UNIQUE(tenantId, providerAccountId, captureId, postingType)
~~~

If a payment has multiple valid captures, the key must distinguish each capture properly. Do not use an overly broad key that drops legitimate captures.

Ledger postings, status updates, and effect records in the same database require an appropriate transaction. Effects outside the database need idempotency or reconciliation at that boundary.

### 6.3. Same event ID with different content

Consistency must be checked per the source contract. If the same event ID suddenly changes amount, account, or target transaction, do not use "last writer wins" to overwrite the old event.

Quarantine and querying the authoritative source may be needed to determine whether it is a bug, a supported representation change, or signs of tampering.

Raw body digests provide per-request evidence. An event content fingerprint may need to exclude contractually variable delivery metadata and normalize business fields. Do not assume raw bodies are identical across all retries, nor arbitrarily strip fields that alter meaning.

### 6.4. Deduplication retention does not equal the signature window

A 5-minute signature window does not mean event IDs can be deleted after 5 minutes. The source may retry that event the next day with a new delivery, or an administrator may request a replay.

Retention duration must account for redelivery capability, reconciliation history, and business lifecycle. Financial effect evidence usually retains protective value longer than a single HTTP delivery.

If the inbox is pruned, retain another layer of evidence sufficient to block duplicate effects. Do not rely solely on a short-TTL cache.

## 7. Asynchronous processing without breaking freshness

### 7.1. Intake evidence stored with the event

The intake record should preserve appropriate information:

~~~text
verified source and account
endpoint identifier and consumer purpose
eventId, event type, schema version
occurredAt per event
receivedAt, signedAt, verifiedAt
verification outcome and applied time policy
key version and request digest
required payload or protected durable reference
~~~

Do not store signing secrets or access tokens to prove verification occurred. Write access to intake evidence must be protected; if any worker can arbitrarily set `verified=true`, the ingress boundary loses meaning.

Internal channels or queues must protect origin and integrity. Workers can read the stored record by ID rather than trusting a verification flag carried by an arbitrary message.

### 7.2. Intake state differs from application state

A simple model:

~~~text
RECEIVED_VERIFIED → PENDING_PROCESSING → APPLIED
                           |
                           ├── WAITING_RECONCILIATION
                           ├── BUSINESS_REJECTED
                           └── NEEDS_INTERVENTION
~~~

`BUSINESS_REJECTED` here may mean the webhook cannot be used to perform a requested state transition, not a denial of the financial fact at the source. The obligation to record that fact must be preserved or routed to the right workflow.

For example, a cancelled order does not open fulfillment, yet the captured funds still need recording for reconciliation or follow-up.

### 7.3. Workers check current conditions

When processing, the worker must read the object in the right tenant and verify:

- Whether the source transaction belongs to the configured account and right environment.
- Whether amount, currency, and order link satisfy the rules.
- Whether the fact is already recorded or the effect already completed.
- Which transitions the current state permits.
- Whether reversals, cancellations, or adjustments require reconciliation.
- If creating a new action, whether that action's authorization and validity window still hold.

Checking and updating in the same database must have a transaction boundary or version condition to prevent races. Do not check that an order is uncancelled and then invoke a separate operation that ignores the order just getting cancelled.

### 7.4. Post-intake timeouts do not create new intent

If a worker crashes after writing a ledger posting but before marking completion, retries must use the same effect key. If calling an external system with an unknown outcome, continue reconciliation or safe retry per contract—do not generate a new effect key.

A fresh webhook must not become an excuse to skip idempotency in post-processing steps.

## 8. Late-arriving events and the reconciliation path

### 8.1. Requests outside the window do not mean fake events

A request with a valid signature outside the window can result from replay, clock skew, or a retry strategy that keeps the original signature. Age alone cannot prove the fact in the event never happened.

The direct intake flow may reject direct application while recording appropriate evidence and creating a bounded reconciliation request. This flow needs its own permissions, resource controls, and observability.

### 8.2. Querying via trusted source configuration

When reconciling, use the server-configured API endpoint, account, and credentials. Use the transaction identifier only after checking scope.

Do not fetch arbitrary URLs inside the webhook. A field named `resourceUrl` or `verificationUrl` does not prove that destination is permitted, and can leak data or cause unintended network access.

Rate-limit and deduplicate duplicate reconciliation requests. Unauthenticated requests must not trigger unlimited privileged calls to the payment gateway.

### 8.3. Cancelled order with captured payment

A proper processing outcome may be:

1. Verify the actual capture belongs to the expected transaction and account.
2. Record the financial fact using the appropriate deduplication key.
3. Keep the order in cancelled state if reopening conditions are not met.
4. Create an obligation to handle captured funds per policy, such as awaiting staff decision or controlled refund.
5. Store evidence of latency, current state, and decision.

Do not auto-refund merely because the webhook arrived late if business rules require other checks. Do not auto-ship merely because the webhook reported successful capture.

### 8.4. Do not use event timestamps to drop unfavorable facts

A dispute, chargeback, or adjustment event may arrive long afterward. Establishing a blanket rule "drop every event older than a few minutes" can cause the system to miss critical financial obligations.

Classify by event type and semantics. The delivery verification window, a command acceptance window, and a historical fact's lifecycle are three separate policies.

## 9. Clocks, keys, and protocol limits

### 9.1. Recording reception time at a clear boundary

`receivedAt` should represent when the request was completely received at the chosen trust boundary. Do not take connection-open time and let a sender trickle an incomplete body indefinitely.

Enforce request read timeouts, size limits, and ingress resource protection. If a gateway stamps the timestamp, know when the gateway stamps it, what data has finished arriving, and how the internal link to the application is protected.

Timestamps from forwarding headers must not be trusted merely because the header name sounds like system data. Client-injected values must be stripped or never used as evidence.

### 9.2. When clocks are unhealthy

Receiver clock drift can make valid requests look too old or in the future. Monitor time offset and clock sync health on nodes participating in decisions.

When a node is unreliable on time, handle per defined policy: route to healthy ingress, quarantine while preserving responsibility, or restrict direct intake. Do not silently disable freshness checks for all requests.

For validly accepted data, preserve existing evidence. A subsequent clock adjustment should not rewrite old timestamps to make them fit the new clock.

### 9.3. Key rotation with a controlled overlap window

Verification keys must be managed per endpoint, source, and environment. If key IDs are supported, use them only to select from the server-permitted key set; do not load keys from an arbitrary URL supplied by the request.

During rotation, define clear policy on old keys, overlap periods, cutoff times, and retry handling. Do not brute-force every key of every tenant to find a matching signature.

Compromised or incident-revoked keys require incident response workflows. A fresh timestamp does not make a signature from a compromised key trustworthy. Someone holding the key can forge both fresh timestamps and new payloads.

Freshness helps bound request replay; it does not replace secret protection and signer authorization.

### 9.4. If the protocol lacks a signed timestamp

You cannot tack on an unsigned timestamp header and claim cryptographic delivery freshness.

Available measures include source authentication per supported mechanism, event and business-key deduplication, state machine checks, querying authoritative sources, and restricting direct effects. Describe the assurance boundaries accurately.

If the sender signs only the event occurrence time, bounding that field's age is an event-age policy, not automatically a delivery-age policy. It can reject legitimate historical retries and requires an appropriate recovery path.

## 10. If your system is the webhook publisher

When designing webhooks yourself, separate the immutable event from each delivery's envelope:

~~~text
Event:
    eventId, occurredAt, eventType, resource reference, event data

Delivery:
    deliveryId, signedAt, endpoint binding, protocol version, signature
~~~

A retry can create a new delivery per protocol while keeping the event ID and occurrence time intact. This lets the receiver verify the delivery is fresh while still recognizing the same event.

Fields affecting authentication, timing, and context must be protected by protocol design. Clearly define the signed bytes, time representation, key scope, rotation process, and behavior when the same event is replayed.

Do not change the event ID on every retry just so the receiver won't treat it as a duplicate. Do not change `occurredAt` to the resend time.

If there is an administrative redelivery button, record who requested it, the original event, the new delivery, and the result. Replay permission does not implicitly grant permission to create a new business transaction or event.

The sender must also distinguish "receiver acknowledged HTTP" from "receiver business work completed". Do not use a successful delivery response as evidence in place of required business confirmation workflows.

## 11. Testing freshness and logic abuse scenarios

Tests need control over receiver clock, signature timestamp, event age, delivery order, and worker processing time.

| Scenario | How to trigger | Outcome to prove |
| --- | --- | --- |
| Tamper signed timestamp | Keep body, change time in protected part | Authentication fails, not applied |
| Unsigned time header | Alter a client-supplied header | Not used as freshness evidence |
| Too old | Valid signature but signedAt outside window | Does not enter new-application flow; handled for recovery per policy |
| Too far in future | signedAt exceeds future skew | Cannot extend validity arbitrarily |
| Exact boundary | Test right at and on both sides of max age and future skew | Consistent comparison per units and boundary inclusivity rule |
| Wrong unit or overflow | Send milliseconds where seconds expected, huge numbers | Format rejected, not guessed to pass |
| Replay within window | Send same request multiple times | One event and one business effect |
| Retry with new signature | Keep event ID, change delivery and valid signedAt | Recognized as same event, no duplicate effect |
| New event for same fact | Different event ID but same capture ID | Business lock prevents duplicate ledger posting |
| Old event, new delivery | Old occurredAt with new protocol-valid signedAt | Classified accurately; fact not dropped merely due to event age |
| Same event ID, different amount | Emit conflicting payload from valid source | No silent overwrite; reconciled or quarantined |
| Slow queue | Received on time, worker processes long afterward | Uses intake evidence; checks current business rules separately |
| Crash after commit before response | Event saved but source never gets HTTP response | Retry creates no new intake or effect |
| Crash after ledger posting | Worker has not recorded completion state | Transaction and effect key prevent double-crediting |
| Mutated body | Parse then re-serialize or alter bytes before verify | Verified against exact raw input required by protocol |
| Slow body read | Open request early and trickle body slowly | Timeouts and full-receipt timestamp apply; connection does not hold validity |
| Spoofed gateway timestamp | Client injects internal timestamp header | Value untrusted outside permitted boundary |
| Cross-tenant or cross-account | Payload or config targets another account | Binding prevents out-of-scope application |
| Environment mismatch | Test event hits production business endpoint | Creates no real effect if binding mismatches |
| Order cancelled before processing | PaymentCaptured arrives after cancellation | Funds recorded or reconciled; fulfillment not auto-opened |
| Late adjustment event | Dispute or reversal delivered long after original event | Obligation not dropped by a command TTL |
| Old key during transition | Signed with keys across rotation policy milestones | Accepted or rejected within right scope; no arbitrary key scanning |
| Revoked key | Fresh timestamp but key no longer permitted | Not trusted solely due to freshness |
| Single node clock skew | Give one node wrong time check | Detected and handled per policy; window not widened indefinitely |
| Failing requests trigger reconciliation | Send many fake event IDs or URLs | No unbounded privileged calls or arbitrary URL fetches |
| Early inbox cleanup | Retry after cache or inbox pruned | Effect-level evidence still prevents duplication |

For time windows, use a controllable clock in tests instead of waiting real minutes. Test both delayed valid requests and active replays.

For unique constraints, transactions, and concurrency, use the system's real database. For external sources, test environments or simulators must reproduce retries retaining old signatures, re-signed deliveries, and timeouts after a fact has occurred.

Verify ledger posting counts, effect records, order states, and reconciliation obligations—not just HTTP responses. A request properly rejected at ingress may still warrant monitoring as an integration incident signal.

## 12. Observing three distinct latencies

### 12.1. Delivery age

~~~text
deliveryAge = receivedAt - signedAt
~~~

This metric applies only to timestamps with appropriate verified semantics. Abnormal increases may reflect network latency, retry behavior, or clock drift.

### 12.2. Event age at intake

~~~text
eventAgeAtIntake = receivedAt - occurredAt
~~~

High age may reflect backlog or legitimate historical redelivery. Do not automatically use the same threshold as delivery age to drop all events.

Also note the reliability and synchronization of time sources before interpreting the value as an exact measurement.

### 12.3. Internal processing lag

~~~text
processingLag = processedAt - receivedAt
~~~

This metric reflects post-intake processing capacity. Adding workers or clearing backlogs can reduce it; widening the signature window will not solve that bottleneck.

Also monitor:

- Rates of signature, too-old, too-future, and schema errors.
- Duplicate deliveries, duplicate events, and content conflicts.
- Events awaiting reconciliation, oldest pending age, and recovery outcomes.
- Effects blocked due to current state or version.
- Account, environment, and tenant mapping errors.
- Key rotation history and requests using disallowed keys.
- Discrepancies between the ledger, order state, and source data.

Logs should link endpoint, source, account, event ID, delivery ID if present, and transaction ID. Do not put signing secrets, API credentials, or full sensitive payment details into logs.

## 13. Recovery and complete example

### 13.1. When many webhooks are treated as stale

A remediation workflow may be:

1. Identify endpoint, source, and error type: signature, timestamp, clock, or latency.
2. Check whether the signed timestamp actually represents the delivery attempt.
3. Cross-check `receivedAt` at the trust boundary and node clock health.
4. Determine which events were received, created effects, or are pending.
5. Request redelivery per source capabilities or query reconciliation via trusted configuration.
6. Preserve event ID, business keys, and source history; do not create new transactions to make data appear fresh.
7. Track until all open obligations are resolved according to authorization.

If window configuration must be changed, base it on identified root cause and scope. Do not disable signature or time checks system-wide just to "let data through".

### 13.2. A capture event arriving after order cancellation

Suppose the source supports re-signing per delivery:

~~~text
10:00  PaymentCaptured occurs at the payment gateway.
10:10  Order is cancelled in the application.
10:30  Source signs retry for the same event and sends webhook.
10:30  Ingress completes intake, validates signature and time window.
10:31  A copy of the request is replayed.
11:00  Worker finally processes due to backlog.
~~~

Correct outcomes:

- The 10:30 delivery can be valid for freshness, even though the event is 30 minutes old.
- The duplicate request at 10:31 creates no additional event to apply or new ledger entry.
- The worker at 11:00 uses the 10:30 intake evidence, neither pretending the request just arrived nor dropping it just because the original signature is now old.
- Captured funds are verified and recorded against the exact transaction, account, currency, and effect lock.
- The order remains governed by the current state machine; fulfillment is not automatically reopened.
- The obligation to handle funds on a cancelled order is routed to an appropriately authorized workflow.

A replayed request outside the window must create no additional effect. If an unrecorded fact needs recovery, the system goes through an evidence-backed reconciliation path rather than altering timestamps.

Freshness protects the temporal validity of a delivery. Idempotency protects against repeated delivery and processing. The state machine, object-level permissions, and transactions determine what an event is allowed to change in the current business state.
