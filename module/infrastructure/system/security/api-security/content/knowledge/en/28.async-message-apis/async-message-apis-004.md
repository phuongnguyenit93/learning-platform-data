# Tenant Context in Messages

In a multi-tenant system, an asynchronous message can trigger data changes after the initial HTTP request has already finished. For example, an API receives an order creation request for tenant A, writes an event to the broker, and a worker processes the event seconds later. If the worker fails to preserve the correct tenant context, or trusts a `tenantId` self-declared by a producer or client, it could read or modify tenant B's data.

Tenant context is the information defining which tenant scope a message and its processing belong to. It must be obtained from an authenticated source, attached to the event in a verifiable manner, propagated across the broker and workers, and enforced in both authorization and data queries. Simply adding a `tenantId` field to JSON does not create a security boundary.

## 1. Why Is Tenant Context Critical in Async APIs?

In synchronous requests, applications typically obtain the tenant from the authenticated principal or a protected session. When work is handed off to a queue, the HTTP request's execution context no longer exists. A worker may execute on a different instance, thread, or service, or at a time when the user has already logged out.

A common flow:

```mermaid
sequenceDiagram
    participant U as User
    participant A as API
    participant D as Database / Outbox
    participant B as Broker
    participant W as Worker
    U->>A: POST /orders (tenant A)
    A->>A: Authenticate and authorize tenant A
    A->>D: Save order + event with tenant A
    D-->>B: Publish event
    B-->>W: Deliver message
    W->>W: Verify producer and tenant context
    W->>D: Read/write within tenant A
```

If a message lacks tenant context, a worker might fall back to a default tenant, read a tenant from untrusted data, or reuse stale context left on the previous thread. If the tenant context is altered in transit, a valid event for tenant A could be processed under tenant B.

Common risks:

- Consumers query by `resourceId` without scoping by tenant.
- Producers copy `tenantId` from the request body into the message without cross-checking the principal.
- Workers use a system-wide service account without verifying tenant bounds.
- Message retries or moves to a DLQ strip tenant metadata.
- Thread pools reuse threads and retain the previous message's tenant context.
- Caches, idempotency records, or object storage keys omit the tenant.
- A batch contains messages from multiple tenants but is processed under a single context.

Tenant isolation must hold across the entire message lifecycle—creation, publishing, routing, consumption, retries, dead-lettering, and redrive.

## 2. Separating Tenant Context from Business Data

Tenant context is security metadata identifying the processing scope. Business data is the content described by the event. Both may appear in the same envelope, but they require distinct provenance and validation rules.

Event example:

```json
{
  "eventId": "evt_01J8YQ7K3F5M",
  "eventType": "order.created",
  "schemaVersion": "1.2",
  "tenantContext": {
    "tenantId": "tenant-42",
    "scope": "TENANT"
  },
  "producer": "orders-api",
  "occurredAt": "2026-11-18T10:15:00Z",
  "data": {
    "orderId": "ord_01J8YQ7K3F5M",
    "customerId": "cus_123",
    "totalAmount": 500000,
    "currency": "VND"
  }
}
```

This envelope illustrates the separation of metadata and payload. The `tenantId` inside the message remains a claim that must be bound to the producer's identity and the actual resource. Consumers must not consider it trustworthy merely because the schema permits the field.

Clearly establish:

- Which tenant owns the event and related resources.
- Which producer is authorized to emit that event type for this tenant.
- Which consumer/service is authorized to receive and process the event.
- Whether the tenant context is signed or integrity-protected across the broker.
- Whether the event is tenant-scoped or a platform-wide event.
- How missing, invalid, or conflicting tenant metadata is handled.

## 3. Obtaining the Tenant from Trusted Sources

The tenant context must be determined from an authenticated identity and authoritative data. Never directly use a tenant sent by the client in the body, query string, or arbitrary headers.

Usable sources:

| Source | Safe Usage |
|---|---|
| Verified principal/access token | Extract tenant claim after verifying issuer, audience, signature, expiry, and scope |
| API key/client registry | Map client credentials to assigned tenant and granted publish permissions |
| Workload identity/mTLS | Identify the producer service and its workload tenant scope |
| Database resource | Load the resource within an already-verified scope and read tenant from the authoritative record |
| Managed job definition | Obtain tenant from authenticated and audited job configuration |

For instance, a request may contain `orderId`, so the server must load the order using a query scoped to the principal's tenant. The tenant in the message comes from the loaded order or verified principal, never from a client-supplied `tenantId` field.

```java
public void createOrder(CreateOrderRequest request, AuthenticatedActor actor) {
    TenantId tenantId = actor.requireTenantId();
    authorization.require(actor, "orders:create", tenantId);

    Order order = orderService.create(tenantId, request);
    outboxRepository.save(OrderCreatedEvent.from(order, tenantId));
}
```

The example above assumes the actor is authenticated and tenant membership has been verified. If a user can belong to multiple tenants, the API must verify the selected tenant is in the list of tenants the user is authorized to act in and that the token/session is properly bound to that context.

### 3.1. Do Not Trust Client-Declared Tenant Headers

Headers such as `X-Tenant-Id` are often useful to select a tenant in an API, but their value is untrusted input. The server must validate it against the principal or client credentials before using it.

Do not write logic like:

```java
// Unsafe: client can select another tenant arbitrarily.
TenantId tenantId = TenantId.of(request.getHeader("X-Tenant-Id"));
```

Instead, verify membership/scope:

```java
TenantId requestedTenant = tenantResolver.parse(request.getHeader("X-Tenant-Id"));
TenantId tenantId = authorization.requireTenantAccess(actor, requestedTenant);
```

If an API does not require the client to select a tenant, it is safer to derive the tenant directly from the principal. If an API gateway injects an internal tenant header, the gateway must strip any client-supplied header of the same name before setting the verified header; backends should trust context only over authenticated internal channels.

### 3.2. Do Not Infer Tenants from Untrusted Data

Never extract a tenant from a filename, client-chosen message topic, callback URL, JSON path, or an unverified `customerId`. If the tenant must be derived from a resource ID, load the resource using a safe query, check relationships, and take the tenant from the authoritative record.

If the resource does not exist or falls outside the caller's scope, reject the request. Never fall back to a default tenant just to "keep the job running."

## 4. Attaching Tenant Context to the Event Envelope

Defining a common envelope helps producers and consumers handle metadata consistently. It may include:

| Field | Purpose | Rules |
|---|---|---|
| `eventId` | Identifies an event | Unique within defined scope; used for deduplication |
| `eventType` | Identifies business type | Allowlisted per producer and consumer |
| `schemaVersion` | Selects schema | Accept only supported versions |
| `tenantId` | Tenant scope | Taken from verified principal/resource |
| `tenantScope` | Distinguishes tenant events from platform events | Explicit enum; no null or ambiguous `*` |
| `producerId` | Producer identity | Bound to credentials/workload identity |
| `audience` | Target consumer/service | Consumer verifies the event is intended for it |
| `occurredAt` | Business occurrence timestamp | Not sufficient alone as replay protection |
| `correlationId` | Links processing steps | For tracing only, never grants access |
| `data` | Business payload | Validated against schema and business rules |

Field names and structures must be standardized in the system's schemas. Broker headers or message attributes may carry some metadata, provided there are rules protecting integrity and handling mismatches between headers and the body.

### 4.1. Single Canonical Tenant Source

If the tenant appears in broker headers, the envelope, and the payload, consumers must know which field is canonical. Ideally, there is one authoritative tenant value in the security envelope; duplicates for indexing or routing must be verified against it.

If `tenantId` in a header differs from `tenantId` in the body, reject or quarantine the message. Never arbitrarily pick the first or last value, as different components may have routed the message under two different tenants.

### 4.2. Protecting Tenant Context Integrity

Broker headers or message attributes are not automatically trustworthy. A producer with publish permission could forge metadata if broker ACLs are not tightly scoped. Consumers need a reliable basis to verify origin and integrity, such as:

- Broker authentication and ACLs binding producers to permitted topics/queues.
- mTLS or workload identity between producer and broker.
- Signed or integrity-protected event envelopes when end-to-end provenance is required.
- Ingress/gateway verification of the producer and construction of internal context per contract.

Do not treat `producerId` or `tenantId` inside JSON as standalone proof of identity. They must match credentials, signatures, or broker-trusted metadata.

## 5. Authenticating Producers and Tenant-Scoped Publish Rights

A producer must not publish arbitrary events for every tenant merely because it can connect to the broker. Both publish rights and tenant scope must be checked.

A publish authorization decision may evaluate:

- Authenticated workload/client identity.
- Which topics or event types the producer may publish.
- Which tenants the producer may operate on.
- Which tenant owns the resource.
- Whether the event has the right audience and schema version.
- Whether the producer is allowed to emit platform events vs. only tenant-scoped events.

Broker ACLs should restrict publish/consume by topic, exchange, queue, or subscription. However, topic-level ACLs cannot always express tenant scope if multiple tenants share a topic; in that case, producers and consumers need complementary application-layer policies.

Do not use one service account with permission to publish every event for every tenant when each producer only needs a narrow subset. Separating workload identities by service or function simplifies revocation and auditing.

## 6. Consumers Must Verify Tenant Context Before Processing

Consumers must not assume that producer-side checks are sufficient. They must verify the message falls within the consumer's own processing scope and carries a valid tenant context.

A consumption pipeline:

```mermaid
flowchart TD
    A[Receive message] --> B[Enforce size limit and parse envelope]
    B --> C[Verify broker/producer identity]
    C --> D[Verify signature and provenance if present]
    D --> E[Validate schema and event type]
    E --> F[Cross-check tenant header/envelope/resource]
    F --> G{Tenant context valid?}
    G -->|No| H[Reject or quarantine]
    G -->|Yes| I[Check audience and consumer permission]
    I --> J[Load resource within tenant scope]
    J --> K[Business authorization and state validation]
    K --> L[Idempotency / deduplication]
    L --> M[Execute side effect]
    M --> N[Commit result and audit]
```

Exact ordering may vary by protocol, but the tenant must be verified before the consumer uses it to select a database, schema, storage bucket, or downstream service call. Never allow an unverified message to select arbitrary infrastructure resources.

### 6.1. Validating Tenant Against the Actual Resource

Suppose an event specifies `tenantId=tenant-A` and `orderId=ORD-42`. The consumer must load the order within tenant A:

```sql
SELECT id, tenant_id, status, total_amount
FROM orders
WHERE id = :order_id
  AND tenant_id = :tenant_id;
```

If the resource is not found within that tenant, do not fall back to querying by `id` alone and processing it. If the resource exists under a different tenant, log a mismatch event and reject.

When creating a new resource, take the record's tenant from the verified tenant context. Never automatically bind `tenantId` from the business payload onto an entity.

### 6.2. Consumer Identities Must Also Be Scoped

A consumer service may be allowed to handle `order.created` events for tenant A without being permitted to read payment details or modify user roles. Authorization must consider service principal, event type, tenant, and downstream actions.

Do not give workers system-wide admin permissions by default. If a worker genuinely needs cross-tenant access, grant purposefully scoped platform permissions with full auditing and restricted operation types.

## 7. Do Not Substitute Producer Permissions for Consumer Permissions

A producer being allowed to emit an event does not mean every consumer is authorized to perform every resulting action. There are at least two separate decisions:

1. Is the producer authorized to emit this event for this tenant/resource?
2. Is the consumer authorized to process this event and trigger the corresponding side effect?

For example, `orders-api` may emit `order.created`, while `billing-worker` is only permitted to create a payment intent matching the order's state. It should not automatically issue refunds or alter ownership details simply because the message came from a trusted producer.

### 7.1. Fact Event vs. Command

Distinguish events describing what already happened from commands requesting an action:

| Message Type | Meaning | Control |
|---|---|---|
| Domain event | A fact that occurred, e.g., `order.created` | Verify origin, tenant, schema; consumer decides handling per subscription and current state |
| Command | Request to perform an action, e.g., `payment.refund.requested` | Verify caller/producer, specific permission, tenant, resource, and business rules prior to side effect |
| Integration event | Information shared across bounded contexts or systems | Define audience, published fields, and consumer permissions |

Do not name a message like a fact event if it is effectively a command triggering privileged side effects. For commands, define who is authorized to issue the command and who is responsible for executing it.

### 7.2. User Context in Messages

Sometimes a worker needs to know which user initiated an action for auditing or "on-behalf-of" rules. `actorId`, `initiatedBy`, or a decision reference may be included in the envelope, but this is attribution metadata, not automatically a credential.

Do not forward user access tokens into queues as a shortcut to preserve permissions. Tokens can expire, leak in brokers/DLQs, and have audiences mismatched with the consumer. If a consumer must evaluate permissions on behalf of a user, use delegation/token exchange with scoped audience, permissions, and lifetime, or re-evaluate policy from identity and current state.

## 8. Tenant Context in Databases and Storage

Validating the tenant at the message layer is insufficient if database queries or caches lack tenant scoping.

### 8.1. Tenant-Aware Queries

Every tenant-scoped read/write query must carry the tenant context:

```sql
UPDATE orders
SET status = :new_status,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND status = :expected_status;
```

Check the updated row count. If it is 0, the resource may not exist in that tenant, may have changed state, or may no longer satisfy conditions. Do not proceed to emit success events if the update did not apply.

Row-level security (RLS) or dedicated database roles can provide defense-in-depth. If using a session variable for tenant context in a connection pool, set the tenant before every transaction and reset/clear it when returning the connection; otherwise, a reused connection may retain the previous message's tenant.

### 8.2. Caches, Locks, and Idempotency Keys

The tenant must be part of cache keys, distributed locks, deduplication keys, and idempotency keys whenever state is tenant-scoped.

Examples:

```text
cache:tenant-42:order:ORD-42
lock:tenant-42:payment:PAY-100
dedup:tenant-42:orders-api:event:evt-123
idempotency:tenant-42:billing-worker:refund:K-456
```

Using only `order:ORD-42` can cause key collisions across tenants if IDs are not globally unique or cache namespaces are shared. If the same event ID can be generated by different producers, deduplication keys should include producer and tenant per the contract.

### 8.3. Object Storage and Search Indexes

File paths, buckets, indexes, or partitions may carry tenant context. Never concatenate a message's tenant ID directly into an arbitrary file path. Map the verified tenant to a configured namespace/bucket/index, check permissions, and prevent path traversal.

Search queries must inject the tenant filter server-side. Do not let consumers pass raw message-supplied filters while skipping tenant scope. For exports or generated files, re-check tenant read permissions when a client downloads the file.

## 9. Propagating Tenant Context Across Event Chains

A consumer may emit subsequent events. Tenant context must be preserved from the original event or from a verified resource, never re-read from untrusted payload fields.

Example:

```mermaid
flowchart LR
    A[orders-api<br/>tenant A] -->|order.created| B[billing-worker<br/>tenant A]
    B -->|payment.requested| C[payment-service<br/>tenant A]
    C -->|payment.succeeded| D[notification-worker<br/>tenant A]
```

Each service must:

- Verify the incoming message and tenant context.
- Perform authorization for its own action.
- Obtain the tenant from the verified context or authoritative resource.
- Attach the corresponding tenant context to the new event.
- Preserve `originalProducer`, `eventId`, or correlation/provenance metadata when needed for auditing.
- Record the current service as the producer of the new event rather than spoofing the original producer.

If a consumer emits an event for a different tenant or transfers resource ownership across tenants, that is a privileged operation requiring an explicit workflow and authorization. Never simply swap `tenantId` in the envelope and treat it as a valid tenant transfer.

## 10. System-Wide Events and Multi-Tenant Operations

Do not overload `tenantId=null`, `*`, or synthetic tenants like `global` to mean multiple different things. Such values easily create code branches that accidentally bypass tenant filters.

If platform-level events are needed, define an explicit scope, for example:

```json
{
  "eventType": "platform.maintenance.started",
  "tenantScope": "PLATFORM",
  "producer": "platform-operations",
  "audience": "maintenance-workers",
  "data": {"maintenanceId":"maint-42"}
}
```

Consumers should accept `PLATFORM` events only when the workload identity is granted platform-scoped permission for that event type. For tenant-scoped events, `tenantId` must be present and valid. A missing tenant must never silently downgrade into a platform event.

For fan-out across multiple tenants, consider emitting one dedicated message per tenant or a job containing a signed/authorized list of tenants with explicit bounds. Never send a wildcard event and expect every consumer to guess its scope. For multi-tenant batches, group items and evaluate permissions per tenant; never process the whole batch under the first item's context.

## 11. Retries, Dead-Letter Queues, and Redrive

Tenant context must be preserved across retries and DLQs. If a broker moves a message to a dead-letter queue while stripping headers or consumer metadata, operators might redrive the message under the wrong tenant.

Principles:

- Preserve the envelope's tenant and event identity across retries.
- Do not allow operators to manually edit tenant metadata in a DLQ without an approval workflow and auditing.
- DLQs need dedicated ACLs; messages may contain sensitive tenant data.
- Redrives must re-verify producer/provenance, schema, tenant scope, and business state.
- Deduplication must prevent redrives from triggering unintended second side effects.
- Quarantine tenant mismatch or signature failure messages for investigation rather than defaulting to a fallback tenant.
- DLQ retention and access permissions must align with per-tenant data requirements.

If a worker commits a side effect and crashes before acking, the broker may redeliver. Consumers need tenant-scoped idempotency keys or unique event records to prevent duplicate processing.

## 12. Context Propagation in Threads and Async Runtimes

Some frameworks use `ThreadLocal`, request context, or MDC to pass tenant context across layers. While convenient for logging, these are not automatically safe across thread pools, reactive pipelines, or message consumers.

A common failure pattern:

1. A worker processes a message for tenant A and sets `ThreadLocal`.
2. Code finishes without clearing the context.
3. The thread is reused for a message belonging to tenant B.
4. A service reads the leftover tenant A context and queries the wrong data.

Pass tenant context explicitly through message handler and service method parameters, or use framework-supported context propagation. If using `ThreadLocal`, always set it before processing and clear it in a `finally` block:

```java
public void handle(OrderCreatedEvent event) {
    TenantContext.set(event.verifiedTenantId());
    try {
        orderProjectionService.update(event);
    } finally {
        TenantContext.clear();
    }
}
```

In this example, `verifiedTenantId` must be constructed only after verifying the producer, envelope, and resource. Never take a raw value directly from the payload to set context. In reactive frameworks, do not rely on `ThreadLocal` since a single execution may hop across threads; use the framework's native context mechanism and test propagation.

MDC should hold only verified tenant references and follow logging policies. Never use MDC values as an authorization source; logging context is not security context.

## 13. Schema, Signatures, and Provenance of Tenant Context

Message schemas must define tenant fields, scope, producer, and audience. Consumers must reject missing fields, mistyped values, or contradictory fields. When end-to-end integrity is required, event signatures should cover tenant context alongside event ID, type, version, and payload digest.

Do not sign the payload while allowing brokers or proxies to alter an unsigned tenant header. Never let `kid`, `producer`, or `tenantId` control arbitrary key loading or verification endpoint selection.

If broker identity is deemed sufficient for the trust boundary, configure ACLs so only authorized producers can publish to that topic while protecting broker admin privileges. When messages traverse multiple brokers or are stored and forwarded, re-evaluate whether broker metadata still proves the original producer or whether a signed envelope is required.

## 14. Testing Tenant Isolation for Async Messages

Tests must prove that a message for tenant A cannot cause a worker to read or write tenant B's data, even when payloads, headers, retries, or context propagation are manipulated.

| Scenario | Outcome to Verify |
|---|---|
| Valid producer emits event for granted tenant | Message carries correct tenant context and is processed within that scope |
| Client sends `tenantId` differing from principal | API rejects or enforces verified tenant; never emits to another tenant |
| Header and envelope tenant mismatch | Rejected/quarantined; never picks one arbitrarily |
| Producer identity lacks permission for event type | Broker/application authorization rejects |
| Valid producer, out-of-scope tenant | Rejected before publish or consume |
| Tenant A event references tenant B resource | Does not read/write resource B; mismatch recorded |
| Missing tenant context | Rejected/quarantined; no default fallback |
| `PLATFORM`-scoped message | Processed only by platform-scoped workloads authorized for that event type |
| Worker handles tenant A then tenant B sequentially on same thread | Context swapped and cleared cleanly; no tenant leakage |
| Retry or DLQ redrive | Tenant, event identity, and authorization preserved/re-verified |
| Duplicate event for same tenant | Side effect occurs once |
| Duplicate event ID across different tenants/producers | Conflict detected; records not merged |
| Cache/idempotency key missing tenant | Tests catch collision or cross-tenant leakage |
| Database query filtering only by resource ID | Tests confirm tenant predicate/RLS blocks cross-tenant access |
| Multi-tenant batch | Each item partitioned and authorized individually; no shared context |
| Consumer calls downstream service | Tenant context propagated over trusted channel and re-verified downstream |
| Operator redrives message | Audited, separately authorized, and tenant re-verified before processing |

Run integration tests against a real broker or equivalent environment, with multiple consumer instances, reused thread pools, shared databases/caches, and DLQs. Unit tests for `setTenant()` are not enough to prove the full pipeline does not leak tenants.

## 15. Auditing and Monitoring

Logs and traces must link producer, broker, and consumer without recording secrets or full sensitive payloads. Useful metadata includes:

- Normalized tenant ID or log-safe tenant reference.
- Verified producer/workload identity.
- Consumer identity and event type.
- Event ID, schema version, audience, and correlation ID.
- Tenant validation and authorization results.
- Topic/queue, retry count, DLQ reference, and processing timestamp.
- Resource reference and side-effect outcome.

Do not log access tokens, API keys, HMAC secrets, or sensitive message content. Metrics should avoid unbounded tenant ID labels if they cause excessive cardinality; use aggregates, sampling, or tenant-scoped dashboards in controlled analytics systems.

Watch for tenant mismatches, messages missing tenant context, producers emitting wrong event types, reject/quarantine spikes, DLQ growth, duplicate rates, and workers attempting out-of-tenant resource access. These signals may indicate integration bugs or active attacks.

## 16. Tenant Context Design Checklist

- [ ] Tenant is derived from verified principal, workload identity, or authoritative resource.
- [ ] Client-supplied tenant is verified against membership/scope; raw body/headers are not trusted.
- [ ] Event envelope has an explicit tenant scope and a single canonical tenant source.
- [ ] Producer identity is bound to topic/event-type/tenant publish permissions.
- [ ] Broker ACLs and service identities appropriately restrict producers and consumers.
- [ ] Consumers verify tenant, producer, audience, schema, and provenance before processing.
- [ ] Resources are loaded and updated using tenant predicates or RLS.
- [ ] Consumers check their own permissions and business state; never rely solely on producer rights.
- [ ] User attribution is not confused with credentials or authorization delegation.
- [ ] Caches, locks, deduplication, idempotency, and storage namespaces include the tenant.
- [ ] Tenant context is propagated safely across threads/reactive runtimes and cleared properly.
- [ ] Platform-scoped events and multi-tenant fan-outs have explicit policies; no ambiguous wildcards.
- [ ] Retries, DLQs, and redrives preserve and re-verify tenant context.
- [ ] Integration tests cover cross-tenant access, duplicates, context leakage, and batch mixing.
- [ ] Auditing and monitoring capture provenance and tenant decisions without exposing secrets.

## 17. Design Principles

Tenant context in messages is part of the multi-tenant security boundary. Obtain the tenant from an authenticated identity or authoritative resource, attach it to the event envelope under a clear schema, and protect its integrity across the broker. Producers must be authorized to publish events for the corresponding tenant; consumers must verify origin, audience, tenant, and their own action permissions before processing.

Propagate the tenant consistently to databases, caches, locks, idempotency stores, storage, retries, and DLQs. Never fall back to a default tenant when context is missing, never trust self-declared headers/bodies, and never grant system-wide admin privileges to ordinary workers. **A message must be processed only when its tenant context is verified, matches the target resource, and falls within both the producer's and the consumer's authorized scope.**
