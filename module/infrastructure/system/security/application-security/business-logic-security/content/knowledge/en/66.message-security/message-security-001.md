# Message producer trust

## 1. Why must we determine which producer is allowed to emit a message?

In an asynchronous system, a consumer often receives a message and then mutates data: confirming payment, reserving inventory, granting permissions, awarding points, or sending reports. **Message producer trust** is how we determine whether an emitting source is trusted to assert that type of information or request, within the right business scope.

If a consumer receives a `payment.capture_confirmed` message and transitions an order to paid, anyone who can emit this message can directly trigger fulfillment. A publish authorization flaw can therefore become a vulnerability that allows receiving goods without paying.

A message cannot be concluded to be trustworthy merely because:

- It has JSON that conforms to the schema.
- It is in a topic named `internal.payments`.
- It contains `producer: payment-service`.
- It traverses an internal network or an encrypted connection.
- It has a valid signature from a key whose permissions the system has not properly verified.
- The producer is authenticated, yet is sending an event type outside its area of responsibility.

Producer trust is a scoped decision. You need to know **which source is authorized to assert what, for which tenant and resource, based on what evidence**.

## 2. Distinguishing source authentication, publish authorization, and business correctness

| Verification layer | Question | Example |
| --- | --- | --- |
| Source authentication | Who actually sent or signed this? | A connection from the payment workload or a self-declared client name? |
| Publish authorization | Is that source allowed to emit this message type on this path? | Is the reporting service forbidden from emitting payment events? |
| Scope | For which tenant, environment, and resource domain is the source allowed to emit? | Test keys must not cause production effects |
| Integrity | Is the content being processed identical to the protected content? | Amount, currency, and order ID were not tampered with in transit |
| Business authority and evidence | Does the content have sufficient basis to cause an effect? | Does the capture belong to the right order, the right receiving account, and the full amount? |
| Freshness and deduplication | Are stale messages or duplicates reprocessed? | A single capture must not be used to pay for two orders |

Authenticating a producer does not prove that every field of the message is correct. A producer may have a bug, misinterpret external data, be over-privileged, or be compromised.

The consumer must still enforce invariants at its own boundary. That does not necessarily mean calling the producer synchronously for every message; event contracts, reference data, and durable constraints can be used as appropriate. However, "authenticated source" must never become "skip all business checks."

### 2.1. Commands and events have different bases of authority

| Type | Meaning | Critical checks |
| --- | --- | --- |
| Command | Requests a component to perform an action | Who is allowed to request it, on which object, under what state and limits? |
| Event | Asserts that an event has occurred in a business domain | Who has authority to confirm the event, with what evidence and version? |

`refund.requested` does not prove that money has been refunded. `payment.authorized` does not automatically mean funds have been captured. A message name must not be used to skip business steps that its semantics do not cover.

If the system uses the `payment.capture_confirmed` event, it must define this as a capture confirmation under a specific payment contract. Do not interpret it as a guarantee that there will never be a dispute, refund, or later adjustment.

## 3. Tracing the provenance chain instead of trusting a producer field

A flow may involve multiple components:

~~~mermaid
flowchart LR
    U[User] --> API[Payment API]
    P[External payment system] --> API
    API --> DB[(Payment data and outbox)]
    DB --> R[Outbox relay]
    R --> B[Broker]
    B --> C[Order consumer]
    C --> O[(Orders, inbox, and audit)]
~~~

Identities to distinguish:

- **Initiating actor:** the person or process that originally initiated the operation.
- **Business issuer:** the domain with authority to assert the event, such as the payment service.
- **Transport publisher:** the component that actually connects and publishes to the broker, which may be a relay.
- **Execution principal:** the technical identity of the consumer executing the change.

In the example, the customer initiates the payment but has no authority to self-confirm capture. The relay transports the event but is not inherently the authority that decides whether the payment is valid.

### 3.1. A self-declared field is not a verified identity

The following message does not prove that it came from the payment service:

~~~json
{
  "producer": "payment-service",
  "event_type": "payment.capture_confirmed",
  "tenant_id": "tenant-a",
  "payload": {
    "order_id": "order-781",
    "amount_minor": 250000,
    "currency": "VND"
  }
}
~~~

A client with broad publish permissions could craft this entire JSON payload itself.

Trustworthy provenance must come from a verifiable mechanism, for example:

- A connection identity authenticated by the broker, combined with strict ACLs on the publish path.
- Metadata provided and protected by trusted infrastructure, separated from headers sent by the client.
- A signature/MAC verified with a key pre-configured for the right issuer, purpose, and scope.
- A restricted relay or connector path whose input data source is protected.

Do not assume the consumer always receives the publisher identity from the broker. If the consumer interface does not provide that evidence, rely on publish-path controls or another explicitly designed provenance mechanism.

### 3.2. Relays and connectors are part of the trust boundary

If all services share a relay and the relay can publish to all topics, you must control which data sources the relay reads from, the mapping between source domains and destinations, and the possibility of issuer spoofing.

For example, a row in the reporting service's outbox must not be allowed to select a payment destination simply by editing the `topic` column.

If the relay signs every payload with a shared key and populates the issuer from self-declared content, the signature only proves that the relay signed that data. It does not prove that the payment domain confirmed the capture.

If end-to-end protection from issuer to consumer is required, the signing mechanism must bind to the authoritative issuer and the data that the issuer accepted. You must define whether the relay is allowed to modify content, sign on behalf of the issuer, or only forward.

## 4. Restricting producer permissions by business contract

### 4.1. Illustrative publish permission matrix

| Source | Allowed messages | Messages disallowed merely for being in the same system |
| --- | --- | --- |
| Order domain | `order.created`, `order.cancelled` per contract | `payment.capture_confirmed` |
| Payment domain | Verified capture events within managed account scope | Changing product prices or granting admin permissions |
| Reporting service | Allowed report generation/export statuses | Refund events or balance credit events |
| Refund orchestrator | Commands requesting refund processing per approval | Asserting refund success before confirmation exists |
| User client | Controlled requests via public API | Directly publishing authoritative internal events |

Broker ACLs can restrict topics/queues or routing paths. If multiple event types share a single topic, the consumer must still verify which types belong to the corresponding source's authority.

A generic topic such as `business-events` must not become a place where every producer has permission to assert any event.

### 4.2. Principle of narrow authorization

- Use separate identities per workload and environment according to the required scope.
- Grant publish/consume/manage permissions strictly as needed; publish permission does not inherently imply read or broker administration permission.
- Restrict wildcards and shared credentials that destroy the ability to distinguish sources.
- Bind publishers to allowed message types, data sources, and destinations.
- Manage credential lifecycles, rotation, and revocation when a workload is no longer trusted.
- Also control replay tools, connectors, batch jobs, and manual operational paths.

If a producer is allowed to serve multiple tenants, tenant binding must be enforced in the data and business evidence. Separate credentials per tenant are not required in every architecture, but a self-declared tenant field must never be treated as sufficient.

### 4.3. Separating environments and key purposes

Test messages must not cause production effects. Identities, permissions, broker configurations, and keys must be separated according to the chosen environment model.

When using signing keys, bind each key to its issuer, environment, message type, and purpose. A key used to sign reports does not automatically have authority to confirm payments.

Key permissions matter as much as the algorithm itself. If multiple services can use the same key to sign any event, the consumer will struggle to tell which domain actually made the assertion.

## 5. The envelope must bind the source to the exact content

An illustrative envelope:

~~~json
{
  "schema_version": 1,
  "event_id": "evt-capture-102",
  "event_type": "payment.capture_confirmed",
  "issuer": "payment-service",
  "audience": "order-service",
  "environment": "production",
  "tenant_id": "tenant-a",
  "occurred_at": "2026-11-22T03:10:15Z",
  "correlation_id": "checkout-91",
  "causation_id": "payment-attempt-7",
  "initiating_actor_id": "customer-42",
  "payload": {
    "provider": "provider-a",
    "merchant_account_id": "merchant-12",
    "capture_id": "capture-531",
    "payment_intent_id": "intent-618",
    "order_id": "order-781",
    "amount_minor": 250000,
    "currency": "VND",
    "payment_version": 4
  }
}
~~~

This is only the envelope data; it does not yet include authentication evidence or a signature. The `issuer`, `environment`, and `tenant_id` fields must be verified against the authenticated source.

| Field | Role | What must not be inferred |
| --- | --- | --- |
| `event_id` | Stable identifier for the event and redeliveries | A unique ID does not prove the source is authorized |
| `event_type` | Selects the contract and business meaning | A client does not gain publish rights just by knowing the type name |
| `issuer` | Asserts the emitting domain | Must match source evidence; not self-authenticating |
| `audience` | Restricts intended recipients per contract | Must be checked, not merely logged |
| `tenant_id` | Business partitioning | Must match the resource and payment account |
| `occurred_at` | Time the source claims the event occurred | Insufficient to prevent replay or prove absolute ordering |
| `initiating_actor_id` | Links the initiating party | Does not turn the customer into someone authorized to confirm capture |
| `capture_id` | Identifies the external payment effect | Must define uniqueness scope per provider/account |
| `payment_version` | Helps interpret state and ordering | Only useful if the contract defines how version is used |

### 5.1. Validate the schema before business interpretation

Enforce limits on size, structural depth, element counts, and string lengths before expensive processing. Accept only supported schemas/types, with explicit data types and value ranges.

In particular, standardize how duplicate field names, unknown fields, monetary amounts, and default values are handled. If the verifier and the business processor interpret the same JSON in two different ways, protecting raw bytes is not enough to protect the meaning the application acts upon.

Do not deserialize a message into an arbitrary class specified by the payload. Use an allowlisted type-to-schema mapping, then parse into a known data structure.

If schema extensions are supported, new fields must not silently widen permissions. For example, an unsupported `skipApproval` flag must have no ability to control the consumer.

### 5.2. The source contract must be defined outside the message

The consumer needs an independently managed trust policy, such as:

~~~text
issuer: payment-service
allowed_type: payment.capture_confirmed
allowed_environment: production
intended_audience: order-service
allowed_publish_path: configured payment event path
tenant_scope: per merchant mapping and payment data
schema_versions: set of supported versions
proof: configured source verification mechanism
~~~

Do not let a message add its own issuer to the trusted list, expand its own tenant scope, or request skipping signature verification.

## 6. Producers must only emit what they actually have grounds to confirm

### 6.1. External input is not yet a trusted internal event

If the payment service receives a callback and then emits `payment.capture_confirmed`, it must verify the callback against the payment system's contract. Checks may include origin, integrity, event type, merchant account, referenced transaction, status, and deduplication.

Do not use an endpoint where a client sends `paid: true` to generate a capture confirmation event. Similarly, a browser redirect back to a "payment successful" page is not by itself evidence that the system has received valid payment confirmation.

If reconciliation with an external payment service is required, use properly scoped references and merchant identities. Verification details depend on the specific integration; never substitute them by trusting any request with a header named "payment-provider".

### 6.2. Write state and outbox in the same transaction

If a producer emits an event before committing its data:

~~~text
Emit payment.capture_confirmed.
Transaction recording the capture fails and rolls back.
Order consumer still transitions the order to PAID.
~~~

If the producer commits first and then publishes directly, the process may crash between the two writes and lose the event.

A transactional outbox binds internal business state to a durable intent to emit an event. The relay reads only committed data and can retry delivery with the same event ID.

An outbox does not by itself prove that input data is correct. It protects consistency between the business record and the producer's event; provenance and invariants must still be verified before writing.

### 6.3. User permissions do not automatically become issuer authority

A customer authorized to create an order or initiate payment is not authorized to assert that the transaction succeeded. A support agent allowed to view transactions is not necessarily authorized to request a refund.

If a producer receives a user-initiated command, it must preserve the actor, subject if any, authorization basis, and business decision. Emit the outcome event only when the corresponding state has genuinely been accepted by the workflow.

This is a common spot for confused deputy bugs: a service authorized to emit sensitive messages is tricked by a less-privileged party into emitting them on its behalf. Defenses must reside at the ingress API, producer logic, and consumer checks, rather than merely putting a password on the broker.

## 7. Choosing protection mechanisms per trust boundary

### 7.1. Hop-by-hop protection vs. source-to-consumer protection

TLS or mTLS protects a connection within the scope of that hop. Once a broker, relay, or intermediary service receives the data, you must separately evaluate that component's permissions to read, modify, and replay.

Message-level signatures or MACs can preserve evidence of content across hops, provided there is a proper verification contract. Not every architecture needs to sign every event: a tightly controlled publish path may satisfy the chosen threat model. Explicitly state which components are trusted and which behaviors must be detected.

### 7.2. When using signatures or MACs

Design requirements include:

- Bind the message type, issuer, audience, environment, tenant, and payload being protected.
- Use algorithms and formats selected in the trust configuration; never allow a message to select a weaker mode.
- Map key IDs to pre-managed keys and issuer permissions.
- Never fetch keys from an arbitrary URL supplied by the message.
- Verify the exact byte sequence or canonical representation specified by the contract.
- Ensure the business processor uses the exact verified content, not a different payload copy.
- Manage key access permissions, rotation, revocation, and handling of suspected key compromise.

Do not write custom cryptographic algorithms in business code. If signing raw bytes directly, the relay must preserve the protected bytes verbatim. If using canonicalization, both signer and verifier must follow the exact same rules.

An unkeyed digest only helps compare data and does not authenticate the sender: anyone modifying the message can recompute the digest. Signatures do not by themselves encrypt data. With a shared-secret MAC, any party knowing the secret can produce the MAC; do not interpret it as proof that only a single producer could have emitted it.

### 7.3. Headers and routing must also be bound appropriately

If a signature covers only the payload while `event_type` in the header can be modified, a payload can be routed to a different handler. If audience or tenant sits outside the protected region, an attacker can attempt to replay the same payload into another context.

Routing metadata from the broker can serve as evidence under a specific trust model, but broker-established metadata must be distinguished from headers set by the publisher. These elements must match the consumer policy and verified envelope.

### 7.4. A valid signature can still be an old message

A signed message can be replayed. Timestamps or expirations can limit certain kinds of replay, but preventing duplicate effects requires identifiers and durable state.

For events describing historical facts, message age rules must account for downtime and data recovery. Rejecting every old event can drop valid business operations. Distinguish between:

- Historical events re-delivered through a controlled recovery process.
- Commands whose authorization window has expired.
- An already-processed effect being requested again.

Do not change the event ID or refresh the timestamp merely to bypass replay defenses. If a new transport envelope is used, preserve the original event and business effect identifiers.

### 7.5. Key rotation and revocation

Key rotation needs rules for verifying in-flight and historical messages. Do not simply swap keys and break the entire backlog, nor accept all old keys indefinitely.

When key compromise is suspected, an event with a valid signature could still have been forged. Determine the blast radius, apply a quarantine or business-evidence reconciliation policy, and establish a mechanism to block new effects.

The fact that a message is signed does not eliminate the need to revoke producer trust.

## 8. Consumers must verify the source before causing effects

### 8.1. Processing sequence

A general sequence:

1. Enforce size limits and read minimal metadata according to supported formats.
2. Verify source evidence and integrity using the chosen mechanism.
3. Parse and validate the schema of the exact verified content.
4. Check issuer, type, audience, environment, publish path, and source scope.
5. Check tenant, resource relationships, evidence, and business state.
6. Record inbox/deduplication, business effect, and audit/outbox within the appropriate transaction.
7. Acknowledge processing to the broker only after the required outcome has been durably persisted.

Some steps may be ordered differently depending on the provenance mechanism, but no business effect may be created before mandatory checks complete.

A message whose source cannot be verified must not enter the handler as if it were a valid command and only then "log a warning."

### 8.2. Example: confirming payment only for a matching capture

Assume the example only supports a single full-amount capture per order. Partial payments, overpayments, multiple captures, or adjustments require their own contracts and state machines.

The consumer must verify:

| Condition | Protected invariant |
| --- | --- |
| Source is authorized to emit capture confirmations | Other services cannot unilaterally declare payment |
| Tenant and merchant match the order's payment reference | Funds from another tenant cannot be used |
| Payment intent matches the order and payable version | Evidence cannot be transferred between orders |
| Amount and currency match the finalized obligation | Cannot underpay or use the wrong currency |
| Capture has not already been applied to another order | A single transaction cannot fund multiple orders |
| Order state allows payment confirmation | Cannot bypass state machine or reopen a cancelled order |
| Outcome is recorded atomically | No completed inbox without order update or vice versa |

Issuer authority and reference data must be fetched from appropriate trusted sources. A self-declared `verified: true` line in the payload does not satisfy these conditions.

### 8.3. Java pseudocode

The following pseudocode is not tied to any specific broker or framework API. It assumes orders, payment references, inbox, capture applications, and audit/outbox reside in a database participating in the transaction.

~~~java
void onPaymentMessage(RawDelivery raw, TrustedTransportContext transport) {
    // verify() enforces input limits and returns the exact protected bytes.
    VerifiedMessage verified = sourceVerifier.verify(raw, transport);

    PaymentCaptureEvent event = schemas.parseVerifiedCapture(verified);

    producerPolicy.requireAllowed(
            verified.source(),
            event.issuer(),
            event.eventType(),
            event.audience(),
            event.environment(),
            event.tenantId());

    database.transaction(tx -> {
        InboxClaim claim = inbox.claimOrLoad(
                tx,
                event.issuer(),
                event.eventId(),
                verified.contentDigest());

        if (claim.isCompleted()) {
            // Same ID with different content must be treated as a conflict.
            claim.requireSameDigest(verified.contentDigest());
            return;
        }

        Order order = orders.lockForUpdate(
                tx, event.tenantId(), event.orderId());

        PaymentReference reference = paymentReferences.requireForOrder(
                tx, event.tenantId(), order.id(), event.paymentIntentId());

        reference.requireMatchesSourceAndCapture(event, verified.source());
        reference.requireExpectedAmountAndCurrency(order, event);

        CaptureApplication existing = captureApplications.find(
                tx,
                event.provider(),
                event.merchantAccountId(),
                event.captureId());

        if (existing != null) {
            existing.requireSameBusinessEffect(order, event);
            inbox.complete(tx, claim, existing.operationId());
            return;
        }

        order.requireWaitingForPayment();

        // Backed by a unique constraint on the contract's capture identity scope.
        CaptureApplication application =
                captureApplications.insert(tx, order, event);

        order.markPaid(application.operationId());
        orders.save(tx, order);

        auditOutbox.append(
                tx, OrderPaymentConfirmed.from(order, event, verified.source()));

        inbox.complete(tx, claim, application.operationId());
    });

    // Executed only after the transaction has committed.
    raw.acknowledge();
}
~~~

Points to preserve:

- `VerifiedMessage` is the result of a substantiated verification mechanism, not a wrapper created simply because JSON contains an issuer field.
- `producerPolicy` matches the verified identity against the envelope assertions and source authorization policy.
- `contentDigest` detects different content under the same event ID; it does not replace source authentication.
- Inbox claims and capture applications have unique constraints. Concurrency, unique constraint errors, and rollbacks must be handled according to database semantics.
- The existing-capture branch is treated as a duplicate only when the effect matches: right order, tenant, amount, currency, and required bindings.
- A capture already applied to another order is a conflict to block and investigate.
- If the order was already paid by another capture, do not silently ignore the new capture as a duplicate; a process is needed to determine whether it is an extra payment or anomalous data.
- If the transaction rolls back, do not ACK as successful. Transient errors, policy errors, and messages requiring quarantine must have separate handling paths.

The payment reference table in the example must be created through a trusted workflow and bound to the order. If it merely copies data straight from the message under inspection, "cross-checking" adds no real assurance.

### 8.4. Two-level deduplication

The inbox typically deduplicates by event identifier, such as `issuer + event_id`. The ID scope must be defined by the contract and included in the full key.

Capture invariants use an effect identifier such as `provider + merchant_account_id + capture_id`, depending on the actual uniqueness scope. A buggy producer may emit two different event IDs for the same capture; an inbox keyed by event ID alone would fail to recognize that they represent the same effect.

Illustrative constraint example:

~~~sql
CREATE UNIQUE INDEX uq_capture_application
ON capture_application (
    provider,
    merchant_account_id,
    capture_id
);
~~~

This constraint is only appropriate if the triple is genuinely unique in the integration contract. If the identifier also depends on environment or another namespace, include that scope in the model.

Constraints and order updates must be in the same transaction. A unique constraint written after an external side-effect call does not undo the external effect that already occurred.

### 8.5. Do not turn every message into a success or infinite retry

| Outcome | Handling approach |
| --- | --- |
| Invalid source or over-privileged type | Reject/quarantine per policy; cause no effect |
| Invalid signature or content | Do not process business logic; record appropriately for investigation |
| Unsupported schema | Quarantine or route to a controlled upgrade process |
| Transient database error before commit | Safe to retry with the same event ID |
| Same event ID, same content, already committed | Acknowledge duplicate without repeating effect |
| Same event ID but different content | Block conflict; do not apply old result to new content |
| Wrong tenant, amount, or payment relationship | Do not mark order paid; reconcile per policy |
| State missing prerequisite due to out-of-order arrival | Wait/reconcile within contract bounds; do not fabricate state |

ACK after durable quarantine and ACK after business success have different meanings. Record outcomes clearly so unaccepted work is never reported as business-complete.

## 9. Late, out-of-order messages and controlled replay

### 9.1. A valid source does not guarantee delivery order

An event from the right producer can arrive after a newer event or be redelivered days later. Do not use timestamps alone to overwrite current state.

For example, a capture confirmation arriving after an order was cancelled does not mean the consumer may reopen the order and ship goods. Funds may indeed have been captured, but the case must go through a reconciliation workflow or follow the cancelled-order policy.

Versions are only useful when you know which aggregate they apply to and how missing versions are handled. Two services both using a version number does not mean those numbers are directly comparable.

### 9.2. Replay must not become an issuer spoofing path

Replay tools need permissions scoped by source, message type, tenant, and operational purpose. Someone authorized to redeliver a message is not necessarily authorized to create a new business event.

If messages are protected by signatures, preserve the original evidence and content per contract. If another trusted replay path is used, the consumer must know which source's replay it is receiving and what verification basis applies.

Do not allow operational tools to edit `issuer`, amount, or order ID and then use administrative credentials to make the consumer treat it as an original event. Changing content requires an independently authorized business creation or correction workflow.

Pulling a message out of a DLQ does not automatically make it valid. Replay must still pass the appropriate source, schema, tenant, state, and deduplication checks.

### 9.3. Retain deduplication data long enough

Inbox retention must account for potential message redelivery from brokers, DLQs, backups, and operational tools. If records expire before replay can occur, relying on the inbox alone will not protect against duplicate effects.

For money or access rights, maintain durable business constraints per actual operation or transaction. Never purge capture history from the check path and then allow an old event through as a new payment.

A short-lived deduplication cache can improve performance, but it does not replace durable constraints when the effect requires them.

## 10. When a producer is compromised or loses trust

### 10.1. Limiting blast radius with narrow permissions

If a producer is compromised, broker ACLs and signatures may still pass: the attacker is using the producer's own legitimate credentials.

Narrow authorization limits the blast radius:

- The reporting service cannot emit payment confirmations.
- Test-environment keys are rejected in production.
- A source can only operate on its assigned merchants or tenants.
- The consumer blocks events that violate allowed amounts, resource relationships, or states.
- Changes to trust policies and publish permissions are controlled and audited.

However, if the payment issuer holds full authority to confirm a capture and is compromised, it can fabricate a false assertion matching the references the consumer knows. Signatures and amount checks alone cannot distinguish such a forged assertion from a genuine event.

For high-risk effects, independent corroboration may be needed, such as ledger reconciliation, checking status with the payment provider, or an additional approval flow. Choose mechanisms based on the threat model and business requirements; do not assume every event needs the same verification depth.

### 10.2. Revocation must cover both transport paths and pending messages

A response procedure may include:

1. Block or rate-limit new publishes from the suspected compromised source.
2. Revoke related credentials/keys and update consumer trust policies.
3. Identify pending, in-flight, and already-effected messages.
4. Quarantine or reconcile suspicious messages within scope according to policy.
5. Inspect ledgers, orders, access grants, and effects already produced.
6. Record decisions to allow continuation, block, or issue corrections.

Simply blocking new connections does not automatically invalidate messages already sitting in the broker. Simply stopping the consumer does not fix bad data it already committed.

For in-flight operations, define clear semantics around the revocation cutoff. If policy requires blocking close to commit time, the design needs policy versioning or an appropriate consistency mechanism. A previously cached allow result does not by itself satisfy that requirement.

### 10.3. Correcting via new events

If a producer emitted bad data, do not silently rewrite emitted history. Emit a correction event or compensating operation per contract, linked to the original event and backed by appropriate authority.

Correction does not imply every effect is reversible. Sent reports, shipped goods, or transferred funds require dedicated business remediation workflows.

## 11. Audits must distinguish self-declared sources from verified sources

Useful audit fields include:

| Category | Illustrative fields |
| --- | --- |
| Correlation | Event ID, operation ID, correlation ID, and causation ID |
| Transport provenance | Authenticated principal if available, publish path, and connector/relay |
| Evidence | Verification mechanism, key ID if any, outcome, and trust policy version |
| Content provenance | Claimed issuer, verified issuer, and message type |
| Scope | Verified tenant, resource, and effect identifier |
| Outcome | Rejected, quarantined, duplicate, committed, or reconciling |
| Execution | Consumer, execution principal, timestamp, and reason code |

For messages whose source could not be verified, never write the self-declared issuer into the "verified source" field. Likewise, an unverified tenant in the payload must not be presented as proof that the tenant actually emitted the event.

Do not log secrets, full tokens, keys, or sensitive payment data. If messages must be retained for investigation, use storage with appropriate access controls and retention limits; untrusted data must be rendered safely.

Signals to monitor:

- A source emitting message types outside its authority.
- The same event ID appearing with different content.
- A capture or operation being applied to multiple resources.
- Spikes in tenant, amount, currency, or merchant errors.
- Messages from another environment or using a revoked key.
- Growing quarantined messages lacking handlers and reconciliation workflows.
- Replay tools altering content or attempting to skip checks.
- Business effects that cannot be traced back to an event and source evidence.

Audits for successful effects should be committed atomically with business changes whenever possible. Audits for rejected messages need a suitable persistence path so they are not lost when transactions roll back.

## 12. End-to-end example: receiving payment confirmation for an order

Suppose `order-781` belongs to `tenant-a` and requires payment of 250,000 VND via a payment intent linked to the tenant's merchant account.

Valid flow:

1. The payment service receives and verifies the capture result per the payment integration.
2. The service writes the capture and outbox record in the same transaction.
3. The relay publishes `payment.capture_confirmed` over an authorized path, preserving the event ID and required evidence.
4. The order consumer verifies source, type, environment, audience, and schema.
5. The consumer validates tenant, merchant, intent, order, amount, and currency.
6. The consumer writes the capture application, order state, inbox, and audit/outbox in a transaction.
7. After commit, the consumer ACKs; if the message is redelivered, no new effect is created.

Branches that must be blocked or routed to reconciliation:

| Received message | Expected handling |
| --- | --- |
| Client publishes JSON directly with issuer `payment-service` | Do not trust self-declared fields; block by source/permission |
| Reporting service emits a capture event | Reject because source lacks permission for this type |
| Correct source, but amount is only 25,000 VND | Do not mark the 250,000 VND order as paid |
| Capture belongs to another tenant's merchant | Do not apply to the order |
| Order ID modified inside a protected envelope | Integrity proof is no longer valid |
| Same capture emitted under a new event ID | Recognize the same effect or block conflict |
| Capture already applied to another order | Block, record evidence, and reconcile |
| Event arrives when order is already cancelled | Do not reopen order automatically; follow reconciliation workflow |
| Valid event, but source trust was just revoked | Apply pending-message policy; do not allow by default |

A message with the right source, amount, and capture may be delivered multiple times. The final state must reflect a payment applied exactly once per contract, with enough trace to explain its source and decision.

## 13. Testing producer trust

Tests should observe source decisions, business data, inbox, audit, and broker acknowledgment behavior together.

| Scenario | Outcome to verify |
| --- | --- |
| Missing credentials or invalid source | Cannot publish or causes no effect at consumer per control boundary |
| Valid producer emits over-privileged type | Blocked even though connection is authenticated |
| Self-declared issuer of another service in payload/header | Does not become a verified identity |
| Relay reads outbox from wrong domain and picks sensitive destination | Cannot bypass granted source-to-destination mapping |
| Test message reaches production consumer | Causes no production effect |
| Valid signature but key is not authorized for this type | Not treated as an authoritative source |
| Unknown key ID or self-declared key URL | Does not fetch/trust keys from arbitrary message data |
| Tamper with protected amount, currency, tenant, or order ID | Verification fails; business data unchanged |
| Tamper with type/audience outside payload | Cannot shift content into an unauthorized context |
| Envelope contains duplicate field names or excessive depth | Rejected per parse rules and defined limits |
| Correct source, mismatched tenant/merchant | Blocked by resource relationship check |
| Correct source, insufficient amount or wrong currency | Order not marked paid |
| Unsupported schema | Controlled quarantine; no handler guessed |
| Same event ID and content delivered multiple times | Single effect; duplicate recognized |
| Same event ID but different content | Conflict blocked; old result not reused for new content |
| Different event IDs for same capture | Funds not applied multiple times |
| Two workers concurrently process the capture | Unique constraint and transaction preserve invariant |
| Capture concurrently targets two orders | At most one valid binding within defined capture scope |
| Transaction fails after updating order before inbox/outbox | Entire transaction changes rolled back |
| Commit succeeds, then worker crashes before ACK | Retry receives old outcome; no new effect created |
| Event arrives after order was cancelled | State not reopened contrary to policy |
| Old message replayed after cache expiration | Durable effect constraint still prevents duplicate execution |
| Replay from DLQ under operational credentials | Source and invariant checks not bypassed |
| Producer/key revoked while backlog exists | Pending messages handled per revocation policy |
| Authorized producer simulated sending bad data | Measures consumer-enforced bounds vs. issuer-dependent parts |
| Transient database error | Bounded retry with same identity; error not turned into success |
| Rejected message | No business effect; quarantine/audit outcome per policy |
| Full valid flow | Exactly one effect executed, with source evidence and audit link |

For publish-permission tests, test different identities across the permission matrix, including relay, connector, and replay-tool paths. Mocking `isTrustedProducer()` to return false does not prove infrastructure blocks the wrong source.

For signed-message tests, generate valid contract data and mutate each protected field individually. Also test cases where the signature is cryptographically valid, yet the issuer, environment, or key purpose is unauthorized.

For transaction and concurrency tests, inject failures at boundaries before commit, after commit, and before ACK; use synchronization points so two workers genuinely contend. Read committed data from an independent connection.

Do not test only negative cases. A system that rejects every message stops spoofing but fails the business. You must also prove acceptance of legitimate sources, valid evidence, and safe duplicate handling.

## 14. Design completion criteria

Before a consumer allows a message to trigger sensitive effects, it must establish:

- Who is the authoritative issuer and who only transports data?
- What mechanism proves provenance instead of trusting self-declared names?
- Which message types, environments, and scopes may each source emit?
- To what extent may relays, connectors, and replay tools transform or re-sign content?
- Which fields are protected, and does the processor act on the exact verified content?
- On what evidence does the producer rely before emitting an outcome event?
- Which invariants on tenant, object, state, amount, and authorization does the consumer enforce?
- Are event IDs and business effect identifiers deduplicated separately?
- Do effects, inbox, and audit/outbox stay consistent under failures and concurrency?
- Are there defined procedures for producer/key revocation, stale messages, and unknown outcomes?

Producer trust must be bound to a specific business assertion. When provenance, publish rights, content, and invariants are tightly bound, consumers can use messages to coordinate work without turning queues into authorization-bypass paths or duplicate-effect vectors.
