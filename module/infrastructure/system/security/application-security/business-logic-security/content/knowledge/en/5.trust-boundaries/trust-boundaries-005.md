# Partner integration boundary

## 1. Objectives and scope

In the **Trust Boundaries** chapter, the partner integration boundary is where data, identities, and requests cross between your system and another organization. Both sides may have contracts and authenticated connections, yet do not thereby share equal decision-making authority over every object or every business rule.

Within Business Logic Security, the central question is: **which business changes is information or a command from a partner permitted to create, on which objects, and under what conditions?** This question must be answered before letting a callback change order state, an API response update prices, or a delivery notice trigger payouts.

After this lesson, you will be able to:

- Identify boundaries across inbound APIs, outbound calls, webhooks, and asynchronous jobs.
- Distinguish source authentication from object-level authority and business decision rights.
- Bind integration accounts, environments, organizations, and external object IDs to internal records.
- Translate partner data into clearly scoped internal evidence or commands.
- Handle retries, out-of-order events, uncertain outcomes, and integration contract changes.
- Design tests proving that an authenticated partner still cannot exceed its granted scope.

The running example uses a shipping partner. The states and policies presented are illustrative assumptions for learning design; real implementations must follow each provider's protocol and data semantics.

## 2. Why do partners still lie outside your decision boundary?

A partner system has its own governance, service accounts, deployment cycles, and data sources. It can suffer bugs, compromise, misconfiguration, or interpret a state differently from how your application interprets it.

Even when the partner operates properly, a valid value on their side may still be insufficient to perform an action on your side. "Delivered" may be accepted shipping evidence, yet does not mean "all conditions to pay out the merchant have been met."

OWASP API10:2023 warns against applying weaker controls to third-party API data by treating that source as inherently trustworthy. Received data still needs checks tailored to how the application uses it. [Source: OWASP Unsafe Consumption of APIs](https://api-security.owasp.org/editions/2023/en/0xaa-unsafe-consumption-of-apis/).

### 2.1. Four questions to keep separate

| Question | Example | What remains unproven |
| --- | --- | --- |
| Who sent it? | Notice authenticated as partner account `A-03` | That account may update any order |
| How far may they act? | `A-03` has permission to report status for linked shipments | They may edit prices or approve refunds |
| What does the data mean? | Partner reports shipment `EXT-73` delivered | All lines in the order were delivered or no disputes remain |
| What may the system do next? | Record evidence and evaluate internal conditions | Automatically skip approval steps or release funds |

A valid signature answers the question of source and protocol integrity. It does not automatically answer all the remaining questions.

### 2.2. The boundary appears in both directions

- **Inbound:** partner calls your API to create or update business state.
- **Outbound:** your application sends requests to the partner and consumes the response.
- **Callback/webhook:** partner proactively notifies outcomes after some elapsed time.
- **Asynchronous:** received data continues through inboxes, queues, workers, and internal services.
- **Integration administration:** registering endpoints, granting permissions, rotating keys, switching environments, or terminating cooperation.

Information does not lose its external origin merely because it was stored in a database or turned into a message on an internal queue.

## 3. Running example: shipping partner reporting delivery

Suppose an e-commerce platform supports multiple stores, each with a `tenantId`. Order `O-605` belongs to `T-01`, with a fulfillment portion dispatched via partner `P-07`, integration account `A-03`, in the `PRODUCTION` environment.

The server created the binding:

```text
partnerId             = P-07
integrationAccountId  = A-03
environment           = PRODUCTION
externalShipmentId    = EXT-73

internalShipmentId    = SH-91
orderId               = O-605
tenantId              = T-01
authorizedContent     = accepted item and recipient snapshot
```

The partner sends an illustrative event:

```json
{
  "eventId": "EV-842",
  "eventType": "shipment.delivered",
  "shipmentId": "EXT-73",
  "occurredAt": "2026-11-21T02:30:00Z"
}
```

Under the illustrative policy, account `A-03` may submit status evidence for shipments belonging to its bindings. It may not arbitrarily select internal orders, change recipients, edit totals, or mark a payout as approved.

### 3.1. Which data belongs to whose authority?

| Data or decision | Acceptable source in example | Checks before use |
| --- | --- | --- |
| External shipment ID and shipping status | Authenticated partner, in right account/environment | Internal binding, event type, and data contract |
| Affected tenant and internal order | System-managed binding record | Do not take from self-declared fields in payload |
| Permitted item content and recipient | Internal fulfillment snapshot | Exact version, scope, and intent |
| Selling price, discount, order total | Internal commercial data and policy | Do not overwrite with shipping data |
| Refund or payout conditions | Internal rules, state, and approvals | Shipping evidence is only one input |
| Partner-reported shipping fee | System-accepted quoting/rating contract | Currency unit, fee scope, limits, and reconciliation per policy |

Trust must be defined by information type and usage scope, rather than a blanket "trusted partner" label.

### 3.2. A signature does not prove the real-world event is true

If the partner's system or keys are compromised, forged notices can still carry a valid signature per the source authentication mechanism. A signature identifies that the notice came from a party holding signing authority; it does not prove a parcel reached the recipient.

If the subsequent decision is high-value or hard to reverse, policy may require additional evidence, waiting periods, reconciliation, or independent review. This risk-acceptance boundary must be stated explicitly, rather than hidden behind "signature verified."

## 4. Integration identity and permission model

### 4.1. Partner identification needs sufficient context

`partnerId` identifies the integrating organization, yet is often insufficient. One partner may have multiple accounts, multiple authorized stores, multiple endpoints, and two environments (sandbox/production).

Trusted context may include:

```text
partnerId
integrationAccountId
environment
verified credential or certificate
granted capabilities
tenant/object scope
active status and permission config version
```

The specific key used for signing is part of verification and tracing. The stable integration account is the business identity; rotating keys should not create a "new partner" with an empty deduplication space.

### 4.2. Connection authentication and authorization are two steps

| Mechanism | What it proves when properly implemented | What must still be checked |
| --- | --- | --- |
| API key | Caller possesses an issued secret | Which account owns the secret, capabilities, and object scope |
| mTLS | Connection identity per certificate and trust config | Which actions that certificate is allowed to call |
| Access token | Claims per verified issuer, audience, and token profile | Current permissions and relationship to specific resource |
| Webhook signature | Source and integrity of protocol-protected payload parts | Freshness if any, deduplication, binding, and business conditions |

Do not accept a token solely because its signature is valid; verification must match the exact token type and protocol. Do not take an `X-Partner-Id` header as trusted identity if external parties can send it themselves.

OWASP Microservices Security distinguishes caller identity from user context and emphasizes enforcement at the service with resource context. This principle is also useful for adapters receiving partner data before calling business services. [Source: OWASP Microservices Security](https://cheatsheetseries.owasp.org/cheatsheets/Microservices_Security_Cheat_Sheet.html).

### 4.3. "Represented customer" fields require delegation authority

In a B2B integration, a partner may submit commands on behalf of a store or customer. Authenticating the partner does not prove they are authorized to represent any subject written in the request.

The server must verify the authorization relationship between the integration account, action, represented subject, and object. That context must be kept separate from the partner's service identity; do not replace every caller with `SYSTEM` and lose decision provenance.

## 5. Binding external objects to internal objects

### 5.1. Object IDs do not have global uniqueness by default

Code `EXT-73` may collide across two accounts or between sandbox and production environments. Looking up solely by this code can attach a valid callback to the wrong order.

The lookup key in the example is:

```text
(partnerId, integrationAccountId, environment, externalShipmentId)
```

Uniqueness scope must follow the provider's contract. If they can reuse object IDs in another lifecycle, model a generation or appropriate lifecycle binding; do not assume tracking codes remain unique forever.

### 5.2. Tenant and order are derived from a validly created binding

Upon receiving a webhook, the server authenticates the account and finds the binding within that account's scope. From the binding, it loads `tenantId`, `orderId`, and the internal shipment.

Do not prioritize payload-declared `tenantId` or `orderId` over the internal binding. If the contract includes those reference fields, compare them to detect conflicts; they do not replace binding lookup.

A tenant in the URL may aid routing or locating verification config. It still must be bound to the verified identity and target object; changing the URL must not let partner A affect tenant B.

### 5.3. Creating and modifying bindings also needs protection

If another API allows arbitrarily attaching an external shipment ID to any order, a correct webhook lookup can still produce wrong effects. Binding creation must originate from an authorized fulfillment intent or controlled reconciliation process.

Prevent hijacking another account's binding, changing a binding's environment, or transferring an active shipment ID to another order without a business decision. Binding history and config versions help explain in which context a notice was applied.

## 6. Layered ingestion across the boundary

A conceptual pipeline for webhooks:

```text
1. Enforce limits early: size, read timeout, and processing resources.
2. Select verification config from server-managed configuration store.
3. Verify source protocol on the exact bytes/data the protocol requires.
4. Construct verified integration account identity and environment.
5. Parse/validate data contract, event type, and supported version.
6. Check capability to receive notice and look up binding in exact scope.
7. Persist durably with appropriate deduplication identifier.
8. Evaluate rules and apply internal changes transactionally.
9. Emit downstream work via outbox when needed.
```

Steps may be arranged differently depending on protocol and architecture, provided corresponding protections are not dropped. For instance, minimally parsing a field to locate a key may be necessary if the protocol requires it, yet that data is only a lookup hint, not trusted identity.

### 6.1. Verify according to the provider's exact protocol

Prefer verification libraries maintained by the provider when available. If the protocol signs the raw body, preserve the exact body bytes for verification; parsing and re-serializing JSON does not guarantee preserving the signed data.

Do not invent custom signing rules, skip required parts, accept arbitrary fallback algorithms, or disable verification on error. A header containing a key name may only select from a bounded trusted config store; do not fetch keys from arbitrary addresses based on a request-supplied `keyId` or URL.

Protocols do not protect the same components. Know which event ID, timestamp, or metadata is actually authenticated. OWASP Webhook Security distinguishes source verification, replay protection, and duplicate-processing prevention, and recommends following the provider's signing format. [Source: OWASP Webhook Security](https://cheatsheetseries.owasp.org/cheatsheets/Webhook_Security_Cheat_Sheet.html).

### 6.2. Separate delivery timestamp from event occurrence timestamp

`occurredAt` describes when the partner reports the event occurred. The delivery timestamp, if protected by the signing protocol, serves a different purpose: evaluating the freshness of that delivery attempt.

An older business event can be resent in a fresh valid delivery. Do not treat an old `occurredAt` as making the signature invalid or discard all late-arriving evidence.

Conversely, a fresh timestamp self-declared by the sender without protection does not provide replay protection. If the protocol lacks an authenticated timestamp, understand that limitation and rely further on persisted processed identifiers and business constraints.

### 6.3. Valid schema is insufficient; semantics must also be valid

Structural validation needs bounds on strings, element counts, value domains, enums, and contract versions. Explicit handling for extra fields is needed: which may be ignored, which must be rejected to avoid overwriting sensitive data.

Then check semantics:

- Does this event apply to the linked object type?
- Do quantities, units of measure, amounts, or currencies match contract semantics?
- Are timestamps and versions valid enough for the intended use?
- Does the data conflict with internal snapshots, states, or decisions?

Avoid letting two parsers or two layers interpret a critical field differently. An unsupported state name should not fall into a default branch signifying success.

### 6.4. Free-form data still requires safe handling where used

Recipient names, notes, error descriptions, and filenames from partners remain external content. Storing them in the database does not make them safe to concatenate into SQL, render as HTML, or write into arbitrary log lines.

Use parameterized queries, context-appropriate output encoding, and safe logging practices. These measures protect storage/display mechanics; they complement authorization and business rule checks rather than replacing them.

## 7. Java illustration: turning notices into scoped evidence

An adapter should map accepted fields into an intentional internal structure. Do not bind entire external JSON directly onto the `Order` entity.

The following Java snippet illustrates only the mapping step after verification and schema validation. Required identifiers are assumed non-null; timestamps and string lengths are already validated. Only the verification layer may construct `VerifiedPartnerContext`; the type name by itself does not prove a trusted source.

```java
import java.time.Instant;
import java.util.UUID;

enum IntegrationEnvironment { SANDBOX, PRODUCTION }

record VerifiedPartnerContext(
        UUID partnerId,
        UUID accountId,
        IntegrationEnvironment environment,
        boolean deliveryEventsAllowed) {}

record PartnerNotice(
        String eventId,
        String externalShipmentId,
        String eventType,
        Instant occurredAt) {}

record ShipmentBinding(
        UUID partnerId,
        UUID accountId,
        IntegrationEnvironment environment,
        String externalShipmentId,
        UUID tenantId,
        UUID orderId,
        UUID shipmentId,
        long revision,
        boolean active) {}

record DeliveryEvidenceCandidate(
        VerifiedPartnerContext source,
        UUID tenantId,
        UUID orderId,
        UUID shipmentId,
        String sourceEventId,
        long bindingRevision,
        Instant reportedOccurredAt) {}

final class PartnerDeliveryMapper {
    static DeliveryEvidenceCandidate map(
            VerifiedPartnerContext source,
            PartnerNotice notice,
            ShipmentBinding binding) {

        if (!source.deliveryEventsAllowed()) {
            throw new IllegalStateException("PARTNER_CAPABILITY_DENIED");
        }
        if (!binding.active()
                || !source.partnerId().equals(binding.partnerId())
                || !source.accountId().equals(binding.accountId())
                || source.environment() != binding.environment()
                || !notice.externalShipmentId()
                          .equals(binding.externalShipmentId())) {
            throw new IllegalStateException("SHIPMENT_SCOPE_MISMATCH");
        }
        if (!"shipment.delivered".equals(notice.eventType())) {
            throw new IllegalStateException("UNSUPPORTED_EVENT_TYPE");
        }

        return new DeliveryEvidenceCandidate(
                source,
                binding.tenantId(),
                binding.orderId(),
                binding.shipmentId(),
                notice.eventId(),
                binding.revision(),
                notice.occurredAt());
    }
}
```

Key points of the mapping:

1. Tenant, order, and internal shipment come from the binding, not from self-declared notice fields.
2. Account and environment must match, even when shipment codes are identical.
3. Event types are handled via an explicit allowlist.
4. Partner-supplied time is preserved under `reportedOccurredAt`, not turned into a server-verified timestamp.
5. The output is a delivery evidence candidate, not a command to pay out, refund, or skip approval.
6. `bindingRevision` is retained so the application layer can detect if the binding changed before write.

This function does not yet implement deduplication, transactions, or evidence acceptance policies. `deliveryEventsAllowed` must be derived from trusted permission config and remain valid under the revocation contract; do not take it from the payload.

If another internal service receives a similar structure over the network, that service still needs to authenticate the caller and check scope. Simply naming a type `Verified...` does not mean any client may construct it.

## 8. Partner state is evidence, not a mirror of internal state

### 8.1. Do not map enums mechanically

States on the two sides can carry different meanings:

| Information received from partner | Controlled usage | What does not happen automatically |
| --- | --- | --- |
| Shipment creation request accepted | Record shipping booking progress | Does not assert goods have been handed over |
| `shipment.delivered` | Record evidence for the linked shipment | Does not assume all parts of the order are delivered |
| Shipment cancelled | Check state, scope, and actual outcome | Does not auto-refund or erase delivery history |
| Fee adjustment reported | Store fee proposal/details for inspection | Does not overwrite selling price or customer limits |
| Object not found | Investigate binding or sync state | Does not conclude prior effects never occurred |

Receiving a validly spelled enum in a schema does not prove the transition is permitted. Rules must be checked against internal state at application time.

### 8.2. Out-of-order events and legitimate corrections

Once delivery evidence is received, a late-arriving `in_transit` notice should not push progress backward merely because it arrived later. Only use external sequences or versions for comparison when the provider guarantees them for the exact resource scope.

Timestamps alone do not necessarily determine ordering. Without strong ordering information, querying status via the partner API, applying safe state-transition rules, and reconciling conflicts may be necessary.

Not every state lives on a strictly monotonic scale. A partner may emit correction events or retract a confirmation. If the contract supports that, model correction events and evaluate impact, rather than permanently ignoring them because a "highest state was reached."

### 8.3. Cancelled internal objects can still receive late real events

A shipment may be delivered by the partner even though the internal order received a cancel request. Real evidence should not be deleted to keep the UI tidy, nor should the order automatically be returned to paid state or have revoked permissions reopened.

Store the evidence, flag the conflict, and route it into handling workflows such as reconciliation, clawback, or review. Which decisions remain valid must follow the internal state machine and business conditions.

## 9. Replay protection, deduplication, and atomicity

### 9.1. Three identifiers to distinguish

| Identifier | Role | Limitation |
| --- | --- | --- |
| Notification delivery | Identifies one HTTP delivery attempt | Can change on every retry |
| Partner logical event | Identifies the same event resent | Can differ between two notices describing one business outcome |
| Business decision/effect | Prevents the same right or benefit from being applied twice | Must be defined by the system at the right unit |

One valid signature does not prevent data from being replayed. Freshness checks, if supported by the protocol, also do not replace storing processed state across the retry window and required history.

### 9.2. Deduplication space must follow stable identity

If event IDs are guaranteed unique within an account, use:

```text
UNIQUE (
  partner_id,
  integration_account_id,
  environment,
  external_event_id
)
```

Columns in the key must be mandatory. Do not use `external_event_id` alone if two accounts can collide on IDs. Do not use key ID as a uniqueness boundary, because rotating keys must not reopen the ability to apply old events.

If an identifier is outside the protocol-protected parts, understand it lacks the same anti-spoofing/replay guarantees as an authenticated identifier. Downstream business constraints still must block duplicate effects.

Same event ID with materially different content must be detected per contract, rather than silently overwritten. Store a normalized semantic fingerprint; hashing the raw body for tracing does not prove two JSON payloads differing only in whitespace are different events.

### 9.3. ACK only after durable persistence per contract

If returning a success acknowledgement before persisting the event and the process crashes, the partner may consider the work delivered while your application loses it.

An inbox model:

```text
Verify source, contract, and context
  → transaction inserts inbox with unique key
  → persist processing work within the same consistency mechanism
  → commit
  → ACK per contract
```

For duplicates already durably received, return the appropriate response without creating extra independent work. If persistence fails, do not report successful receipt. Responses must follow the protocol and not leak key configs or internal details.

If the binding is not yet found, do not create or modify orders from self-declared IDs. Quarantine authenticated events in a bounded area for reconciliation, since a callback may arrive before the external creation result finishes saving. Recovery must rely on server-valid intents or references.

### 9.4. Transactions when applying events

An inbox worker should:

```text
BEGIN TRANSACTION
  1. Claim processing right on the record and verify unfinished status.
  2. Load object and binding within the exact scope.
  3. Check binding revision, blocking conditions, and currently applicable policy.
  4. Record evidence or permitted state transition.
  5. Record inbox processing outcome and related outbox.
COMMIT
```

If marking "processed" before changes and then failing, work can be lost. If changing first and recording processed state in another transaction, a crash can cause re-execution. Transactions and business constraints must protect both sides.

When follow-up work has effects outside the database, use intents/outbox and dedicated deduplication mechanisms. An inbox does not automatically provide once-only guarantees for every downstream service.

## 10. Preserving trusted provenance across internal queues and services

Verified context must be stored with the event: source account, environment, verification config used, receipt time, fingerprint, and expected binding. Access to the inbox and internal messaging paths must be protected.

Do not let another client directly send a message claiming `signatureVerified=true` and bypass verification. That flag is only meaningful inside a flow whose emitters and access boundaries are protected.

A worker may run after the delivery timestamp window has elapsed. If the delivery was verified and safely persisted at intake, queue backlog should not turn the original signature into a failure and drop the event. Distinguish intake evidence from current permission policies and business conditions at application time.

Disabling a partner account may require halting pending work, allowing some committed outcomes to proceed, or routing them to reconciliation. This policy must be defined; do not assume every queued message may run forever under old permissions.

## 11. Protecting outbound calls and API responses

### 11.1. Send only an accepted internal intent

Before calling to create a shipment, the system must determine which fulfillment is permitted, which content and recipient are locked, and which partner account is used. Do not let clients arbitrarily choose a broad-privilege credential or switch the payload to another order after approval.

Outbound intent should have a durable identifier and content revision. When retrying, reuse the same intent's identifier per partner contract; do not generate a new commercial order for each network attempt.

Outbound data should suffice for integration purposes within permitted scope. Permission to report shipping status does not implicitly grant the partner permission to receive full payment records or other customers' data.

### 11.2. HTTP success does not mean business success

Responses must be checked for structure, outcome type, and linkage to the sent command. A "queued" result is not "shipment created"; a label-created response does not prove goods were handed over.

Reconcile contract-significant data such as account, server-issued reference, shipping service product, quantities, and recipient snapshot. Do not take the external body and overwrite the entire order entity.

Monetary values or units of measure must have explicit conventions. An integer might represent minor currency units, major units, or another unit. Do not guess solely from a field named `amount`; unit errors can corrupt limit or cost decisions even with valid JSON.

### 11.3. Timeouts create uncertainty, not permission to recreate

If the partner created the shipment yet the response was lost, sending a new intent can create extra parcels or reserve extra resources.

Persist intent before calling, keep an uncertain state, query using accepted references, or retry with the same identifier supported by the receiver. Understand the partner's idempotency scope and retention window; key expiration does not prove the old command never executed.

If a partner lacks strong lookup or deduplication support, build checkpoints and reconciliation processes. You cannot infer a single-effect guarantee solely from transactions in your own database.

Failing over to a backup carrier while the original carrier's outcome is unknown can also produce double shipping. Failover must handle the possibility that the effect already happened at the first carrier, rather than just swapping URLs and resending the same content.

### 11.4. Downloaded URLs and content also cross the boundary

Partners may return URLs for proof images, shipping labels, or next-step endpoints. Those URLs are inputs controlling outbound connections if your application fetches them.

Enforce an allowlisted destination policy, protocol checks, actual resolved address at connect time, and redirect handling; do not let an arbitrary external URL steer the application into internal networks or metadata services. Credentials must not automatically forward to a different destination across redirects.

Limit response size, timeout, redirect count, and decompression/parsing cost, including for error responses. Downloaded content must also be handled according to its intended use; filename extensions do not prove content type.

## 12. Integration contracts and permission config lifecycle

### 12.1. Contracts must describe semantics, not just field names

For each flow, agree on:

- Identity and uniqueness scope of objects, events, deliveries, and outbound intents.
- Which fields are authenticated and the exact verification mechanism.
- Which states are interim, final, or subject to adjustment.
- Ordering rules, retries, ACKs, errors, and idempotency retention windows.
- Quantity units, currencies, timezones, and timestamp precision.
- How missing, late, or unbound events are detected and recovered.
- Authority to change endpoints, accounts, scopes, environments, and contract versions.

A happy-path sample JSON is not an adequate contract for building business controls.

### 12.2. New versions must not silently expand permissions

A new version may add enums or change state semantics. Adapters must know which versions are supported and handle unrecognized values per policy, such as rejecting or controlled quarantine.

Do not automatically map an unknown state to `DELIVERED` to avoid errors. Nor allow new fields like `refundApproved`, `overridePrice`, or `beneficiaryId` to write into business logic merely because a mapping library supports them.

When supporting old and new endpoints concurrently, deduplication must still follow stable event/business identity. Adding parser version into the key in a way that gives each endpoint a blank history can cause the same outcome to be applied twice.

### 12.3. Old data and new rules must be distinguished

Replaying events for recovery does not mean arbitrarily recomputing every decision with today's configuration. Know under which contract an event was interpreted and which internal decisions were already committed.

Editing mappings or enabling a new integration account needs change control. Someone configuring endpoints is not implicitly granted extra financial authority for a partner; connectivity privileges and business modification rights are distinct scopes.

### 12.4. Key rotation does not change business identity

Keys and secrets must be protected, separated by required scope, and never appear in logs. During planned key rotation, overlapping acceptance must follow the protocol and managed validity windows.

If a key is compromised, do not keep accepting it merely for a convenient overlap window. Revoke, rotate, and investigate potentially affected events or effects.

Separate sandbox and production across credentials, endpoints, accounts, mappings, and effect paths. A sandbox event must never create real shipments or real payouts even if external order codes collide.

Do not place key ID into deduplication keys in a way where rotating keys erases memory of old events. At the same time, do not assume rotating a key fixes previously corrupted bindings or bad decisions.

## 13. Availability and blast-radius limits when partners fail

### 13.1. Limit resources per flow and per partner

Bound inputs, concurrency, queue depth, and outbound cost within appropriate scopes. A partner sending valid retries can still exhaust resources if each triggers expensive queries or creates new work.

Budgets can be separated across webhook intake, new creation calls, and outcome reconciliation. Reserving capacity for finishing work prevents the system from stalling because all resources are spent spawning new intents.

Retries need bounded counts and duration, appropriate backoff, and avoidance of multi-layer load amplification. Do not automatically retry permission errors, contract errors, or invalid content as if they were transient network glitches.

### 13.2. Graceful degradation must still preserve safety invariants

If source or required permissions cannot be verified, do not skip checks to boost success rates. If a partner stops responding, display honest internal state, throttle new creations, and prioritize reconciliation.

An unverified callback does not become valid merely because the system needs to drain a queue. An error response also does not authorize erasing externally completed history.

### 13.3. Suspending an integration needs a plan for in-flight work

When suspecting a partner or credential compromise:

1. Restrict or suspend affected scope per policy.
2. Stop accepting new rights or effects lacking sufficient basis.
3. Classify un-sent, in-flight, and unknown-outcome work.
4. Preserve evidence and context for investigation; do not purge inbox/outbox to clean up metrics.
5. Reconcile against independent sources or processes before reopening.

Suspending an account should not accidentally destroy all trails for tracing past outcomes. However, incident query or reconciliation privileges must also be controlled, not an authentication bypass.

## 14. Evidence, monitoring, and boundary reconciliation

### 14.1. Retain enough data to explain decisions

A record can link:

```text
partnerId, integrationAccountId, environment
externalEventId, externalObjectId
receivedAt, reportedOccurredAt
verificationConfigurationReference
contractVersion, semanticFingerprint
bindingId, bindingRevision
tenantId, internalObjectId
inboxId, operationId, correlationId
action, outcome, reasonCode
stateBefore, stateAfter
outboundIntentId and externalEffectReference if any
```

Referencing verification config aids tracing without storing secrets, full signature headers, or tokens. Avoid logging entire bodies if they contain addresses, personal data, or unnecessary fields. Detailed evidence needs appropriate access control and retention policies.

### 14.2. Discrepancies worth alerting on

- Sharp spike in source verification failures or requests targeting the wrong environment.
- Valid account repeatedly submitting object IDs outside its scope.
- One event ID carrying conflicting semantic contents.
- Frequent appearance of unsupported event types or contract versions.
- Cancelled shipment continuing to receive delivery notices or orders reopening outside allowed flows.
- One internal intent producing multiple external effects inconsistent with the model.
- Rising backlog, age of uncertain jobs, or reconciliation lag.

Do not use HTTP success counts as proof that the entire business flow is sound. Observe the counts of accepted changes, rejected changes, and pending conflict resolutions.

### 14.3. Two-way relationship reconciliation

Verify that every external object used has a valid internal binding, every applied piece of evidence has an accepted source, and every external effect corresponds to an authorized intent.

If data remediation is needed, preserve decision history and reasons. Never patch an order to look "clean" while erasing why it was shipped, cancelled, or triggered a financial task.

## 15. Boundary testing with abuse scenarios

| Scenario | What must be proven |
| --- | --- |
| Missing or invalid request authentication | No business evidence recorded or effect created from unaccepted source |
| Valid signature but account lacks capability for event type | Blocked by scope, not relying solely on source authentication |
| Partner A reports object ID belonging to B | Cannot affect B's binding |
| Same object ID in sandbox and production | No cross-mapping or real effects triggered from test events |
| Payload self-declares another party's tenant or order | Does not overwrite binding-derived tenant/order; conflicts handled per contract |
| Payload adds refund approval, payout, or recipient change flags | Does not unlock permissions or assign system fields from external data |
| Body altered after signing under raw-body protocol | Verification fails; adapter does not re-serialize parsed data to mimic signed content |
| Fresh timestamp outside authenticated parts | Not treated on its own as replay protection |
| Valid redelivery of old event | Effects not applied twice; late evidence still reconcilable |
| Retry with new delivery ID but same logical event | Does not spawn an independent business job per delivery |
| Two accounts share valid identical event ID | Neither loses events due to an overly broad deduplication key |
| Rotate key then replay processed event | Does not reopen deduplication history under new key ID |
| Same event ID with materially different content | Not silently overwritten; conflict trace recorded |
| Out-of-order or corrective event | Does not regress state wrongly or ignore valid contract corrections |
| Binding changed after adapter read it | Application step detects conflict or uses proper synchronization |
| Process crashes before/after inbox commit | No false ACK or lost acknowledged work |
| Process crashes while applying changes | Processing record and business change stay consistent, no duplicate effects |
| Partner executes command yet response is lost | Queries/retries same intent per contract; does not arbitrarily create new effect |
| Evidence URL redirects to unauthorized destination | Cannot be used for off-policy network access or credential leakage |
| Payload, response, or backlog exceeds limits | Resources bounded at threshold without reporting false business completion |
| Integration permission revoked while work sits on queue | Handled per defined validity policy, not assuming old permissions last forever |

### 15.1. Choosing test layers for what needs proving

**Unit tests** fit source mapping, account/environment scoping, contract versions, state tables, and turning external data into bounded internal commands.

**Protocol tests** use provider-appropriate test vectors and tools to verify signatures, raw bodies, identifiers, delivery windows, and key rotation. A mock always returning `verified = true` does not prove real verification capability.

**Database/queue integration tests** verify unique keys, inbox transactions, processing states, rollbacks, and concurrent scheduling. Independent transactions are needed to test concurrent processing of the same event.

**Failure and recovery tests** simulate timeouts, lost responses, restarts, missing events, out-of-order events, and suspended integrations. After recovery, reconcile both internal state and external effect counts.

These scenarios are test specifications for the lesson, not a report of a specific implementation having run and passed. Expected conditions must follow the contract of the partner in use.

## 16. Specification template for an integration boundary

```text
Flows and assets:
  What does the partner send/receive and what valuable changes can occur?

Identity:
  Which partner, account, environment, and credential?
  How is data authenticated by protocol, and which parts are covered?

Authority:
  Which events may it report or commands issue, for which tenant and objects?
  Which fields can be sources of truth, and which are merely proposals/evidence?

Binding:
  What is the external object key's uniqueness scope?
  Under what authority are bindings created, updated, revoked, and reconciled?

Semantic contract:
  How are versions, units, states, ordering, and adjustments interpreted?

Internal application:
  Which rules, state machine, and enforcement point decide changes?
  Which data do transactions protect?

Retries and effects:
  How do delivery, event, intent, and effect IDs differ?
  How do durable persistence, ACKs, retries, and uncertain outcomes work?

Limits and lifecycle:
  What are limits on payload, timeout, concurrency, queue, and cost?
  How are key rotation, contract changes, suspension, and termination handled?

Evidence and testing:
  How do we prove right source, right scope, and no duplicate effects?
  What are cases where an authenticated partner is still unauthorized?
```

An integration boundary is protected when **source identity, authority scope, data semantics, and business change conditions** are verified separately and then joined with clear evidence. A valid response or webhook should produce only the exact change the partner is authorized to contribute to deciding, within the state and scope your system has accepted.
