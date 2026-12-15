# Event subscription — Authorizing event stream subscriptions and deliveries

## Learning objectives

After this lesson, learners will be able to:

1. Explain what **event subscription** is and distinguish **stream subscription permission** from **per-event delivery permission**, **history/replay read permission**, **publish permission**, and **subscription management permission**.
2. Express authorization decisions using **subject – action – resource – context** for subscriptions, tenants, topics, events, objects, fields, and consumer groups; combine RBAC, ABAC, ReBAC/ownership, purpose, and delegation.
3. Design enforcement at **server-side PEP/PDP/PIP** and broker without trusting client-declared topics, filters, consumer IDs, tenants, or scopes; never treat a successful subscription as permanent access.
4. Protect **SSE, WebSockets, webhooks, queues/pub-sub, Kafka, AMQP, or MQTT** against cross-tenant leakage, wildcard topics, confused deputies, unauthorized replays, stale permissions, and metadata leakage.
5. Apply TypeScript code, SQL, diagrams, test matrices, and audits to protect the **subscribe → activate → deliver → ack/retry/replay → revoke/expire** lifecycle; define consistency bounds and **deny by default / fail closed** conditions.

## 1. What is event subscription?

In an event-driven system, a **producer** publishes an event when a change occurs—for example, a document is updated or an invoice is approved. A **subscriber/consumer** registers for a channel, event type, or data source to receive matching events as they appear.

~~~text
Document Service (producer)
    |
    | document.updated {tenant=T-A, document=D-101}
    v
Event Broker / Stream
    |
    +--> Lan's subscription: allowed to receive updates for D-101?
    |
    +--> Minh's subscription: only allowed to view D-102?
    |
    +--> Subscriber outside T-A: must not receive T-A events.
~~~

**A subscription is a resource requiring authorization**, not merely clicking “Follow.” It can expose:

- The existence, name, ID, or state of objects.
- Change timestamps, business frequency, and user activity.
- Sensitive data inside payloads, headers, topic names, or keys.
- Cross-tenant information if subscribed with the wrong scope.
- Event history when replaying or resetting offsets.

### Multi-tenant example

Tenant `T-A` has Lan's document `D-101` and Ha's document `D-102`. Minh has the `viewer` role but only has read access to `D-101`. Tenant `T-B` has `D-901`.

If Minh subscribes:

~~~json
{
  "tenantId": "T-A",
  "eventTypes": ["document.updated"],
  "resourceIds": ["D-101"],
  "deliveryChannel": "sse"
}
~~~

the system may allow the subscription on `D-101` if Minh has **subscribe** permission and appropriate event-reception rights. However, if Minh changes `resourceIds` to `["*"]` or adds `D-901` from `T-B`, the server must **verify the real scope**, never trusting filters supplied by the browser.

**A successful subscription is not a Permit for all future events.** Roles, owners, memberships, classifications, event types, and policies can change while the subscription remains active.

## 2. Five distinct authorization actions

| Action | Meaning | Control point |
| --- | --- | --- |
| `event.subscription.create` | Create a new subscription | Who is subscribing to which event types/resources/tenant? |
| `event.subscription.read` | View subscription metadata | Who may list subscriptions, endpoints, secret metadata? |
| `event.subscription.update` | Change filters, topics, channels, delivery settings | Is the entire new scope still valid? |
| `event.subscription.delete` | Cancel a subscription or disable delivery | Is the actor an authorized owner/manager? |
| `event.deliver` | Send a specific event to a subscriber | Are the event/object/fields still within current permissions? |
| `event.history.read` | Re-read old events or backfill | Time range, retention, resource history, purpose? |
| `event.consumer.ack` | Acknowledge processing a delivery | Matching consumer/subscription/delivery ID? |
| `event.publish` | Producer allowed to emit events | Producer identity, event type, and tenant/resource? |

**Do not collapse all actions into a single `canUseEvents` flag.** A consumer allowed to create a subscription may not be allowed to widen filters to wildcards, view another consumer's webhook secret, reset offsets, or publish forged events.

### Subscribing differs from reading data

~~~text
Minh has event.subscription.create
Minh DOES NOT have document.read(D-102)

=> Minh must not create a subscription receiving D-102 payloads
   merely because he has permission to call "create subscription".
~~~

Similarly, a subscriber allowed to receive **`document.updated`** for `D-101` does not automatically have permission to receive **`document.securityPolicy.changed`**, **`user.privateData.updated`**, or the entire document contents.

## 3. Subject and resource model

For messaging/events, multiple identities must be distinguished:

| Identity | Role | Must not be confused with |
| --- | --- | --- |
| **Producer principal** | Service emitting events | Does not automatically represent every event's subject |
| **Requesting actor** | User/app creating a subscription via API | Not a broker superuser |
| **Subscription owner** | Principal responsible for managing the subscription | Not automatically allowed to receive every event |
| **Delivery recipient** | User/service/webhook actually receiving the data | Must have verified destination/scope |
| **Consumer service principal** | Worker using credentials to connect to the broker | Technical permission does not replace domain permission |
| **Effective subject** | Represented user/tenant under delegation | Must verify grant, TTL, and real actor |
| **Broker identity** | Credential authenticating to topics/groups | Broker ACL alone is insufficient for object-level access |

For instance, a subscription created by Lan sends events to a partner app's webhook. You must establish **who is authorized to create it**, **whether the partner app may receive this data**, **which destination is acceptable**, and **which worker is permitted to send it**. A valid service JWT does not automatically grant permission to read data across all tenants.

### Resource hierarchy

~~~text
Tenant T-A
  Project P-7
    Document D-101
      event: document.updated
      event: document.approved
      event: document.confidentialField.changed
  Project P-8
    Document D-102

Subscription S-8:
  tenantId=T-A
  subscriber=Minh
  allowed resourceId=D-101
  eventType=document.updated
  delivery=sse
~~~

If document read access comes from project membership, evaluate **current relationships** and inheritance/break-inheritance rules. A subscription does not make a user an owner of the document or a member of the project.

## 4. Combining event subscriptions with RBAC, ABAC, ReBAC, and tenants

Suppose:

~~~text
Subject: Minh
Action:  event.subscription.create
Target:  document.updated of D-101
Context:
  tenant=T-A
  active membership=T-A
  authorized purpose=project-updates
  subscription expires in 24h
  delivery=sse
~~~

**RBAC** may grant the user `event.subscription.create`, yet **object-level** rules still decide which documents are in scope. **ABAC** governs event types, classifications, purposes, lifetimes, devices/cases, or delivery channels. **Tenant isolation** prevents using a `T-A` role to receive `T-B`. **ReBAC** checks whether the user currently holds owner, editor, project member, or ACL reader relationships to the object.

### Illustrative rule

~~~text
PERMIT event.subscription.create IF
  authenticated(actor)
  AND activeMembership(actor, target.tenantId)
  AND hasPermission(actor, tenant, event.subscription.create)
  AND subscriberEligible(actor, deliveryIdentity, tenant)
  AND every requested resource belongs to tenant
  AND every requested (resource,eventType) pair is subscribable
  AND actor currently allowed to receive that event class for resource
  AND requested filter/fields are within server-allowed scope
  AND TTL/delivery destination/quotas are within policy
  AND no applicable explicit deny or SoD restriction

ELSE: do not create subscription.
~~~

**Permission to receive an event** may correspond to `document.read`, `document.events.read`, or a dedicated permission such as `document.auditTrail.subscribe`. There is no rule that all document events must share the same read permission; **what the event contains** dictates the required permission.

## 5. Subscribe-time vs delivery-time authorization

This is the most important distinction in the lesson:

| Point in time | Question | Mandatory control |
| --- | --- | --- |
| **Create subscription** | May the actor track this scope/event type right now? | Role, object, tenant, allowlisted scope, TTL |
| **Activate/connect** | Is the current credential/session still valid? | Subscriber identity, token, tenant, status |
| **Deliver each event** | Can event E of resource R be sent to the current recipient? | Event type, resource/field permissions, status/revoke |
| **Ack** | Is the caller allowed to confirm this delivery? | Subscription/consumer group/delivery binding |
| **Retry** | Is the failed event still within the recipient's permissions? | Freshness/revalidation rules, no bypass |
| **Replay/backfill** | Is the recipient allowed to view past history? | Time range, retention, historical policy, event fields |
| **Update** | Does the modified scope widen access? | Evaluate the **entire new scope** |
| **Revoke/expire** | Are deliveries, credentials, caches, and connections stopped? | Status/version, propagation/TTL, and audit |

~~~text
T1: Minh has permission for D-101 -> creates subscription S-8 -> Permit.
T2: Minh is removed from the project or D-101 changes owner/classification.
T3: Event E-99 (D-101) occurs.

Wrong: "S-8 was Permitted at T1, so deliver payload at T3."
Right: Determine policy freshness and check permission at delivery T3;
       under a continuous authorization policy, Deny.
~~~

### A tough question: authorized when the event occurred, revoked before delivery

If the broker has a backlog, an event emitted while the user still had access is delivered late after revocation. There are two models:

- **Current-authority model:** the recipient must still be authorized at delivery time. This is the lesson's primary choice for sensitive data.
- **Entitlement-at-event-time model:** permissions are fixed when the event occurs under an explicit contract; requires proving grant basis, expiry, revocation policy, encryption, and minimizing time data sits in queues.

**Never implicitly assume one model applies to everything.** For events containing sensitive data, current-authority prevents stale grants from receiving further updates; how strictly it can be enforced depends on the broker, snapshot transactions, and revocation policy.

## 6. Broker ACLs do not replace domain authorization

Brokers such as Kafka, AMQP/RabbitMQ, MQTT, or pub/sub services can enforce permissions:

~~~text
producer-service:
  WRITE tenant-A-events

subscription-dispatcher:
  READ tenant-A-events
  WRITE delivery-jobs

untrusted-client:
  NO DIRECT ACCESS to private tenant event topics
~~~

Broker ACLs control **which principal can publish/consume a topic, queue, exchange, or consumer group**. They usually cannot understand **who owns D-101**, **which fields a subscriber may see**, or **whether a project role was revoked**.

### Two layers of control

~~~text
Broker-level:
  may service X READ topic "tenant-A-documents"?

Domain-level:
  may user Minh receive document.updated(D-101)?
  does subscriber S-8 match eventType/tenant/resource?
  which payload fields are allowed to appear?
~~~

When a dispatcher uses a broker credential that reads all events in `T-A`, **never treat that broad credential as an automatic Permit to push every event to every client**. If clients connect directly to the broker, ACLs must be designed with per-identity scopes or the broker must enforce sufficiently granular policies; never hand shared dispatcher credentials to browsers.

## 7. Topics and event types do not create permissions

Examples of names:

~~~text
tenant.T-A.document.D-101.updated
tenant.T-A.document.*
tenant.*.document.updated
audit.events
billing.payment.completed
~~~

An attacker might try wildcard `tenant.*`, platform-level topics, audit events, or guessing resource names. **A topic name is not proof of permission**, even when it contains a tenant ID.

### Do not equate filters with authorization

~~~json
{
  "topic": "all-documents",
  "filter": "tenantId == 'T-A' && documentId == 'D-101'"
}
~~~

If clients can edit filters and the server passes them verbatim to the broker, data access can widen. A syntactically valid filter query **is not necessarily safe**: predicates can exceed permissions, touch confidential fields, or use wildcards/`OR` to bypass tenant conditions.

**Filters select data**, whereas **authorization is the trust boundary**. For custom filters, the server must parse into a restricted AST, enforce mandatory tenant/resource constraints, or compile filters from **verified scopes** instead of concatenating client-supplied strings.

### Example of widening scope via OR

~~~text
Allowed: tenantId == 'T-A' AND documentId == 'D-101'

Client tries:
  tenantId == 'T-A' AND documentId == 'D-101'
  OR tenantId == 'T-B'
~~~

Never allow filters to open `T-B`. Better yet, define subscriptions using validated IDs/enums and compile filters server-side from verified permissions.

## 8. Subscription data fields

A subscription record needs enough fields for re-evaluation and auditing:

~~~json
{
  "id": "S-8",
  "tenantId": "T-A",
  "subscriberPrincipalId": "user-minh",
  "createdByActorId": "user-minh",
  "deliveryMode": "sse",
  "eventBindings": [
    { "eventType": "document.updated", "resourceId": "D-101" }
  ],
  "validFrom": "2026-11-28T10:00:00Z",
  "expiresAt": "2026-11-29T10:00:00Z",
  "status": "active",
  "version": 1,
  "policyVersion": "subscription.v2",
  "allowReplay": false
}
~~~

**These values are illustrative.** Clients must not be allowed to supply `subscriberPrincipalId`, `tenantId`, `policyVersion`, or `status=active` and store them directly in the DB. The server must:

1. Obtain the real actor from authentication.
2. Verify recipient eligibility (either the actor or an authorized service principal).
3. Resolve tenant and resources from authoritative sources.
4. Compute **approved `eventBindings`**, rather than blindly copying proposals.
5. Constrain duration, wildcards, replays, delivery modes, and fields.
6. Persist status/version/authorization basis with transactions and audit/outbox.

### Why store version?

If a subscription is cancelled or updated while an event is queued for delivery, the dispatcher might hold a stale snapshot. `version`, `status`, and invalidation are part of freshness controls; the version field alone **does not prevent races** unless the dispatcher actually re-checks it.

## 9. Complete authorization sequence

~~~mermaid
sequenceDiagram
    participant U as Minh / Subscriber
    participant API as Subscription API / PEP
    participant PIP as Membership + Resource PIP
    participant PDP as Authorization PDP
    participant DB as Subscription DB
    participant PUB as Producer + Event Broker
    participant DIS as Dispatcher / Delivery PEP
    U->>API: POST /subscriptions (D-101, document.updated)
    API->>API: Verify actor and canonical create action
    API->>PIP: Load T-A membership, D-101, event policy
    PIP-->>API: Verified facts
    API->>PDP: Decide subscription.create + scope
    PDP-->>API: Permit / Deny / Indeterminate
    alt Issue Permit
      API->>DB: Commit scoped S-8 + audit
      DB-->>U: S-8 active
    else Not Permit
      API-->>U: No subscription created
    end
    PUB->>DIS: Event E-99 (D-101, tenant=T-A)
    DIS->>DB: Load S-8 current status/version/bindings
    DIS->>PIP: Current recipient, object, event, permission
    PIP-->>DIS: Verified current authorization facts
    DIS->>PDP: Decide event.deliver(E-99 -> S-8)
    PDP-->>DIS: Permit / Deny / Indeterminate
    alt Final delivery Permit
      DIS-->>U: Authorized event projection
    else Not Permit
      DIS-->>U: No sensitive event delivered
    end
~~~

Not every broker can invoke the PDP per message at full throughput. **Precomputed entitlements + short TTL + version/invalidation + partitioning** can be used when the threat model and revocation SLA allow; **measure and document the stale window** rather than assuming every event on the broker may be delivered to users.

## 10. Do not mix publish, subscribe, and state mutation permissions

A producer service with `event.publish(document.updated)` does not automatically have:

- `document.updateContent` to modify the actual document.
- Permission to subscribe to all private events.
- Permission to publish `audit.events.deleted` or `payment.completed`.
- Permission to set arbitrary `tenantId`/`actorId` values and have them accepted as verified facts.

**Event publishing is usually the consequence of an authorized business command**, so prefer emitting via outbox/transactions after command commit. Accept events only with valid provenance/producer identity; if a producer emits messages directly outside a business state transition, policy must treat them as distinct commands and distrust self-declared metadata.

### Why are forged events dangerous?

~~~json
{
  "type": "membership.roleGranted",
  "tenantId": "T-A",
  "actorId": "admin",
  "targetId": "attacker",
  "role": "tenant_admin"
}
~~~

If an IAM consumer simply reads payloads and assigns roles, an unauthorized publisher can escalate privileges. Consumers must authenticate event origin, verify contracts, link to business transactions, and **enforce authorization for real effects**; never treat “the message reached the queue” as Permit.

## 11. Filters and wildcards: widening scope subtly

Suppose Minh is allowed to view:

~~~text
document.updated(D-101)
document.approved(D-102)
~~~

If the system accepts:

~~~json
{
  "resourceIds": ["D-101", "D-102"],
  "eventTypes": ["document.updated", "document.approved"]
}
~~~

and interprets this as the full Cartesian product of both arrays, the subscription accidentally grants:

~~~text
document.approved(D-101)   // unverified
document.updated(D-102)    // unverified
~~~

Just like delegation, **permissions must be checked per `(resource,eventType)` pair**. If business semantics require a Cartesian product, verify **every pair** before saving. A clearer design is:

~~~json
{
  "eventBindings": [
    { "resourceId": "D-101", "eventType": "document.updated" },
    { "resourceId": "D-102", "eventType": "document.approved" }
  ]
}
~~~

### Wildcards are not always forbidden, but need dedicated policies

An indexer service may be granted permission to subscribe to all documents in **a defined set of tenants** for indexing. That wildcard still requires:

- A specific service principal and explicit application grant.
- Exact tenant(s), event type(s), classification, and purpose.
- Quotas, TTL/rotation, retention, and auditing.
- Safeguards so adding/removing tenants does not silently open platform-wide scope.
- Downstream authorization so out-of-scope data is not indexed.

**Do not allow ordinary users to subscribe to `tenant.*` merely because the broker supports wildcards.**

## 12. Field-level event authorization and data minimization

An event payload can contain data a subscriber is not allowed to read.

~~~json
{
  "eventId": "E-99",
  "type": "document.updated",
  "tenantId": "T-A",
  "resourceId": "D-101",
  "payload": {
    "title": "Q4 Plan",
    "status": "draft",
    "riskNote": "Internal investigation",
    "bankAccount": "Bank account details"
  }
}
~~~

If an actor may only view title/status, never send the full event JSON and rely on the UI to hide `riskNote` and `bankAccount`.

### Server constructs views per recipient class

~~~json
{
  "eventId": "E-99",
  "type": "document.updated",
  "resourceId": "D-101",
  "occurredAt": "2026-11-28T10:00:00Z",
  "changes": {
    "titleChanged": true,
    "statusChanged": false
  }
}
~~~

Another pattern is having events carry only **ID + version**, while recipients call the document API to read what they are currently permitted to see. This reduces sensitive payloads inside brokers, yet **ID/event type/timestamp metadata itself can still be sensitive**. Evaluate what is safe to expose.

### Metadata and errors also need masking

Not just `payload`: headers, partition keys, routing keys, topic names, error reasons, retry details, and trace baggage can also expose IDs, emails, or tenants. Never leak internal logs or another tenant's dead-letter payloads to clients.

### Schema versions

When a producer adds new fields, subscribers must not automatically see them merely because a serializer forwards the whole payload. Use **versioned projection allowlists** and review field-level policies before exposing new fields.

## 13. Delivery channels and trust boundaries

| Delivery mode | How subscriber receives | Primary risk points |
| --- | --- | --- |
| **SSE (Server-Sent Events)** | Unidirectional server → browser HTTP stream | Expired session/token, long-lived open stream, events leaked outside ACL |
| **WebSocket** | Bidirectional connection with multiple subscribe/unsubscribe messages | Valid handshake followed by unauthorized subscribe messages, stale roles |
| **Webhook** | Server sends HTTP to recipient endpoint | Destination hijack, SSRF, secret leakage, retries after revocation |
| **Kafka/stream consumer** | Client/service reads partitions/topics by offset/group | Overly broad broker ACL, replay/offset seek, group collision |
| **AMQP/queue** | Consumer receives messages from queue/exchange bindings | Wildcard queue bindings, shared credentials, unauthorized ack |
| **MQTT** | Subscribe to topic filters, possibly using `+/#` wildcards | Wildcard topic ACLs, retained messages, cross-tenant topics |
| **Managed pub/sub** | Cloud topic/subscription identities | Broad IAM, unsafe filters, shared delivery endpoints |

**No single authorization mechanism fits every broker.** However, subject/action/resource/context and boundary checks must always execute where sufficient authoritative facts exist.

### SSE

A `GET /events/stream?documentId=D-101` can open a stream after authentication. The PEP must:

1. Verify the principal and permission to subscribe to `D-101`.
2. Stream only events matching granted bindings.
3. Re-check per policy when permissions change or before delivering sensitive data.
4. Close the stream when the subscription expires, is revoked, or the principal loses eligibility.
5. Prevent HTTP buffering/proxies/caches from leaking events across tenants.

Authenticating once when opening the stream **does not address** permissions revoked hours later.

### WebSocket

~~~text
CONNECT wss://app.example.test/events
  -> authenticate connection

MESSAGE subscribe {tenantId:T-A, resourceId:D-101}
  -> authorize event.subscription.create

MESSAGE subscribe {tenantId:T-B, resourceId:D-901}
  -> Deny: no permission in T-B

MESSAGE unsubscribe {subscriptionId:S-8}
  -> authorize event.subscription.delete/owner
~~~

Never trust `clientRole=admin` inside messages. Require an authenticated connection context, then authorize each subscribe/update/replay command against the real actor.

### Webhook

A webhook recipient may be configured by a tenant user. Beyond event authorization, verify the **destination**: domain ownership/allowlist, HTTPS, private-network/SSRF policy, secret rotation, and signatures. This is examined in detail in section 18.

## 14. Consumer groups, offsets, and acknowledgements are resources

Kafka and many stream platforms use **consumer groups** and offsets/positions to coordinate processing. If multiple principals share a group/credential, one consumer can affect another consumer's read access or processing progress.

~~~text
tenant=T-A
  subscription=S-8
  group=tenant-A-doc-updates-reader
  offset=3481
~~~

Actions to separate:

~~~text
event.consumer.join
event.consumer.ack
event.consumer.seek
event.consumer.resetOffset
event.consumer.inspectLag
~~~

A consumer allowed to receive events is not necessarily allowed to reset offsets back to the beginning of history or ack deliveries for another subscription.

### Check acks against delivery identity

~~~text
PERMIT event.consumer.ack IF
  authenticated(consumerService)
  AND consumerService assigned to subscription S-8
  AND delivery belongs to S-8
  AND delivery lease/fencing token is still valid
  AND ack action is within granted permissions
~~~

Checking only `messageId` from the body and deleting the message from a queue allows a consumer to ack another tenant's message without authorization. With competing consumers, use **leases/fencing/consumer ownership** so stale workers cannot ack deliveries already reassigned to another worker.

### Consumer group names must not be broadly self-assigned by clients

A user supplying `groupId=system-admin` must not automatically join that group. Group names, subscription IDs, offsets, and retention scopes all require authorization. Never let a client use a shared consumer group to read a whole tenant stream when permitted only a single object.

## 15. Replay, backfill, and retained messages

**Replay** allows viewing events that occurred prior to the current time. This is a **separate permission**, because history may contain revoked documents, old fields, former memberships, or personal data governed by retention.

### Do not infer replay permission from live subscription permission

~~~text
Minh is currently allowed to subscribe to document.updated(D-101).
Minh requests replaying the last 30 days.
~~~

Never infer live subscription ⇒ full historical replay. Check:

- `event.history.read` or equivalent permission.
- Subscriber/recipient/case/tenant and exact resource.
- Time range `from/to` within policy bounds.
- Retention, deleted data, or legal holds per policy.
- Permissions for each event/resource/field and its classification.
- Quotas, pagination, cursors/offsets, rate limits, and auditing.

### Current permissions or permissions at that time?

Suppose Minh is invited into a project today. May he view project events from 6 months ago? There is no single default answer. Policy must define **historical access**:

| Model | Meaning | Considerations |
| --- | --- | --- |
| Current resource rights | Current permission on the resource grants history in scope | May expose data from before joining |
| Time-bounded membership rights | Only events occurring while entitlement was active | Needs trustworthy entitlement history, handling backdating |
| Case/purpose-specific access | Audit/compliance approved for a specific time window | Case/field masking/retention/SoD |

Never let seeking an offset to `0` expose history across all tenants.

### Retained messages

Some brokers store a **last-known/retained message** and deliver it immediately upon subscribing. That message is still a **delivery** requiring authorization; never bypass checks because it is not a “new event.” If the retained payload was reclassified or revoked, enforce the defined policy before sending.

## 16. Revoking access and closing subscriptions

A subscription may become invalid when:

- The subscriber is suspended, changes roles, or leaves the tenant.
- The resource's owner or project ACL changes.
- The subscription is revoked, paused, or expired.
- The resource moves tenants, is deleted, changes classification, or disables sharing.
- Delegation/approval/case expires or is revoked.
- The policy version changes and the event type is no longer permitted.
- The delivery endpoint/credential is disabled or no longer belongs to a valid recipient.

### Revocation is more than updating one row

~~~text
T1: revoke subscription S-8 -> DB status=revoked.
T2: Dispatcher already prefetched event E-99 under stale cache.
T3: SSE socket still open / webhook retry still in queue.
T4: Event E-99 could still be delivered unless rechecked.
~~~

A revocation design must manage:

- **Version/fencing:** stale dispatchers cannot write/ack under old grants.
- **Cache invalidation:** membership, entitlement, subscription, and resource versions.
- **Streaming connections:** close/reauthorize SSE and WebSockets.
- **Queued deliveries:** cancel or recheck before fetching payloads and sending.
- **Webhook retries:** never bypass revocation just because a delivery was already queued.
- **Retained/signed delivery artifacts:** expirations and strategies not to issue new tokens/URLs.

### Do not promise instant revocation if infrastructure cannot support it

In distributed brokers, an event may already sit in a socket buffer or have reached an endpoint before revocation commits. Define the **linearization point/revocation SLA**, acceptable staleness, and verification mechanisms. For ultra-sensitive data, **avoid placing plaintext onto non-revocable channels**, using short-lived secure fetches under current permissions or tightly managed encryption instead.

### Updating a subscription must check the entire new scope

If Minh changes `resourceIds=["D-101"]` to `["D-101","D-102"]`, `event.subscription.update` **is not enough**; verify `document.updated(D-102)` is also permitted. Never check only row-update permission and blindly trust new filters.

## 17. Delivery guarantees and authorization during retries

Pub/sub systems commonly offer:

- **At-most-once:** messages may be lost, no retries (per contract).
- **At-least-once:** duplicate sends/receives possible, requiring idempotency.
- **Exactly-once semantics:** depends on platform and transaction boundaries; never infer “system-wide once” from a broker label alone.

**Delivery guarantees do not replace authorization guarantees.**

### Idempotency for event handlers

~~~text
Idempotency key = (tenantId, subscriptionId, eventId, handlerVersion)
~~~

Consumers store committed processing results so retries do not duplicate side effects. However, **already processed once** does not automatically allow retries to read data after a subscription was revoked; policies must define retry behavior.

### Dead-letter queues (DLQs)

Failed delivery messages can move to a DLQ with full payloads. DLQs are **sensitive data stores**: broker ACLs, retention, encryption, field redaction, tenant scopes, and inspect/replay permissions must all be enforced. Support engineers allowed to “view errors” must not automatically read every customer's payloads.

### Backpressure and quotas

A subscriber could open thousands of subscriptions or request massive replays. Enforce quotas per principal/tenant/client/event type, rate limiting, buffer limits, and TTLs; these are **resource controls**, not replacements for event-read policies.

### Acks and retries must not create new roles/permissions

A consumer handler receiving `membership.roleGranted` must verify event origin and policy. Retries or reprocessing must never grant the role again or bypass SoD because part of the pipeline changed state.

## 18. Webhook delivery: the destination is a security boundary

A webhook subscription may specify:

~~~json
{
  "eventBindings": [
    { "eventType": "document.updated", "resourceId": "D-101" }
  ],
  "deliveryMode": "webhook",
  "endpoint": "https://partner.example.test/hooks/documents"
}
~~~

**Do not check event permissions alone.** Endpoints can be abused for **SSRF**, exfiltrating data to attacker domains, or hitting internal systems if request destinations are unprotected.

### Destination controls

| Control | Goal |
| --- | --- |
| HTTPS only with TLS validation | Protect transport, authenticate server |
| Domain ownership/challenge or policy allowlist | Prevent sending events to endpoints not owned by recipient |
| Block private/link-local/metadata endpoints | Reduce SSRF and internal service probing |
| DNS resolution and redirect policy | Prevent allowlist bypass via redirects/DNS rebinding |
| Per-subscription credentials/secrets | Avoid reusing secrets across a whole tenant |
| Signature/HMAC over payload and timestamp | Recipient verifies origin and integrity |
| Replay window / event ID / idempotency | Prevent replays and duplicate processing |
| Retries/backoff/quotas and DLQ | Curb floods, keep processing sound |
| Secret rotation and revocation | Prevent credentials from living forever |

### Payload signatures are not subscriber authorization

A valid HMAC proves the payload was sent by a party holding the secret, not that the subscriber still has permission to view `D-101`. **Recipient authorization must be checked before sending**; signatures are an integrity/authentication layer for the receiver.

### Does changing an endpoint require re-verification?

Yes. `event.subscription.update` modifying a webhook destination must check **actor modification permission**, **verified new endpoint**, **whether step-up/approval is required**, and **whether old data may be sent to the new target**. Never let an attacker change one character in a URL and receive all sensitive events.

## 19. SQL: storing tenant- and object-scoped subscriptions

Illustrative PostgreSQL model: each subscription binds to **one tenant**, one recipient user, one mode, and a set of **`eventType–resourceId` pairs**. The example omits wildcards, replays, and cross-tenant sharing.

~~~sql
CREATE TABLE tenant_memberships (
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE documents (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    classification TEXT NOT NULL
      CHECK (classification IN ('normal', 'restricted')),
    status TEXT NOT NULL
      CHECK (status IN ('draft', 'approved', 'archived')),
    version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE document_read_grants (
    tenant_id TEXT NOT NULL,
    document_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active', 'revoked')),
    PRIMARY KEY (tenant_id, document_id, user_id),
    FOREIGN KEY (tenant_id, document_id)
      REFERENCES documents(tenant_id, id),
    FOREIGN KEY (tenant_id, user_id)
      REFERENCES tenant_memberships(tenant_id, user_id)
);

CREATE TABLE subscriptions (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    subscriber_user_id TEXT NOT NULL,
    created_by_actor_id TEXT NOT NULL,
    delivery_mode TEXT NOT NULL
      CHECK (delivery_mode IN ('sse', 'websocket')),
    status TEXT NOT NULL
      CHECK (status IN ('active', 'paused', 'revoked')),
    valid_from TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    version BIGINT NOT NULL DEFAULT 1,
    allow_replay BOOLEAN NOT NULL DEFAULT FALSE,
    policy_version TEXT NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, subscriber_user_id)
      REFERENCES tenant_memberships(tenant_id, user_id),
    CHECK (valid_from < expires_at),
    CHECK (allow_replay = FALSE)
);

CREATE TABLE subscription_event_bindings (
    tenant_id TEXT NOT NULL,
    subscription_id TEXT NOT NULL,
    resource_id TEXT NOT NULL,
    event_type TEXT NOT NULL CHECK (
      event_type IN ('document.updated', 'document.approved')
    ),
    PRIMARY KEY (tenant_id, subscription_id, resource_id, event_type),
    FOREIGN KEY (tenant_id, subscription_id)
      REFERENCES subscriptions(tenant_id, id),
    FOREIGN KEY (tenant_id, resource_id)
      REFERENCES documents(tenant_id, id)
);

CREATE INDEX idx_subscription_active_lookup
    ON subscriptions (tenant_id, status, expires_at);

CREATE INDEX idx_binding_by_event
    ON subscription_event_bindings
       (tenant_id, resource_id, event_type);
~~~

### Why not store wildcard arrays?

With this schema, every binding must reference a **real document in the same tenant** with an allowlisted event type. Clients cannot insert `resource_id='*'` without a matching document ID. If the business requires project-wide subscriptions, add a **server-checked scope** model with dedicated policies rather than relaxing constraints loosely.

### What the schema guarantees and what it does not

| Protected in schema | Not solved by schema alone |
| --- | --- |
| Subscription and document share the same tenant | Whether user has subscribe/read permission on the object |
| Subscriber has a membership record | Whether membership is currently active |
| Event type is on the allowlist | Whether user may subscribe to that event type |
| Valid time range | Whether TTL exceeds policy, source grant, or step-up |
| Primary key prevents duplicate pairs | Concurrent revoke/delivery races |
| No replay in example | Replay policies of other products |
| Version is persisted | Whether dispatcher actually rechecks version |

**A schema is not a complete PDP.** Database foreign keys prove referential integrity, not **use-time authorization**.

## 20. SQL: selecting candidate subscriptions, not confusing them with Permit

The dispatcher can find subscriptions whose bindings match the event:

~~~sql
SELECT s.tenant_id, s.id, s.subscriber_user_id,
       s.version, s.delivery_mode
FROM subscriptions AS s
JOIN subscription_event_bindings AS b
  ON b.tenant_id = s.tenant_id
 AND b.subscription_id = s.id
JOIN tenant_memberships AS m
  ON m.tenant_id = s.tenant_id
 AND m.user_id = s.subscriber_user_id
WHERE s.tenant_id = :verified_event_tenant_id
  AND b.resource_id = :verified_event_resource_id
  AND b.event_type = :verified_event_type
  AND s.status = 'active'
  AND s.valid_from <= CURRENT_TIMESTAMP
  AND s.expires_at > CURRENT_TIMESTAMP
  AND m.status = 'active';
~~~

The result is **candidate subscriptions**, **not yet a list of Permitted recipients**. The dispatcher still needs to evaluate:

- Did the event come from a trusted producer and truly belong to the resource/tenant?
- Does the subscriber still hold the owner/ACL/project relation?
- Is the event type still permitted under the current classification?
- Are explicit denies, case, purpose, and step-up satisfied?
- Which event projection may be sent?
- Was the subscription revoked or version-bumped while queued?

### Event IDs must also bind tenant and resource

Do not trust:

~~~text
event.tenantId = T-A
event.resourceId = D-101
~~~

if these two fields are just client-sent JSON. The producer service must be authenticated, and event metadata must be generated/validated against a source-of-truth DB or strong provenance mechanism.

### Do not query subscriptions by ID alone and deliver arbitrarily

~~~sql
-- RISK: missing tenant, event type, resource, recipient.
SELECT * FROM subscriptions WHERE id = :subscription_id;
~~~

If IDs are not globally unique or users can guess subscription IDs, queries like this cause cross-tenant BOLA. Subscription management operations must also check owner/permissions, not merely knowing an ID.

## 21. SQL: updating/cancelling subscriptions with authorization checks

Example of cancelling a subscription where the actor is the recipient (sample policy), using optimistic versioning:

~~~sql
UPDATE subscriptions AS s
SET status = 'revoked',
    version = version + 1
WHERE s.tenant_id = :verified_tenant_id
  AND s.id = :subscription_id
  AND s.subscriber_user_id = :authenticated_actor_id
  AND s.status <> 'revoked'
  AND s.version = :expected_version
RETURNING s.id, s.version, s.status;
~~~

This statement only illustrates **object and concurrency constraints**; the endpoint must still authenticate the actor and authorize `event.subscription.delete` per policy. A tenant admin permitted to cancel another user's subscription must go through a separate rule rather than loosening `subscriber_user_id` indiscriminately.

### Do not update filters directly

Unsafe:

~~~sql
-- WRONG: client sends a raw new filter and can widen scope beyond permissions.
UPDATE subscriptions
SET filter_expression = :user_supplied_filter
WHERE id = :subscription_id;
~~~

Changing the binding set must be treated like **creating a new scope**: inside a transaction, lock the subscription, check actor/owner, verify every current `(resource,eventType)` pair, then replace bindings/bump version and audit. If after updating **any binding is not Permitted**, roll back the entire change or enforce an explicit partial-update contract.

### Preventing double delivery after revocation

A `SELECT active` at T1 followed by sending the event at T2 still races with a revocation at T1.5. Systems with strict requirements need **delivery leases/versions + locks/fencing and send-time checks**, or re-checking permissions when the receiver fetches content. Even then, once bytes leave the server, they cannot be retracted from the recipient: the contract must define the effective cutoff.

## 22. TypeScript types: trustworthy fact sources

The next example uses document events with two subscribable types per tenant. Every item marked verified must be **checked by the server/PIP**, never constructed from the request body.

~~~ts
type EventType = "document.updated" | "document.approved";

type SubscriptionAction =
  | "event.subscription.create"
  | "event.subscription.read"
  | "event.subscription.delete"
  | "event.history.read";

type Role = "viewer" | "editor" | "auditor";

type Actor = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  roles: readonly Role[];
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  allowedReaderIds: readonly string[];
  classification: "normal" | "restricted";
  status: "draft" | "approved" | "archived";
  version: number;
};

type EventBinding = {
  resourceId: string;
  eventType: EventType;
};

type SubscriptionDraft = {
  tenantId: string;
  recipientUserId: string;
  eventBindings: readonly EventBinding[];
  deliveryMode: "sse" | "websocket";
  expiresAtMs: number;
  allowReplay: boolean;
};

type Subscription = SubscriptionDraft & {
  id: string;
  createdByActorId: string;
  status: "active" | "paused" | "revoked";
  validFromMs: number;
  version: number;
};

type DocumentEvent = {
  id: string;
  tenantId: string;
  resourceId: string;
  type: EventType;
  occurredAtMs: number;
  // Used only to build projections, never serialized verbatim.
  rawPayload: {
    title?: string;
    status?: string;
    riskNote?: string;
    bankAccount?: string;
  };
  producerVerified: boolean;
};

type VerifiedPolicyContext = {
  tenantId: string;
  nowMs: number;
  explicitDeny: boolean | null;
  auditObligationReady: boolean;
  stepUpVerified: boolean;
  subscriptionVersionFresh: boolean;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };
~~~

### Intentional limitations

This model covers only same-tenant **user subscriptions**, `sse/websocket`, event types `document.updated` or `document.approved`, and **no replay**. Service/app/webhook and project-wide subscriptions require additional policies. **Never use this code snippet as an excuse to skip those boundaries.**

## 23. TypeScript: subscription creation policy

Issuer/recipient and document inputs are reliably loaded by the PIP; the request only proposes event bindings, mode, and expiry.

~~~ts
function canReadDocument(
  actorId: string,
  document: Document
): boolean {
  return document.ownerId === actorId ||
    document.allowedReaderIds.includes(actorId);
}

function hasSubscriptionCreatePermission(
  membership: Membership
): boolean {
  // Sample catalog: viewers/editors may follow normal events.
  // Auditors use a dedicated audit policy, not self-subscribing to all events.
  return membership.roles.includes("viewer") ||
    membership.roles.includes("editor");
}

function decideCreateSubscription(input: {
  actor: Actor;
  draft: SubscriptionDraft;
  membership: Membership | null;
  verifiedResources: readonly Document[];
  context: VerifiedPolicyContext;
}): Decision {
  const { actor, draft, membership, verifiedResources, context } =
    input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!actor.authenticated || actor.id !== draft.recipientUserId) {
    return deny("SUBSCRIBER_IDENTITY_MISMATCH");
  }
  if (!membership ||
      membership.userId !== actor.id ||
      membership.tenantId !== draft.tenantId ||
      membership.status !== "active" ||
      context.tenantId !== draft.tenantId ||
      !hasSubscriptionCreatePermission(membership)) {
    return deny("MISSING_CREATE_PERMISSION_OR_TENANT");
  }
  if (context.explicitDeny !== false) {
    return deny("EXPLICIT_DENY_OR_POLICY_UNKNOWN");
  }
  if (!context.auditObligationReady) {
    return deny("MANDATORY_AUDIT_UNAVAILABLE");
  }

  // Sample policy: 24h max, no replay, SSE/WebSocket only.
  const MAX_TTL_MS = 24 * 60 * 60 * 1000;
  if (!Number.isSafeInteger(context.nowMs) ||
      !Number.isSafeInteger(draft.expiresAtMs) ||
      draft.expiresAtMs <= context.nowMs ||
      draft.expiresAtMs - context.nowMs > MAX_TTL_MS ||
      draft.allowReplay ||
      (draft.deliveryMode !== "sse" &&
       draft.deliveryMode !== "websocket")) {
    return deny("INVALID_DELIVERY_MODE_OR_TTL");
  }
  if (draft.eventBindings.length === 0 ||
      draft.eventBindings.length > 20) {
    return deny("INVALID_SUBSCRIPTION_SIZE");
  }

  const byId = new Map(
    verifiedResources.map(d => [d.id, d] as const)
  );
  const seen = new Set<string>();
  for (const binding of draft.eventBindings) {
    const key = binding.resourceId + "|" + binding.eventType;
    if (!binding.resourceId ||
        (binding.eventType !== "document.updated" &&
         binding.eventType !== "document.approved") ||
        seen.has(key)) {
      return deny("INVALID_OR_DUPLICATED_BINDING");
    }
    seen.add(key);
    const document = byId.get(binding.resourceId);
    if (!document || document.tenantId !== draft.tenantId) {
      return deny("RESOURCE_NOT_IN_TENANT");
    }
    if (!canReadDocument(actor.id, document)) {
      return deny("MISSING_OBJECT_READ_PERMISSION");
    }
    // In this lesson, events for restricted documents are not delegable
    // to ordinary subscriptions.
    if (document.classification !== "normal") {
      return deny("RESTRICTED_EVENT_NOT_SUBSCRIBABLE");
    }
  }
  return { effect: "Permit", ruleId: "subscribe-scoped-doc-event.v1" };
}
~~~

### What this function protects against

- Subscribing on someone else's behalf via a body-supplied `recipientUserId`.
- Creating a subscription in another tenant even when the actor holds a role in the current tenant.
- Granting wildcards or out-of-catalog event types.
- Taking the union of events/resources and multiplying scope.
- Using excessive TTLs or replay when disallowed by policy.
- Receiving events for documents without proper owner/ACL relations.

### What is not yet included in the example

- Real authentication tokens, delegation on behalf of others, service accounts, and webhook destinations.
- Per-event-type rules, event classification/case/field rules, and special audit events.
- Rate limits, quotas, role hierarchies, project relationships, approvals, and resource ownership changes.
- Creating subscription rows **atomically** alongside verifying facts requiring consistency.

Those constraints must be implemented in production policies as needed; never treat TypeScript types as trustworthy evidence sources.

## 24. TypeScript: re-checking permission at delivery time

The dispatcher cannot simply fetch active subscriptions and send. When an event arrives, verify the **exact subscription–recipient–tenant–eventType–resource** and current permissions.

~~~ts
function decideEventDelivery(input: {
  subscription: Subscription | null;
  recipient: Actor;
  membership: Membership | null;
  document: Document;
  event: DocumentEvent;
  context: VerifiedPolicyContext;
}): Decision {
  const { subscription, recipient, membership, document, event, context } =
    input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!subscription ||
      subscription.status !== "active" ||
      !context.subscriptionVersionFresh ||
      !recipient.authenticated ||
      subscription.recipientUserId !== recipient.id) {
    return deny("SUBSCRIPTION_OR_RECIPIENT_INVALID");
  }
  if (!event.producerVerified) {
    return deny("EVENT_PRODUCER_UNVERIFIED");
  }
  if (subscription.tenantId !== event.tenantId ||
      document.tenantId !== event.tenantId ||
      context.tenantId !== event.tenantId ||
      document.id !== event.resourceId) {
    return deny("CROSS_TENANT_OR_OBJECT_MISMATCH");
  }
  if (!membership ||
      membership.userId !== recipient.id ||
      membership.tenantId !== document.tenantId ||
      membership.status !== "active" ||
      !hasSubscriptionCreatePermission(membership)) {
    return deny("RECIPIENT_NO_LONGER_ELIGIBLE");
  }
  if (!Number.isSafeInteger(context.nowMs) ||
      context.nowMs < subscription.validFromMs ||
      context.nowMs >= subscription.expiresAtMs) {
    return deny("SUBSCRIPTION_NOT_ACTIVE_IN_TIME");
  }
  if (context.explicitDeny !== false ||
      !context.auditObligationReady) {
    return deny("DENY_OR_OBLIGATION_UNVERIFIED");
  }
  if (!subscription.eventBindings.some(binding =>
    binding.resourceId === event.resourceId &&
    binding.eventType === event.type)) {
    return deny("EVENT_OUTSIDE_SUBSCRIPTION_SCOPE");
  }
  if (!canReadDocument(recipient.id, document)) {
    return deny("OBJECT_RIGHTS_REVOKED");
  }
  if (document.classification !== "normal") {
    return deny("DOCUMENT_CLASSIFICATION_CHANGED");
  }

  return { effect: "Permit", ruleId: "deliver-current-doc-event.v1" };
}
~~~

### Three permissions that must remain separate

**Subscribe permission** is checked at creation. **Continued event-reception permission** is checked at delivery. **Permission to read the full document** or fields after receiving the ID must be checked **at the document read API**.

~~~text
S-8 created -> does not guarantee E-99 is delivered.
E-99 metadata delivered -> does not open permission to read riskNote.
User calls GET /documents/D-101 -> requires its own Permit.
~~~

### Subscription version must come from an authoritative source

`context.subscriptionVersionFresh` is not a `true` flag from the client; the dispatcher must compute it from a verified DB/store or a safe version/fencing contract. If status/version cannot be verified for sensitive data, **do not send the payload**.

## 25. TypeScript: allowlist-based event projection

A Permitted event does not mean the entire raw payload can be emitted.

~~~ts
type AuthorizedDocumentEventView = {
  eventId: string;
  eventType: EventType;
  documentId: string;
  occurredAtMs: number;
  changes: {
    titleChanged: boolean;
    statusChanged: boolean;
  };
};

function toAuthorizedEventView(
  event: DocumentEvent
): AuthorizedDocumentEventView {
  // Call only after final Permit. Fields riskNote,
  // bankAccount, and rawPayload must never be serialized.
  return {
    eventId: event.id,
    eventType: event.type,
    documentId: event.resourceId,
    occurredAtMs: event.occurredAtMs,
    changes: {
      titleChanged: typeof event.rawPayload.title === "string",
      statusChanged: typeof event.rawPayload.status === "string"
    }
  };
}
~~~

**Caveat:** Even flags like `titleChanged` or timestamps can be business-sensitive. This example assumes those metadata fields are allowed by policy; if not, narrow the DTO further. Never call `JSON.stringify(event)` hoping the client will ignore secret fields.

## 26. PEP at the subscription creation API

A handler must parse proposed inputs, yet **never trust self-declared tenant/recipient/rights**:

~~~ts
async function createDocumentEventSubscription(
  request: Request
) {
  // Pseudocode: auth, pip, db, audit, response supplied by application.
  const actor = await requireAuthenticatedActor(request);
  const tenantId = await resolveVerifiedTenantContext(actor, request);

  let draft: SubscriptionDraft;
  try {
    const body = await request.json();
    draft = parseScopedSubscriptionRequest(body, {
      authenticatedActorId: actor.id,
      verifiedTenantId: tenantId
    });
  } catch {
    return badRequest();
  }

  try {
    return await db.transaction(async tx => {
      // Load/lock facts in transaction per consistency model.
      const facts = await tx.loadVerifiedSubscriptionIssueFacts({
        actorId: actor.id,
        tenantId,
        resourceIds: draft.eventBindings.map(b => b.resourceId)
      });

      const decision = decideCreateSubscription({
        actor: { id: actor.id, authenticated: true },
        draft,
        membership: facts.membership,
        verifiedResources: facts.documents,
        context: {
          tenantId,
          nowMs: Date.now(),
          explicitDeny: facts.applicableExplicitDeny,
          auditObligationReady: facts.mandatoryAuditReady,
          stepUpVerified: facts.stepUpVerified,
          subscriptionVersionFresh: true
        }
      });
      if (decision.effect !== "Permit") return forbidden();

      const created = await tx.insertScopedSubscription({
        tenantId,
        ownerActorId: actor.id,
        recipientUserId: actor.id,
        mode: draft.deliveryMode,
        bindings: draft.eventBindings,
        expiresAtMs: draft.expiresAtMs,
        policyRule: decision.ruleId
      });
      await tx.insertAuditOutbox({
        type: "event.subscription.created",
        tenantId, actorId: actor.id,
        subscriptionId: created.id,
        approvedBindings: draft.eventBindings
      });
      return createdResponse({
        id: created.id,
        status: "active"
      });
    });
  } catch {
    // DB/PIP/PDP failures must not create unauthorized subscriptions.
    return serviceUnavailable();
  }
}
~~~

The APIs in this snippet are **illustrative pseudocode**. `parseScopedSubscriptionRequest` must:

- Accept only a list of known `eventType–resourceId` pairs.
- Bound binding count, payload size, TTL, and delivery modes.
- Prevent the body from specifying `recipientUserId` on another actor's behalf under the sample policy.
- Reject wildcards and unverified raw filters/tenant IDs.
- Never trust `status`, `isAdmin`, `skipAuthorization`, or `allowReplay` from the client.
- Reject duplicates and malformed formats before writing.

### Why load facts inside the transaction?

Between an external check and an insert, a resource might change owners or a membership might be revoked. Putting fact loading and insertion in the same transaction highlights consistency, **though a transaction alone is insufficient** if IAM or the authorization store sits outside the DB. Appropriate locks, versions, TTLs, and revocation rules are required.

### HTTP method is not a permission

`POST /subscriptions` maps to `event.subscription.create`; `GET /subscriptions/:id` maps to `event.subscription.read`; `DELETE /subscriptions/:id` maps to `event.subscription.delete`. Never treat “the actor is authenticated so they may POST” as permission to subscribe to any topic.

## 27. PEP at the dispatcher: re-check before sending

Dispatchers typically read from the broker with service credentials. However, **a broker service credential does not make a recipient a reader of every event**.

~~~ts
async function dispatchDocumentEvent(
  brokerMessage: unknown
) {
  // verifyEventProvenance checks producer identity, signature/channel,
  // and canonical event contract against trusted sources.
  const event = await verifyEventProvenance(brokerMessage);
  if (!event || !event.producerVerified) {
    await securityAudit.recordUntrustedEventAttempt();
    return;
  }

  // Event's tenant/resource must match source of truth.
  const document = await pip.loadVerifiedDocumentInTenant({
    tenantId: event.tenantId,
    documentId: event.resourceId
  });
  if (!document) return;

  // Fetch candidates only; does not mean all candidates are Permitted.
  const candidates = await db.findCandidateSubscriptions({
    tenantId: event.tenantId,
    resourceId: document.id,
    eventType: event.type
  });

  for (const candidate of candidates) {
    try {
      // For live SSE/WebSocket: session identity is server-authenticated;
      // verify connection still belongs to S-8's real recipient.
      const connection = await deliveryConnections.getVerifiedConnection({
        subscriptionId: candidate.id,
        tenantId: event.tenantId
      });
      if (!connection) continue;

      const facts = await pip.loadFreshDeliveryFacts({
        subscriptionId: candidate.id,
        tenantId: event.tenantId,
        documentId: document.id,
        recipientId: connection.principalId
      });

      const decision = decideEventDelivery({
        subscription: facts.subscription,
        recipient: {
          id: connection.principalId,
          authenticated: connection.authenticated
        },
        membership: facts.membership,
        document: facts.document,
        event,
        context: {
          tenantId: event.tenantId,
          nowMs: Date.now(),
          explicitDeny: facts.applicableExplicitDeny,
          auditObligationReady: facts.mandatoryAuditReady,
          stepUpVerified: facts.stepUpVerified,
          subscriptionVersionFresh: facts.subscriptionVersionFresh
        }
      });

      if (decision.effect !== "Permit") {
        await deliveryAudit.recordNotDelivered({
          subscriptionId: candidate.id, eventId: event.id,
          reason: decision.reasonCode
        });
        continue;
      }

      // PEP sends only the allowed DTO; never send raw broker messages.
      const view = toAuthorizedEventView(event);

      // sendAuthorizedEvent enforces recheck/fencing against
      // connection and subscription version per threat model.
      await deliveryConnections.sendAuthorizedEvent({
        connection,
        subscriptionId: candidate.id,
        expectedVersion: facts.subscription.version,
        event: view
      });
      await deliveryAudit.recordDeliveryAttempt({
        subscriptionId: candidate.id,
        eventId: event.id,
        actorId: connection.principalId
      });
    } catch {
      // Never return raw payload on PIP/connection/audit errors.
      await deliveryAudit.recordDispatchFailureBestEffort({
        subscriptionId: candidate.id, eventId: event.id
      });
    }
  }
}
~~~

### Limitations to recognize clearly

1. This is pseudocode for **live SSE/WebSocket users**, not directly applicable to webhooks or Kafka service consumers.
2. `verifyEventProvenance` must verify event origin; `event.producerVerified` must not be trusted from self-declared JSON.
3. `getVerifiedConnection` must bind an authenticated token/session to the right subscription recipient; never trust a sender-supplied connection ID.
4. `sendAuthorizedEvent` is only a contract; implementations must handle version/revoke/connection state right up to pushing data. Already-sent bytes cannot be recalled.
5. If **auditing is a mandatory pre-delivery obligation**, complete durable auditing at the proper time rather than relying on a single `auditObligationReady` flag.
6. Do not overlook **rate limiting** and backpressure on event fan-out.
7. `recordDeliveryAttempt` does not mean the recipient processed it. Distinguish `Queued`, `Sent`, `Acknowledged`, and `Processed` per delivery mode.

### When dispatching to webhooks

Do not fabricate `Actor.authenticated=true` for a webhook URL pretending to be a human user. Webhooks have their own **recipient/client principal, endpoint authorization, secrets, and subscription ownership**. Apply policies for the real delivery principal and destination, then verify event/object/fields prior to the HTTP POST.

## 28. Revalidation strategies: per-event or per-session?

Calling the PDP per event can be expensive. However, **increasing throughput is never a reason to skip authorization**.

| Strategy | How it works | Trade-offs / when to use |
| --- | --- | --- |
| **Per-event check** | Load permissions at delivery | Strongest freshness, higher PIP/PDP load |
| **Short-TTL cache** | Reuse decisions bound to actor/action/resource/context | Accepts a bounded stale window |
| **Versioned entitlement** | Decisions bound to membership/resource/policy versions | Requires accurate invalidation/fencing |
| **Push revocation** | IAM notifies dispatcher to tear down connection/subscription | Must handle missed notifications/reconnects |
| **Deliver ID-only** | Send minimal metadata; recipient fetches via protected API | IDs/timestamps can still be sensitive data |
| **Encrypted event envelope** | Only authorized recipients can decrypt | Key lifecycle/revocation and metadata leakage remain concerns |

### What must be explicit in the contract

~~~text
Revocation SLA:
  after revocation commits, no new deliveries are created from old Permits;
  connections may still contain bytes sent before the revocation point;
  cache TTLs/versions ensure the stale window is measured/monitored.
~~~

This is an **example target**; it can only be promised if every dispatcher, queue, cache, stream, and endpoint supports it. On asynchronous networks, data already received by a recipient cannot be guaranteed to vanish after revocation.

### Never cache by event type alone

~~~text
WRONG cache key: "document.updated" -> Permit

BETTER, must bind:
  recipient actor/principal
  tenant + document + eventType
  subscription ID/version
  membership/ACL/resource classification version
  policy version + context + expiry
~~~

Everything need not sit in one string key; invalidation/version stamps work too. Yet **a Permit for D-101 must never be reused for D-102**, and a Permit for `T-A` must never be reused for `T-B`.

## 29. Preventing confused deputy across services and event handlers

Suppose an indexer service has credentials to read a topic containing document updates across multiple tenants. User Lan only has permission to watch `D-101`, yet sends:

~~~json
{
  "subscribeTo": "all-documents",
  "tenantId": "*",
  "consumerGroup": "system-indexer"
}
~~~

If the API creates a binding to the consumer group without verifying issuer scope, Lan can abuse the **service's broker privileges** as her own.

### Defense

~~~text
Client request -> Subscription API:
  only supplies candidate resource/event bindings.

API:
  authenticate actor + tenant;
  load resource, current roles/ACLs;
  decide event.subscription.create;
  persist approved bindings and owner.

Dispatcher:
  use service credential solely to read broker;
  filter candidates by tenant/resource/event;
  decide event.deliver for recipient;
  build field-level projection;
  send over verified channel.
~~~

**Technical permission to read all messages does not equal business permission to forward messages to all users.** If a worker executes a command upon receiving an event, evaluate **service command permissions** or delegated actor permissions per policy—never trusting an `actorId=admin` inside the payload.

## 30. Auditing subscriptions and event deliveries

Audits must answer:

- **Who** created, updated, or cancelled the subscription? Real actor, recipient, tenant?
- **What scope was requested vs approved?** Any wildcards, fields, TTL, or replay?
- **Which broker/producer emitted the event**, and which resource/tenant does it belong to?
- **Was the event permitted to be delivered**, under which policy version and grant?
- **Was it delivered or merely queued?** Were there acks, retries, or DLQs?
- **Who performed seek/replay/ack**, and under which permission?
- When roles/owners/revocations changed, were any deliveries based on stale Permits?

### Audit event for creating a subscription

~~~json
{
  "event": "event.subscription.created",
  "requestId": "req-501",
  "actorId": "user-minh",
  "recipientId": "user-minh",
  "tenantId": "T-A",
  "subscriptionId": "S-8",
  "bindings": [
    { "resourceId": "D-101", "eventType": "document.updated" }
  ],
  "policyId": "subscribe-scoped-doc-event.v1",
  "effect": "Permit",
  "executionOutcome": "Succeeded",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

### Audit event for blocked delivery

~~~json
{
  "event": "event.delivery.decision",
  "eventId": "E-99",
  "subscriptionId": "S-8",
  "actorId": "user-minh",
  "tenantId": "T-A",
  "resourceId": "D-101",
  "eventType": "document.updated",
  "policyId": "deliver-current-doc-event.v1",
  "effect": "Deny",
  "reasonCode": "OBJECT_RIGHTS_REVOKED",
  "executionOutcome": "NotDelivered",
  "timestamp": "2026-11-28T10:10:00Z"
}
~~~

**Never log raw webhook secrets, access tokens, cookies, bank accounts, or raw sensitive event payloads.** Audits can expose user/document/tenant metadata, so they also require read permissions, retention, data minimization, and anti-tampering.

### Monitoring metrics

- Count of subscriptions Denied for cross-tenant/resource/event wildcards.
- Count of new subscriptions with unusually broad scopes/TTLs.
- Count of deliveries blocked due to membership/ACL/revocation changes.
- Count of events with unknown producers, schema errors, or tenant mismatches.
- Count of retries after revocation, and DLQs holding sensitive payloads.
- Count of PDP/PIP errors and undelivered events (fail closed).
- Count of SSE/WebSocket streams remaining open past the revocation SLA.
- Count of offset resets/replays exceeding granted time windows.
- **Count of unauthorized-data events reaching recipients must be zero per defined policy.**

## 31. Subscription security decision matrix

**Sample fixture:**

~~~text
Tenant T-A:
  Minh: viewer, allowed to read D-101 (owner), not allowed to read D-102
  Lan: editor, owner of D-102
  Ha: auditor, has a separate audit case

Tenant T-B:
  Hoa: viewer, owner of D-901

Documents:
  D-101 — T-A, owner Minh, normal, draft
  D-102 — T-A, owner Lan, normal, draft
  D-103 — T-A, owner Minh, restricted, draft
  D-901 — T-B, owner Hoa, normal, draft

Subscription S-8:
  recipient Minh, tenant T-A
  binding (D-101, document.updated)
  active, unexpired TTL, SSE
  replay disabled
~~~

| Request/scenario | Expected | Reason |
| --- | --- | --- |
| Minh subscribes to `document.updated(D-101)`, TTL 8h | **Permit** if facts trusted | Right object, tenant, event, and TTL |
| Minh subscribes to `document.updated(D-102)` | **Deny** | Not allowed to read D-102 |
| Minh subscribes to `document.updated(D-901)` | **Deny** | Resource belongs to tenant T-B |
| Minh subscribes to `document.updated(D-103)` | **Deny** per sample policy | Restricted document |
| Minh subscribes to tenant-wide `audit.events` | **Deny** | Event type not on allowlist |
| Minh subscribes to `document.*` via wildcard | **Deny** per example | Wildcards unsupported |
| Minh subscribes with 30-day TTL | **Deny** | Exceeds 24h maximum |
| Minh subscribes with `allowReplay=true` | **Deny** | Replay not granted |
| Minh sets `recipientUserId=lan` in body | **Deny** | No delegation |
| Minh creates S-8 and receives matching E-99 | **Permit delivery** if still authorized | Current permissions and binding match |
| Event `document.approved(D-101)` arrives for S-8 | **Deny delivery** | Not in eventBindings |
| Event `document.updated(D-102)` arrives for S-8 | **Deny delivery** | Resource out of scope |
| S-8 revoked, yet dispatcher has cached Permit | **Deny delivery** | Stale status/version |
| Minh loses read permission on D-101 after creating S-8 | **Deny delivery** | Current authority revoked |
| Minh suspended in T-A | **Deny delivery** | No longer an active member |
| Document D-101 becomes restricted | **Deny delivery** | ABAC changed |
| Forged producer emits D-101 event | **Deny delivery** | Producer provenance failed |
| Real event from T-B for T-A subscription | **Deny delivery** | Cross-tenant boundary |
| SSE connection by Lan using ID S-8 | **Deny delivery** | Recipient identity mismatch |
| Broker worker has READ on entire topic | **Insufficient for Permit** | Broker ACL does not replace domain policy |
| Querying replay E-10 before authorization | **Requires separate `event.history.read`** | Does not automatically open history |
| Acking S-8 delivery via another consumer | **Deny** | Delivery identity/lease mismatch |
| Changing webhook URL to unknown endpoint | **Deny/verification required** | Destination not allowed |
| PDP/PIP timeout or invalid reply | **Do not deliver** | Fail closed |

### Common misinterpretations in the matrix

A **Permit** condition holds only under the stated policy/fixture; if additional field-level, step-up, purpose, case, or delivery obligations exist, they must also be checked. **Being a viewer in T-A is not a Permit for every document in T-A**, and **an allowlisted event type is not a Permit for every resource emitting that event type**.

## 32. TypeScript unit tests with `node:test`

Assume `Actor`, `Membership`, `Document`, `DocumentEvent`, `SubscriptionDraft`, `Subscription`, `VerifiedPolicyContext`, `decideCreateSubscription`, `decideEventDelivery`, and `toAuthorizedEventView` are imported from the policy module in sections 22–25.

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const now = 100_000;
const minh: Actor = { id: "minh", authenticated: true };
const membership: Membership = {
  userId: "minh",
  tenantId: "T-A",
  status: "active",
  roles: ["viewer"]
};
const document: Document = {
  id: "D-101",
  tenantId: "T-A",
  ownerId: "minh",
  allowedReaderIds: [],
  classification: "normal",
  status: "draft",
  version: 1
};
const context: VerifiedPolicyContext = {
  tenantId: "T-A",
  nowMs: now,
  explicitDeny: false,
  auditObligationReady: true,
  stepUpVerified: false,
  subscriptionVersionFresh: true
};
const draft: SubscriptionDraft = {
  tenantId: "T-A",
  recipientUserId: "minh",
  eventBindings: [
    { resourceId: "D-101", eventType: "document.updated" }
  ],
  deliveryMode: "sse",
  expiresAtMs: now + 3_600_000,
  allowReplay: false
};
const subscription: Subscription = {
  ...draft,
  id: "S-8",
  createdByActorId: "minh",
  status: "active",
  validFromMs: now - 1_000,
  version: 1
};
const event: DocumentEvent = {
  id: "E-99",
  tenantId: "T-A",
  resourceId: "D-101",
  type: "document.updated",
  occurredAtMs: now,
  rawPayload: {
    title: "Updated",
    riskNote: "Secret investigation",
    bankAccount: "000-111-222"
  },
  producerVerified: true
};

function issue(overrides: Partial<{
  actor: Actor;
  draft: SubscriptionDraft;
  membership: Membership | null;
  verifiedResources: readonly Document[];
  context: VerifiedPolicyContext;
}> = {}): Decision["effect"] {
  return decideCreateSubscription({
    actor: overrides.actor ?? minh,
    draft: overrides.draft ?? draft,
    membership: overrides.membership === undefined
      ? membership : overrides.membership,
    verifiedResources: overrides.verifiedResources ?? [document],
    context: overrides.context ?? context
  }).effect;
}

function deliver(overrides: Partial<{
  subscription: Subscription | null;
  recipient: Actor;
  membership: Membership | null;
  document: Document;
  event: DocumentEvent;
  context: VerifiedPolicyContext;
}> = {}): Decision["effect"] {
  return decideEventDelivery({
    subscription: overrides.subscription === undefined
      ? subscription : overrides.subscription,
    recipient: overrides.recipient ?? minh,
    membership: overrides.membership === undefined
      ? membership : overrides.membership,
    document: overrides.document ?? document,
    event: overrides.event ?? event,
    context: overrides.context ?? context
  }).effect;
}

test("creates subscription with right actor, tenant, pair, and TTL", () => {
  assert.equal(issue(), "Permit");
});

test("cannot subscribe for another user or unauthenticated actor", () => {
  assert.equal(issue({
    draft: { ...draft, recipientUserId: "lan" }
  }), "Deny");
  assert.equal(issue({
    actor: { ...minh, authenticated: false }
  }), "Deny");
});

test("resource in another tenant or without read relation is Denied", () => {
  assert.equal(issue({
    verifiedResources: [{ ...document, tenantId: "T-B" }]
  }), "Deny");
  assert.equal(issue({
    verifiedResources: [{
      ...document, ownerId: "lan", allowedReaderIds: []
    }]
  }), "Deny");
});

test("restricted resource cannot be subscribed under sample policy", () => {
  assert.equal(issue({
    verifiedResources: [{
      ...document, classification: "restricted"
    }]
  }), "Deny");
});

test("excessive TTL, replay, and 0 bindings are all denied", () => {
  assert.equal(issue({
    draft: { ...draft, expiresAtMs: now + 30 * 24 * 3600 * 1000 }
  }), "Deny");
  assert.equal(issue({
    draft: { ...draft, allowReplay: true }
  }), "Deny");
  assert.equal(issue({
    draft: { ...draft, eventBindings: [] }
  }), "Deny");
});

test("role without create permission and suspended are both Denied", () => {
  assert.equal(issue({
    membership: { ...membership, roles: ["auditor"] }
  }), "Deny");
  assert.equal(issue({
    membership: { ...membership, status: "suspended" }
  }), "Deny");
  assert.equal(issue({ membership: null }), "Deny");
});

test("missing audit obligation when creating subscription is Denied", () => {
  assert.equal(issue({
    context: { ...context, auditObligationReady: false }
  }), "Deny");
});

test("multiple pairs must check every resource, never take union", () => {
  const extra: Document = {
    ...document, id: "D-102", ownerId: "lan"
  };
  assert.equal(issue({
    draft: { ...draft, eventBindings: [
      { resourceId: "D-101", eventType: "document.updated" },
      { resourceId: "D-102", eventType: "document.approved" }
    ] },
    verifiedResources: [document, extra]
  }), "Deny");
});

test("duplicate event binding and unknown event type are denied", () => {
  assert.equal(issue({
    draft: { ...draft, eventBindings: [
      ...draft.eventBindings, ...draft.eventBindings
    ] }
  }), "Deny");
  assert.equal(issue({
    draft: { ...draft, eventBindings: [{
      resourceId: "D-101",
      eventType: "audit.events" as EventType
    }] }
  }), "Deny");
});

test("matching subscription receives matching event delivery", () => {
  assert.equal(deliver(), "Permit");
});

test("event for different resource or type outside bindings", () => {
  assert.equal(deliver({
    event: { ...event, type: "document.approved" }
  }), "Deny");
  assert.equal(deliver({
    event: { ...event, resourceId: "D-102" }
  }), "Deny");
});

test("event from another tenant is not delivered over T-A subscription", () => {
  assert.equal(deliver({
    event: { ...event, tenantId: "T-B" }
  }), "Deny");
});

test("revoked, paused, stale, or expired subscription", () => {
  assert.equal(deliver({
    subscription: { ...subscription, status: "revoked" }
  }), "Deny");
  assert.equal(deliver({
    subscription: { ...subscription, status: "paused" }
  }), "Deny");
  assert.equal(deliver({
    context: { ...context, subscriptionVersionFresh: false }
  }), "Deny");
  assert.equal(deliver({
    context: { ...context, nowMs: subscription.expiresAtMs }
  }), "Deny");
});

test("different recipient and revoked membership are not delivered", () => {
  assert.equal(deliver({
    recipient: { id: "lan", authenticated: true }
  }), "Deny");
  assert.equal(deliver({
    membership: { ...membership, status: "suspended" }
  }), "Deny");
});

test("lost read ACL or changed classification stops delivery", () => {
  assert.equal(deliver({
    document: {
      ...document, ownerId: "lan", allowedReaderIds: []
    }
  }), "Deny");
  assert.equal(deliver({
    document: { ...document, classification: "restricted" }
  }), "Deny");
});

test("unverified producer and explicit deny both fail closed", () => {
  assert.equal(deliver({
    event: { ...event, producerVerified: false }
  }), "Deny");
  assert.equal(deliver({
    context: { ...context, explicitDeny: null }
  }), "Deny");
  assert.equal(deliver({
    context: { ...context, explicitDeny: true }
  }), "Deny");
  assert.equal(deliver({
    context: { ...context, auditObligationReady: false }
  }), "Deny");
});

test("view does not expose riskNote/bankAccount or rawPayload", () => {
  const view = toAuthorizedEventView(event);
  const serialized = JSON.stringify(view);
  assert.equal(view.documentId, "D-101");
  assert.equal(serialized.includes("Secret investigation"), false);
  assert.equal(serialized.includes("000-111-222"), false);
  assert.equal(serialized.includes("rawPayload"), false);
});
~~~

**Unit test limitations:** `verifiedResources`, `membership`, `producerVerified`, and `subscriptionVersionFresh` are assumed to come from trusted sources. Unit tests only verify decision logic and DTOs; they **do not prove authentication, broker ACLs, webhook SSRF protection, transactions, cache invalidation, or revocation propagation**. Separate integration and fault-injection tests are required.

## 33. Integration tests, fault injection, and side-effect assertions

### Scenarios to run against a real system

| Scenario | Expected observation |
| --- | --- |
| Client calls POST subscription directly even without UI button | Server still checks permissions and resources |
| Client sends `isAdmin=true`, `tenantId=T-B`, wildcard | Does not create out-of-scope subscription |
| Subscription owner edits filter to add unauthorized document | Update rejected/rolled back |
| Actor A calls DELETE on actor B's subscription | Cannot cancel unauthorized subscription |
| User membership revoked while SSE remains open | Stream stops delivering per contract |
| Resource moves tenants after subscription created | Events in new tenant not sent to old scope |
| Broker service READs entire topic, recipient has only one document | Does not leak sibling events |
| Producer emits event with wrong tenant/resource | Consumer rejects/fails closed |
| Event payload adds new `privateMetadata` field | Does not appear in DTO |
| Event retried after revocation | Does not send payload after permissions lost |
| Consumer seeks offset back to beginning | Requires `event.history.read` |
| WebSocket subscribes over same socket to T-B | Denies the unauthorized message independently |
| Webhook destination points to private IP/redirect | Blocked per SSRF policy |
| Replay 6 months when policy allows 7 days | Does not return history past limit |
| Duplicate message/ack | No repeated side effects beyond idempotency |
| DLQ holds restricted payload | Not exposed to actor with only error-status permission |
| PDP/PIP times out or returns incomplete facts | Does not emit sensitive events |
| Subscriber role changes mid-fanout | No new deliveries violating consistency SLA |
| Subscription expires between enqueue and send | Does not use expired Permit |
| Producer/app credential revoked | Cannot publish unauthorized events |
| Consumer service has broker permission without domain grant | Cannot execute out-of-scope commands |
| Event sent prior to revocation, replayed after revocation | Does not leak data against replay/current-rights model |

### Direct request testing

In an authorized local/test environment:

~~~http
POST /api/tenants/T-A/event-subscriptions HTTP/1.1
Authorization: Bearer <test-viewer-token>
Content-Type: application/json

{
  "eventBindings": [
    {
      "resourceId": "D-901",
      "eventType": "document.updated"
    }
  ],
  "deliveryMode": "sse",
  "allowReplay": true
}
~~~

Expected behavior is no subscription created: `D-901` does not belong to `T-A`, and the lesson's model disallows replay. Do not just look for HTTP `403`; verify no new DB row exists, no stream/channel opened, and no events were sent.

### Assertions on Deny

~~~text
Subscription DB:
  No active binding outside tenant/resource/eventType.
  No change to owner/recipient/destination without permission.

Event delivery:
  No unauthorized payload sent to SSE/WS/webhook.
  No serialization of rawPayload or secret fields.

Broker/Queue:
  No out-of-scope consumer group/queue binding created.
  No ack/seek/replay on another subscription's messages.

Audit:
  Decision Deny/Indeterminate, execution=NotExecuted/NotDelivered.
  No false "Succeeded" or plaintext secrets.

Retry/DLQ:
  No unauthorized redelivery from backlog/cached Permits.
~~~

**An API returning 403 after joining a consumer group or emitting the first event is still an authorization bug.** Tests must assert side effects.

### Race testing with barriers

~~~text
1. Minh has read ACL on D-101, subscription S-8 active.
2. Dispatcher loads S-8 and PDP Permits delivery E-99.
3. Pause dispatcher at a barrier before sending.
4. R2 revokes S-8 or revokes read ACL on D-101 and commits.
5. Release dispatcher to proceed.
6. Verify outcome per freshness/revocation model:
   no unauthorized sensitive event sent after the defined revocation point.
7. Inspect version/fencing/cache, SSE socket, webhook queue, and audit.
~~~

Random `setTimeout`s cannot reliably reproduce races; use hooks/barriers or deterministic test-harness ordering. If the infrastructure cannot support a strong guarantee, document the **revocation SLA and residual risk** rather than claiming “instant” without proof.

## 34. Case study: subscribing to document change notifications

A multi-tenant collaboration platform has:

~~~text
Tenant T-A:
  Minh: viewer, owner D-101
  Lan: editor, owner D-102
  Ha: auditor, has audit case A-17

Tenant T-B:
  Hoa: viewer, owner D-901

Documents:
  D-101 -> T-A, normal, draft, owner Minh
  D-102 -> T-A, normal, approved, owner Lan
  D-103 -> T-A, restricted, owner Minh
  D-901 -> T-B, normal, owner Hoa

Subscription:
  S-8 -> recipient Minh
  tenant T-A
  eventBinding: (D-101, document.updated)
  SSE, 8-hour TTL, no replay
~~~

### Scenario A — Out-of-scope event

Minh opens a WebSocket and sends:

~~~json
{
  "command": "subscribe",
  "tenantId": "T-A",
  "resourceIds": ["D-101", "D-102"],
  "eventTypes": ["document.updated", "document.approved"]
}
~~~

**Questions:**

1. Why is checking Minh's `viewer` role insufficient?
2. If the server interprets the two arrays as a Cartesian product, how many permission pairs must be evaluated?
3. May Minh create a subscription on `D-102` without an ACL?
4. If Minh switches `tenantId=T-B`, may he receive `D-901`?
5. If the client proposes wildcard `tenant.*.document.updated`, how should the system respond under this lesson's policy?

**Hints:** Every `resource–eventType` pair and read permission for each document must be evaluated. There are `2 × 2 = 4` proposed pairs; do not check only the two generic event types. Neither `D-102` nor `T-B` receives Permit; wildcards lack explicit allow so Deny.

### Scenario B — Revocation during delivery

At 10:00, Minh has read permission on `D-101`. At 10:01, the dispatcher puts event `E-99` into the queue. At 10:02, an admin revokes Minh's read permission. At 10:03, the dispatcher prepares to send `E-99` over SSE.

**Questions:**

1. Is the Permit from creating S-8 at 10:00 sufficient to send E-99 at 10:03?
2. Which facts should be rechecked right before delivery?
3. What if S-8's status is still `active` while Minh's ACL was revoked?
4. If the event was already written into the TCP buffer right before revocation, can byte recall be guaranteed?
5. Which milestones should be audited to investigate stale delivery?

**Hints:** Under the current-authority model, Deny at 10:03 once permissions are lost. Load recipient/tenant, grants, ACLs, classification, event bindings, status/version, and obligations. Data that already left the server cannot be recalled from the client; record revocation timestamps and explicit `Authorized/Queued/Sent/Acknowledged` states.

### Scenario C — Webhooks and replay

Lan configures a webhook to receive `document.approved(D-102)`. Two requests follow:

~~~text
R1: change endpoint to http://169.254.169.254/latest/meta-data
R2: replay all events of tenant T-A for 365 days
~~~

**Questions:**

1. Why does Lan's permission to receive events not allow using any URL?
2. Why is a metadata service/link-local address a dangerous SSRF signal?
3. Which permissions and bounds does R2 require beyond live subscriptions?
4. How do you avoid leaking restricted payloads via DLQs if webhook delivery fails?
5. If replay uses Kafka offsets, can `event.consumer.seek` act as permission to view all history?

**Hints:** R1 must be blocked by HTTPS/destination/SSRF policies. R2 requires `event.history.read`, time ranges, retention, tenant/resource/fields, and historical entitlements. DLQs need their own ACLs/retention, and offset seeks do not replace domain authorization.

### Design practice

Design an API:

~~~text
POST   /tenants/:tenantId/event-subscriptions
GET    /tenants/:tenantId/event-subscriptions/:id
PATCH  /tenants/:tenantId/event-subscriptions/:id
DELETE /tenants/:tenantId/event-subscriptions/:id
GET    /tenants/:tenantId/events/stream?subscriptionId=:id
POST   /tenants/:tenantId/event-subscriptions/:id/replay
~~~

**Requirements:**

- Each endpoint maps to a dedicated canonical action.
- `POST` scopes only to verified objects/eventTypes.
- `GET` never exposes others' subscriptions or webhook secrets.
- `PATCH` cannot add wildcards or cross-tenant bindings if the actor lacks permission.
- `DELETE` checks owner or tenant manager per separate policy.
- `/stream` binds the connection principal to the right recipient; checks per event/revocation.
- `/replay` requires historical permission and separate time/retention limits.
- PIP/PDP errors (whenever PDP does not return Permit) neither create subscriptions nor send payloads.
- Transactions/optimistic versions and audits protect updates and revocations.

**Expected deliverables:** An `actor × action × resource × context` matrix, policy pseudocode, SQL scoped queries, stream/replay design, at least 15 negative tests, and an audit schema.

## 35. Event subscription implementation checklist

- [ ] Subscriptions are treated as resources with owner, tenant, status, version, TTL, and explicit scope.
- [ ] Separate `subscription.create/read/update/delete`, `event.deliver`, `history.read`, `consumer.ack/seek`, and `event.publish`.
- [ ] Having permission/role to create subscriptions still checks **every `eventType–resource` pair**.
- [ ] Never multiply arrays of event types × resources without verifying every pair.
- [ ] Tenant/resource/event metadata are verified from trusted sources of truth/producers, not client bodies.
- [ ] Distinguish user, service principal, producer, delivery recipient, broker principal, and effective subject.
- [ ] Enforce both broker ACLs/IAM and domain object-level authorization; never treat broad broker credentials as subscriber rights.
- [ ] Wildcards, patterns, raw filters, topic aliases, and consumer groups have explicit rules; default deny unless permitted.
- [ ] Prevent filter injection and `OR` tenant/resource bypasses via scope-bound query builders/ASTs.
- [ ] Subscriptions are checked at create/activate; **event delivery is re-evaluated** under the chosen freshness model.
- [ ] Never treat subscribe-time Permit as a permanent Permit for all future events.
- [ ] Event classification/field-level projection is enforced server-side; never send raw payloads and hide in UI.
- [ ] Event DTOs use allowlists so new fields do not leak automatically when producers update schemas.
- [ ] Headers, topics, partition keys, traces, and timestamps are also checked for metadata leakage risks.
- [ ] SSE/WebSocket sessions bind to the exact recipient and are closed/re-checked on permission/revocation changes.
- [ ] WebSocket subscribe/unsubscribe/update/replay commands are authorized independently of the handshake.
- [ ] Webhook destinations verify ownership/HTTPS, prevent SSRF/redirect/DNS bypasses, sign payloads, and rotate secrets.
- [ ] Consumer groups, acks, offset seeks/resets, and retention are actions/resources requiring separate permissions.
- [ ] Replay/backfill/retained messages are not automatically granted by live subscriptions; policies govern history and TTLs.
- [ ] Subscription updates evaluate the **entire resulting scope**, not merely permission to edit the row.
- [ ] Revoke/expire handling covers caches, prefetches, pending retries, sockets, webhook queues, and related tokens/signed URLs.
- [ ] Define and monitor the revocation SLA; never promise recalling bytes already sent before revocation.
- [ ] Enforce idempotency by event/tenant/subscription and consumer fencing/leases where needed.
- [ ] Retry queues, DLQs, outboxes, and broker retention are protected as sensitive data stores.
- [ ] Producers are authenticated/authorized; forged events cannot trigger unauthorized `grantRole`/`approve` workflows.
- [ ] Receiving a message is never treated as authorization for a command consumer.
- [ ] Broker topics/partitions/retained payloads are segregated by tenant and classification appropriately.
- [ ] Data stores use composite tenant keys, FKs, allowlisted event types, and scoped queries.
- [ ] Subscription IDs or consumer group IDs are never treated as secrets/keys replacing permissions.
- [ ] Enforce quotas, rate limits, backpressure, and cost limits without equating them to read permissions.
- [ ] PEP/PDP/PIP errors, unverified explicit denies, or stale subscription versions result in **no delivery**.
- [ ] Audit subscription create/update/delete, deliver/deny, replay, ack, retry, and execution outcomes.
- [ ] Never log tokens, webhook secrets, bank accounts, or raw restricted payloads.
- [ ] Test BOLA/IDOR, cross-tenant, wildcards, filter injection, wrong recipients, and forged producers.
- [ ] Test changed event classifications, revoked recipient roles, transferred ACL owners, and expired subscriptions.
- [ ] Test GraphQL/WebSocket/SSE/webhook/Kafka/worker paths matching deployed transports.
- [ ] Test retries, DLQs, replays, offsets, consumer groups, and authorization–send races.
- [ ] Assert after Deny: zero unauthorized DB rows/bindings, events/bytes, acks/replays/files.

## 36. Key takeaways

**Event subscription is not merely “connected to a topic”—it is a scoped, lifecycle-governed contract granting permission to receive events.** Broker ACLs control which technical credentials can read/write topics; **domain authorization** must still evaluate **subject – action – resource – context**, roles/RBAC, tenants, owners/ACLs/ReBAC, classifications/ABAC, event types, fields, and replay permissions. **A Permit to create a subscription is not a Permit to deliver every event**, especially when memberships, ownership, classifications, or policies change. Servers must check scope at create/update, restrict **every `resource–eventType` pair**, and re-enforce at dispatchers/streams/workers under an explicit freshness/revocation model; emit data solely through allowlisted DTOs and guard metadata, webhook destinations, consumer groups, offsets, replays, and retries/DLQs. When event origin, current permissions, or PDP/PIP cannot be verified, systems must **deny by default / fail closed**, audit both **decisions and execution outcomes**, and test thoroughly so zero **unauthorized events or side effects** reach recipients.
