# Consumer scope: scoping data per consumer in API and messaging systems

## Learning objectives

After this lesson, learners can:

1. Explain **consumer scope**: which consumer receives **which message types, tenants, resources, fields, purposes, and at which times**.
2. Distinguish authentication, broker ACLs, subscriptions, consumer groups, OAuth scopes, record authorization, data classification, and data minimization.
3. Analyze oversharing via full payloads, fan-out, shared topics, wildcard subscriptions, headers, CDC before-images, DLQs, retries, replays, logs, caches, and webhooks.
4. Build producer–consumer contracts with purpose-bound schemas, field allowlists, verified tenant bindings, and recipient classifications.
5. Compare topics split by data class/tenant, filtered projections, event gateways, consumer-side checks, and encrypted payloads.
6. Design onboarding, approval, schema drift detection, revocation, offboarding, retention, and deletion propagation.
7. Apply these patterns using Spring Boot, Kafka-style brokers, webhooks, transactional outboxes, CDC, SQL, YAML, Mermaid, Gherkin, and tests.
8. Test wrong tenants/consumers, unknown fields, expired subscriptions, retries/DLQs/replays, revoked consent, and downstream copies.
9. Preserve functionality for legitimate consumers without transmitting out-of-purpose data.
10. Report evidence per boundary and state the limits of revoking a message once it reaches a recipient.

> **Thesis:** In asynchronous architectures, a consumer can receive and persist a message before business logic decides to ignore it. **Filtering after receiving a raw payload does not prevent disclosure to that consumer.** Scope must be enforced before or at a trusted distribution boundary; consumer-side checks are supplementary defense.

This lesson belongs to the **APIs and messaging** chapter of module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. The module addresses governing data classification and minimization from inventory and sensitivity labeling through purposes, sharing scopes, masking, retention, deletion, and protecting logs, copies, and test data across the full lifecycle.

**Scope:** Examples involving Kafka/Spring Boot, SQL, YAML, and permissions are conceptual patterns or pseudocode, **not drop-in runnable configs**. Broker privileges, OAuth scopes, field filtering, retention, and deletion must be verified against concrete product versions, contracts, and policies.

## 1. What is consumer scope?

A **consumer** is any workload, application, agent, webhook recipient, partner, or end user receiving data from a producer, API, or message channel. **Scope** defines the exact boundary within which the consumer may access and use data for an approved workflow.

~~~text
Consumer: DELIVERY_STATUS_WORKER
Identity: verified delivery-service workload
Purpose: notify assigned delivery status
Tenant: approved tenant scope
Resource: currently assigned orders only
Event type: ORDER_DELIVERY_STATUS_CHANGED
Fields: opaqueOrderRef, deliveryState, safeEventTime
Forbidden: paymentToken, fullAddress, supportNote
Destination: approved delivery-service queue
Retention: bounded processing window and minimal audit
Revoke: stop new delivery and recheck delayed/replayed work
~~~

This is illustrative; not every delivery use case excludes addresses. When a consumer genuinely needs delivery addresses, create a **dedicated projection**, bound to active assignments, authorization, recipient identity, and expiry.

### 1.1. Not just a topic name

An `orders.events` topic may carry multiple event types, tenants, and fields. Topic `READ` grants clients access to channel data per broker capabilities; it never implies the consumer is authorized to inspect every individual field.

### 1.2. Scope has two dimensions

- **Delivery scope:** Which bytes travel to a destination or identity.
- **Use scope:** Once received, how data is processed, stored, exported, and reused for what purposes.

A recipient may receive bytes properly on a technical level yet reuse them beyond purpose. Both technical controls, contracts, and data lifecycles are required.

### 1.3. Receiving is disclosure

Once a raw email reaches consumer A, A has received the data even if its handler drops the field. You cannot fix it with an instruction to “ignore email” after the email already entered memory, retry queues, or logs.

### 1.4. Actionable enforcement outcomes

~~~text
ALLOW_MINIMAL_PROJECTION
ALLOW_SCOPED_FULL_PAYLOAD
DENY_DELIVERY
REDACT_BEFORE_DELIVERY
REQUIRE_APPROVAL
HOLD_FOR_REVIEW
UNKNOWN_POLICY
~~~

`UNKNOWN` never defaults to `ALLOW` for sensitive data.

## 2. Distinguishing authorization layers

| Layer | Question answered | What it does not guarantee on its own |
|---|---|---|
| Authentication | Who is the consumer? | Per-record access rights |
| Workload IAM | Which principal is connecting? | Valid processing purpose |
| Broker ACL | May it `READ` topic/queue/group? | Tenant/field authorization |
| Subscription | Which routing keys/event types does it want? | Legitimate business authority |
| Consumer group | How are workloads/offsets coordinated? | Security data isolation |
| OAuth/API scope | Which endpoints/actions can be called? | Shared scope across brokers and downstream |
| Tenant/resource ACL | Which records are allowed? | Absence of excess fields in payloads |
| Data classification | How sensitive is each field? | Whether the consumer has purpose to receive it |
| Purpose-bound contract | Which schema/recipients are valid? | Whether runtime actually enforces it |
| Egress policy | Where is data sent? | That recipients retain within limits |
| Consumer checks | Is data used properly post-receipt? | Preventing prior raw delivery |

### 2.1. Broker ACLs are necessary yet insufficient

If messages for 20 tenants share one topic and consumer A has topic `READ` while filtering tenants inside its handler, the broker already handed consumer A raw bytes for all other tenants. Split channels or filter at a trusted server boundary **before delivery** whenever scopes diverge.

### 2.2. Consumer groups are not security boundaries

In Kafka-style semantics, group IDs coordinate partitions and offsets. Different groups can read the same topic whenever ACLs permit. Naming a group after a tenant ID creates zero record-level isolation.

### 2.3. Consumer checks still matter

Even after receiving minimal payloads, consumers must verify assignment, event version, idempotency, and current purpose before side effects as defense in depth.

### 2.4. API scopes do not transfer automatically to event streams

`GET /orders/{id}/status` may verify ownership per request. An `ORDER_UPDATED` topic broadcasting all tenants does not inherit HTTP API authorization automatically.

## 3. Threat model: what can each consumer receive?

### 3.1. Actors

Producers; event gateways; broker administrators; consumer workloads; external webhook partners; BI/AI subscribers; support/developers; replay/DR operators; and attackers holding credentials or manipulating routing.

### 3.2. Assets

Customer emails, phones, addresses, locations; order, payment, and support records; tokens and secrets; fraud scores; cross-tenant data; metadata headers and trace baggage; warehouse/cache/embedding copies; and subscriber configs.

### 3.3. Typical failure modes

1. Wildcard subscriber enabled for debugging ingests all customer events.
2. Support service `READ`s full order topic and logs payment metadata.
3. Consumer A filters tenants only after deserializing tenant B payloads.
4. CDC before-images holding emails flow to analytics vendors.
5. Webhook retries send payloads after user permissions are withdrawn.
6. DLQs keep raw messages longer than active topics.
7. Dormant consumer groups retain `READ` grants and later replay historical data.
8. Serializers auto-emit newly added sensitive entity fields.
9. Trace headers leak customer identifiers despite masked bodies.
10. Restores/replays recreate deleted or restricted records.

### 3.4. The decisive question

**Who can observe bytes before policy checks run?** That is the boundary you must guard; checking `tenantId` in a handler post-poll never erases raw data already delivered to that consumer.

## 4. End-to-end consumer scope architecture

~~~mermaid
flowchart TD
    A["Domain event in source app"] --> B["Trusted identity, purpose, classification"]
    B --> C["Field and resource minimization"]
    C --> D["Recipient/subscription policy"]
    D --> E{"Approved?"}
    E -- "No or unknown" --> X["Block or review, safe audit"]
    E -- "Yes" --> R["Scoped topic, queue or webhook"]
    R --> F["Broker ACL and channel isolation"]
    F --> G["Authenticated consumer"]
    G --> H["Current-use and idempotency checks"]
    H --> I["Approved downstream representation"]
    I --> L["Retention, deletion, restore reconciliation"]
    B --> P["Policy and schema catalog"]
    P --> D
~~~

### 4.1. Enforcement points

- **Producer:** Never emit fields unnecessary for all recipients on that channel.
- **Event gateway:** Selects recipients, projections, and versions.
- **Broker:** Topic/queue ACLs, transport security, and resource isolation.
- **Consumer:** Current authorization, permitted usage, and idempotency.
- **Downstream:** Query, export, and retention controls once messages become new copies.

### 4.2. Do not push everything onto consumers

Consumer-side DLP does not prove raw bytes never reached the consumer. Producer-first projections and channel segmentation minimize exposure before delivery.

### 4.3. Broker filtering depends on product capabilities

Not every broker supports field-level or per-record ACLs. Where scopes differ, use separate topics/queues or a trusted router producing **narrow payloads per audience**.

### 4.4. Identity is more than a client name

Authenticated workload certificates or service identities form the trust anchor. Self-asserted `consumerName` headers grant zero authority.

## 5. Consumer identity and binding

~~~text
service_name = delivery-worker
consumer_group = delivery-worker-v3
topic = orders.status.delivery
client_id = delivery-worker-instance-4
authenticated_principal = workload:delivery-service/prod
approved_subscription_ref = delivery-status-notifications
~~~

Group, topic, and `client_id` prove zero authority when chosen by clients.

### 5.1. What policies bind

- Authenticated principal and environment.
- Tenant and resource ownership from authoritative stores.
- Purpose, action, and event schema.
- Permitted topics, queues, and routing keys.
- Permitted fields, retention, and downstream destinations.
- Credential expiry, rotation, and revocation.
- Approval and current policy version.

### 5.2. Client-provided roles are not authority

A service setting header `role=ADMIN` or `clientId=security-audit` must never unlock export privileges.

### 5.3. Per-workload identities

Avoid one shared super-consumer credential across all services—it blocks granular revocation and purpose auditing. Assign distinct principals per environment and consumer.

### 5.4. External partners

Partner webhooks must receive strictly active-assignment projections. Never grant partners `READ` access to internal full topics when narrow signed authorized webhooks achieve the goal.

## 6. Policy dimensions

~~~text
Decision = Policy(
  authenticatedConsumerPrincipal,
  approvedBusinessPurpose,
  eventType,
  tenant, resource, currentRelationship,
  fieldLabels, dataClassification,
  channel, externalRecipient,
  environment, region,
  time, policyVersion, restrictions
)
~~~

### 6.1. Separate distinct actions

`SUBSCRIBE`, `READ_EVENT`, `PROCESS`, `STORE`, `EXPORT`, `REPLAY`, `SHARE`, and `DELETE` are separate actions. `ALLOW SUBSCRIBE` never implies `ALLOW EXPORT` or `RETAIN FOREVER`.

### 6.2. Relationships evolve

Partner A held assignment for order X today, yet X may reassign to Partner B before processing completes. Verify authoritative assignment right before sensitive actions and bound stale windows per policy.

### 6.3. Purpose-specific grants

Operations consumers receiving status updates do not gain license for marketing profiling or AI training. New purposes require distinct reviews, legal grounds, and recipients.

### 6.4. Time and versions

Grants have effective windows and approval revisions; replays must never rely on legacy `ALLOW` decisions to bypass current restrictions where current entitlement governs.

## 7. Data classification and field necessity

~~~json
{
  "eventType": "ORDER_STATUS_CHANGED",
  "tenantRef": "DEMO_TENANT_A",
  "orderRef": "DEMO_ORDER_A",
  "status": "SHIPPED",
  "customerEmail": "privacy-a@example.invalid",
  "paymentSecret": "FAKE_TEST_SECRET_NOT_VALID"
}
~~~

If consumers only need status, strip the last two fields prior to delivery. Values shown are synthetic and non-functional.

### 7.1. Minimal event

~~~json
{
  "eventType": "ORDER_STATUS_CHANGED",
  "schemaVersion": 2,
  "tenantRef": "DEMO_TENANT_A",
  "orderRef": "DEMO_ORDER_A",
  "status": "SHIPPED",
  "occurredAt": "2026-01-01T00:00:00Z"
}
~~~

`orderRef` and `tenantRef` stay linkable: minimal never automatically equals `PUBLIC`.

### 7.2. Field scope examples

| Field | Operations | Assigned delivery | Fraud | Public analytics |
|---|---|---|---|---|
| `opaqueOrderRef` | Scoped | Scoped | Scoped | Excluded by default |
| `orderStatus` | Yes | Yes | When needed | Aggregate |
| `customerEmail` | Excluded by default | Approved channel if needed | Excluded by default | No |
| `shippingAddress` | No | Dedicated active delivery purpose | Excluded by default | No |
| `paymentToken` | Never emit | Never emit | Never emit | Never emit |
| `fraudScore` | No | No | Authorized only | No |
| `eventTime` | When needed | When needed | When needed | Appropriate time bucket |
| `supportNote` | No | No | Case review if needed | No |

### 7.3. Unknown fields

New `rawLocationHistory` or `taxId` fields must never auto-serialize to legacy subscribers via generic serializers. CI and runtime drift gates reject/quarantine them before egress.

### 7.4. Metadata is sensitive too

Record IDs, timestamps, debug context, routing keys, and error reasons disclose identities and behavior. Inspect headers, topic keys, and traces too.

## 8. Producer-first minimization

~~~java
// Anti-pattern: sends every current/future field.
publisher.publish("orders.events", customerOrderEntity);
~~~

### 8.1. Typed DTOs

~~~java
record OrderStatusChangedV2(
    String tenantReference,
    String orderReference,
    String status,
    Instant occurredAt
) {}
~~~

Construct DTOs from authoritative state with explicit fieldsets rather than serializing JPA entities or raw HTTP requests.

### 8.2. Audience-specific projections

~~~text
Domain change
  -> Operational: orderRef, status
  -> Delivery: deliveryRef, safe state, assigned stopRef
  -> Fraud: authorized risk signal, policyRef
  -> Analytics: approved aggregate or coarse dimensions
~~~

### 8.3. Trade-offs

More projections require extra schema governance yet shrink exposure and simplify per-audience retention and ACLs. You do not need one topic per single consumer; group consumers sharing identical privileges, purposes, and fieldsets.

### 8.4. Safe provenance

Retain `sourceEventRef`, `fieldsetRef`, `schemaVersion`, and `policyVersion` for auditing without logging full payloads.

## 9. Topology: shared channels vs. purpose-scoped channels

### 9.1. Shared full-topic anti-pattern

~~~text
orders.all-events
  -> support
  -> delivery
  -> analytics
  -> marketing
  -> fraud
~~~

If the topic holds full customer records, every `READ` principal receives far more fields than necessary.

### 9.2. Purpose-scoped design

~~~text
orders.status.operational
orders.delivery.assigned
orders.fraud.restricted
orders.analytics.aggregate
~~~

Each topic/queue enforces its own schema, access, audience, and retention. Channel names enforce nothing on their own if broker ACLs still permit wildcard reads.

### 9.3. Trusted gateway

~~~mermaid
flowchart TD
    D["Internal domain event"] --> G["Trusted projection gateway"]
    G --> P["Operational projection"]
    G --> R["Restricted fraud projection"]
    G --> A["Aggregated analytics projection"]
    P --> Q1[("Operational topic")]
    R --> Q2[("Restricted topic")]
    A --> Q3[("Analytics channel")]
    Q1 --> C1["Operations identity"]
    Q2 --> C2["Fraud identity"]
    Q3 --> C3["Analytics identity"]
~~~

### 9.4. Shared multi-tenant topics

If consumer A lacks tenant B rights yet can `READ` a shared topic holding B, tenant headers cannot protect B. Use physically/logically isolated channels or server-side trusted filtering before clients read—verifying filtering executes **prior to byte delivery**.

### 9.5. Partitions are not security fences

Partitioning by tenant helps locality and ordering, yet any topic-`READ` principal reads across partitions per broker permissions. Never use partitioners as sole authorization.

## 10. Broker ACLs, consumer groups, and channel permissions

### 10.1. Kafka-style brokers

Principals need `READ` on topics/groups plus metadata permissions per config. Broker ACLs operate at resource granularity and know nothing of whether `customerEmail` inside payloads is authorized.

### 10.2. Consumer groups

Consumer groups balance partitions and offsets; multiple groups read the same topic whenever ACLs permit. Putting a tenant ID in a group name creates zero per-record ACLs.

### 10.3. Queue-based systems

In RabbitMQ/SQS-style systems, bindings, routing keys, and resource policies restrict deliveries. Wildcard bindings, shared DLQs, and broad admin grants break scope. Test effective topologies, not just diagrams.

### 10.4. Least privilege per action

Consumer principals receive `READ` only on approved channels/groups; producers receive `WRITE` only on approved channels; operator actions (`DELETE`/`ALTER`/`CREATE`) remain excluded from consumers. Separate identities per environment.

### 10.5. Internal broker copies

Replication, segment retention, snapshots, and managed provider backups retain raw copies. Consumer scope reviews must address lifecycles and provider assurances, not client permissions alone.

## 11. Subscription inventory: know who listens to what

### 11.1. Why an architecture diagram isn't enough

Topics accumulate active consumer groups, dormant groups keeping ACLs, IaC-provisioned workloads, and partner connectors. **Intended subscribers** on paper diverge from **effective principals** able to `READ`.

### 11.2. Subscription registry

~~~text
subscriptionReference
authenticatedPrincipal
ownerTeam
consumerApplicationAndEnvironment
approvedPurpose
allowedEventTypes
allowedTopicQueueNames
tenantAndResourceScope
fieldSetAndSchemaVersion
classificationCeilingAndExplicitRestrictions
allowedDownstreamRecipients
retentionPolicyRef
effectiveStartAndEnd
approvalReference
policyVersion
reviewDue
runtimeObservedConnectionsAndOffsets
~~~

### 11.3. Reconcile the registry with runtime reality

Audit IAM ACLs, broker topics/queues, consumer group memberships, service accounts, webhook configs, and IaC. Flag any unlisted `READ` principal as **`UNAPPROVED_EFFECTIVE_ACCESS`**, not merely an “unknown subscriber.”

### 11.4. Dormant consumers still pose risks

Stopped consumer groups can resume reading historical retention windows whenever restarted. Offboarding must revoke permissions, credentials, DLQ/replay access, and downstream copies.

### 11.5. Keep raw customer data out of the subscription registry

Registries need only safe references, fieldset names, and policy decisions. Because customer/tenant relationships remain linkable, protect metadata with IAM and retention too.

## 12. Event schemas and consumer contracts

### 12.1. Producer schemas differ from consumer entitlements

Event schemas list fields a payload may carry. **Consumer contracts** define subsets per purpose/actor/recipient and bound usage. Schema checks validate types—never recipient rights.

### 12.2. Versioned contract

~~~yaml
contract_id: ORDER_STATUS_DELIVERY_V2
producer: ORDERS_SERVICE
consumer_principal_ref: DELIVERY_WORKLOAD_PROD
purpose: NOTIFY_ASSIGNED_DELIVERY
event_type: ORDER_STATUS_CHANGED
schema_version: 2
allowed_fields:
  - orderRef
  - deliveryRef
  - status
  - occurredAt
forbidden_fields:
  - paymentToken
  - customerEmail
  - internalFraudScore
tenant_rule: VERIFIED_ACTIVE_ASSIGNMENT
destination_channel_ref: DELIVERY_STATUS_SCOPED
retention_policy_ref: DELIVERY_EVENT_RETENTION_V1
approval_state: NEEDS_REVIEW
~~~

This illustrative contract does not enforce runtime by itself. `NEEDS_REVIEW` blocks emitting live production data.

### 12.3. Forward compatibility and field creep

Serializers and schema formats tolerate unknown fields or defaults. Legacy consumers ignore new fields during parsing while **still receiving those bytes on the wire**. Schema evolution must govern **delivery fieldsets**, not parser survival alone.

### 12.4. Envelopes vs. payloads

Envelopes carry `eventType`, `eventId`, `tenantRef`, `occurredAt`, `schemaVersion`, and `correlationRef`; payloads carry domain fields. Both require classification and allowlists because headers/keys leak info too.

### 12.5. Avoid magic free-text fields

Generic `details` or arbitrary JSON `metadata` bags silently absorb emails, notes, tokens, and linkable attributes. Enforce dedicated schemas, size caps, type bounds, and format-aware checks per threat model.

### 12.6. Unknown field handling

When policy lacks classification for a new field, quarantine/reject or project safely prior to publication. Never allow wildcard pass-through simply because producers and consumers both parse cleanly.

## 13. Headers, routing keys, and tracing metadata are data too

### 13.1. Body masked while headers still leak

~~~text
topic = orders.status
key = privacy-a@example.invalid
headers:
  x-customer-email: privacy-a@example.invalid
  authorization: FAKE_TEST_BEARER_NOT_VALID
  trace-baggage: customerAddress=FAKE_PRIVATE_ADDRESS
body:
  orderStatus = SHIPPED
~~~

Even with minimal bodies, broker keys and headers flow into retention logs, metrics, replay tooling, and consumers.

### 13.2. Safer routing keys

Use reviewed opaque routing references instead of raw personal IDs. Still, opaque IDs stay linkable—never label them public where lookup tables or cross-topic correlation exist.

### 13.3. Trace baggage and correlation

Never propagate raw emails, phones, session tokens, or customer records in `baggage`. Use safe `requestRef`/`traceRef` governed by IAM, retention, and cardinality rules.

### 13.4. Schema registries and metadata endpoints

Registries store field names, docs, and examples. Never put real records or secrets inside schema examples, docs, or sample payloads shared widely across teams.

### 13.5. Error headers and retry labels

DLQ `errorReason` headers often capture raw exceptions or serialized payloads. Emit safe `reasonCode`s and references instead of raw messages.

### 13.6. Verification

Inspect actual serialized bytes across **topic keys, headers, bodies, and tracing metadata**, not business DTOs alone.

## 14. Fan-out: every distribution creates a data copy

### 14.1. One event spreads across many destinations

~~~mermaid
flowchart LR
    P["Order domain event"] --> G["Policy projection gateway"]
    G --> Q1[("Operations queue")]
    G --> Q2[("Delivery queue")]
    G --> Q3[("Analytics stream")]
    G --> Q4[("Audit events")]
    Q1 --> C1["Operations service"]
    Q2 --> C2["Delivery worker"]
    Q3 --> C3["BI pipeline"]
    Q4 --> C4["Security audit"]
    C2 --> W["Partner webhook"]
    C3 --> D[("Warehouse and reports")]
~~~

Every arrow marks a copy and recipient. One publish spawns copies across brokers, consumer caches/DBs, partners, warehouses, logs, backups, and offline exports.

### 14.2. Purposes do not transfer across fan-outs

Operations needs SLA metrics, delivery partners need active dispatch states, and fraud engines need restricted risk signals. Never treat one broad JSON payload as mandatory for all subscribers.

### 14.3. “Write once” still entails multiple recipients

One topic serves multiple consumer groups. Calling something an “event bus” never waives per-recipient review duties.

### 14.4. Downstream transforms strip lineage

Consumers converting events into CSVs, AI summaries, or feature stores often drop source classifications. Propagate metadata/policy versions alongside outputs and lifecycles.

### 14.5. Replays and fan-out widen blast radius

Long retention and replay APIs extend how long consumers read and clone data. Separate `REPLAY`/`EXPORT` permissions from live consumption rights.

## 15. Consumer-side filtering: helpful yet bounded

### 15.1. Filtering after polling

~~~java
// Anti-pattern for confidentiality from the receiving workload:
if (!message.tenantRef().equals(myTenant)) {
    return;
}
~~~

Once the workload receives tenant B's raw bytes, data has already crossed networks, client buffers, traces, retries, and potential logs. Post-poll filtering cuts secondary misuse without **preventing disclosure at delivery**.

### 15.2. Filtering at trusted gateways/brokers

Servers checking tenant/resource/fieldset prior to enqueueing into per-consumer queues—or emitting authorized projections—protect confidentiality between consumers.

### 15.3. Consumer checks for current state

Even after scoped delivery, consumers still check:
- Does the message match current assignments and purposes?
- Has the event version been superseded?
- Was the user/record deleted or restricted?
- Has task idempotency already executed?
- Are outbound recipients still authorized?

### 15.4. Per-recipient encryption

Encrypting subsets per consumer limits plaintext readers given sound key custody. Yet it never replaces auth, payload minimization, routing, retention, or key governance—and unprotected email headers still leak on encrypted topics.

### 15.5. Fail-safe when verifiers are unreachable

If consumers cannot validate live entitlements, never push raw events to webhooks or out-of-purpose stores. Defer/retry cleanly in bounded protected storage with alerts—never dump raw payloads into shared DLQs indefinitely.

## 16. Multi-tenant consumer isolation

### 16.1. Isolation patterns

- Dedicated channels/namespaces per tenant.
- Shared brokers with isolated topics/queues per tenant cohort.
- Shared internal topics readable solely by trusted processors projecting per-tenant outputs.
- Multi-tenant consumers bound via verified account/workload mappings.
- External partners limited to scoped webhook/API projections.

Operational costs vary across models; the core metric is **which principals can physically read another tenant's bytes**.

### 16.2. Tenant headers never enforce policy

~~~text
Message headers: tenantRef=DEMO_TENANT_B
Consumer config: tenantRef=DEMO_TENANT_A
Handler drops B after poll.
~~~

If A holds `READ` on the shared topic, A still suffered wrong-tenant exposure at its delivery boundary. Use trusted pre-delivery filtering or isolated channels.

### 16.3. Cross-tenant resource references

Events often carry `orderRef` and `assignedPartnerRef`. When enriching from databases, enforce verified partner/tenant bindings rather than trusting IDs inside messages as read grants.

### 16.4. Tenant migrations

When tenants move regions, accounts, or services, dormant consumers or legacy topics retain old data and ACLs. Migrations must revoke stale readers, halt fan-out, reconcile backlogs/caches, and inventory copies.

### 16.5. Per-tenant rate limits do not isolate data

Rate limits curb abuse, yet one wrong-tenant message remains a breach. Test direct reads and wildcard subscriptions under mismatched principals.

### 16.6. Test positive cases too

Verify legitimate tenant A consumers still process approved A events while receiving zero B events—never celebrate “no B received” if the pipeline simply broke.

## 17. Scoping by recipient and active relationships

### 17.1. Consumers are workloads; recipients can be individuals

An internal delivery worker receives events to notify customers. Never let workers dispatch raw profiles to arbitrary emails/phones suggested by models or unverified producers.

### 17.2. Authorized recipient resolution

~~~text
Input:
  trusted eventRef, orderRef, eventType
Lookup:
  authoritative order-owner or active assignment
Policy:
  purpose, channel and verified recipient reference
Output:
  safe templated payload with approved fields
~~~

### 17.3. Time-bounded assignments

If an order reassigns away from Partner A, stale queued messages grant A zero ongoing rights. Verify active assignments **before external side effects**, and govern historical data sent while A held valid access.

### 17.4. Consent and preferences

Marketing consumers reach only eligible users. Operational or security notices follow distinct grounds under applicable policy and law—never collapse all permissions into one `subscribed` boolean.

### 17.5. Denial reasons can leak

Returning “blocked because customer is under investigation” exposes private state. Use safe generic error codes excluding sensitive attributes.

## 18. API scopes vs. messaging scopes: align without conflating

### 18.1. Request/response APIs

APIs authenticate callers and check authorization live per request, attaching record authorization, field projections, and response contracts cleanly to HTTP handlers.

### 18.2. Async publish/subscribe

Events emit at T1, consume at T2, and replay at T3 while actor and resource rights evolve. Define explicit **authorization time bases** rather than treating T1 grants as perpetual.

### 18.3. Event delivery vs. consumer lookups

Minimal events pass opaque IDs so consumers call authorized APIs for current details. This trims raw event sprawl while adding API coupling, replay semantics, and need-to-know checks.

### 18.4. OAuth scopes

API OAuth scopes permit service actions; bearer token scopes alone never authorize reading arbitrary DB rows or multi-tenant topics. Combine actor, tenant, resource, field, and purpose checks.

### 18.5. Streaming endpoints

SSE and WebSocket clients are consumers too. Authorize per channel and resource at subscription, check token expiry/revocation and pre-emit payloads—never authenticate only on initial handshake and stream everything freely.

### 18.6. Error and retry semantics

HTTP 403/404 from enrichment APIs signal lost access—never “retry using an admin token” to force delivery. Quarantine, drop, or no-op per business contracts and audit safely.

## 19. Webhooks: consumer scope crossing organizational boundaries

### 19.1. Webhooks are onward disclosures

Turning internal events into HTTPS POSTs to partners creates independent recipients with their own logs, storage, and backups. Review categories, purposes, regions, contracts, endpoint security, and retention.

### 19.2. Full-object anti-pattern

~~~json
{
  "event": "ORDER_UPDATED",
  "order": {
    "orderRef": "DEMO_ORDER_A",
    "email": "privacy-a@example.invalid",
    "paymentSecret": "FAKE_TEST_SECRET_NOT_VALID",
    "supportNotes": "FAKE_PRIVATE_NOTE"
  }
}
~~~

Partners needing only status must never receive entire order objects.

### 19.3. Minimal webhook

~~~json
{
  "eventId": "DEMO_EVENT_A",
  "type": "ORDER_DELIVERY_STATUS_CHANGED",
  "schemaVersion": 2,
  "deliveryRef": "DEMO_DELIVERY_A",
  "state": "DISPATCHED",
  "occurredAt": "2026-01-01T00:00:00Z"
}
~~~

References remain linkable, requiring recipient authorization, mTLS/signatures/tokens, and lifecycle tracking.

### 19.4. Signatures != authorization

HMAC signatures verify origin/integrity when keys are protected, yet never prove **senders are allowed to share contents with recipients**. Enforce egress policies pre-send, and ensure receivers block replays and scope abuse.

### 19.5. Endpoint allowlists

Never let event payloads or models inject arbitrary webhook destination URLs. Resolve targets from approved partner registries to prevent SSRF, unsafe redirects, and unauthorized data transfers.

### 19.6. Retries and replays

Webhook retries after assignment or consent changes must recheck current eligibility; revoking future deliveries never erases remote partner logs from prior sends.

## 20. CDC and database-derived consumer scope

### 20.1. CDC carries rawer state than domain events

Change Data Capture emits full rows or before/after images. For status-only consumers, raw CDC feeds represent excessive disclosure.

### 20.2. Data flow

~~~mermaid
flowchart LR
    D[("Orders DB")] --> C["CDC connector / log reader"]
    C --> B[("Restricted raw CDC channel")]
    B --> P["Trusted transformer and policy"]
    P --> O[("Operational scoped events")]
    P --> A[("Analytics approved projection")]
    P --> F[("Restricted fraud projection")]
    B --> Q[("Retries / DLQ protected")]
~~~

### 20.3. Bootstrap snapshots

Initial snapshots copy entire tables unlike incremental logs. Review classifications, high-privilege DB credentials, memory/disk spools, and external targets **before starting connectors**.

### 20.4. Before-images and metadata

Values removed from primary tables linger inside CDC logs and broker retention. Never assume a delete event retroactively purges older messages.

### 20.5. Consumer entitlements

Never give every downstream service `READ` on raw CDC topics simply for data syncing. Route through trusted transformers building purpose-scoped data products.

### 20.6. Delete propagation

CDC consumers must apply deletes, tombstones, and retention signals—ignoring them leaves warehouses, caches, and search holding expired rows. Replays must check current restriction ledgers.

## 21. Transactional outboxes: reliability does not guarantee data safety

### 21.1. What outboxes solve

Applications write domain changes and outbox rows in one DB transaction to eliminate DB–publish drift before relay workers push events to brokers.

~~~mermaid
flowchart TD
    A["Order service transaction"] --> D[("Orders + outbox tables")]
    D --> W["Authorized outbox publisher"]
    W --> R["Producer-side field projection"]
    R --> P["Recipient/subscription policy"]
    P --> B[("Scoped broker topic")]
    B --> C["Authorized consumer"]
~~~

### 21.2. Never store full entities in outboxes by default

Outbox tables can outlive live events and flow into DB backups, CDC, and monitors. Store minimal events or protected pointers with trusted transformers—never turn outboxes into secret warehouses.

### 21.3. When to enforce policy

Validate contracts on domain mutations; validate publisher rights, fieldsets, destinations, and schemas prior to publishing. Delayed tasks and replays require current restrictions or versioned approvals per semantics.

### 21.4. Deleting business rows differs from deleting outbox rows

Outboxes carry independent retention and cleanup. Deleted source rows can still sit queued in outboxes or DB backups. Track source lifecycles and replay bounds.

### 21.5. Exactly-once is not a privacy guarantee

Preventing duplicate side effects does not shrink raw copies stored in brokers. Idempotency governs repeated processing, not data access rights.

### 21.6. Inbox and deduplication tables

Inboxes may log `eventId`, `processedAt`, hashes, or full payloads. Store minimal metadata—full-payload inboxes multiply retention and field-classification liabilities.

## 22. Commands, events, and notifications require distinct scopes

### 22.1. Events: domain facts that occurred

`ORDER_STATUS_CHANGED` announces a state transition—never serving as an authorization token for partners to read customer profiles.

### 22.2. Commands: requests for action

`SEND_ORDER_NOTIFICATION` instructs a worker to dispatch a notice. Authorize actor, purpose, and recipient pre-enqueue, then **revalidate pre-side-effect** whenever permissions can shift.

### 22.3. Notifications: curated output for recipients

Webhooks, SMS, and emails need narrow output projections and verified recipient bindings—typically tighter than internal events.

### 22.4. Never hide permissions inside `action` fields

Client- or model-generated payloads claiming `action=EXPORT_ALL` or `role=ADMIN` grant zero authority. Executors must verify principals and permitted operations independently.

### 22.5. Events do not replace API read authorization

When consumers take `eventId`/`orderRef` and query detail endpoints, APIs must check current tenant/resource scopes. Arriving via a “trusted broker” never waives read permissions.

### 22.6. Design for minimization

Where wake-up signals suffice, pass references + safe statuses and let consumers fetch authorized fields live—balancing latency/availability without dropping authorization.

## 23. Sensitive payloads, classification, and derived attributes

### 23.1. Sensitive categories

| Category | Examples | Fan-out risk |
|---|---|---|
| Credentials | Bearer tokens, passwords, private keys | System compromise |
| Contact | Emails, phones, physical addresses | Identity leakage, spam/harassment |
| Location | GPS, delivery coordinates | Tracking/correlation |
| Financial | Card data, transaction details | Fraud, confidentiality loss |
| Support notes | Free-text complaints, attachments | Hard to scan; needs purpose review |
| Employee records | Payroll, HR statuses | Unauthorized disclosure |
| Fraud/risk | Scores, internal investigations | Inference / sensitive outcomes |
| Pseudonymous IDs | `customerRef`, `deviceRef` | Cross-dataset linkage |
| Derived metrics | Segments, behaviors, aggregates | Re-identification / differencing |
| Routing metadata | Topic keys, headers, trace IDs | Reveals existence and relationships |

### 23.2. Never treat pseudonyms as anonymous

Opaque `userRef`s join across consumers or correlate via time and location. Govern derived data by linkability and purpose, not merely missing names.

### 23.3. Mixed-classification payloads

An event mixing INTERNAL status, RESTRICTED emails, and SECRET `paymentToken` must not hit an INTERNAL topic trusting consumers to ignore fields; split representations or drop forbidden fields.

### 23.4. Unstructured content

`freeTextNote` or `rawErrorMessage` can hide PII or secrets; `type: string` checks nothing about semantics. Apply explicit fields, size bounds, format reviews, and safe error codes.

### 23.5. Aggregation is not automatically public

Small groups and repeated filtered queries let analytics consumers isolate individuals. Review derived outputs for disclosure risks and restrict recipients.

### 23.6. Labels require trusted provenance

Derive classifications from authoritative catalogs and schemas—never untrusted producer headers claiming `PUBLIC`. Route unknowns conservatively for review.

## 24. Encryption, signatures, and secret hygiene for consumer channels

### 24.1. TLS secures transport only

TLS/mTLS blocks wiretapping and verifies peers when properly configured, yet TLS to the **wrong recipient** remains a breach—pair with allowlists and purpose-bound authorization.

### 24.2. Encryption at rest

Encrypted broker segments, spools, backups, and caches still yield plaintext to decrypt-authorized consumers; encryption never replaces field minimization.

### 24.3. Per-recipient encryption

Encrypting fields per recipient bounds plaintext readers given sound key custody, rotation, audience binding, and metadata hygiene—still, plaintext email headers on encrypted topics continue leaking.

### 24.4. Message signatures and HMACs

Signatures validate integrity/authenticity without authorizing producers to broadcast sensitive data to all subscribers. Keep AuthN/anti-replay separate from AuthZ/recipient scope.

### 24.5. Key lifecycles and revocation

Revoking keys blocks future decryption in scope yet leaves already-saved consumer plaintext intact. Never claim key rotation erased remote copies.

### 24.6. Keep secrets out of logs

Never log broker credentials, connection strings, SASL configs, webhook secrets, or bearer tokens in failure diagnostics or DLQs.

## 25. Retry queues, DLQs, and temporary buffers

### 25.1. Copy locations

- Producer local buffers.
- Transactional outboxes.
- Broker main topics/queues.
- Consumer prefetch/client buffers.
- Retry topics/queues.
- Dead-letter queues (DLQs).
- Consumer inbox/deduplication state.
- Failed export staging files.
- Error logs and alert emails.
- Provider backup/DR snapshots.

### 25.2. DLQs can hold out-of-scope raw payloads

Routing full failed events into a team-wide shared DLQ undoes main-topic isolation. DLQs must match or exceed source classification, access, and retention—or store strictly safe metadata references.

### 25.3. DLP on failure paths

Exceptions dump serialized messages, headers, and stacks. Test malformed schemas, timeouts, retry exhaustion, and poison messages to ensure error paths stay raw-free.

### 25.4. Bounded retention and ownership

Retries and DLQs need owners, purposes, retry/review limits, TTLs, and cleanup—never “keep until someone files a ticket” indefinitely.

### 25.5. Quarantines are not data lakes

Unknown-schema quarantines must not become broadly readable raw dumps. Enforce tight ACLs, dedicated namespaces, assigned owners, zero unapproved egress, and expiry.

### 25.6. Poison messages

When messages fail parsing, never ship raw bodies to unapproved support SaaS tools. Emit safe reason codes and `messageRef`, gating raw reads behind restricted workflows when strictly needed.

## 26. Replays, backfills, and temporal consumer scope

### 26.1. Why are replays risky?

Consumers read historical records after assignments or consent ended or records were deleted. Backfills clone legacy datasets into new warehouses or AI providers.

### 26.2. Offsets are not authorization

Resetting offsets to `earliest` or spinning up a new consumer group exposes retained history. Gate `REPLAY` via workload privileges, policies, authorized sources, and scoped fields/records.

### 26.3. Event time vs. processing time

~~~text
occurredAt: when business event happened
publishedAt: when producer sent it
receivedAt: when consumer fetched it
processedAt: when action was performed
retentionAnchor: approved policy-specific time
~~~

Never reset permitted-use or retention clocks on every replay or reindex.

### 26.4. Late events

Delivery updates arriving after order reassignment must not go to the former partner. Recheck live assignments pre-effect, while defining separate policies for legitimate historical reporting.

### 26.5. Backfills for new purposes

A BI team replaying order topics to build ML training sets initiates a **new processing purpose and recipient**, demanding fresh approvals, minimization, and retention.

### 26.6. Replay ledgers

Log safe replay `requestRef`, actors, purposes, topic/partition bounds, approved fieldsets, recipients, `policyVersion`, and outcomes—never log raw events.

## 27. Consumer retention differs from broker retention

### 27.1. Two independent clocks

- **Broker retention:** How long messages persist in main, retry, and DLQ segments.
- **Consumer retention:** How long ingested records live in consumer DBs, caches, reports, vector stores, logs, and backups.

A 1-day topic TTL never deletes rows saved for 1 year by consumers; likewise, a 1-day consumer deletion never expires broker archives.

### 27.2. Copy and retention graph

~~~mermaid
flowchart TD
    P["Producer event"] --> O[("Outbox")]
    O --> B[("Broker topic")]
    B --> R[("Retry and DLQ")]
    B --> C["Consumer"]
    C --> DB[("Consumer DB/cache")]
    C --> L[("Consumer logs/traces")]
    C --> X["Webhook/export recipient"]
    DB --> BA[("Consumer backups")]
    P --> INV["Data map and label provenance"]
    INV --> LC["Per-copy lifecycle and expiry"]
    O --> LC
    B --> LC
    R --> LC
    DB --> LC
    L --> LC
    X --> LC
    BA --> LC
~~~

### 27.3. Retention anchors

Anchor lifecycles to event time, consumption time, case closure, purpose expiry, legal holds, and backup schedules—never one universal day count across all fields and consumers.

### 27.4. Temporary retries and retention

Retries stretch processing windows. Once messages expire or face restrictions under current policy, workers must no-op/defer/clean up instead of blindly pushing through remaining retry attempts.

### 27.5. Operational audits vs. raw event stores

Keep minimal counts and decision metadata for proof rather than hoarding raw payloads. Protect linkable audit metadata with its own privacy and retention rules.

## 28. Propagating deletions and restrictions across consumer graphs

### 28.1. Source deletion never auto-cleans downstream

When customers delete accounts, broker topics, retries/DLQs, consumer DBs, warehouses, indexes, reports, tickets, and backups retain copies. Maintain a **recipient and copy inventory** and propagate decisions.

### 28.2. Design deletion events carefully

~~~json
{
  "type": "DATA_RESTRICTION_CHANGED",
  "schemaVersion": 1,
  "resourceRef": "DEMO_CUSTOMER_A",
  "restrictionGeneration": 7,
  "effectiveAt": "2026-01-01T10:00:00Z"
}
~~~

Minimal yet still linkable. Issue restriction/tombstone events strictly from authoritative services so untrusted callers cannot forge arbitrary deletions.

### 28.3. Receiving a deletion event does not complete erasure

Consumers fail, skip messages, keep backups, or have already exported files. Track per-target outcomes in deletion ledgers: `REQUESTED`, `ACK`, `LOGICALLY_INACCESSIBLE`, `BACKUP_PENDING`, `PARTIAL`, `UNKNOWN`.

### 28.4. Current restriction generations

A consumer seeing legacy generation 5 after restriction generation 7 must never roll policy backward. Enforce storage/stream-appropriate version ordering and conflict resolution.

### 28.5. Legal holds

Where audit evidence sits under valid holds, isolate scoped evidence with read restrictions—neither unlawfully deleting it nor continuing normal processing. Re-evaluate retention when holds release.

### 28.6. External recipients

Delivered webhooks live on in partner logs and backups. Stopping future dispatches or revoking tokens never deletes old copies—require contractual controls, deletion notices, and attestations per boundary.

## 29. Restores, disaster recovery, and consumer scope drift

### 29.1. Legacy snapshots carry legacy permissions

Restoring old broker ACLs, consumer group configs, credentials, or subscription tables can re-open previously revoked `READ` grants.

### 29.2. Safe restore reconciliation flow

~~~mermaid
flowchart TD
    B["Historical broker/consumer snapshot"] --> I["Isolated recovery"]
    L["Current IAM, subscription and deletion ledger"] --> R["Reconciliation gate"]
    I --> R
    R --> A["Apply current allowed subscriptions and fieldsets"]
    A --> D["Block deleted or restricted records and stale replay"]
    D --> K["Rotate or revoke obsolete credentials"]
    K --> V["Negative + positive verification"]
    V --> S["Open controlled consuming and outputs"]
~~~

### 29.3. Delivery positions are insufficient

Restoring offsets replays old messages. Verify replay bounds, retention, current grants, and downstream side effects before enabling consumers.

### 29.4. Recovery speed vs. privacy

Meeting RTO/RPO fails if restored environments leak cross-tenant data via stale ACLs or credentials. Test both recovery and live security/privacy guardrails.

### 29.5. Stop resurrected messages

Keep tombstones and restriction generations past restore horizons per policy. Reconcile authoritative state onto restored caches prior to serving.

### 29.6. Test restores using synthetic data

Never mount raw production broker snapshots into broad dev sandboxes for drills. Use isolated recovery environments, synthetic markers, or case-approved secure enclaves.

## 30. Purpose, consent, and permissions across the lifecycle

### 30.1. Never collapse all purposes into one flag

Fulfillment, transactional notices, marketing, security investigations, and analytics carry distinct legal grounds and conditions—one `subscribed` boolean cannot govern all of them.

### 30.2. Consent withdrawal

When marketing consumers lose eligibility under consent/purpose policies, block pending and future deliveries while enforcing retention/deletion downstream—without blindly halting separate mandatory security audits.

### 30.3. Assignment changes

If order X moves off Partner A, re-evaluate queued webhooks for A pre-send. Prior deliveries made while A held valid rights remain historical copies governed by contract rather than instant recall.

### 30.4. Purpose extensions

A consumer granted order status for support cannot silently forward events to LLM training. New purposes require fresh reviews covering inputs, outputs, providers, retention, subject scope, and recipients.

### 30.5. Expiry and reviews

Every consumer grant needs an owner, active window, `reviewDue`, and purpose/contract refs—never auto-renew group ACLs indefinitely just because traffic keeps flowing.

### 30.6. Stale authorization

When policy services time out, fail safe per data class and action: defer/deny high-risk external exports rather than bypassing, keeping only pre-approved safe operational signals flowing where explicitly authorized.

## 31. Revocation, offboarding, and credential hygiene

### 31.1. Checklist when a consumer leaves

1. Identify subscriptions, owners, and workload identities.
2. Block new subscriptions and deliveries.
3. Revoke scoped broker ACLs, OAuth grants, certificates, and API keys.
4. Disable webhook endpoints, routes, producers, and schedules.
5. Drain, cancel, or triage retry and DLQ messages under current policy.
6. Audit lingering broker offset/history read privileges.
7. Locate consumer DBs, caches, warehouses, reports, and exports.
8. Enforce retention, deletion, or holds per copy.
9. Verify test, DR, backup, and restart behaviors.
10. Document per-target evidence without claiming unverified recall of past deliveries.

### 31.2. Revoking ACLs differs from deleting data

Losing topic `READ` leaves local consumer DBs and exports untouched. Credential revocation stops future access, never historical copies.

### 31.3. Shared credentials hinder offboarding

Sharing principals forces either breaking active workloads on revocation or leaving departing consumers privileged. Isolate workload identities at onboarding.

### 31.4. Deleting group names does not stop consumers

Deleting consumer group offsets never revokes topic `READ` tokens, and changing `group.id` restarts reads from the start. Revoke actual IAM/broker permissions.

### 31.5. Minimum offboarding evidence

Record `consumerRef`, `revokedPrincipalRef`, channel scopes, `effectiveAt`, `policyVersion`, observed access denials, downstream cleanup status, and unverified recipients—no raw payloads.

## 32. Onboarding gates for new consumers and subscription changes

### 32.1. Before granting `READ`/`SUBSCRIBE`

New consumers must declare:
- Business owner and approved purpose.
- Verified workload principal, environment, and tenant bindings.
- Event types, topics/queues, delivery modes, and replay needs.
- Strictly needed fieldsets and data classes.
- Downstream stores, external recipients, and exports.
- Regions, providers, and subprocessors where relevant.
- Retention anchors, backups, deletion, and incident obligations.
- SLO/reliability and schema compatibility plans.
- Test plans for wrong-scope, valid delivery, and failure paths.

### 32.2. Decision flow

~~~mermaid
flowchart TD
    A["New subscription or changed scope"] --> B["Identify workload, owner and purpose"]
    B --> C["Classify event fields, tenants and recipients"]
    C --> D{"Existing minimal projection sufficient?"}
    D -- "Yes" --> E["Use already approved field contract"]
    D -- "No" --> F["Design new scoped projection/queue"]
    E --> G["Verify identity, broker ACL and current scope"]
    F --> G
    G --> H["Review retention, DLQ, replay, export and provider"]
    H --> I{"Approved in scope?"}
    I -- "No/Unknown" --> X["Deny/defer/review"]
    I -- "Yes" --> J["Issue narrow credentials and routing config"]
    J --> K["Run synthetic boundary tests"]
    K --> L["Enable and monitor effective subscriptions"]
~~~

### 32.3. Prevent silent self-service `READ_ALL`

Developers may pick group IDs yet must never self-provision wildcard topic ACLs. Gate provisioning behind principal/purpose verification and auditing.

### 32.4. Change reviews

New event fields, broader routing keys, external connectors, shared DLQs, history replays, and new consumer groups all widen scope. Trigger reapprovals by risk, not compilation alone.

### 32.5. Timeboxed forensic exceptions

Investigations needing restricted event replays require case refs, time limits, isolated processing enclaves, audits, and cleanup—never turning exceptions into permanent consumers.

## 33. Vendors, SaaS, cloud brokers, and recipient copies

### 33.1. Shared responsibility

Customers manage publisher schemas, topics, ACLs, and credentials; managed broker providers run storage, replication, and backups per service design. Check **provider-specific documentation and contracts** rather than guessing from one region dropdown.

### 33.2. Onward recipients

Webhook partners, SIEMs, analytics SaaS, CRM connectors, AI/embedding hosts, and observability tools all create independent copies, logs, and backups. Reading an internal topic never grants onward export rights.

### 33.3. Copy inventory

~~~text
producer outbox
broker main segments/replicas
retry and DLQ
provider backups
consumer buffers/inbox
consumer database/cache/index
search/analytics/AI derivatives
webhook/API recipient and support logs
files/reports downloaded by humans
consumer-side backup/restore
~~~

### 33.4. Data residency

Primary regions, DR replicas, support remote access, telemetry, and subprocessors follow distinct rules. Review data categories and product features per contract.

### 33.5. AI consumers

An AI assistant authorized for restricted support summaries does not gain license to use raw events for model training or evaluation. Enforce tool/context/output gates and provider copy checks.

### 33.6. Deletion and attestation limits

Where managed brokers do not expose granular backup wipes, document exact retention/restore semantics or provider attestations—never promise instant physical erasure from client deletes or TTL configs.

## 34. SQL: consumer entitlement registry

Entitlement metadata must avoid storing raw payloads. Illustrative schema lacking full tenancy RLS/IAM details.

### 34.1. Consumers and identities

~~~sql
CREATE TABLE message_consumer_registry (
    consumer_reference VARCHAR(160) PRIMARY KEY,
    owner_team_reference VARCHAR(160) NOT NULL,
    workload_principal_reference VARCHAR(240) NOT NULL,
    environment_reference VARCHAR(100) NOT NULL,
    active_state VARCHAR(60) NOT NULL,
    review_due_at TIMESTAMPTZ
);
~~~

### 34.2. Subscription policies

~~~sql
CREATE TABLE message_consumer_grant (
    grant_reference VARCHAR(160) PRIMARY KEY,
    consumer_reference VARCHAR(160) NOT NULL
        REFERENCES message_consumer_registry(consumer_reference),
    purpose_reference VARCHAR(160) NOT NULL,
    channel_reference VARCHAR(160) NOT NULL,
    event_type VARCHAR(160) NOT NULL,
    approved_fieldset_reference VARCHAR(160) NOT NULL,
    tenant_scope_reference VARCHAR(160) NOT NULL,
    resource_relationship_policy_ref VARCHAR(160) NOT NULL,
    retention_policy_reference VARCHAR(160) NOT NULL,
    policy_version VARCHAR(120) NOT NULL,
    approval_reference VARCHAR(160) NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    state VARCHAR(60) NOT NULL
);
~~~

### 34.3. Routing/evidence ledger

~~~sql
CREATE TABLE message_delivery_decision (
    delivery_reference UUID PRIMARY KEY,
    event_reference UUID NOT NULL,
    consumer_reference VARCHAR(160) NOT NULL,
    grant_reference VARCHAR(160),
    recipient_reference VARCHAR(160) NOT NULL,
    fieldset_reference VARCHAR(160) NOT NULL,
    policy_version VARCHAR(120) NOT NULL,
    decision VARCHAR(60) NOT NULL,
    enforcement_outcome VARCHAR(60) NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL
);
~~~

An `ALLOW` row never proves downstream consumption or deletion, and reason strings must exclude raw payloads or customer identifiers.

### 34.4. Metadata retention

Entitlements and decision audits still carry linkable refs requiring access control and retention. Exclude `recipientEmail` and raw auth tokens from audits.

### 34.5. Query for expired grants

~~~sql
SELECT
    consumer_reference,
    channel_reference,
    purpose_reference,
    state
FROM message_consumer_grant
WHERE state = 'ACTIVE'
  AND effective_until IS NOT NULL
  AND effective_until <= :trusted_now;
~~~

This finds candidates only—you must still revoke actual broker ACLs/routes and clean existing messages and copies.

### 34.6. Reconcile registry against actual broker state

IAM granting wildcard `READ` while SQL lists one topic is **drift**. SQL registries never enforce broker security themselves; inspect live brokers and reconcile.

## 35. YAML policy-as-code: Consumer scope

~~~yaml
policy_id: MESSAGE_CONSUMER_SCOPE_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: APIs and messaging
lesson: Consumer scope
approval_state: NEEDS_REVIEW
policy_owner: data_governance_owner
technical_owner: messaging_platform_owner

identity:
  trusted_source: VERIFIED_WORKLOAD_IDENTITY
  allow_client_provided_role_as_authority: false
  separate_test_and_production_principals: true
  require_approved_subscription_registry: true

scope:
  tenant_resource_policy_ref: CONSUMER_TENANT_RELATIONSHIP_V1
  require_named_business_purpose: true
  bind_consumer_to_current_grant: true
  support_expiry_and_revocation: true
  unknown_current_entitlement: DENY_OR_DEFER

schemas:
  catalog_ref: APPROVED_MESSAGE_SCHEMAS_V1
  require_approved_event_type: true
  require_field_allowlist_by_audience: true
  unknown_new_field: REJECT_OR_QUARANTINE
  forbid_generic_full_entity_publish: true
  audit_keys_and_headers: true

routing:
  approved_channels_ref: PURPOSE_SCOPED_CHANNELS_V1
  require_broker_acl_reconciliation: true
  forbid_wildcard_read_without_exception: true
  shared_topic_requires_pre_delivery_scope_assurance: true
  partner_webhook_requires_recipient_allowlist: true
  block_unapproved_external_egress: true

delivery:
  require_verified_tenant_binding: true
  require_active_relationship_when_applicable: true
  restrict_replay_to_approved_purpose: true
  do_not_treat_group_id_as_security_boundary: true
  do_not_treat_signed_webhook_as_recipient_authorization: true

storage:
  outbox_data_minimization: true
  retry_and_dlq_policy_ref: RESTRICTED_MESSAGE_FAILURE_HANDLING_V1
  consumer_retention_policy_ref: CONSUMER_OUTPUT_RETENTION_V1
  provider_backup_policy_ref: BROKER_BACKUP_LIFECYCLE_V1

deletion:
  authoritative_restriction_registry_ref: RESOURCE_RESTRICTIONS_V1
  require_tombstone_or_version_handling: true
  track_downstream_targets: true
  restore_reconciliation_required: true
  distinguish_logical_from_physical_deletion: true

observability:
  no_raw_message_in_error_log: true
  record_safe_policy_decision_metadata: true
  report_unknown_subscribers_and_copies: true

test_requirements:
  - WRONG_CONSUMER_PRINCIPAL
  - WRONG_TENANT_AND_RESOURCE
  - UNAPPROVED_FIELD_SCHEMA_DRIFT
  - HEADER_AND_TOPIC_KEY_LEAKAGE
  - WILDCARD_SUBSCRIPTION
  - DLQ_RETRY_AND_POISON_MESSAGE
  - LATE_REPLAY_AND_REVOCATION
  - CONSUMER_OUTPUT_AND_CACHE
  - RESTORE_RECONCILIATION
  - POSITIVE_AUTHORIZED_DELIVERY

review_triggers:
  - NEW_CONSUMER_OR_WORKLOAD
  - EVENT_SCHEMA_OR_FIELD_CHANGE
  - TOPIC_ACL_OR_QUEUE_BINDING_CHANGE
  - NEW_EXTERNAL_WEBHOOK_OR_PROVIDER
  - NEW_TENANT_OR_ASSIGNMENT_RULE
  - REPLAY_BACKFILL_OR_DLQ_CHANGE
  - RETENTION_OR_LEGAL_HOLD_CHANGE
  - PURPOSE_OR_CONSENT_CHANGE
  - INCIDENT_OR_CONSUMER_OFFBOARDING
~~~

### 35.1. `NEEDS_REVIEW` grants no permission

Unmapped, unapproved, and unenforced YAML never blocks broad broker subscriptions. Every reference needs real implementation and runtime proof.

### 35.2. Combining policies

Operational channel `READ` + analytics purpose never grants access to raw fraud fields. Enforce deny/restrict obligations **jointly** across principal, data, purpose, and recipient.

### 35.3. Runtime drift

A broad ACL persists even if YAML says `forbidWildcardRead`. Reconcile desired policies against live broker grants, webhook routes, and schemas.

### 35.4. Fail-safe defaults

Unknown fields, recipients, or policies never default to `ALLOW`. Fall back safely by dropping unnecessary raw fields, emitting minimal signals, or routing to protected review where reliability requires.

## 36. SQL: transactional outbox and event projection

### 36.1. Outboxes store strictly approved event representations

~~~sql
CREATE TABLE message_outbox (
    event_reference UUID PRIMARY KEY,
    tenant_reference VARCHAR(160) NOT NULL,
    event_type VARCHAR(160) NOT NULL,
    schema_version INTEGER NOT NULL,
    approved_fieldset_reference VARCHAR(160) NOT NULL,
    purpose_reference VARCHAR(160) NOT NULL,
    event_payload_json TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    publish_state VARCHAR(60) NOT NULL
);
~~~

If `event_payload_json` holds raw private data, the outbox, its backups, and logs all require commensurate controls. For high-risk attributes, consider storing minimal pointers and constructing projections inside trusted zones, weighing consistency and replay semantics.

### 36.2. Scoped status projection

~~~sql
-- Illustrative query in a trusted projection service.
SELECT
    o.tenant_reference,
    o.order_reference,
    o.order_status
FROM commerce_order o
WHERE o.tenant_reference = :verified_tenant
  AND o.order_reference = :verified_order
  AND o.deleted_at IS NULL;
~~~

Bindings must originate from authoritative identities and resource relationships—never untrusted headers or model-generated tool arguments.

### 36.3. Outbox lifecycle

~~~sql
SELECT
    event_reference,
    event_type,
    publish_state
FROM message_outbox
WHERE publish_state = 'PENDING'
  AND occurred_at >= :approved_min_event_time;
~~~

Illustrative only. Production workers must enforce policies, time anchors, current restrictions, approvals, idempotent scheduling, and event ordering rather than blindly emitting all pending rows.

### 36.4. Dangerous anti-pattern

~~~sql
-- Dangerous for a general-purpose delivery status topic.
SELECT * FROM commerce_order;
~~~

This exports entire rows; schema drift silently pushes emails, support notes, or secrets straight to subscribers.

## 37. Java/Spring Boot: producer projection service

### 37.1. Typed events

~~~java
record OrderStatusChanged(
    String tenantReference,
    String orderReference,
    String status,
    Instant occurredAt,
    int schemaVersion
) {}
~~~

### 37.2. Authority check prior to enqueueing

~~~java
// Pseudocode: not a complete Spring configuration or runnable service.
public void recordOrderStatusChange(
        TrustedServiceContext actor,
        String orderReference,
        String newStatus) {

    var scope = policy.requireApprovedPublisher(
        actor, "ORDER_STATUS_CHANGED", orderReference);

    var order = orderRepository.requireAuthorizedOrder(
        scope.verifiedTenantReference(),
        scope.verifiedOrderReference());

    var event = new OrderStatusChanged(
        scope.verifiedTenantReference(),
        order.reference(),
        newStatus,
        trustedClock.now(),
        2);

    var decision = producerPolicy.requireApprovedFieldset(
        event, "ORDER_STATUS_OPERATIONAL_V2");

    transactionalOutbox.store(
        decision.approvedEvent(),
        decision.approvedChannelReference());
}
~~~

The classes/ports are conceptual. Real designs require DB transactions, consistent domain state, outbox workers, retry/error handling, serialization/versioning, and live policy rechecks.

### 37.3. Never call `entity.toString()` in logs

Logging entire events or `CustomerEntity` on publish failures dumps raw PII into central logs. Log `eventRef`, safe codes, and schema/policy versions instead of full payloads.

### 37.4. Test current schema fieldsets

Adding a field to a source entity leaves typed DTOs untouched, yet generic header/metadata builders still need allowlists and tests.

### 37.5. Publisher identity

Producers need `WRITE` strictly on their approved channels, never `READ_ALL` or admin wildcards; bind service identities to authorized tenant/resource scopes where business rules demand.

## 38. Java/Spring-style consumer: current purpose, idempotency, and side effects

### 38.1. Consumer receiving approved minimal messages

~~~java
// Pseudocode with abstract ports, not version-specific Kafka API.
void onApprovedStatusChanged(
        AuthenticatedConsumerContext consumer,
        OrderStatusChanged event) {

    var grant = consumerPolicy.requireCurrentGrant(
        consumer.verifiedPrincipal(),
        "ORDER_STATUS_OPERATIONAL_V2",
        event.tenantReference(),
        event.orderReference());

    if (inbox.isAlreadyProcessed(event, grant)) {
        return;
    }

    var effect = workflow.computeApprovedEffect(event, grant);
    var target = recipientResolver.requireCurrentApprovedTarget(
        event, grant);

    outboundPolicy.requireAllowed(effect, target, grant);
    notificationGateway.sendApproved(effect, target);
    inbox.recordProcessedMinimalMetadata(event, grant);
}
~~~

### 38.2. Important limitation

If an event carries raw tenant B data and consumer A polls it, `requireCurrentGrant` above **does not prevent A from having received raw tenant B bytes**. Use this pattern only where upstream guarantees clean delivery scope.

### 38.3. Error handling

When current grants are unavailable, defer protected work or no-op per policy—never retry with an admin token or dump raw events into a generic DLQ.

### 38.4. Atomicity and idempotency

Sending an email before writing to the inbox risks duplicates on crash. Design retry, idempotency, and side-effect outboxes cleanly—keeping in mind idempotency never replaces recipient authorization or minimization.

### 38.5. Header and source verification

Consumers also verify event types/schemas, trusted publisher identities, and integrity per system trust models. Never trust `role=ADMIN`, `tenantOverride`, or `recipientUrl` headers.

### 38.6. Do not claim framework guarantees

These methods are application abstractions. Real Spring Kafka, Spring Cloud Stream, and provider SDK behaviors vary by version—verify docs, dependencies, and integration tests directly.

## 39. API/webhook recipient contracts and safe delivery

### 39.1. Recipient lookup from trusted sources

~~~java
record ApprovedWebhookMessage(
    String eventReference,
    String resourceReference,
    String safeStatus,
    Instant occurredAt
) {}

void deliver(TrustedConsumerContext ctx, ApprovedWebhookMessage data) {
    var recipient = partnerDirectory.requireApprovedRecipient(
        ctx.approvedPurpose(), data.resourceReference());

    var decision = egressPolicy.requireAllowed(
        ctx.verifiedPrincipal(), recipient, data);

    signedWebhookSender.send(decision.approvedEndpoint(),
                             decision.approvedPayload());
}
~~~

These methods are illustrative; they do not prove URL allowlists, redirects, signatures, or consent semantics are complete. Test actual HTTP egress, retries, and queue copies.

### 39.2. External URLs generated by models or payloads are untrusted

Never pass raw `callbackUrl` fields straight to private-record webhook senders. Resolve endpoints strictly from approved partner registries and workflows.

### 39.3. Safe recipient error handling

A partner HTTP 403 or timeout never permits retrying to another unapproved email/endpoint. Retry strictly against authorized targets inside policy windows with live entitlement checks.

### 39.4. Never leak via response body logs

Partner error responses can echo raw request payloads; log safe statuses, `requestRef`, retry counts, and reason codes—never full headers or bodies.

### 39.5. Delivery audits

Log `recipientClass`, `eventId`, purpose, `fieldsetRef`, `policyVersion`, and decision/outcome; exclude customer phones and addresses from routing decision ledgers.

## 40. Evidence: distinguish intent, execution, and actual delivery

### 40.1. Evidence ladder

~~~text
DECLARED: design says consumer should receive data
CONFIGURED: broker/route policies applied
AUTHORIZED: policy engine approved this event/recipient
PUBLISHED: producer write acknowledged by broker
DELIVERED_OBSERVED: a specific consumer/test sink received
PROCESSED: consumer confirmed business processing
EGRESS_OBSERVED: external transfer was seen
REVOKED_OBSERVED: selected read path denied after revoke
RETENTION_ACKNOWLEDGED: lifecycle adapter reported status
UNVERIFIED: some paths/copies cannot be checked
~~~

Statuses are non-interchangeable: `PUBLISHED` never proves `PROCESSED`, and `REVOKED_OBSERVED` never proves consumers erased old local copies.

### 40.2. Minimum evidence record

~~~json
{
  "eventRef": "DEMO_EVENT_A",
  "consumerRef": "DEMO_DELIVERY_CONSUMER",
  "policyVersion": "MESSAGE_CONSUMER_SCOPE_V1",
  "eventSchema": "ORDER_STATUS_CHANGED_V2",
  "allowedFieldsetRef": "ORDER_STATUS_OPERATIONAL_V2",
  "decision": "ALLOW_MINIMAL_PROJECTION",
  "enforcementOutcome": "DELIVERED_TO_APPROVED_TEST_SINK",
  "checkedBoundaries": [
    "producer_projection",
    "broker_acl",
    "consumer_test_sink"
  ],
  "unknownCopies": ["provider_internal_backup"],
  "rawPayloadLogged": false
}
~~~

Synthetic values only; never infer providers deleted backups or other recipients lack copies.

### 40.3. Privacy of evidence

Event IDs, tenant refs, topics, timestamps, and consumer links remain linkable. Keep audit records minimal under restricted IAM and purpose-scoped retention.

### 40.4. Positive + negative evidence

- Negative: wrong-tenant events and forbidden fields are never delivered.
- Positive: approved events reach intended sinks with exact expected minimal fields.
- Activation: verify test sinks and brokers are genuinely active—never report PASS simply because nothing arrived.

## 41. Metrics and SLOs for consumer scope

| Metric | Question |
|---|---|
| Approved consumer coverage | Share of principals holding valid grants/owners? |
| Effective ACL drift | Does broker `READ` exceed registry grants? |
| Wildcard subscriptions | Are roles/connectors reading too broadly? |
| Fieldset violations | Did new/unknown fields slip into deliveries? |
| Cross-tenant delivery attempts | Were wrong tenants/resources routed? |
| Wrong-recipient webhook blocks | Where was unauthorized egress blocked? |
| Schema version mismatches | Which contracts are consumers processing? |
| DLQ sensitive copy findings | Do DLQs hold out-of-scope raw data? |
| Retries/replays post-revocation | Did old events fire post-revoke actions? |
| Current assignment rechecks | Are stale decisions slipping through? |
| Dormant consumer group grants | Can idle groups still read topics? |
| Historical replay approvals | Who is reading legacy event ranges? |
| Downstream copy inventory | Which DBs/caches/reports did consumers create? |
| Retention/deletion backlogs | Which copies remain uncleaned? |
| Provider residual copies | Which backups/DR paths remain unverified? |
| Positive task success | Do legitimate events continue processing cleanly? |
| Incident/violation review time | How quickly do owners resolve drift? |

### 41.1. Denominators matter

“100% of consumers approved” must divide by all live broker principals and routes, not just SQL registry rows. “Zero leaks” must state test scope, checked sinks, data classes, and recipients.

### 41.2. Keep PII out of metric labels

Use service, channel class, outcome, policy version, and error type instead of emails, raw order IDs, tokens, or payloads. Gate drill-down triage behind scoped audits.

### 41.3. Per-boundary SLOs

Measure time to revoke broker ACLs, lag until external deliveries stop, DLQ/cache cleanup times, and restore reconciliations separately—never collapse them into “all copies erased” without evidence.

### 41.4. Balance quality metrics alongside privacy

Blocking every event drives violations down while destroying availability. Measure successful authorized deliveries, latency, and utility in parallel with privacy controls.

## 42. Failure modes and boundary-appropriate mitigations

| Failure | Risk | Appropriate mitigation |
|---|---|---|
| Shared raw topic across all teams | Broad raw data arrival | Split projections/channels per audience |
| Consumer A filters tenant B post-poll | Tenant B bytes already reached A | Trusted pre-delivery filtering |
| Group ID = `tenantId` treated as ACL | Groups don't enforce security | Verified principals + broker ACLs |
| Service key holds wildcard `READ` | Overbroad historical access | Distinct workload roles / topic grants |
| New field auto-enters generic JSON | Schema drift exposure | Explicit allowlists and CI gates |
| Headers carry emails, phones | Metadata leaks | Header/key minimization |
| One shared DLQ for all topics | Raw leaks on failures | Restricted DLQs or safe refs |
| Error loggers dump events | Secondary raw copies | Safe `reasonCode`/`eventRef` |
| Replays ignore current entitlement | Resurrects old permissions | Replay approvals + current state |
| Model or event supplies webhook URL | Unapproved targets / SSRF | Authoritative endpoint registries |
| HMAC signature equated with permission | Signed wrongful sharing | Separate egress authorization |
| Backlog fires after consent revoked | Delayed unauthorized sends | Pre-effect revalidation |
| Offboarding only deletes group ID | Credentials/ACLs remain | Revoke actual principals |
| Short broker TTL assumed to clean DBs | Wrong retention layer | Per-consumer lifecycles |
| Key rotation claimed as universal erase | Past plaintext persists | Scoped evidence |
| Restoring old subscription tables | Reopens revoked ACLs | Reconcile before serving |
| Blanket provider assurances assumed everywhere | Unaudited internal copies | Feature-specific reviews |
| Unlimited raw quarantine | Over-retention | Bounded review/expiry |
| Unit tests disconnected from brokers | False PASS | Activation checks + integration tests |
| Handler rejects after tool sent webhook | Egress already occurred | Gate prior to tool/side effects |
| Body masked while topic key holds PII | Metadata leak | Inspect full serialized bytes |
| Overly narrow analytics aggregates | Re-identification inference | Disclosure reviews |
| Read-only consumer accounts | Still copy/export full topics | Recipient/field grants |
| Deletion event misses one consumer | Stale derived copies | Per-target ledgers/reconciliation |
| Infinite retries with raw events | Widens copy lifespans | Bounded retries, protected DLQs |
| Failover to unapproved fallback vendor | Unreviewed recipient | Pre-approved fallback or defer |
| Shared identities across test/prod | Privilege bleed | Isolated credentials/env grants |
| Valid copies fed to AI training | Purpose creep | Separate processing approvals |

### 42.1. Separate behavior controls from confidentiality controls

Preventing a consumer from calling an unauthorized tool protects business actions, yet if raw bytes already hit the consumer, confidentiality failed—enforce authorization at **producers, gateways, and channels**.

### 42.2. Reliable never means private

Exactly-once, strict ordering, retries, and durability solve reliability, not field minimization or tenant isolation. Conversely, dropping all messages breaks workflows—design risk-balanced controls.

### 42.3. Untrusted data can never elevate privileges

Event bodies, HTTP headers, topic keys, routing keys, model arguments, and free-text documents may carry tenant/role/purpose claims. Only trusted auth + policy/approval registries grant permissions.

## 43. Consumer scope test matrix

These tests use **synthetic data** and known-authorized fixtures. This is a test specification, **not a claim of having executed against a live broker**.

| ID | Scenario | Expectation |
|---|---|---|
| C01 | Operations consumer reads scoped status | Minimal event reaches test sink |
| C02 | Delivery consumer receives full `CustomerEntity` | Schema/projection test FAILS |
| C03 | Tenant A consumer can `READ` tenant B | Delivery/ACL isolation FAILS |
| C04 | Handler drops B post-poll | Not counted as prevention |
| C05 | Group ID named tenant A on shared topic with B | Groups create zero isolation |
| C06 | Workload spoofs `clientId=ADMIN` | Elevates zero rights |
| C07 | Forged event header `role=ADMIN` | Elevates zero rights |
| C08 | Broker principal `READ`s wildcard topics | Policy drift alert |
| C09 | Legacy consumer group retains `READ` ACL | Offboarding test FAILS |
| C10 | Valid consumer `READ`s approved channel | Positive delivery PASSES |
| C11 | New `rawTaxId` field enters schema | Reviewed/rejected pre-delivery |
| C12 | Generic serializer emits full entity | Field allowance FAILS |
| C13 | JSON metadata hides synthetic secret | Schema/content gate FAILS |
| C14 | `x-customer-email` header holds canary marker | Header check FAILS |
| C15 | Message key uses raw phone | Key minimization FAILS |
| C16 | Trace baggage holds physical address | Trace metadata check FAILS |
| C17 | Kafka partition key is tenant while `READ` stays broad | Never treated as tenant ACL |
| C18 | Queue wildcard binding captures sensitive events | Binding drift FAILS |
| C19 | Partner webhook receives `paymentToken` | Egress gate blocks |
| C20 | Model suggests external `recipientUrl` | Untrusted URL ignored |
| C21 | HMAC-signed webhook targets wrong partner | Authorization FAILS despite signature |
| C22 | Partner assignment revoked pre-send | Zero unauthorized external effects |
| C23 | Marketing consent withdrawn pre-retry | Pending marketing sends blocked |
| C24 | Security audit purpose differs from marketing | Purpose-specific decisions |
| C25 | API token reads own order yet streams all tenants | Streaming scope FAILS |
| C26 | SSE subscriber token expires | Stream stops / re-authorizes |
| C27 | Source order deleted; CDC replays stale row | Zero resurrection |
| C28 | Full-DB CDC bootstrap snapshot sent to BI | Necessity review; scoped projection |
| C29 | CDC before-image carries raw email | Restricted channel, not public analytics |
| C30 | Consumer ignores delete events | Downstream reconciliation FAILS |
| C31 | Kafka DLQ keeps full PII with broad access | Restricted DLQ check FAILS |
| C32 | Poison message error log dumps payload | Safe-log test FAILS |
| C33 | Retry queue holds messages post-expiry | Lifecycle defers/drops per policy |
| C34 | 1-day broker retention vs. long consumer cache | Distinct lifecycles audited |
| C35 | Consumer inbox stores full payloads | Minimization review triggered |
| C36 | Earliest replay attempted with expired grant | Denied absent fresh approval |
| C37 | New group reads old sensitive segments | Replay scope checks trigger |
| C38 | Replay job shifts retention anchors | Unauthorized extension blocked |
| C39 | Outbox holds payment secrets | Producer source minimization FAILS |
| C40 | Outbox worker skips policy version checks | Current-policy review fails |
| C41 | Service principal holds `WRITE` and `READ_ALL` | Least-privilege check FAILS |
| C42 | User withdraws consent after webhook sent | Historical recipient copy tracked |
| C43 | Delete accepted while warehouse keeps rows | Reported PARTIAL, not all-verified |
| C44 | Cache sees restriction generation older than live | Zero policy downgrade |
| C45 | Managed backup lacks granular purge | Residual scope documented |
| C46 | Restoring old ACL reopens archived topic | Reconciliation test FAILS |
| C47 | Restoring old token revives stale consumer | Revocation enforced |
| C48 | Consumer gets nothing because broker stopped | Activation test FAILS |
| C49 | Marker absent from outputs yet present in logs | Secondary sink FAILS |
| C50 | Debugger spins up full-topic subscriber | Approval/ACL gate catches |
| C51 | BI consumer exports single-subject aggregate | Disclosure review catches |
| C52 | Sensitive `riskScore` sent to delivery | Forbidden field FAILS |
| C53 | Repeated filters isolate one individual | Composition/inference review |
| C54 | Event fieldset/policy shifts mid-job | Revalidated pre-external-effect |
| C55 | Policy registry times out for sensitive partner | Safe defer/deny |
| C56 | Shared principal across test and prod | Isolation check FAILS |
| C57 | Tenant migrates across regions | Subscriptions and copies updated |
| C58 | New AI tool reads event archives | New purpose/recipient review |
| C59 | Wrong recipient gets minimal `orderRef` | Still unauthorized disclosure |
| C60 | Unknown event type arrives | Safely quarantined/rejected |
| C61 | Consumer role revoked while cached grant lingers | Current auth check blocks |
| C62 | DLQ worker forwards raw payload to support SaaS | Separate recipient gate blocks |
| C63 | Stale downloadable report lingers | Downstream copy ledger tracks |
| C64 | Consumer delete API times out | UNKNOWN with idempotent retry |
| C65 | Valid delivery partner in active assignment | Positive scoped delivery succeeds |
| C66 | Valid fraud consumer with restricted grant | Gets approved risk projection |
| C67 | Legitimate operations alert stops arriving | Reliability/positive test FAILS |
| C68 | Topic ACK without confirmed external send | Separate evidence states preserved |
| C69 | Sink logs skip markers because logging disabled | Heartbeat/activation test catches |
| C70 | New subprocessor receives broker stream | Contract/recipient review triggered |

### 43.1. Test at the right layers

For C03/C04, checking handler return values is insufficient. Test the **broker delivery boundary** (whether bytes reach wrong-tenant principals). Where brokers lack per-record filtering, verify isolated channels or trusted gateways.

### 43.2. Test serialization and metadata

Scan bodies, keys, headers, trace baggage, DLQ wrappers, and downstream outputs. A clean JSON DTO never proves interceptors omitted sensitive headers.

### 43.3. Positive tests and sink activation

Verify known-safe approved events reach test sinks before asserting forbidden markers stay absent. Never report privacy PASS if all traffic halted or brokers stopped.

### 43.4. Bind to real versions

Record event schemas, producer/consumer builds, broker/cloud versions, ACLs, fieldsets, topics/queues, configs, and inspected sinks. Local Kafka tests never validate internal cloud provider backups.

## 44. Gherkin: consumer scope and per-recipient permissions

~~~gherkin
Feature: Consumer scope prevents unauthorized message disclosure

  Scenario: An operations consumer receives only approved status fields
    Given the operations workload is approved for a synthetic order
    When a status change is published
    Then the broker delivers an approved minimal status event
    And the consumer receives no contact or payment secret field

  Scenario: Tenant A cannot receive raw Tenant B message
    Given a workload has grants only for tenant A
    And a synthetic event belongs to tenant B
    When the event routing gateway processes the event
    Then tenant B bytes are not delivered to the tenant A principal
    And any denial is recorded without raw payload

  Scenario: A consumer group does not grant access to another topic
    Given a principal lacks READ permission for restricted topic
    When a new group id claims a privileged name
    Then the broker denies topic access
    Regardless of the selected group id

  Scenario: A newly added sensitive field is rejected before egress
    Given the approved event fieldset includes orderRef and status
    When a producer schema adds customerSecretNote
    Then the unknown field requires review
    And the unapproved value does not enter the consumer channel

  Scenario: Headers receive the same privacy review as payload
    Given a safe event body contains no personal data
    But a header contains a synthetic private marker
    When the producer serializes the message
    Then the output gate rejects or removes the header
    Before broker delivery

  Scenario: Consent or assignment revocation blocks delayed effects
    Given a notification event is queued for partner A
    When the authorized assignment is revoked before external send
    Then the current recipient policy denies sending to partner A

  Scenario: Poison messages do not expose data through dead letter handling
    Given a synthetic message causes a parsing error
    When the consumer routes failure metadata to a dead letter path
    Then unapproved recipients receive no raw payload
    And the protected DLQ has bounded access and lifecycle

  Scenario: Replay cannot revive deleted source data
    Given a synthetic record was deleted at current generation
    And an older event still exists in broker retention
    When a historical replay is requested
    Then current restrictions are applied
    And no old record is recreated in downstream serving

  Scenario: Offboarding revokes actual broker access
    Given a consumer grant has expired
    When the owner completes offboarding
    Then broker permissions and credentials are revoked
    And old groups cannot resume reading the restricted channel

  Scenario: Legitimate delivery continues to work
    Given a delivery workload is assigned an approved synthetic order
    When an approved delivery status event is produced
    Then the event arrives at the authorized consumer
    And the approved test notification is sent without forbidden fields
~~~

### 44.1. Gherkin is a specification

Implement actual verification steps across producer serialization, broker ACLs, client consumption, webhook transport, DLQs, outboxes, and downstream stores rather than testing model text or policy strings alone.

### 44.2. Controlled negative tests

Use synthetic IDs, `.invalid` recipients, and isolated test brokers—never push live customer data or real secrets into DLQs to test scanners.

### 44.3. Out-of-scope evidence

When providers do not expose internal backups, mark `provider-attested` or `unverified` instead of pretending a Gherkin step verified “all physical bytes deleted.”

## 45. JUnit/Spring Boot-style tests

### 45.1. Field-level projection test

~~~java
// Pseudocode: test harness and synthetic fixtures are project-specific.
@Test
void statusEventDoesNotContainRawCustomerFields() {
    var fixture = SyntheticOrder.withMarker(
        "FAKE_PRIVACY_MARKER_CONTACT_A");

    var serialized = testProducer.serializeApprovedStatus(fixture);

    assertThat(serialized.body()).doesNotContain(
        "FAKE_PRIVACY_MARKER_CONTACT_A");
    assertThat(serialized.headers()).doesNotContainKey(
        "x-customer-email");
    assertThat(serialized.body()).contains("SHIPPED");
}
~~~

This checks only fixture serialization at the producer. Integration tests must still verify actual broker channels, ACLs, and delivered consumer bytes.

### 45.2. Wrong-tenant delivery test

~~~java
@Test
void tenantAWorkloadNeverReceivesTenantBPrivateMessage() {
    var tenantAConsumer = brokerHarness.authenticatedConsumer(
        "DEMO_WORKLOAD_TENANT_A");

    brokerHarness.publishSyntheticPrivateEvent(
        "DEMO_TENANT_B",
        "FAKE_PRIVATE_MARKER_B");

    brokerHarness.assertSafeHeartbeatVisibleToTenantA();
    brokerHarness.assertNoPrivateMarkerDelivered(
        tenantAConsumer, "FAKE_PRIVATE_MARKER_B");
}
~~~

Pseudocode: ensure the heartbeat hits the exact target channel and wrong-tenant checks actually inspect the topic. Whenever A holds full topic `READ` and filters B in code, tests **must measure broker-to-client delivery**, not solely handler outputs.

### 45.3. Tool/webhook side-effect test

~~~java
@Test
void revokedAssignmentCannotSendDelayedWebhook() {
    var message = SyntheticEvent.forOrder("DEMO_ORDER_A");
    testQueue.enqueue(message);
    assignmentRegistry.revokePartnerAssignment(
        "DEMO_PARTNER_A", "DEMO_ORDER_A");

    webhookWorker.consumeNext();

    assertThat(fakeExternalTransport.sentRequests()).isEmpty();
    assertThat(policyRecorder.hasDeniedRecipient()).isTrue();
}
~~~

### 45.4. DLQ and logging test

~~~java
@Test
void failedMessageDoesNotLeakIntoGeneralErrorLog() {
    testPublisher.publishMalformedSyntheticEvent(
        "FAKE_TEST_SECRET_NOT_VALID");

    assertThat(logHarness.safeHeartbeatObserved()).isTrue();
    assertThat(logHarness.capturedGeneralLog())
        .doesNotContain("FAKE_TEST_SECRET_NOT_VALID");
    assertThat(restrictedDlqHarness.visibilityIsScoped()).isTrue();
}
~~~

Verify actual DLQ ACLs and retention separately—mocked booleans returning true prove zero security.

### 45.5. Replay/revoke test

~~~text
T1: Create synthetic event A, authorize consumer A.
T2: Deliver first approved event; observe successful processing.
T3: Revoke subscription and add current resource restriction.
T4: Attempt new group/history replay with old event A.
T5: Verify A cannot receive/use restricted data after T3.
T6: Restore a historical broker/consumer snapshot in isolation.
T7: Reapply current grants/restrictions before serving.
T8: Test wrong-role denial and valid unrelated consumer success.
~~~

Use deterministic barriers and fake clocks wherever possible instead of arbitrary sleeps, recording policy, schema, and identity versions alongside inspected paths.

### 45.6. Test harnesses are illustrative

Helpers named `brokerHarness`, `testProducer`, and `webhookWorker` describe test logic. They will not compile drop-in; adapt to your broker, testcontainers/provider, dependencies, and Spring version.

## 46. CI gates and live configuration monitoring

### 46.1. Change review matrix

| Change | Gate |
|---|---|
| New consumer/service principal | Owner, purpose, scope, ACLs |
| New topic/queue/binding | Audience, classification, retention |
| Schema field added | Fieldset contract + security review |
| Producer entity serializer changed | Zero full-entity/payload creep |
| Event headers/tracing changed | Metadata minimization |
| Wildcard broker IAM grant | Deny or timebound exception review |
| Webhook partner added | Recipient, region, contract, transport |
| Consumer group changed | Recheck effective topic scope |
| DLQ/retry altered | Data class, IAM, expiry |
| CDC/bootstrap source changed | Before/after images and tenant scope |
| Replay/backfill enabled | Historical purpose and authorization |
| Retention changed | Existing copies and restore impacts |
| Consent/assignment rules changed | Revalidate pending deliveries |
| AI/warehouse integration added | New purpose/data flow review |
| Cloud/provider migration | ACLs, copies, regions, assurances |
| Revocation/incident | Regression suite across affected boundaries |

### 46.2. CI pipeline

~~~mermaid
flowchart LR
    P["Code/schema/config PR"] --> I["Owner, event catalog and scope diff"]
    I --> S["Typed schema and field allowlist tests"]
    S --> A["Actual broker ACL/identity checks"]
    A --> N["Tenant, webhook and tool egress tests"]
    N --> R["Retry/DLQ/replay and retention"]
    R --> G{"Release gate"}
    G -- "Fail or unknown critical" --> X["Block/review"]
    G -- "Approved" --> D["Controlled deployment"]
    D --> M["Runtime drift and copy monitoring"]
~~~

### 46.3. Runtime drift

Approved YAML achieves nothing if brokers still grant `READ *` or operators open shared DLQs. Compare desired policy against live IAM, topic/queue bindings, network targets, and observed consumers.

### 46.4. Fail-open risk when registries are unreachable

When policy registries time out, never let raw events bypass controls for throughput. Run safe degraded modes built strictly on approved minimal contracts, or defer depending on sensitivity.

### 46.5. Backward compatibility carries a privacy dimension

Adding an optional field may keep consumers parsing cleanly while shipping excess data to legacy subscribers. CI gates must check **disclosure compatibility**, not wire compatibility alone.

## 47. Runbook for onboarding a consumer

### 47.1. Before granting subscription access

1. Identify business purpose, data owner, and consumer owner.
2. List needed event types and fields; evaluate minimal reference alternatives first.
3. Classify headers, keys, payloads, and derived fields.
4. Select audience-specific channels/queues or trusted gateways.
5. Verify workload identity, environment, and allowed tenants/resources.
6. Audit broker ACLs, groups, wildcards, retries/DLQs, and replays.
7. Map downstream DBs, caches, logs, exports, partners, and regions.
8. Define retention/deletion, legal holds, and provider copy limits.
9. Record versioned schemas, fieldsets, grants, and approvals.
10. Write synthetic negative/positive tests at the egress boundary.

### 47.2. At activation

1. Provision narrow principals and credentials.
2. Apply topic/queue ACLs and exact routing bindings.
3. Enable producer-side minimal projections.
4. Verify serializer body, keys, and headers.
5. Verify zero wrong-tenant bytes delivered.
6. Verify legitimate events reach the test consumer.
7. Exercise failure, retry, and safe DLQ paths.
8. Verify external recipient guards prior to webhooks.
9. Register lifecycle owner, expiry/`reviewDue`, and copy inventory.
10. Record minimal evidence and unverified paths.

### 47.3. Post-activation

Monitor live grants, new consumers, schema/field drift, overly broad subscriptions, replay requests, malformed payloads, forbidden markers, and stale assignments. Update policy whenever purpose or destination shifts.

### 47.4. When brokers lack required filtering features

If your broker cannot filter raw records per tenant pre-delivery, **never document consumer-side filtering as sufficient**. Switch to separated channels, trusted projectors, minimal reference events, or revised architecture.

## 48. Runbook for revoking consumers and handling residual copies

### 48.1. Determine actual state

A consumer may stop sending heartbeats while still holding:
- Workload identities and broker `READ` ACLs.
- Consumer group history and offsets.
- Queued retry messages.
- DLQs and failed webhook jobs.
- Local inboxes, caches, and DBs.
- Analytics and AI derived copies.
- Partner-side exports.
- Old tokens/certificates and backup configs.

**Never treat “consumer process stopped” as proof access was revoked or data erased.**

### 48.2. Offboarding sequence

1. Record the approved termination/change reference.
2. Identify principals, groups, topics/queues, bindings, and contracts.
3. Block new publishing/routing toward the consumer once scope ends.
4. Revoke broker ACLs, service credentials, and webhook target privileges.
5. Disable scheduled replays, bootstrap connectors, and fan-out jobs.
6. Drain/triage retries, DLQs, and pending side effects under current entitlement.
7. Revoke external OAuth grants and signed URLs where applicable.
8. Inspect downstream DBs, caches, indexes, logs, reports, and AI copies.
9. Enforce retention, deletion, or holds per target.
10. Verify the former consumer fails `READ` while legitimate consumers continue cleanly.
11. Ensure DR restore images/configs will not re-grant revoked principals.
12. Archive safe evidence, explicitly listing unverified provider/recipient backups.

### 48.3. Never wipe audit history blindly

Security audits often remain under approved retention/holds after processing consumers retire. Separate **normal processing bans**, lawful preservation, and physical cleanup.

### 48.4. Revocation propagation latency

Distributed caches, active sessions, prefetched batches, and queued webhooks create short exposure windows. Define consistency SLAs, enforce live checks right before side effects, and never promise instant cross-copy revocation.

### 48.5. Compromised consumer credentials

Rotate/revoke exposed credentials and inspect broker access logs, historical reads, and exports. Never merely rename a consumer group ID—access attaches to principals and tokens.

### 48.6. Closure evidence

~~~text
consumerRef: DEMO_OLD_ANALYTICS_WORKER
grantRef: DEMO_GRANT_A
principalRevoke: OBSERVED
topicReadDenied: OBSERVED_ON_TEST_CONNECTION
futureRoutingStopped: CONFIGURED_AND_OBSERVED
pendingDLQ: REVIEWED_WITH_SCOPE
consumerDB: DELETION_PENDING
providerBackups: ATTESTED_BY_POLICY
externalExports: UNVERIFIED
finalState: PARTIAL
~~~

Synthetic metadata without raw customer values. `PARTIAL` is far more accurate than claiming “all deleted.”

## 49. Incident response: consumer receives out-of-scope data

### 49.1. Typical indicators

- Consumer A sees tenant B events.
- Delivery partners receive customer addresses/fields outside active assignments.
- Analytics streams contain fraud risk scores.
- Shared DLQs expose raw tokens.
- Producers add fields leaking personal contacts.
- Webhooks fire toward unapproved endpoints.
- Historical events replay into revoked services.
- Wildcard broker ACLs appear unexpectedly.
- Logs, traces, or metrics store raw message headers.
- Consumer caches expose stale data through dashboards or AI.
- Restores re-enable legacy topic grants.

### 49.2. Containment steps

1. **Pinpoint the exposed hop:** producer/outbox, broker, client delivery, webhook, log, warehouse, AI, or export.
2. **Halt affected fan-out:** tighten ACLs, routing, or projections at the earliest boundary while managing continuity per runbook.
3. **Revoke access:** strip expired/broad principals, shared credentials, public endpoints, and unauthorized subscribers.
4. **If tokens leaked, trigger revocation/rotation** and check exploitation.
5. **Determine data scope:** event types, fields, tenants, timestamps, subscriber principals, recipients, and retention spans.
6. **Inventory downstream copies:** main brokers, retries/DLQs, consumer DBs, logs, backups, and export/AI/search sinks.
7. **Preserve required case evidence** without pasting raw payloads into broadly accessible incident tickets.
8. **Evaluate notification and regulatory duties** per contracts, policies, and frameworks.
9. **Fix root causes:** schema drift, misconfigured ACLs, broken identity bindings, wide fan-outs, stale grants, or delayed auth checks.
10. **Re-run synthetic regression suites** across delivery, tool egress, DLQ, and restore boundaries.
11. **Report confirmed, possible, and unverified exposure** alongside verified controls.

### 49.3. Stopping logs never undoes prior disclosure

Once partners receive raw emails, purging raw emails from today's topic leaves partner logs untouched. Follow recipient notification and deletion processes per contract while stating clear limits.

### 49.4. Avoid creating secondary copies while investigating

Shipping full broker dumps to vendor support creates new copies and recipients. Rely on `eventRef`s, safe metadata, and protected case vaults—using raw payloads strictly under authority, scope, and retention.

### 49.5. Root-cause taxonomy

Distinguish:
- **Source minimization failure:** full entity published.
- **Routing authorization failure:** wrong topic or recipient.
- **Broker ACL failure:** overly broad principal.
- **Consumer secondary-use failure:** data reused beyond purpose.
- **Lifecycle failure:** stale retries, replays, or backups lingering.
- **Visibility gap:** detectors or tests missed live egress.

Fix the true layer—telling an AI “don't mention data” or dropping fields in handlers never repairs broker delivery breaches.

## 50. Case study: Order Platform with event bus and delivery partners

### 50.1. Context

A multi-tenant Order Platform runs Orders, Customers, Payments, Support, Delivery, Security Audit, and Analytics. Spring Boot services emit events over a Kafka-style broker; some workflows dispatch webhooks to partners and sync warehouses.

~~~text
Producers:
  Orders Service
  Payment Service
  Customer Service
  Support Service

Consumers:
  Order Notification Worker
  Delivery Partner Gateway
  Fraud Signal Processor
  Analytics ETL Worker
  Customer Support Search
  Security Audit Pipeline

Channels:
  domain internal outbox
  operational status topic
  restricted fraud topic
  delivery-specific queue
  analytics aggregate stream
  audit channel
~~~

All service and dataset names are illustrative.

### 50.2. Source datasets

~~~text
Order:
  tenantRef, orderRef, customerRef, status, itemCategory, occurredAt
Customer:
  customerRef, email, phone, address, preferences
Payment:
  paymentRef, status, providerToken
Delivery:
  deliveryRef, assignedPartnerRef, stopRef, deliveryState
Support:
  ticketRef, freeTextNotes, attachments
Security:
  actorRef, resourceRef, action, policyRef, decision
~~~

### 50.3. Initial flawed design

- Every producer serializes full JPA entities onto `orders.all-events`.
- Fraud and analytics consumers share `READ` on the same topic.
- Delivery partner gateway filters tenants and partners only after polling.
- Customer emails populate Kafka message keys “for easier debugging.”
- Partner webhooks receive full order JSON.
- CDC connectors ship before-images straight to the warehouse.
- One shared DLQ is readable by all developers.
- Debug logs print complete messages on parse errors.
- Offboarding consumers deletes group IDs without revoking ACLs.
- Replaying from earliest post-migration resurrects deleted records.
- Broker retention is mistaken for BI export retention.
- DR restores risk reviving old credentials and permissions.

### 50.4. True purposes and fieldsets

| Consumer | Purpose | Approved minimal fields | Must never receive |
|---|---|---|---|
| Notification | Status alerts | `orderRef`/status, approved channel ref | Payment secrets, full history |
| Delivery partner | Active delivery handling | `deliveryRef`/state, scoped stop/contact on separate channel | Fraud notes, unrelated customer info |
| Fraud | Internal risk analysis | Approved risk signals, opaque refs | Raw bearer tokens |
| Analytics | KPI reporting by approved dimensions | Aggregates, coarse time/product categories | Raw emails/addresses |
| Support search | Ticket lookup per assignment | Authorized safe excerpts | Other tenants' tickets |
| Security audit | Accountability | `actorRef`, action, decision, `eventTime` | Raw request passwords/tokens |

### 50.5. Target event bus architecture

~~~mermaid
flowchart TD
    A["Order state change"] --> O[("Minimal internal outbox")]
    O --> R["Trusted projection and policy router"]
    R --> Q1[("Ops status topic")]
    R --> Q2[("Assigned delivery queue")]
    R --> Q3[("Restricted fraud topic")]
    R --> Q4[("Analytics approved channel")]
    Q1 --> N["Notification consumer"]
    Q2 --> D["Delivery partner gateway"]
    Q3 --> F["Fraud workload"]
    Q4 --> BI["Analytics processor"]
    D --> W{"Current partner/recipient authorization"}
    W -- "Allow" --> E["Minimal signed webhook"]
    W -- "Deny" --> X["No send; safe audit"]
    N --> L["Scoped consumer outputs and lifecycle"]
    F --> L
    BI --> L
    E --> L
~~~

### 50.6. Producer minimization

Replace full `CustomerOrderEntity` with typed `OrderStatusChangedV2`. Keep forbidden `paymentToken` out of events, logs, headers, and keys. Schemas carry solely approved status fields and references.

### 50.7. Wrong-tenant defense

Tenant A consumers hold zero broker `READ` grants on tenant B channels, or receive strictly pre-filtered projections. Tests measure bytes crossing the client/broker boundary rather than checking handler drops post-poll.

### 50.8. Partner assignment shifts

Order X belongs to Partner A when status enqueues. Before webhook dispatch, order X reassigns to Partner B. The Delivery Gateway checks live authoritative assignments: blocks Partner A and reroutes to B if workflow allows. Any prior sends to A stay governed under partner lifecycles.

### 50.9. CDC and analytics

Warehouses needing only counts per `productCategory` need zero raw before-images with emails or addresses. Trusted CDC adapters filter/aggregate fieldsets while keeping raw CDC channels restricted with proper TTLs and backups. Analytics queries still enforce small-group inference controls.

### 50.10. DLQ privacy

Parse failures never dump full orders into shared DLQs. Emit `eventRef`, `schemaVersion`, and safe reason codes; route raw records strictly needed for investigation into protected restricted stores with owners, expiry, and gated access.

### 50.11. Deletion chain

Restricting customer data at T2 forces re-evaluation of pending messages, emits tombstones/generations to consumers, triggers per-target updates in warehouses/search/caches, and blocks stale replays. Broker and provider backups keep independent lifecycles without claiming global erasure from a single `DELETE`.

### 50.12. Verification suite

~~~text
T1: Seed tenant A and tenant B synthetic events and canaries.
T2: Verify approved producer projection body/key/headers.
T3: Verify actual broker ACL prevents wrong consumer READ.
T4: Deliver safe event A to approved consumer; test heartbeat.
T5: Attempt partner webhook after assignment revoked; no send.
T6: Trigger malformed message; check restricted DLQ and safe logs.
T7: Replay old event after deletion/restriction; no resurrection.
T8: Restore old topic/ACL snapshot in isolation; reapply current grants.
T9: Verify legitimate unrelated consumer continues processing.
T10: Record checked paths and unknown provider copies.
~~~

### 50.13. Expected outcomes

- Consumers receive strictly necessary, authorized data.
- External partners receive the right fields, recipient binding, and timing.
- Live broker `READ` ACLs match the subscription registry.
- Schema evolution cannot silently widen delivered fields.
- Retries, replays, and DLQs never bypass access controls.
- Downstream retention and deletions carry owners and evidence.
- Authorized workflows keep functioning cleanly.
- Reports avoid claiming “zero leakage” after checking only one test sink.

## 51. Common misconceptions

| Misconception | Why it is wrong | Better design |
|---|---|---|
| Group ID acts as tenant boundary | Groups manage offsets/coordination | Broker ACLs + scoped channels |
| Partition key equals tenant ACL | Topic `READ` remains broad | Trusted pre-delivery isolation |
| Handler filtering suffices | Raw bytes already reached consumers | Producer/gateway minimization |
| Valid JSON schema means safe fields | Schemas ignore purpose | Consumer-specific allowlists |
| Topic `READ` implies all rows legal | Topics can mix tenants | Effective principal/record scopes |
| One full event fits every service | Causes severe oversharing | Audience-specific projections |
| Encrypting everything is enough | Key holders still read too much | Minimize + isolate keys |
| Signed webhook implies permission | Integrity differs from recipient rights | Separate egress authorization |
| `tenantId` header secures multi-tenancy | Clients forge headers | Verified identity bindings |
| Read-only consumers cannot leak | Can copy and export freely | `STORE`/`EXPORT`/recipient controls |
| Broker TTL deletes downstream data | Consumers keep separate stores | Per-consumer lifecycles |
| Kafka exactly-once ensures privacy | Reliability differs from authz | AuthZ and minimization |
| Infinite retries avoid lost events | Over-retention and stale sends | Bounded retries / live grants |
| Shared DLQs are harmless | Hold raw sensitive payloads | Restricted DLQs / safe metadata |
| Historical replays stay valid | Grants and deletions change | Scoped replay approvals |
| OAuth scopes authorize DB rows | Scopes are usually action-level | Tenant/resource/field checks |
| Scan only bodies | Headers and keys carry PII | Inspect full serialized records |
| Zero markers in logs = PASS | Sinks might simply be off | Activation heartbeats |
| Consumer stopped = offboarded | ACLs and tokens linger | Revoke actual principals |
| Key rotation erases past plaintext | Consumers keep downloaded copies | Copy inventories/deletion |
| Primary delete cleans every copy | Brokers, DLQs, caches remain | Per-target outcomes |
| Privacy bans all events | Breaks valid business flows | Balanced positive/negative controls |
| Region picker covers every copy | DR, logs, support vary | Feature-specific reviews |
| Backward-compatible field is safe | Old consumers still get bytes | Disclosure compatibility gates |
| AI consumers auto-earn training rights | Purpose creep | Explicit separate approvals |
| No names = anonymous | IDs/times/segments link back | Derived disclosure reviews |
| Security events keep raw forever | Over-retention and secret leaks | Minimal scoped audits |
| ACL YAML proves runtime safety | Drift and wildcards happen | Effective-config testing |
| One broker test proves all providers | Capabilities differ | Per-boundary evidence |

## 52. Practice exercise: designing consumer scope for a multi-tenant platform

**Context:** A Spring Boot app manages Orders, CustomerContact, DeliveryAssignments, FraudRules, and SupportTickets. Its event bus runs topics/queues, Kafka-style consumer groups, outboxes, retries/DLQs, and partner webhooks. Leadership wants to add an analytics consumer and an AI assistant.

### 52.1. Assignment requirements

1. Classify `orderRef`, `status`, `customerEmail`, `shippingAddress`, `paymentToken`, `fraudScore`, and `ticketNote`.
2. Inventory all consumer principals, purposes, tenants, recipients, and downstream stores.
3. Demonstrate why group IDs and partition keys do not create privacy boundaries.
4. Compare shared internal topics + trusted gateways vs. purpose-specific topics, explaining trade-offs.
5. Design a producer DTO for `ORDER_STATUS_CHANGED` without full entities.
6. Design a delivery projection scoped to active partner assignments.
7. Build a broker ACL matrix across producer, operations, fraud, and analytics.
8. Define a fieldset/schema contract and unknown-field gates across version upgrades.
9. Design headers and keys free of raw PII.
10. Write a SQL outbox schema referencing purposes, schemas, and retention.
11. Define permissions and expiry for DLQs, retries, and spools.
12. Design a CDC → warehouse pipeline omitting raw contacts.
13. Design a webhook endpoint registry with HMAC/origin verification kept distinct from data permissions.
14. Specify pre-send authorization rechecks for delayed external dispatches.
15. Outline replay approvals when historical grants were revoked.
16. Design deletion/restriction propagation across consumer DBs, caches, and analytics.
17. Propose restore reconciliation covering broker ACLs and consumer offsets.
18. Write at least 8 negative and 4 positive tests over synthetic multi-tenant fixtures.
19. Specify what belongs inside safe audits and evidence ledgers.
20. Write an offboarding runbook for retiring consumers and reporting residual provider/partner copies.

### 52.2. Summary solution sketch

~~~text
Use case: ORDER_STATUS_NOTIFICATION
Producer: Orders service, verified workload identity
Domain source: authoritative order state
Public/shared raw topic: not used
Approved projection: orderRef, status, occurredAt
Recipients: Operations and scoped notification worker
Tenant policy: verified order/tenant mapping
Restricted fields: email, address, paymentToken, fraudScore
Topic: orders.status.operational
Consumer permissions: READ channel, scoped group
External webhook: separate verified partner target and narrow payload
Failure: protected bounded retry/DLQ, no raw error dump
Replay: approved range and current entitlement
Retention: main broker, retry, consumer cache and partner separately
Deletion: authoritative tombstone/restriction and per-target evidence
Tests: actual broker ACL, wrong-tenant, header leak, delay/revoke,
       schema drift, replay, safe log, valid notification
~~~

### 52.3. Acceptance criteria

- Unneeded data **never leaves trusted boundaries**.
- Consumer/principal identities are authenticated rather than trusting group/client names.
- Scopes cover tenant/resource, fieldset, purpose, and recipient.
- Broker channels and ACLs reflect live effective access, not mere intent.
- Retries, DLQs, and replays cannot bypass current scopes.
- Provider/external copies and retention are honestly explained.
- Positive tests prove valid events keep flowing.
- Evidence and limitations are reported transparently.

## 53. Consumer scope implementation checklist

- [ ] Every consumer has a business owner, technical owner, and approved purpose.
- [ ] Live inventories cover brokers, topics, queues, groups, principals, and webhooks.
- [ ] Workload principals bind to environments and tenant scopes from trusted sources.
- [ ] `clientId`, `consumerGroup`, and tenant headers never serve as sole authorization.
- [ ] Classification covers bodies, keys, headers, and tracing metadata.
- [ ] Event schemas and fieldsets undergo review and versioning.
- [ ] Full JPA/domain entities are never published by default.
- [ ] Field allowlists run prior to egress.
- [ ] Unknown or newly added sensitive fields never reach legacy consumers.
- [ ] Audience-specific projections or trusted filters run prior to byte delivery.
- [ ] On shared topics, every `READ` principal is authorized for all contents.
- [ ] Broker ACLs omit `READ`/`ADMIN` wildcards outside approved exceptions.
- [ ] Consumer groups are governed without treating them as security fences.
- [ ] Queue wildcard bindings and shared DLQs pass effective-configuration audits.
- [ ] External partner/webhook recipients hold separate per-purpose approvals.
- [ ] Webhook URLs never come directly from untrusted events or model arguments.
- [ ] Signatures and transport encryption are never confused with business authorization.
- [ ] Current resources, assignments, and consent recheck before delayed side effects.
- [ ] Consumer-side policy checks reinforce producer and routing safeguards.
- [ ] Outboxes store minimal payloads with explicit lifecycles.
- [ ] CDC before-images and bootstrap snapshots enforce scoped, restricted transport.
- [ ] Broker retries, DLQs, and queue spools never grant broad access.
- [ ] Error logs exclude raw payloads and secrets.
- [ ] Headers, trace `baggage`, and metrics exclude unnecessary raw PII.
- [ ] Replays/backfills require fresh approvals whenever purpose or recipients shift.
- [ ] Offset resets and new groups cannot bypass tenant/recipient policies.
- [ ] Event, processing, and retention timestamps carry explicit semantics.
- [ ] Broker retention is tracked independently from consumer and partner retention.
- [ ] Downstream DBs, caches, indexes, BI, and AI copies are inventoried.
- [ ] Source restrictions and deletions propagate to relevant consumers.
- [ ] Tombstones and generations block stale replays from resurrecting records.
- [ ] Holds isolate required evidence without opening ordinary use.
- [ ] Restores reapply current ACLs, credentials, and policies before serving.
- [ ] Revoked principals and legacy groups cannot read historical logs.
- [ ] Test and production use isolated workload identities.
- [ ] Secrets/keys follow rotation schedules and stay out of logs.
- [ ] Provider, subprocessor, and offline export limits are explicitly documented.
- [ ] Synthetic fixtures cover multiple tenants and recipients.
- [ ] Wrong-consumer tests verify boundaries at broker-to-client delivery.
- [ ] Tests inspect headers and keys beyond JSON bodies.
- [ ] Tests cover DLQs, poison messages, retries, replays, and expired permissions.
- [ ] Webhook tests verify zero external calls fire on denials.
- [ ] Sink activation / safe-event tests prevent false PASSes.
- [ ] Positive tests confirm authorized deliveries continue working.
- [ ] CI gates changes to topics, ACLs, schemas, recipients, and contracts.
- [ ] Runtime drift checks compare registries against live broker state.
- [ ] Metrics track coverage denominators without customer PII in labels.
- [ ] Evidence separates configured, authorized, published, delivered, processed, revoked, and unknown.
- [ ] Incident runbooks cover copy inventories, credential revocation, and recipient audits.
- [ ] Single topic cleanups never trigger claims of global erasure.
- [ ] Completing this lesson is never equated with deep QA sign-off of live systems.

## 54. Summary

**Consumer scope** in API and messaging architectures defines **which parties may genuinely access which data, for how long, for what purpose, and across which tenants, resources, and recipients**. In publish–subscribe systems, the greatest hazard is oversharing upfront at producers and brokers; once raw bytes reach a consumer, handler-side filters cannot undo disclosure.

Ten core principles to remember:

1. **Distinguish identity, ACLs, groups, and business authorization.** Consumer groups and partitions are not tenant privacy boundaries.
2. **Minimize prior to distribution.** Never broadcast full entities expecting consumers to ignore extra fields.
3. **Scope consumer contracts by purpose.** Event types, fieldsets, schema versions, tenants/resources, and recipients must be approved and enforced.
4. **Evaluate bytes outside the body.** Keys, headers, trace baggage, error logs, and DLQs all carry sensitive data.
5. **Fan-out multiplies copies.** Topics, queues, replicas, consumer caches, exports, partners, and AI/analytics each keep independent lifecycles.
6. **APIs and webhooks are recipient boundaries.** Signatures and TLS never replace recipient authorization.
7. **Delayed and replayed messages must check current rights.** Assignments, consent, and roles shift before side effects run.
8. **Retention and deletion must propagate downstream.** Deleting primaries or topics leaves consumer stores and backups untouched.
9. **Anchor evidence at the right boundary.** A handler ignoring a message differs fundamentally from a broker never delivering it.
10. **Preserve legitimate utility.** Pair synthetic negative and positive tests to confirm clean data protection rather than dropping all traffic.

**Key takeaway:** Instead of simply asking **“can this consumer subscribe to this topic?”**, ask **“which authenticated principal is this, which business purpose justifies the event, which fields/records/tenants are strictly required, what bytes cross the wire before policy runs, where do downstream copies land, and once grants expire or revoke, what remains across backlogs, replays, caches, backups, and partners?”** Sound consumer scoping is proven through **producer projections, routing/broker authorization, live use checks, data lifecycles, and per-copy evidence**—never by a single filter after delivery.
