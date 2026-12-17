# Message Integrity and Idempotency

## Learning objectives

After this lesson, learners will be able to:

1. Distinguish **message integrity**, **authenticity**, **authorization**, **anti-replay**, **idempotency**, and **ordering** in distributed service systems.
2. Identify trust boundaries as a business event traverses APIs, databases, outboxes, message brokers, consumers, and destination data stores.
3. Build a message envelope carrying event identifier, source identity, schema, tenant, aggregate revision, and appropriate anti-tampering proof.
4. Explain the capabilities and limits of TLS/mTLS, broker ACLs, checksums, HMACs, digital signatures, timestamps, nonces, and key rotation.
5. Combine **transactional outbox**, **inbox**, **unique constraints**, **business ledgers**, state machines, and idempotency keys to prevent duplicate side effects.
6. Specify fail-safe behavior when messages are forged, unsigned, wrong-tenant, delayed, replayed, processed concurrently, or hit crashes pre/post-commit.
7. Verify with negative tests, fault injection, audits, and acceptance criteria reflecting least privilege, secure defaults, and defense in depth.

## 1. Case study: a payment event unlocks course access

A multi-tenant learning platform sells subscription course access. After confirming payment, **Billing Service** emits `billing.payment_settled` to **Entitlement Service** to grant learning access. **Notification Service** consumes related events to send emails.

The system experiences two incidents: one subscription receives two billing cycles of learning access when the broker redelivers the same event; another message carries `plan_ref="enterprise"` even though the original order purchased the standard plan. Every connection uses TLS and the broker reports zero errors.

These two risks are distinct:

- **Message integrity / authenticity:** who is permitted to declare that payment settled, and could the event contents be tampered with or spoofed in origin?
- **Idempotency / consistency:** can a valid event delivered repeatedly or out of order inflate privileges or resurrect revoked access?

**A message with a valid signature can still create duplicate effects** if the consumer lacks idempotency. Conversely, a consumer that grants access only once can still grant **the wrong access once** if it trusts a forged or out-of-scope message.

In the *Case study service* chapter of module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, the objective is upholding invariants when services combine **least privilege, secure defaults, defense in depth, fail-secure error handling, trust boundary identification, and attack-surface reduction**.

### 1.1. Component roles

| Component | Legitimate duty | Consequence if abused |
| --- | --- | --- |
| Checkout API | Create purchase intent after authn and authz | Create orders for wrong tenant or price/plan |
| Billing Service | Verify settlement and persist payment state | Emit false payment-settled claims |
| Billing database | Store payments and transaction references | Duplicate or corrupt payment–subscription links |
| Message broker | Deliver messages between authorized producers and consumers | Redeliveries, unauthorized injections, or replays |
| Entitlement Service | Grant/revoke access per valid subscription | Grant higher tier, cross-tenant, or duplicate access |
| Notification Service | Send notifications from confirmed events | Send duplicates or leak information |
| Audit/telemetry | Record decisions and alert anomalies | Miss discrepancies or expose sensitive data |

All names and events are hypothetical scenarios, not descriptions of real systems.

### 1.2. Mandatory security invariants

1. Only an approved Billing identity may emit events carrying `billing.payment_settled` semantics in permitted topics/environments.
2. Decision fields—**event type, tenant, subscription, billing cycle, revision, and effect**—must be integrity-protected or verified against authoritative sources.
3. Each valid `(tenant_id, subscription_id, billing_cycle_id, effect_type)` has **at most one activation effect** in the ledger.
4. Granted access must match the **tenant, product, billing cycle, and state** confirmed by Billing.
5. Old, delayed, or replayed events must never **resurrect revoked access** in violation of the state machine.
6. Whenever provenance, signature, policy, or subscription state cannot be verified, the consumer **never defaults to ALLOW**.
7. Retries, crashes, concurrency, and redeliveries never lose evidence or cause inconsistent side effects.
8. Every committed entitlement change carries an audit linked to operation, producer, and revision without containing secrets.

Invariants must be tested against **real artifacts and configurations**, not merely diagrams or claims that "the broker is trusted."

## 2. Architecture diagram and trust boundaries

### 2.1. Flow from payment to learning entitlement

```mermaid
flowchart LR
    U["Client"] --> C["Checkout API"]
    C --> B["Billing Service"]
    B --> BD[("Billing DB")]
    B --> O[("Transactional outbox")]
    O --> R["Relay / publisher"]
    R --> Q[("Broker: billing events")]
    Q --> E["Entitlement consumer"]
    Q --> N["Notification consumer"]
    E --> ED[("Entitlement DB + ledger + inbox")]
    E --> AU["Audit / monitoring"]
    E -. "Verify / reconcile state" .-> B
    N --> AU
```

Check every edge, not just inbound HTTP:

- **Client → Checkout:** identity, price, product, and tenant must be verified; never trust request bodies as truth.
- **Provider → Billing:** webhooks may be spoofed or duplicated; verify source and authoritative transaction.
- **Billing DB → outbox:** emitted events must correspond to committed business state.
- **Relay → broker:** producer identity, topic ACLs, transport encryption, and signing privileges.
- **Broker → Entitlement:** integrity, producer identity, message type, schema, scope, replay, and ordering.
- **Entitlement → DB:** per-tenant authorization, unique business effects, and atomic transactions.
- **Consumer → audit:** event provenance, minimal fields, protection against unauthorized edits/deletions.
- **DLQ/replay:** operators must never bypass verification merely because they are handling an incident.

### 2.2. Commonly overlooked entry paths

| Entry path | Risk | Review question |
| --- | --- | --- |
| HTTP gateway | User self-declares tenant or higher tier | Who decides price/plan and purchase authority? |
| Admin/ops tool | Emits events manually | Which privileges allow this, with what audit and approval? |
| Batch settlement job | Emits events bypassing Checkout | Does it share the same trust policy and business keys? |
| Broker DLQ | Replays very old events | Are revision, age, and business state rechecked? |
| Backup region failover | Old and new consumers run concurrently | Is business dedup enforced in shared/authoritative DB? |
| Dynamic schema version | Parser ignores security fields | Does consumer reject unknown versions or silently ALLOW? |
| Shared service account | Multiple services publish to the same topic | Can true producer and privilege scope be distinguished? |

**Simply arriving via the broker does not prove a message came from the right service.** If publish ACLs are overly broad or identity headers go unverified by the broker, another producer can craft messages mimicking Billing.

### 2.3. Assets and trust scope

Critical assets include signing keys, producer credentials, the subscription ledger, tenant–owner mappings, payment statuses, active learning entitlements, and audits. Know **who reads/writes** each asset and what happens if a component is compromised.

A buggy JSON parser, a consumer permitted to update all subscriptions, and broad network egress produce a vastly different blast radius than an isolated consumer writing only to verified-scope resources. Thus **least privilege** remains vital even when cryptographic verification is active.

## 3. Six properties that must not collapse into one word "trusted"

### 3.1. Comparison table

| Property | Question answered | What it does not automatically prove |
| --- | --- | --- |
| **Integrity** | Have protected bytes/fields been altered? | That content is valid business-wise |
| **Authenticity** | Does source or signing key match expected identity? | That the source holds rights for every tenant |
| **Authorization** | Is that identity permitted this action on this resource? | That the operation executes only once |
| **Freshness / anti-replay** | Is the event still valid for current time/version? | That prior side effects have not already occurred |
| **Idempotency** | Does repeating the same logical operation preserve the same effect? | That the event was not forged |
| **Ordering/consistency** | Can an older event overwrite newer state? | Signature validity or prior event deduplication |

A bare checksum detects differences between bytes and an **expected** digest. If an attacker can alter both payload and accompanying digest, checksums authenticate nothing.

### 3.2. TLS/mTLS protects hop-by-hop

```text
Billing --TLS/mTLS--> Broker --TLS/mTLS--> Entitlement
```

TLS/mTLS secures **connections** and can authenticate both endpoints. Yet the broker terminates connections in the middle: any actor with broker privileges or an improperly scoped producer can still influence messages delivered to consumers.

If the threat model demands **end-to-end message integrity** from Billing to Entitlement across a partially trusted broker, require producer-generated proof verified by the consumer alongside policies confirming producer authority for that event.

Not every system must sign every message: internal architectures with strong identities, ACLs, isolation, and broker controls may choose other designs, provided **boundaries, limits, and evidence** are clearly evaluated. Heavy cryptography never replaces authorization and state machines.

### 3.3. A valid signature is insufficient to grant access

A validly signed `payment_settled` message might still reference a canceled subscription, mismatched tenant, or stale revision. The consumer must also verify:

- Is this event type in the producer's permitted emit list?
- Do subscription, tenant, and billing cycle match in authoritative data stores?
- Is payment genuinely settled according to the authoritative ledger/status?
- Do the plan and granted entitlements match the approved transaction?
- Does the revision allow the current transition?
- Does the business effect already exist in the ledger?

Integrity proves data **did not change since confirmation**; it does not prove the creator made no mistake or was uncompromised.

## 4. Verifiable message envelope

### 4.1. Illustrative structure

```json
{
  "schema_version": "billing.payment_settled.v2",
  "event_id": "evt_demo_827d",
  "event_type": "billing.payment_settled",
  "producer_id": "billing-prod",
  "environment": "production",
  "tenant_id": "tenant_demo_17",
  "aggregate_type": "subscription",
  "aggregate_id": "sub_demo_405",
  "aggregate_revision": 27,
  "business_operation_id": "payment_demo_912",
  "billing_cycle_id": "cycle_demo_2026_12",
  "occurred_at": "2026-12-03T03:24:11Z",
  "payload": {
    "payment_state": "settled",
    "plan_ref": "plan_standard",
    "currency": "VND",
    "amount_minor": 850000
  },
  "integrity": {
    "scheme": "approved-envelope-signature-v1",
    "key_id": "billing-signing-key-demo",
    "signature": "<illustrative-signature-value>"
  }
}
```

Values are **fake data**. `signature` is not a real cryptographic signature and `scheme` is not a concrete standard; production systems must select tested formats, algorithms, and verifiers.

### 4.2. Event ID vs. business operation ID

| Field | Meaning | Do not confuse with |
| --- | --- | --- |
| `event_id` | Identifies one emitted event; preserved across redeliveries | All events for a business intent |
| `business_operation_id` | Processed transaction/intent | Auth tokens or privileges |
| `billing_cycle_id` | Specific period receiving active entitlement | Payment amount or plan name alone |
| `aggregate_revision` | Per-subscription sequence from authoritative source | Global ordering across all events |
| `tenant_id` | Declared resource scope | Proof of tenant without cross-checking |
| `producer_id` | Declared origin | Trusted identity unless bound to signer/connection |
| `key_id` | Selects a key solely from trust policy | Arbitrary URL/key specified by sender |
| `schema_version` | Parsing and validation rules | Excuse to ignore unrecognized fields |

Two distinct event IDs can still claim **the same billing cycle**. And two legitimate payments can carry the same amount/plan. Thus never deduplicate every 850,000 VND charge for a user.

### 4.3. Security-critical fields must be bound

Signing only `payload` while leaving `event_type`, `tenant_id`, `environment`, `aggregate_id`, and `revision` outside verification allows altering **security context** while signatures still PASS.

Protect or reload from authoritative sources every field driving action and resource decisions: type, schema, producer, tenant, aggregate, operation, revision, timestamp/freshness, and business content. Topic/broker metadata must be verified independently or bound into policy.

### 4.4. Canonicalization and signed bytes

JSON serializes differently across whitespace, key ordering, numeric formats, Unicode, and escaping. Signing one representation and re-serializing with another library can break verification or invite ambiguity.

Two approaches:

1. **Sign canonicalized byte sequences produced per a specified, supported serialization standard.**
2. **Sign the exact raw bytes transmitted** inside an explicitly framed and versioned envelope.

Never invent a DIY "sort JSON keys then hash" scheme assuming all parsers agree on duplicate keys, nested structures, or Unicode normalization. Use vetted libraries/standards, strict parsing, size/depth caps, and cross-language negative tests when producer/consumer stacks differ.

## 5. Cryptographic integrity checks and trust policies

### 5.1. Checksums, HMACs, digital signatures, and TLS

| Mechanism | Value | Important limitation |
| --- | --- | --- |
| Digest/checksum | Compares bytes to expected digest | Cannot identify who supplied the digest |
| Shared-key HMAC | Verifies secret holder and payload | Every party holding the secret can forge producer MACs |
| Asymmetric signature | Consumers verify with public key; producer holds private key | Signer/key can still be compromised |
| TLS/mTLS | Hop-by-hop channel/peer trust | Does not protect payloads across intermediary brokers |
| Broker ACL | Restricts producers/consumers per topic | Does not guarantee payload matches business state |
| Build attestation/provenance | Links artifact to approved builder/signer | Does not prove runtime business messages are correct |

HMAC fits compact models with scoped shared secrets. Yet if Notification and Entitlement both hold Billing's HMAC secret, **both can mint MACs identical to Billing's**. When consumers should only verify, separate signing rights or scope keys per role appropriately.

### 5.2. Consumer verification pseudocode

```text
verify_envelope(raw_bytes, transport_context):
    reject_if_oversized_or_invalid_frame(raw_bytes)
    envelope = strict_parse_with_supported_schema(raw_bytes)

    require_allowed_event_type_and_environment(envelope)
    require_allowed_signature_algorithm(envelope.integrity.scheme)

    trusted_key = trust_policy.lookup(
        expected_producer="billing-prod",
        event_type="billing.payment_settled",
        environment="production",
        key_id=envelope.integrity.key_id
    )

    require(trusted_key.is_authorized_and_usable)
    require(verify_signature_on_specified_bytes(raw_bytes, trusted_key))
    require(message_scope_matches_transport_policy(transport_context))
    require(valid_aggregate_and_operation_identifiers(envelope))

    return VERIFIED_MESSAGE
```

This is pseudocode, not a drop-in signing API. Minimal parsing/validation may inspect framing and `key_id` safely prior to signature checks; **never use unverified fields to cause side effects or grant permissions**.

Never honor `alg=none`, unlisted algorithms, or key-download URLs embedded in messages. Select keys solely from a **trust store/policy independent of message inputs**.

### 5.3. Signing keys and key rotation

Procedures should cover:

1. Generate and distribute new keys through approved identity/key management.
2. Producer switches to the new key; consumers accept the allowed key set during a **bounded transition window**.
3. Events carry `key_id`, yet still enforce identity, scope, and key validity.
4. Old keys expire/revoke per policy; define handling for late-arriving events.
5. Monitor old-key usage, signature failures, and trust-root changes.
6. On suspected key compromise, isolate the producer, revoke/rotate keys, reconcile side effects, and audit history.

A self-reported timestamp inside an attacker-forged message signed after key compromise **is not enough** to prove the event originated pre-revocation. Require additional trust evidence before accepting historical records.

## 6. Replay/freshness and out-of-order messages

### 6.1. Old messages still carry valid signatures

When the broker redelivers a signed event, its signature remains valid because bytes are unchanged. Replays arise from:

- Consumer crashing before ack.
- Relay timing out and resending.
- Queue partition failovers.
- Operators replaying a DLQ.
- Multi-day backlog events draining after recovery.
- An attacker with publish rights replaying a previously observed valid event.

**Timestamp or nonce replay windows do not replace business-effect idempotency.** Too-short windows drop legitimate delayed events; too-long windows in RAM caches fail across restarts.

### 6.2. Revisions and state machines for access revocation

```text
rev=27: payment_settled       -> subscription ACTIVE
rev=28: subscription_revoked  -> subscription REVOKED
rev=29: subscription_reactivated_by_authorized_new_operation -> ACTIVE
```

If `rev=27` arrives after `rev=28`, the consumer must never reapply the stale event to re-enable access. Require revisions from an **authoritative source** and a state machine defining permitted transitions.

Ordering within a single broker partition, if offered, does not guarantee global order across partitions, topics, or regions. Partition by aggregate where helpful and **always verify revisions**.

### 6.3. Gaps and late-arriving events

| Scenario | Appropriate handling |
| --- | --- |
| Older revision already superseded | Ignore stale effect / dedup with audit; never overwrite newer state |
| Revision gap observed | Hold pending or fetch authoritative snapshot to reconcile |
| Valid signature yet cycle already refunded | Check state; never reactivate automatically |
| Nonce cache lost on restart | Business ledger and revision still block side effects |
| Long-delayed DLQ replay | Re-run full verification, authorization, and state transition checks |
| Timestamp outside window | Quarantine/reconcile when it may be a valid delayed event |
| Same event ID, different digest | Raise integrity conflict alert; never treat as harmless duplicate |

A late historical event might still be recorded in a **historical ledger** without altering **current active entitlements** if newer state has moved on. Separate current-access projections from per-cycle effect ledgers.

## 7. Idempotency at business operations instead of event IDs

### 7.1. Three layers of identifiers

```text
event_id                  -> single emitted event record, for inbox dedup
business_operation_id     -> single payment intent, preserved across retries
entitlement_effect_key    -> specific grant/revoke entitlement effect
```

For example, if Billing emits two distinct `event_id`s for the same `business_operation_id`, a consumer deduplicating only by `event_id` still processes twice. Enforce a **business unique key** such as:

```text
UNIQUE (tenant_id, subscription_id, billing_cycle_id, effect_type)
```

`effect_type` separates `activate` from `revoke` and other effects; exact rules match the business domain. One user can legitimately buy two cycles for the same amount, so never key deduplication on `user_id + amount`.

### 7.2. Never blindly add days

If the consumer executes `remaining_days += 30` on each `payment_settled`, a normal retry doubles access. Model entitlements per cycle with stable identity, status, validity window, and revision instead of incrementing a bare counter.

A refund must revoke **only the refunded cycle**; never wipe all entitlements if the user holds other active cycles. Business effects also require policies for subsequent events and compensation.

### 7.3. Idempotency keys are not credentials

Event IDs and operation IDs do not prove authority to emit events or access data. They may appear in traces or tickets. Consumers must still verify source identity, tenant, ownership, payment state, and policy.

Bound new event/operation counts and key lengths to curb storage abuse or attacks creating distinct IDs to bypass deduplication.

## 8. Transactional outbox: consistency from Billing DB to broker

### 8.1. Why DB update followed by direct publish is flawed

If Billing runs:

```text
UPDATE payment SET state = SETTLED
COMMIT
PUBLISH billing.payment_settled
```

the process can crash **after commit but before publish**: payment succeeded while Entitlement never learns. Conversely, publishing before commit risks consumers granting access for a settlement that rolled back.

A **transactional outbox** persists **payment state and event intent inside the same DB transaction**. A relay subsequently publishes events to the broker. This preserves consistency between *local state* and *publication intent*; it does not guarantee at-most-once broker delivery.

### 8.2. Crash window diagram

```mermaid
sequenceDiagram
    participant V as Verified provider event
    participant B as Billing Service
    participant D as Billing DB + outbox
    participant R as Outbox relay
    participant Q as Broker
    V->>B: Settlement confirmed
    B->>D: BEGIN; payment state + outbox event
    D-->>B: COMMIT
    B-->>V: Response according to contract
    R->>D: Fetch pending outbox
    R->>Q: Publish stable event_id
    Q-->>R: ACK
    R->>D: Mark delivered
    Note over R,Q: Crash before mark delivered may re-publish
```

If the relay publishes and crashes before marking delivered, it may republish the **same `event_id`**. That is precisely why Entitlement needs an **inbox and business idempotency**, not a flaw in the outbox pattern.

### 8.3. Producers must verify settlements too

An outbox ensures durable emission, yet events still **lie** if Billing trusts forged callbacks. Producers must:

1. Verify payment provider webhooks/transaction references per trust contract.
2. Reconcile subscription, order, tenant, amount, currency, status, and operation in authoritative DB.
3. On provider timeouts, persist a **stable reference/idempotency key** and `UNKNOWN` state to reconcile—never assume failure.
4. Write `payment_settled` only once state is verified and committed.
5. Prevent ordinary clients from publishing `billing.payment_settled` or self-asserting settlements.

### 8.4. Relay privileges and signing keys

The relay only needs permission to **read committed outbox rows and publish to the designated topic**—not alter business ledgers or read provider secrets.

If the relay signs messages, the relay itself becomes **an entity authorized to mint provenance proof**. Ensure it signs only valid in-scope outbox events, exposing zero "sign arbitrary payload" APIs. Protect, restrict, rotate, and audit signing keys. Never let signatures exempt consumers from tenant/authorization checks.

## 9. Consumer inbox and transactions: preventing duplicate side effects

### 9.1. Proper processing order

A consumer should:

1. Verify **integrity, source, schema, event type, and scope** before trusting content.
2. Cross-check subscription, tenant, payment cycle, and authoritative status.
3. Open a transaction on Entitlement's authoritative data store.
4. Check the inbox and prevent races with **unique constraints**.
5. Persist business ledger/entitlements, inbox record, and notification outbox inside the same transaction.
6. **Commit before acking** the message; if crashing pre-ack, broker redelivery remains safe.

### 9.2. Consumer pseudocode

```text
consume_payment_settled(raw_message):
    event = verify_integrity_identity_schema_and_scope(raw_message)
    require(event.event_type == "billing.payment_settled")

    authoritative = load_authoritative_subscription(event.aggregate_id)
    require(authoritative.tenant_id == event.tenant_id)
    require(authoritative.cycle_is_settled(event.billing_cycle_id))
    require_event_matches_business_intent(authoritative, event)

    begin_transaction()

    # Real implementations must prevent races between check and commit:
    # use locking/CAS/transaction isolation fitting source state.
    current = lock_or_load_local_subscription_for_update(event.aggregate_id)
    require_transition_is_safe(current, authoritative, event.aggregate_revision)

    previous = find_inbox(event.producer_id, event.event_id)
    if previous:
        if previous.payload_digest != digest_of_verified_payload(event):
            abort_and_security_alert("EVENT_ID_PAYLOAD_CONFLICT")
        commit_transaction()
        acknowledge()
        return ALREADY_PROCESSED

    effect_inserted = insert_entitlement_effect_if_absent(
        tenant=authoritative.tenant_id,
        subscription=authoritative.id,
        billing_cycle=event.billing_cycle_id,
        effect_type="activate"
    )

    if effect_inserted:
        update_entitlement_state_with_revision_check(current, authoritative)
        create_notification_outbox_intent(event.business_operation_id)

    insert_inbox_event(
        producer=event.producer_id,
        event_id=event.event_id,
        payload_digest=digest_of_verified_payload(event)
    )
    commit_transaction()
    acknowledge()
```

This pseudocode models logical flow, not runnable syntax. Reading Billing state before opening Entitlement's transaction **does not atomically lock across two separate databases**. Where state can shift between check and commit, use revision/version checks, signed state snapshots, or reconciliation gates—pausing sensitive grants when final state is ambiguous.

### 9.3. Durable constraints over check-then-insert

Fragile pattern:

```text
if event_id not in memory_cache:
    grant_30_more_days()
    cache.add(event_id)
```

It fails when caches wipe on restart, TTLs expire, or two replicas check concurrently. Replace with **unique constraints in the authoritative store**:

```text
UNIQUE (producer_id, event_id)
UNIQUE (tenant_id, subscription_id, billing_cycle_id, effect_type)
```

The first handles redeliveries of the **same event**; the second guards the **business effect** even when two distinct event IDs point to one settlement.

When a duplicate `event_id` carries a differing payload digest, treat it as an **integrity/source conflict**, never silently ACKing it as a benign duplicate. A genuine redelivery matches the previously verified payload and scope.

### 9.4. ACK timing and common failures

| Failure point | Consequence | Invariant to preserve |
| --- | --- | --- |
| Before opening transaction | Broker will retry | Zero local effects |
| After writes, before commit | Transaction rolls back | Retry executes cleanly |
| After commit, before ACK | Message redelivered | Inbox and ledger block duplicate effect |
| ACK before commit | Message lost on DB error | **Never do this** |
| Concurrent consumers | Both workers view event as "new" | Unique constraint / CAS arbitrates |
| Invalid schema or signature | Poison message | Quarantine and alert, zero effects |
| Transient dependency failure | Redelivery/backoff | Avoid overload retry loops |
| Revision gap / tenant mismatch | Ambiguous or invalid context | Hold/reconcile rather than granting |

## 10. Out-of-order events, leases, and state consistency

### 10.1. Multiple workers claiming the same subscription

TTL-based distributed locks do not guarantee mutual exclusion. Worker A can pause past lease expiry while Worker B acquires the lock. **Fencing tokens** help only if the side-effect target **verifies the token**; an email provider lacking fencing support will not reject stale calls.

Combine:

- Claims using compare-and-swap or aggregate-level transaction locks.
- Monotonically increasing revisions; reject invalid state transitions.
- Unique business ledgers and durable inbox deduplication.
- External idempotency keys where providers support them.
- Monitoring concurrent attempts on the same operation and reconciling contention.

### 10.2. When revocation arrives before settlement

Suppose Entitlement stands at `REVOKED` revision 28 when `payment_settled` revision 27 arrives. Blindly applying stale content could **re-grant access against policy**.

Proper design:

1. Record historical settlements in the ledger if required, never overwriting current active rights with stale events.
2. Verify revisions against authoritative Subscription/Billing sources.
3. Permit only explicitly defined transitions—reactivation requires a **new business operation** and fresh authorization.
4. On revision gaps, hold or sync authoritative snapshots rather than "fast-forwarding" recklessly.
5. Audit skip/reconciliation reasons so genuine payments are never silently dropped.

### 10.3. Fresh events with invalid business effects

Even the latest revision is insufficient: a `payment_settled` for Tenant B's subscription must never entitle Tenant A's user. Cross-check owner/tenant relationships, order/payment references, plans, and cycles in the authoritative DB.

**Least privilege** dictates services write only to authorized scoped resources rather than holding system-wide root credentials simply because "the broker verified signatures."

## 11. External side effects: notifications and refunds

### 11.1. Notifications need separate idempotency

If Entitlement commits a grant, sends an email, and crashes before ACKing, retries can resend the email even though the grant did not duplicate. Mitigate via:

1. Writing `notification_outbox_intent` **in the same transaction** as the business effect.
2. Keying by `(operation_id, notification_type, recipient_scope)`.
3. Supplying the same provider operation key across retries when supported.
4. On timeout with unknown outcome, hold in `UNKNOWN` or reconcile.
5. Never promising "strictly one email" unless the provider offers matching guarantees.

A `202 Accepted` from an email provider may mean only queued acceptance—**not proven delivery or receipt**.

### 11.2. Refunds and compensation

When a payment refunds, `refund_settled` must undergo the same verification as settlement, bound to the **exact payment operation and billing cycle**.

Never revoke all of a user's entitlements over one refunded cycle if they hold other subscriptions. A refund is a **distinct business operation** with its own dedup key and audit—not an atomic rollback of prior side effects.

## 12. Defense in depth for brokers, keys, and data

### 12.1. Least privilege by role

| Principal | Required permissions | Must not hold by default |
| --- | --- | --- |
| Billing producer | Publish billing topic, sign in-scope events | Publish arbitrary admin topics |
| Outbox relay | Read committed outbox, publish to exact topic | Edit payment ledgers |
| Entitlement consumer | Consume designated topic, write scoped ledger | Sign Billing events or mutate provider transactions |
| Notification consumer | Process eligible notifications | Grant/revoke course access |
| Broker administrator | Audited infrastructure management | Read all application secrets |
| Security investigator | Scoped read of events/audits per case | Arbitrary edits to business ledgers |
| DLQ replay operator | Scoped replay per ticket/approval | Bypass integrity/authorization checks |

Avoid sharing one service account across services to "simplify IAM"; compromising one service then lets attackers spoof origins or touch out-of-role data.

### 12.2. Confidentiality differs from integrity

Signatures do not encrypt payloads. A valid-origin message can still leak PII to personnel reading brokers or DLQs. Conversely, encryption does not replace authorization and anti-replay.

Protect data via:

- Minimizing event payloads: pass business references instead of full customer profiles.
- TLS/mTLS on channels, encryption at rest, and end-to-end encryption where threat-modeled.
- Broker ACLs/consumer group permissions, quotas, and DLQ read controls.
- Protecting signing/private/HMAC secrets; keep out of source, logs, and images.
- Logging only safe event/operation IDs, types, revisions, reason codes, and verification outcomes.
- Proper retention/cleanup; never purge business ledgers prematurely and let replays create fresh effects.

### 12.3. Fail-safe matrix

| Error or anomalous input | Safe handling |
| --- | --- |
| Invalid signature | Reject/quarantine, alert, create **zero** grants |
| Key outside trust policy | `UNKNOWN`/`REJECT`, never fetch sender-suggested arbitrary keys |
| Unsupported schema | Quarantine or reviewed compatibility path; never default permissive |
| Duplicate `event_id` with altered digest | Alert conflict and investigate; never ignore silently |
| DB tenant/aggregate mismatch | Block business effect, audit mismatch |
| Payment state unverifiable | Hold or reconcile; never grant access |
| Consumer DB/inbox unavailable | Never store grants in memory cache and ACK |
| Policy service timeout | Scope-limited fail-safe, never `allow all` |
| Massive queue backlog | Backpressure, rate limits, alerts; never disable verification |
| Stale event revision | Never overwrite newer state; obey state machine |
| DLQ replayed | Re-apply identical integrity, scope, dedup, and revision checks |

**Fail closed** should stay scoped. Entitlement failing to issue **new** grants must not halt unrelated platform features unnecessarily.

## 13. Testing integrity, replay, concurrency, and crashes

### 13.1. Negative tests for provenance and bytes

| Test | Input | Expected result |
| --- | --- | --- |
| Payload altered by one byte post-signing | Invalid MAC/signature | Reject; zero effects |
| Altered `tenant_id`/`event_type` | Mismatched context | Signature/scope check rejects |
| Valid signature from unauthorized signer | Key outside producer allowlist | Reject per trust policy |
| Unsupported algorithm | Unknown scheme or `none` | Reject |
| `key_id` points to attacker URL | Message-supplied key location | Never fetch or trust that URL |
| Oversized event | Huge payload or deep nesting | Bounded rejection without exhausting resources |
| Duplicate JSON keys | Parsers may disagree | Strict schema/canonicalization rejects |
| Valid signature for different tenant's sub | Wrong business scope | Zero grant, audited |
| Producer on topic A publishes to topic B | Exceeds ACL scope | Blocked at broker and consumer |
| Signature with revoked old key | No longer trusted | Reject/quarantine per policy |

### 13.2. Negative tests for dedup and authorization

| Test | Input | Expected result |
| --- | --- | --- |
| Same `event_id` delivered 20 times | Normal redelivery | Single logical business effect |
| Two `event_id`s for same cycle | Logical duplicate from producer | Business unique key prevents doubling |
| Same `event_id` with different payload | Integrity conflict | Alert; never treat as benign duplicate |
| Two replicas receive same event | Inbox/ledger race | Atomic uniqueness preserves invariant |
| Rev 28 revoke arrives before rev 27 settle | Out-of-order | Access never resurrected |
| Revision gap | Missing prior event | Hold/reconcile |
| DLQ replay days later | Historical event | Re-verified and state-checked |
| Inbox TTL expired | Late replay | Business ledger still blocks effect |
| Two cycles with identical monetary amount | Two valid business operations | Never falsely deduplicated together |
| Message tenant A targeting resource B | Scope mismatch | Zero cross-tenant reads/writes |
| Notification provider timeout | Ambiguous outcome | Retry/reconcile per provider contract |
| Unauthorized manual admin event replay | Operational path | Blocked and audited |

### 13.3. Fault injection at exact inconsistency windows

```text
A. Billing crashes before DB commit
B. Billing crashes after committing payment + outbox, before response
C. Relay publishes then crashes before marking delivered
D. Consumer verifies then crashes before transaction
E. Consumer writes ledger then crashes before commit
F. Consumer commits inbox + ledger + notification outbox, crashes before ACK
G. Two consumers concurrently process the same business operation
H. Region failover redelivers older events
I. Subscription revoked between verification and grant commit
J. Key rotation or policy service unavailable
K. Payment provider accepts request then response times out
```

Collect evidence from databases, ledgers, inboxes, outboxes, mock provider sources, and audits. The objective is proving **attempts may multiply while permitted effects stay exact and within scope**.

### 13.4. Property-based invariant tests

```text
for any valid_or_invalid_event_sequence:
    inject_duplicates_delays_reordering_and_crashes()

    assert no_unverified_message_creates_entitlement()
    assert no_cross_tenant_effect_is_committed()
    assert at_most_one_activation_per_approved_cycle()
    assert old_revision_never_overrides_revocation()
    assert every_committed_effect_has_authoritative_operation_reference()
```

This is a testing model, not an absolute mathematical proof. Expand test corpora with operational scenarios: stale workers, canaries, batch jobs, DLQs, failovers, and credential rotation.

## 14. Observability, auditing, and runbooks

### 14.1. Metrics must separate events from business effects

| Metric or alert | Purpose | Note |
| --- | --- | --- |
| `message_signature_failures_total` | Catch wrong signers/bytes or broken key rotations | Never label with raw event IDs |
| `message_source_denied_total` | Detect out-of-scope producers/topics | Omit secrets and raw messages |
| `message_schema_rejects_total` | Catch version/mapping errors | Alert on unusual spikes |
| `consumer_duplicate_event_total` | Observe broker redeliveries | Duplicates do not inherently mean attacks |
| `business_duplicate_prevented_total` | Confirm business ledger blocks duplicate effects | Track per business scope, not just event ID |
| `aggregate_revision_gap_total` | Spot out-of-order events | Triggers reconciliation |
| `outbox_pending_age_seconds` | Spot delayed Billing emissions | Compare against business commits |
| `entitlement_unexpected_grant_total` | Catch grants deviating from baseline | Needs prompt investigation |
| `verification_unknown_total` | Track insufficient proof states | `UNKNOWN` is not `PASS` |
| `audit_freshness_lag_seconds` | Catch telemetry loss | "No logs" does not prove clean behavior |

### 14.2. Audit records free of secrets

```json
{
  "audit_type": "entitlement.effect.committed",
  "audit_id": "audit_demo_181",
  "event_id": "evt_demo_827d",
  "operation_id": "payment_demo_912",
  "producer_identity_verified": "billing-prod",
  "consumer_identity": "entitlement-prod",
  "tenant_ref": "tenant_demo_17",
  "subscription_ref": "sub_demo_405",
  "billing_cycle_ref": "cycle_demo_2026_12",
  "aggregate_revision": 27,
  "integrity_decision": "verified",
  "business_decision": "allowed",
  "effect": "activate",
  "result": "committed",
  "policy_revision": "entitlement-policy-demo-v4"
}
```

Values are illustrative only. `integrity_decision` must come from a **tested verifier**, never from `verified=true` inside the message. Gate audit reads by role and purpose; audit queries/exports themselves should be traceable.

### 14.3. Runbook upon detecting forged messages or duplicate grants

1. **Isolate within scope:** pause affected producers, consumers, or event types; never shut down unrelated flows needlessly.
2. **Preserve evidence:** event/operation IDs, digests, key IDs, producer identities, policy revisions, business ledgers, and timestamps.
3. **Inspect provenance:** broker ACLs, workload identities, signing keys, key rotation, outboxes, and provider settlements.
4. **Reconcile:** verify which subscriptions/cycles were genuinely paid vs. which entitlements were granted.
5. **Contain impact:** revoke compromised credentials, lock replay paths, and revoke unauthorized grants via audited operations.
6. **Check downstreams:** notifications, certificates, coupons, reward points, or other systems consuming the same event.
7. **Fix and verify:** update trust policies, parsers, state machines, unique ledgers, and negative/fault tests.
8. **Monitor recovery:** alert on signature failures, unexpected grants, and outbox/inbox lag during rollout.
9. **Update threat model:** add missed paths and review triggers whenever trust boundaries shift.

A signature failure might stem from rotation or schema bugs rather than an attacker. Regardless of cause, **never execute business effects** without valid evidence.

## 15. Practical exercise: signed events still grant wrong access

### 15.1. Context

A team currently runs:

- `billing-service` emits `payment_settled` with random `event_id`s.
- `entitlement-worker` checks HMAC over the **JSON payload**, then executes `subscription.remaining_days += 30`.
- The broker uses at-least-once delivery and allows DLQ replays.
- Billing, Entitlement, and Notification share **one common HMAC secret**.
- The consumer checks only that `subscription_id` exists, without matching tenant/cycle against an authoritative DB.
- The worker calls Notification API before committing DB, lacking an inbox or unique ledger.
- Policy service timeouts default to `allow=true`.
- Event rev 12 arrives after `subscription_revoked` rev 13.

The engineering team concludes: "TLS and HMAC solved both spoofing and duplicate messages."

### 15.2. Tasks

1. Identify at least **eight gaps or dangerous assumptions**.
2. Write two invariants for identity/integrity and three for idempotency/authorization.
3. Design an envelope binding type, tenant, aggregate, operation, cycle, and revision.
4. Propose replacing the shared HMAC so consumers can only verify per threat model.
5. Draft a consumer flow with inbox, unique ledger, and post-commit ACK.
6. Handle rev 12 arriving after revocation 13 without resurrecting access.
7. Specify crash/race/tenant/signature tests and acceptance evidence.
8. List residual risks even when integrity and ledgers PASS.

### 15.3. Reference analysis

**Core flaws:** shared HMAC lets every secret holder mint MACs; envelope not signed holistically; broker ACLs/producer rights unproven; consumer trusts tenant blindly; day-addition is non-idempotent; missing business unique key and atomic transaction; notification outside transaction lacks its own key; fail-open on policy timeout; stale events resurrect entitlements; DLQ replays skip state checks.

**Invariants:** only authorized Billing emits verified settlements; uncertain-origin messages yield zero side effects; at most one activation per cycle; grants always match tenant/plan/payment; stale events never overwrite revocations.

**Remediation:** verify producers via trust policy and asymmetric/scoped signing binding all security-relevant fields; cross-check Billing source of truth. Enforce unique business ledger keys, inbox dedup, state machine/revisions, notification outbox, and post-commit ACK. Ambiguous steps hold/reconcile rather than `ALLOW`.

**Evidence:** test two competing consumers, crash post-commit pre-ACK, bad signatures, same ID altered digest, tenant swaps, stale replays, failovers, and key rotations. Inspect ledgers, entitlement state, and audits—not just HTTP status codes.

**Residual risks:** signer compromise, Billing reading bad provider status, over-privileged workload tokens/roles, or schema changes shifting semantics; still requires least privilege, monitoring, incident response, and reviews.

### 15.4. Self-assessment questions

**Is an event passing signature verification delivered 100 times automatically safe?** Not enough. Durable event and business-scope idempotency, revision checks, and authorization are required.

**If the inbox already holds an `event_id` with a different payload digest, can we ACK it as a duplicate?** No. That is a conflict requiring rejection/quarantine and alerting.

**If the broker guarantees ordering within a partition, can we drop revision checks?** No. DLQs, multi-partition topics, failovers, and external state still require business revision/order checks.

**When an event cannot be verified due to a key-store timeout, should we accept it to drain the queue?** Never for sensitive privilege grants. Hold and report missing assurance rather than granting implicitly.

## 16. Common pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Equating TLS with end-to-end integrity | Intermediary brokers/producers can tamper with payloads | Trust boundaries, ACLs, and message-level protection per policy |
| Relying on accompanying checksums against spoofing | Attacker alters both payload and digest | Trusted MAC/signatures or authoritative provenance |
| Equating valid signature with authorization | Wrong tenant, payment, or plan possible | Authorization and authoritative state verification |
| Signing only `payload` | Type/tenant/topic headers swapped | Protect or independently verify full context |
| Trusting message-supplied algorithm/key URL | Attacker chooses trust root | Independent allowlists and trust stores |
| Sharing one HMAC across all consumers | Consumers can sign as Billing | Separate signing/verification capabilities or keys |
| Deduplicating only by `event_id` | Two event IDs trigger one effect | Business unique keys |
| Unlocked check-then-insert | Races across replicas | Unique constraints and transactions |
| ACKing before commit | Events lost on DB failures | ACK only after durable commit |
| Sending emails pre-commit | Hard-to-reverse side effects | Notification outbox and separate idempotency |
| Relying on fresh timestamps alone | Replayed/stale events still cause effects | Revisions, replay policies, and source state |
| Stale event overwrites revocation | Resurrects revoked access | State machines and aggregate revisions |
| Policy timeout allows access | Opens privileges during low assurance | Fail-safe handling and backpressure |
| DLQ replay skips validation | Injects stale/forged messages into sensitive flows | Reapply full verification and dedup |
| Short inbox TTL | Late replays create new effects | Durable business ledgers |
| Logging entire messages | Leaks sensitive data and secrets | Structured safe metadata, RBAC, retention |
| Relying on broker "exactly once" everywhere | External side effects and cross-DB boundaries still duplicate | Outbox/inbox/ledgers and reconciliation |

## 17. Pre-release review checklist

### A. Integrity and provenance

- [ ] Threat model covers producer, broker, consumer, DLQ, and failover.
- [ ] Producers can publish only to designated topics/event types/environments without broad shared credentials.
- [ ] Envelopes include schema, event ID, operation, tenant, aggregate, revision, and payload.
- [ ] Security-relevant fields are signed/verified or reloaded from authoritative sources.
- [ ] Key/signature policies enforce allowlists, identities, scopes, rotation, and revocation.
- [ ] Parsers reject ambiguous content, oversized payloads, and unsupported schemas.
- [ ] TLS/mTLS, ACLs, source validation, and integrity have explicit scopes distinct from authorization.

### B. Idempotency and state

- [ ] `event_id`, `business_operation_id`, and business effect keys are separated.
- [ ] Durable inbox/dedup detects matching event IDs with differing digests.
- [ ] Business unique constraints stop two event IDs from creating duplicate effects.
- [ ] Grants, inbox, and outbox commit atomically or under verified consistency semantics.
- [ ] ACK occurs post-commit; crashes, retries, and races have been tested.
- [ ] Late events cannot overwrite revocations or newer states.
- [ ] Revision gaps and unknown states hold/reconcile; never default to `ALLOW`.
- [ ] DLQ replays re-verify identity, integrity, authorization, and state.
- [ ] External side effects have idempotency/references and reconciliation workflows.
- [ ] TTL/retention settings prevent late replays from duplicating business effects.

### C. Operations, evidence, and security

- [ ] Producers, relays, consumers, replay operators, and admins hold least privileges.
- [ ] No secrets, tokens, or sensitive payment details appear in brokers/DLQs/logs.
- [ ] Alerts exist for signature failures, schema rejections, unknowns, duplicates, gaps, unexpected grants, and outbox lag.
- [ ] Audits link events, operations, source identities, state transitions, and policy revisions.
- [ ] Tampering, spoofing, replays, key rotations, crashes, concurrency, cross-tenant, and rollbacks tested.
- [ ] Evidence binds artifacts, config/trust policy revisions, environments, and release gates.
- [ ] Runbooks exist for isolating producers, revoking keys, and reconciling/revoking bad grants.
- [ ] Residual risks, owners, and re-review triggers documented for trust boundary or schema changes.

## Conclusion

**Message integrity and idempotency** are complementary defensive layers in distributed services. Integrity/authenticity assures consumers of **verified provenance and untampered payload/context**; authorization and authoritative business sources confirm **whether the message may trigger that specific effect**; inboxes, business ledgers, unique constraints, transactional outboxes, and state machines guarantee **retries, replays, crashes, and out-of-order arrivals never duplicate or revert privileges**. Neither a lone signature, an "exactly once" broker claim, nor an in-memory dedup cache solves the whole problem. Combining strict boundary checks, least privilege, secure defaults, defense in depth, fail-safe handling, and fault testing lets services collaborate safely while upholding security and business invariants.
