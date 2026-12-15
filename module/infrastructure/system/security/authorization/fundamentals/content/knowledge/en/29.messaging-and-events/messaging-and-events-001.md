# Message producer identity: verifying who actually publishes messages and events

In a multi-tenant invoicing platform, An is an employee of tenant A and has permission to request exporting invoice I-10. After An clicks **Export**, the API saves a job and publishes the message `invoice.export.requested` to the broker; a worker receives the message and generates a PDF file. An attacker without permission to export invoices might try to send a forged message:

```json
{
  "type": "invoice.export.requested",
  "tenantId": "tenant-B",
  "invoiceId": "I-99",
  "initiatedBy": "admin-B",
  "authorized": true
}
```

If the worker only looks at `authorized: true` and `initiatedBy` in the payload and uses a service account with broad database privileges to export I-99, authorization at the HTTP API has been **bypassed through the messaging path**.

The problem does not stop at forged events. Even a message published by a legitimate service can contain the wrong `tenantId`, an expired command, an initiator whose permissions were revoked, or data that changed after being checked. The system needs to know **which producer published the message**, **who initiated the business intent**, and **which permissions are allowed at the time the consumer executes**.

**Message producer identity** is the authenticated identity bound to the **technical principal that actually publishes** a message or event. It is the starting point for verifying **provenance**, but it does not by itself prove that every claim in the payload is true or that every consumer side effect is allowed.

This lesson belongs to the **Messaging and events** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Learners apply the **subject–action–resource–context** model, distinguish authentication from authorization, combine **RBAC, ABAC, object-level, and tenant isolation**, enforce at the server, manage policies, audit, and test access vulnerabilities in asynchronous flows.

## 1. Who is the producer? Do not confuse them with the data creator

In an event-driven system, there are at least four identities to distinguish:

| Identity | Role | Example |
| --- | --- | --- |
| **Authenticated producer principal** | Service/account that actually connects and publishes to the broker or trusted ingress | `svc-invoice-outbox-relay` |
| **Application event source / emitter** | Business component that creates the event content or decides what needs to be published | `invoice-api` |
| **Original initiator / business actor** | User or service that previously initiated the business operation | `user-an` |
| **Consumer principal** | Worker/service that is reading and processing the message | `svc-invoice-export-worker` |

There may also be other identities:

- **Delegator / represented subject:** the person on whose behalf a service or delegate acts, if a valid delegation exists.
- **Approver / checker:** the person who approves an action requiring maker-checker control.
- **Resource owner:** the principal that holds the current ownership relationship to the object.
- **Broker operator:** the administrator operating the broker; not automatically the initiating actor of every event.
- **Retry/replay operator:** the principal requesting to replay events from a DLQ or storage system.

With the **transactional outbox** pattern, the database/API creates the outbox record, but the **relay** is the actual producer connecting to the broker. Therefore:

```text
An (user) -> Invoice API -> DB outbox -> Outbox Relay -> Broker
    |             |              |             |
 business actor  event source    durable fact  technical producer

Broker -> Export Worker
             |
       consumer principal
```

If the audit log only records `actor=user-an`, it will not know which relay published the message. If it only records `producer=outbox-relay`, it will not know who requested the invoice export. **Both are important, but they prove different things.**

### Distinguishing events from commands

- **Event** describes something that has already happened, such as `invoice.approved` after the approval transaction has committed.
- **Command/request message** proposes an action, such as `invoice.export.requested` or `payment.execute.requested`. The consumer **is not allowed to execute solely because the message exists**.
- **Notification** may merely report information; recipients and data still need to be checked before sending.

An event name does not determine security semantics. A forged string `user.admin.granted` does not turn a grant into a valid one. Define **who is allowed to publish which message types, from which sources, with what scope, and what a consumer is allowed to do upon receipt**.

## 2. Three mandatory questions about producer identity

When receiving a message, the system needs to answer in order:

1. **Who published it?** Does the connection or envelope authenticate the actual service principal?
2. **What is that service allowed to publish?** Which topic/queue/exchange, event type, and tenant/resource scope is the principal allowed to publish to?
3. **Is the consumer allowed to perform this side effect?** Is the message bound to a real resource, initiator, action, state, and permissions at the specified point in time?

An affirmative answer to question 1 **is not automatically a Permit** for question 2 or 3.

For example:

```text
Authentication:
  producer = svc-invoice-outbox-relay  [VERIFIED]

Publish authorization:
  canPublish(producer, topic=invoice-events, type=invoice.export.requested)
  -> PERMIT if in allowlist

Business authorization:
  canExecuteExport(initiator=An, invoice=I-10/A, job=J-17, now)
  -> PERMIT or DENY according to policy and job state
```

In particular, a producer may be misconfigured with overly broad permissions or compromised. A valid producer **can also generate incorrect messages**. Therefore, consumers should not trust self-asserted fields even when the sending service is an internal component.

## 3. Difference between authentication and authorization at the broker

A broker such as Kafka, RabbitMQ, or a messaging platform can authenticate principals via **mTLS, SASL, or a supported identity mechanism**. After authentication, broker ACLs or policies control publish/consume permissions on the corresponding resources.

### Two layers of control

| Layer | Question | Example |
| --- | --- | --- |
| **Broker authentication** | Who is connecting to the broker? | `svc-invoice-api-publisher` is verified |
| **Broker authorization** | Where is this principal allowed to publish/subscribe? | Has write permission on `invoice.events` |
| **Message provenance** | Which service/transaction did this event actually originate from? | `invoice-api` committed outbox event E-501 |
| **Business authorization** | Which action in the message is allowed on which object? | An is allowed to request exporting I-10, and the worker is still allowed to execute |
| **Data authorization** | Which fields is the consumer allowed to read/return? | PDF export does not include restricted fields without authorization |

**Important:** in standard Kafka, a consumer reading a record **does not automatically receive a broker-attested producer principal field**. The broker authenticates the producer on the connection, while **record headers can be written by the producer itself**. For other brokers as well, do not assume `X-Producer-Id` in the payload/header is attested identity unless you have verified that the broker mechanism actually protects that field.

To prove the provenance of each event, you may need:

- **A topic/queue with a very narrow writer allowlist**, where only a single trusted service publishes that event type.
- **A trusted ingress/relay** that authenticates the producer and attaches provenance inside a protected envelope.
- **A message-level signature/MAC** or equivalent proof binding the payload to a publisher service issued a key.
- **Outbox origin** controlled via a transactional DB, event ID, and commit record.

Each approach has its own trust assumptions. A single-writer topic is an operational guarantee based on ACL configuration, **not a per-message signature**. A signature from a service proves that the service/key signed the content, **not that a human user personally signed an approval** if the workflow has no evidence of that.

### Do not trust client-supplied producer names

```json
{
  "producer": "trusted-payment-service",
  "initiatedBy": "admin",
  "tenantId": "tenant-A",
  "type": "payment.approved"
}
```

The fields above **are only claims** if sent over an unprotected channel or by an unverified service. Do not use:

```ts
// WRONG: the producer field is chosen by the sender.
if (message.headers["x-producer"] === "trusted-payment-service") {
  await executePayment(message.data);
}
```

Better: extract the producer identity from an **authenticated channel or envelope**, compare it against the allowed producer registry for that event type/topic, and still enforce business policy on the message.

## 4. Where do trust boundaries cross components?

```mermaid
flowchart TD
    U["User / external caller"] --> API["API / PEP: AuthN + object/action policy"]
    API --> DB["Database transaction"]
    DB --> OUT["Outbox: event + verified initiator + scope"]
    OUT --> RELAY["Outbox relay: authenticated producer"]
    RELAY --> BROKER["Broker: authenticate + topic write ACL"]
    BROKER --> INGRESS["Consumer ingress: verify provenance + schema"]
    INGRESS --> PDP{"PDP: tenant/resource/action/job policy"}
    PDP -->|DENY / INDETERMINATE| REJECT["Reject / quarantine / record denial"]
    PDP -->|PERMIT| WORK["Worker PEP: claim job, scoped work"]
    WORK --> DATA["Resource DB / file storage"]
    WORK --> AUD["Audit + idempotent outcome"]
    DATA --> AUD
```

Boundaries to distinguish:

1. **Client → API:** the client cannot self-declare as admin, approver, or producer.
2. **API → outbox DB:** the application must record `initiatedBy` from the authenticated principal and only create an event after a valid action.
3. **Relay → broker:** the relay uses its own service identity, with **least-privilege publish permission** to designated topics.
4. **Broker → consumer ingress:** the consumer only accepts events from streams with a corresponding trust policy; payloads/headers are still validated.
5. **Consumer → resource/side effect:** the worker holds a service credential but **must not skip tenant/object/action authorization**.
6. **Worker → downstream systems:** files, emails, webhooks, or RPCs all require scope and permissions, avoiding confused deputy.

An event can cross multiple trust boundaries. **“Internal” does not mean “fully trusted”**; in particular, do not use a single superuser account for all producers and consumers.

## 5. Designing identity in the message envelope

An illustrative envelope:

```json
{
  "schemaVersion": 1,
  "eventId": "evt-501",
  "eventType": "invoice.export.requested",
  "sourceService": "invoice-api",
  "producerServiceId": "svc-invoice-outbox-relay",
  "tenantId": "tenant-A",
  "resourceType": "invoice",
  "resourceId": "I-10",
  "jobId": "J-17",
  "initiatedByPrincipalId": "user-an",
  "originatingRequestId": "req-907",
  "occurredAt": "2026-11-28T10:00:00Z",
  "resourceVersion": 8,
  "payload": {
    "format": "pdf"
  }
}
```

**Fields in the envelope are content**, not self-verifying proof. Trust must come from:

- Events are created from a **trusted transaction/use case**, and clients are not allowed to modify server-owned fields.
- The relay producer is authenticated; topic/event-type policies restrict publishing rights.
- The consumer verifies the source (trusted ingress metadata, signed envelope, or exclusive source configuration) **before trusting producer claims**.
- Resource, job, tenant, initiator, and version are cross-checked against **authoritative data** before side effects.

| Field | Purpose | Pitfall |
| --- | --- | --- |
| `eventId` | Correlation and dedup/idempotency | Do not use as proof of permission merely because the ID is hard to guess |
| `eventType` | Select registered handler/action | Do not let payload choose arbitrary methods |
| `sourceService` | Intended business source | This string is not yet attestation |
| `producerServiceId` | Technical publisher claim | Only trustworthy after binding to a verified publisher |
| `tenantId` | Claimed scope, must be verified | Do not turn a payload tenant ID into a trusted tenant |
| `resourceId` | Selector for the real object | A swapped ID can lead to BOLA |
| `jobId` | Links to the committed request | Must exist in DB with matching tenant/initiator |
| `initiatedByPrincipalId` | User who created the business request | Must come from API authentication, not the request body |
| `resourceVersion` | Helps prevent stale processing | Does not replace actual version checking |
| `occurredAt` | Ordering/temporal context | Does not prove publish time or permission validity time |
| `payload` | Data for the use case | Validate schema, size, field allowlist, and semantics |

**Do not embed a user's access JWT inside an event**. Tokens can expire or leak; workers should not carry a broad bearer credential just to know `initiatedBy`. Use a reference to a scoped job/authorization record or a specifically designed delegated credential when truly needed.

### Enrichment and event forwarding

Another service may consume `invoice.export.requested` and emit `export.render.queued`. The producer of the second event is the **intermediary service**, not the original producer. If a provenance chain is needed, store:

```text
currentProducer = svc-export-orchestrator
originatingProducer = svc-invoice-outbox-relay
initiatedBy = user-an
causationId = evt-501
correlationId = req-907
```

Do not replace `currentProducer` with `initiatedBy` to make logs look as if the user sent the event directly.

## 6. Producer identity, RBAC/ABAC, and publish permissions

A publish policy should evaluate:

```text
authorize(
  subject = verifiedProducerService,
  action = "message.publish",
  resource = topic + eventType + tenant/domain scope,
  context = environment + service identity + policy version
)
```

For example:

| Service principal | Topic / event type | Example decision |
| --- | --- | --- |
| `svc-invoice-outbox-relay` | `invoice.events` / `invoice.export.requested` | PERMIT |
| `svc-invoice-outbox-relay` | `invoice.events` / `invoice.approved` | PERMIT **only if the API workflow emits this event after approval commit** |
| `svc-notification-worker` | `invoice.events` / `invoice.approved` | DENY |
| `svc-notification-worker` | `notification.jobs` / `email.send.requested` | May PERMIT within scope |
| `svc-export-worker` | `invoice.events` / `payment.executed` | DENY |
| `anonymous-client` | Any protected topic | DENY |
| `svc-invoice-outbox-relay` in staging | Production topic | DENY if environments are isolated |

Grant permissions according to **least privilege**:

- Publisher accounts only have **write** access to the required topics/exchanges.
- Consumers only have **read/subscription** access to the required streams.
- Do not share a single producer secret across all services; rotate credentials and manage keys separately per environment.
- An ACL allowing writes to an entire topic still lacks granular event-type permissions: a **publisher API/ingress policy** is needed to restrict types, or topics must be organized accordingly.
- Admin permissions to configure topics, policies, and ACLs must not be combined with ordinary publish permissions.
- A user with `invoice.export` permission does not automatically have `message.publish` permission on the broker.

**Broker ACLs are an infrastructure layer**, while business policies must evaluate tenant, object, state, classification, amount, and SoD.

### Topic names are not authorization

A topic named `tenant-A.events` or partition key `A` does not prove an event belongs to tenant A. If a producer has write access to this topic and writes `tenantId=B`, the consumer must still deny it or cross-check against the DB.

Similarly, Kafka partition/offset, RabbitMQ routing keys, or message keys **are not security principals**. They serve routing, ordering, or performance, unless the system builds a dedicated protection mechanism with verifiable scope.

## 7. Provenance from API to outbox: do not let the client write claims

A trustworthy model:

```mermaid
sequenceDiagram
    actor A as An (user)
    participant API as Invoice API / PEP
    participant DB as Invoice + job + outbox DB
    participant R as Authenticated outbox relay
    participant B as Broker
    participant W as Export worker / PEP
    A->>API: POST /invoices/I-10/export
    API->>API: AuthN An, tenant, invoice, export policy
    alt DENY
        API-->>A: 403 / do not create job
    else PERMIT
        API->>DB: TX: insert job J-17 + outbox E-501 + audit
        DB-->>API: COMMIT
        API-->>A: 202 Accepted, job J-17
        R->>DB: Read committed outbox E-501
        R->>B: Publish with service identity + narrow ACL
        B-->>W: Deliver event (may duplicate)
        W->>DB: Validate job/tenant/invoice/initiator + use-time policy
        alt DENY / expired / stale
            W->>DB: Mark denied/cancelled + audit
        else PERMIT
            W->>DB: Claim job by version/idempotency
            W->>W: Generate authorized export
        end
    end
```

What matters is that the event **originates from a committed record** under policy, not from arbitrary JSON pushed directly by a user to the broker.

### Why is transactional outbox useful?

If the API performs:

```text
1. UPDATE invoice or create export job in DB
2. publish directly to broker
```

it can reach a state where **the DB committed but publish failed**, or publish succeeded while the DB transaction rolled back, leaving an event that does not correspond to actual business state.

**Transactional outbox** writes the business data and the event to be published **in the same DB transaction**; the relay publishes after commit. However, outbox **does not automatically create exactly-once delivery between the DB and the broker**: the relay can publish and crash before marking the row as sent, causing the broker to receive it again. Therefore, consumers still need **idempotency/dedup**.

### Outbox data must be server-owned

Do not accept from the client:

```json
{
  "tenantId": "tenant-B",
  "initiatedBy": "admin-B",
  "approved": true,
  "producerServiceId": "svc-trusted",
  "eventType": "invoice.approved"
}
```

instead, the API sets principal, action, data source, and event type according to the handler. If a feature allows users to submit arbitrary content onto a bus, a **separate ingestion API**, schema, and publish permissions must be designed; never map arbitrary fields into authoritative internal events.

## 8. SQL schema: jobs, outbox, and audit linked to tenants

Assume the system has:

```text
invoices(
  tenant_id, id, project_id, owner_id, status,
  classification, version, deleted_at
)
tenant_memberships(
  tenant_id, principal_id, active, role
)
export_jobs(
  tenant_id, id, invoice_id, initiated_by, status,
  invoice_version, created_at, expires_at, version
)
outbox_events(
  id, tenant_id, aggregate_type, aggregate_id,
  event_type, schema_version, payload_json, created_at,
  published_at
)
processed_events(
  consumer_name, event_id, processed_at, outcome
)
```

Abbreviated PostgreSQL DDL example:

```sql
CREATE TABLE invoices (
  tenant_id UUID NOT NULL,
  id UUID NOT NULL,
  project_id UUID NOT NULL,
  owner_id UUID NOT NULL,
  status TEXT NOT NULL,
  classification TEXT NOT NULL,
  version BIGINT NOT NULL DEFAULT 1,
  deleted_at TIMESTAMPTZ,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE export_jobs (
  tenant_id UUID NOT NULL,
  id UUID NOT NULL,
  invoice_id UUID NOT NULL,
  initiated_by UUID NOT NULL,
  status TEXT NOT NULL
    CHECK (status IN ('queued', 'processing', 'completed',
                     'denied', 'failed', 'cancelled')),
  invoice_version BIGINT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  version BIGINT NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, invoice_id)
    REFERENCES invoices (tenant_id, id)
);

CREATE TABLE outbox_events (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  aggregate_type TEXT NOT NULL,
  aggregate_id UUID NOT NULL,
  event_type TEXT NOT NULL,
  schema_version INTEGER NOT NULL,
  payload_json JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL,
  published_at TIMESTAMPTZ,
  CHECK (schema_version > 0)
);

CREATE TABLE processed_events (
  consumer_name TEXT NOT NULL,
  event_id UUID NOT NULL,
  processed_at TIMESTAMPTZ NOT NULL,
  outcome TEXT NOT NULL,
  PRIMARY KEY (consumer_name, event_id)
);
```

This is an **illustrative schema**, not a guide to storing every broker offset in the same DB. The unique key on `processed_events` only deduplicates **within that consumer's scope**; external effects outside the DB (email, object storage, payment) still require dedicated idempotency mechanisms or execution contracts. If the system must prevent two requests with different `eventId`s from acting on the same job, an invariant on **`jobId`/business operation** is also required.

### Reading jobs and invoices scoped by tenant

```sql
SELECT
  j.id AS job_id, j.status AS job_status,
  j.initiated_by, j.invoice_version, j.expires_at,
  i.id AS invoice_id, i.tenant_id, i.project_id,
  i.status AS invoice_status, i.classification,
  i.version AS current_invoice_version
FROM export_jobs AS j
JOIN invoices AS i
  ON i.tenant_id = j.tenant_id
 AND i.id = j.invoice_id
WHERE j.tenant_id = :trustedTenantId
  AND j.id = :jobId
  AND j.invoice_id = :invoiceId;
```

`:trustedTenantId` **is not a trusted value simply because it appears in the payload**. It must be verified in the event source/tenant verification flow or come from a canonical job/resource within the scope the consumer is permitted to read. For a multi-tenant consumer, a tenant selector from a message can be used safely to perform a lookup via **tenant-scoped DB access**, without turning that selector into a permission.

A consumer whose service credential can access multiple tenants still needs policies and authoritative data to prevent an event in A from being used to read B. Composite keys and foreign keys reduce accidental cross-tenant joins.

## 9. TypeScript: defining producer identity and policy

An illustrative example using service principals:

- `svc-invoice-relay` is allowed to publish `invoice.export.requested` to `invoice.export.commands`.
- `svc-notifier` is not allowed to publish this action.
- Consumer `svc-export-worker` receives the message and must cross-check the real job.
- The originating user may be An, but **does not become the authenticated producer**.

### 9.1. Verified data types

```ts
type EventType = "invoice.export.requested";
type Topic = "invoice.export.commands";

type VerifiedServiceIdentity = {
  principalId: string;
  environment: "production" | "staging";
  // Derived from mTLS/SASL/trusted ingress, not from payload headers.
  authMethod: "mtls" | "sasl" | "trusted-ingress";
};

type TrustedMessageProvenance = {
  producer: VerifiedServiceIdentity;
  topic: Topic;
  ingressVerified: boolean;
  // Ensures body is bound to the publisher per the trust contract.
  payloadIntegrityVerified: boolean;
};

type ExportRequestedEnvelope = {
  schemaVersion: 1;
  eventId: string;
  eventType: EventType;
  producerServiceId: string; // Claim must match verified producer.
  tenantId: string;
  invoiceId: string;
  jobId: string;
  initiatedByPrincipalId: string;
  resourceVersion: number;
  occurredAtMs: number;
  payload: { format: "pdf" };
};

type PublishDecision =
  | { effect: "PERMIT"; reason: "PRODUCER_ALLOWED" }
  | { effect: "DENY"; reason: string };

function denyPublish(reason: string): PublishDecision {
  return { effect: "DENY", reason };
}
```

**Design note:** `TrustedMessageProvenance` is a value **constructed by the adapter at the trust boundary**, never deserialized from message JSON. A Kafka record read directly does not automatically provide a broker-attested `producer`; if an adapter simply copies `headers["producer"]` into this structure, all evidence is forged.

### 9.2. Publish PDP based on producer identity

```ts
function authorizeProducer(input: {
  provenance: TrustedMessageProvenance | null;
  claimedEvent: ExportRequestedEnvelope | null;
}): PublishDecision {
  const { provenance, claimedEvent } = input;
  if (!provenance || !claimedEvent ||
      !provenance.ingressVerified ||
      !provenance.payloadIntegrityVerified) {
    return denyPublish("PROVENANCE_UNVERIFIED");
  }
  if (provenance.producer.environment !== "production") {
    return denyPublish("ENVIRONMENT_DENIED");
  }
  if (provenance.producer.principalId !== "svc-invoice-relay" ||
      provenance.topic !== "invoice.export.commands") {
    return denyPublish("PUBLISHER_OR_TOPIC_DENIED");
  }
  if (claimedEvent.schemaVersion !== 1 ||
      claimedEvent.eventType !== "invoice.export.requested" ||
      claimedEvent.producerServiceId !==
        provenance.producer.principalId) {
    return denyPublish("EVENT_TYPE_OR_PRODUCER_MISMATCH");
  }
  return { effect: "PERMIT", reason: "PRODUCER_ALLOWED" };
}
```

This is an **illustrative policy for one event type and one producer**, not an out-of-the-box provenance solution. In a real system, publisher/event-type policies can come from a versioned registry and be enforced at the ingress/publisher service. Consumers may trust provenance only when there is **a verification mechanism independent of the payload**.

**Even if `authorizeProducer` returns PERMIT, the worker is still not allowed to export the invoice**. It has only verified that the event source is on the allowlist, not the contents, job, or business permissions.

### 9.3. Two ways to construct `TrustedMessageProvenance`

- **Trusted ingress:** the producer sends to an ingress using mTLS/dedicated credentials; the ingress checks ACLs + schema, then signs/wraps the envelope and attaches the authenticated producer identity. The consumer verifies the ingress signature/audience and the claims validated by the ingress.
- **Direct signed envelope:** the producer signs the entire canonical envelope (including tenant/event type/resource/action/id/time), and the consumer verifies the key against a producer registry, algorithm allowlist, signature, and event-type policy. Keys must be managed, rotated, and scoped by environment.

Do not write examples that manually assign `verify = true` to unauthenticated messages. If relying solely on a topic ACL with a single publisher, the consumer can rely on **that topic's trust contract**, but must acknowledge that there is no per-record attestation; any writer or administrator capable of injecting messages is part of the threat model.

For signatures:

- `kid` must only select keys from a trusted registry; never allow the payload to drive arbitrary key loading.
- Verify the **algorithm allowlist** and proper binding of producer/audience/event type/tenant.
- Protect against tampering/swapping of **all authorization-affecting fields**; do not sign only the `payload` section.
- Timestamps, expiry, and nonce/eventId need replay-protection policies tailored to message semantics.
- Events may need legitimate replays days later: **do not blindly apply a multi-second TTL** to durable domain events; use retention, epochs, idempotency, and revalidation per contract.
- A service signature does not guarantee business data accuracy if the service is compromised; DB/policy checks are still required.

## 10. Producer API: creating events from an authenticated actor and transaction

Suppose the endpoint is:

```http
POST /tenants/A/invoices/I-10/export
Authorization: Bearer <access-token>
Content-Type: application/json

{ "format": "pdf" }
```

The client must not submit `initiatedBy`, `producerServiceId`, `tenantId`, `approved`, or `eventType`. The API must derive values from the real principal/route/resource.

### 10.1. Export request policy

```ts
type VerifiedActor = {
  principalId: string;
  tenantId: string;
  active: boolean;
  projectIds: readonly string[];
  permissions: readonly string[];
};

type Invoice = {
  id: string;
  tenantId: string;
  projectId: string;
  status: "draft" | "approved" | "cancelled";
  classification: "internal" | "restricted";
  version: number;
};

type RequestDecision =
  | { effect: "PERMIT"; reason: "EXPORT_REQUEST_ALLOWED" }
  | { effect: "DENY"; reason: string };

function authorizeExportRequest(input: {
  actor: VerifiedActor | null;
  invoice: Invoice | null;
  format: string;
  purposeApproved: boolean;
}): RequestDecision {
  const { actor, invoice, format, purposeApproved } = input;
  if (!actor || !actor.active || !invoice) {
    return { effect: "DENY", reason: "IDENTITY_OR_RESOURCE_MISSING" };
  }
  if (actor.tenantId !== invoice.tenantId ||
      !actor.projectIds.includes(invoice.projectId)) {
    return { effect: "DENY", reason: "TENANT_OR_PROJECT_DENIED" };
  }
  if (!actor.permissions.includes("invoice.export") ||
      format !== "pdf" || !purposeApproved ||
      invoice.status !== "approved" ||
      invoice.classification === "restricted") {
    return { effect: "DENY", reason: "EXPORT_POLICY_DENIED" };
  }
  return { effect: "PERMIT", reason: "EXPORT_REQUEST_ALLOWED" };
}
```

This example intentionally simplifies ACLs, MFA, field-level rules, and consent. `purposeApproved` must come from a verified workflow/policy, **not from `{ approved: true }` in the body**. For restricted invoices, another product might allow export under dedicated approval; here the sample policy returns **Deny**.

### 10.2. PEP recording job and outbox atomically

```ts
async function requestInvoiceExportEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  // Only allowlist user-settable fields.
  const format = parseAllowedExportFormat(request.body);
  if (format !== "pdf") return badRequest();

  try {
    return await db.transaction(async (tx) => {
      const actor = await tx.memberships.loadVerifiedActor({
        principalId: principal.id,
        selectedTenantId: request.params.tenantId,
      });
      if (!actor) return forbidden();

      const invoice = await tx.invoices.findScopedForUpdate({
        tenantId: actor.tenantId,
        id: request.params.invoiceId,
      });
      if (!invoice) return notFound();

      const purposeApproved = await tx.exportPurposes
        .isApprovedForActorAndInvoice({
          actorId: principal.id,
          tenantId: invoice.tenantId,
          invoiceId: invoice.id,
        });

      const decision = authorizeExportRequest({
        actor, invoice, format, purposeApproved,
      });
      if (decision.effect !== "PERMIT") return forbidden();

      const nowMs = Date.now();
      const jobId = newSecureJobId();
      const eventId = newSecureEventId();

      await tx.exportJobs.insert({
        id: jobId,
        tenantId: invoice.tenantId,
        invoiceId: invoice.id,
        initiatedBy: principal.id, // Server-derived actor.
        invoiceVersion: invoice.version,
        status: "queued",
        createdAtMs: nowMs,
        expiresAtMs: nowMs + 10 * 60 * 1000,
      });

      await tx.outbox.insert({
        id: eventId,
        tenantId: invoice.tenantId,
        aggregateType: "invoice",
        aggregateId: invoice.id,
        eventType: "invoice.export.requested",
        schemaVersion: 1,
        // Server-owned fields; do not copy raw request body.
        payloadJson: {
          jobId,
          invoiceId: invoice.id,
          initiatedByPrincipalId: principal.id,
          resourceVersion: invoice.version,
          format: "pdf",
          occurredAtMs: nowMs,
        },
      });

      await tx.audit.insert({
        eventId,
        actorId: principal.id,
        tenantId: invoice.tenantId,
        invoiceId: invoice.id,
        action: "invoice.export.request",
        outcome: "JOB_AND_OUTBOX_COMMITTED",
      });
      return accepted({ jobId, status: "queued" });
    });
  } catch (error) {
    await reportFailureWithoutSensitivePayload(error);
    return serviceUnavailable(); // Do not assert commit outcome when unverified.
  }
}
```

This is **TypeScript pseudocode**; the repositories/helpers are not standard library APIs. In a real implementation, if the transaction commits successfully but the response is lost, an **idempotency key bound to actor/tenant/action/payload** is needed so HTTP retries do not create multiple jobs. Distinguish post-commit errors from pre-commit errors, and never definitively claim “no job created” when the commit outcome is unknown.

**Do not publish directly to the broker before the transaction commits** if consumers might run against data that does not yet exist. Outbox ensures events are only emitted from committed records in this flow, while consumers must handle duplicate messages.

## 11. Outbox relay: the technical producer must have its own service identity

The relay uses **its own credentials**, not user An's access token. The relay may only read valid outbox rows and publish configured event types.

```ts
async function publishExportOutboxRow(row: CommittedOutboxRow) {
  // Row read from outbox DB using relay's DB identity, not
  // client-supplied HTTP JSON sent to a publish API.
  if (row.eventType !== "invoice.export.requested" ||
      row.schemaVersion !== 1 ||
      row.aggregateType !== "invoice") {
    throw new Error("OUTBOX_EVENT_TYPE_NOT_ALLOWED");
  }

  const event = buildAndValidateExportEnvelope({
    outboxRow: row,
    serviceProducerId: "svc-invoice-relay",
  });

  await brokerClient.publish({
    topic: "invoice.export.commands",
    key: event.tenantId + ":" + event.invoiceId,
    value: signOrProtectEnvelopeWithServiceIdentity(event),
    eventId: event.eventId,
  });
  // Only mark published per semantics after broker ACK.
  await outbox.markPublishedConditionally(row.id);
}
```

**Partition keys are not authorization**. `brokerClient` must be configured with service mTLS/SASL/credentials and least-privilege ACLs; `signOrProtectEnvelopeWithServiceIdentity` is an abstraction for protecting provenance, not simply “adding a producer ID field.”

If the relay publishes successfully but `markPublishedConditionally` fails, the next run may re-send. Consumers must be idempotent. Do not delete or mark as published **before** the broker confirms per contract.

### Service keys and operations

- Separate producer credentials per service, environment, and workload.
- TLS/mTLS or broker-supported mechanisms to authenticate peers and protect channels.
- Write ACLs only for required topics; do not grant broker-wide admin privileges.
- Manage secrets in a secret manager, rotate them, and do not log them.
- When a service account is compromised, revoke credentials, inspect published messages, and reconcile state.
- Monitor topic ACL drift, unknown producer principals, anomalous volume, and invalid event schemas.

The producer remains the **service**, even when the outbox row contains `initiatedBy=user-an`.

## 12. Consumer ingress: verify source before running handlers

Consumers typically receive data through an adapter:

```ts
async function onBrokerRecord(record: BrokerRecord) {
  const incoming = await verifiedMessageIngress.accept(record, {
    expectedTopic: "invoice.export.commands",
    expectedEventType: "invoice.export.requested",
    requiredSchemaVersion: 1,
    allowedPublishers: ["svc-invoice-relay"],
  });
  if (!incoming) {
    await quarantineInvalidRecord(record);
    return;
  }

  const decision = authorizeProducer({
    provenance: incoming.verifiedProvenance,
    claimedEvent: incoming.event,
  });
  if (decision.effect !== "PERMIT") {
    await recordDeniedMessageSafely(incoming, decision.reason);
    return;
  }

  await handleExportRequestedUseCase(incoming.event, {
    authenticatedProducer:
      incoming.verifiedProvenance.producer.principalId,
    receivedAtMs: Date.now(),
  });
}
```

**No default `verifiedMessageIngress` library is assumed here**; the implementation team must build or configure an adapter that **actually verifies** the source via a signed envelope, authenticated gateway, or specific broker trust policy. Simply constructing `verifiedProvenance` by copying from JSON invalidates the example.

### Schema validation is necessary but not sufficient

Validate:

- Event type/version for the handler; do not let unknown types execute automatically.
- IDs, tenant IDs, resources, and formats have valid shapes and length limits.
- Event size, field counts, nested structures, data types, and encoding.
- No ambiguous duplicate fields, prototype pollution, or unsafe deserialization.
- Timestamps, versions, and job IDs follow semantic contracts.
- Do not execute code described by the payload, and do not accept arbitrary callback URLs to avoid SSRF or exfiltration without separate controls.

Schema-valid JSON may still contain unauthorized `tenantId=B`, `invoiceId=I-99`. **Business authorization must follow.**

### An important note on consume permissions

A consumer having **read** permission on a topic is not automatically allowed to read all data and execute all side effects in the DB. Consumer services should use least-privilege database roles, tenant scoping, and action-specific PDPs. If a service holds broad DB superuser privileges for convenience, any forged or mis-scoped event becomes far more dangerous.

## 13. Consumer PEP: cross-checking the real job and use-time permissions

For `invoice.export.requested`, the consumer must bind the message to a **job legitimately created by the API**:

```text
event.jobId = J-17
event.tenantId = A
event.invoiceId = I-10
event.initiatedBy = An
event.resourceVersion = 8
         |
         v
DB export_jobs(J-17, A, I-10, initiatedBy=An, invoiceVersion=8)
         |
         v
DB invoices(I-10, tenant=A, current status/version/classification)
         |
         v
Policy: is action invoice.export still allowed?
         |
         v
Claim job by state/version; export data within scope
```

A job ID may be hard to guess, but **it is not a bearer permission**. If an event claims `initiatedBy=admin-B` while the actual job was created by An, Deny/quarantine it—do not update the DB initiator to match the event.

### 13.1. Decision function based on trusted data

```ts
type ExportJob = {
  id: string;
  tenantId: string;
  invoiceId: string;
  initiatedBy: string;
  invoiceVersion: number;
  status: "queued" | "processing" | "completed" |
          "denied" | "failed" | "cancelled";
  expiresAtMs: number;
  version: number;
};

type TrustedMembership = {
  principalId: string;
  tenantId: string;
  active: boolean;
  allowedProjectIds: readonly string[];
  permissions: readonly string[];
};

type WorkerDecision =
  | { effect: "PERMIT"; reason: "JOB_EXECUTION_ALLOWED" }
  | { effect: "DENY"; reason: string };

function authorizeExportJob(input: {
  event: ExportRequestedEnvelope;
  job: ExportJob | null;
  invoice: Invoice | null;
  initiatorMembership: TrustedMembership | null;
  nowMs: number;
}): WorkerDecision {
  const { event, job, invoice, initiatorMembership, nowMs } = input;

  if (!job || !invoice || !initiatorMembership ||
      !Number.isSafeInteger(nowMs) || nowMs <= 0) {
    return { effect: "DENY", reason: "TRUSTED_DATA_UNAVAILABLE" };
  }

  if (job.tenantId !== invoice.tenantId ||
      event.tenantId !== job.tenantId ||
      event.invoiceId !== job.invoiceId ||
      event.jobId !== job.id ||
      event.initiatedByPrincipalId !== job.initiatedBy ||
      event.resourceVersion !== job.invoiceVersion ||
      event.payload.format !== "pdf") {
    return { effect: "DENY", reason: "EVENT_JOB_RESOURCE_MISMATCH" };
  }

  if (initiatorMembership.principalId !== job.initiatedBy ||
      initiatorMembership.tenantId !== invoice.tenantId ||
      !initiatorMembership.active ||
      !initiatorMembership.allowedProjectIds.includes(invoice.projectId) ||
      !initiatorMembership.permissions.includes("invoice.export")) {
    return { effect: "DENY", reason: "INITIATOR_AUTHORITY_REVOKED" };
  }

  if (job.status !== "queued" || job.expiresAtMs <= nowMs ||
      invoice.status !== "approved" ||
      invoice.classification === "restricted" ||
      invoice.version !== job.invoiceVersion) {
    return { effect: "DENY", reason: "JOB_STATE_OR_RESOURCE_CHANGED" };
  }
  return { effect: "PERMIT", reason: "JOB_EXECUTION_ALLOWED" };
}
```

Here, **use-time authorization** is chosen: the initiator must still have export permission when the worker prepares to execute. Another system might design an independent **task-specific delegated grant** with explicit scope/expiry/revocation; if so, the policy must rely on that grant rather than implicitly retaining an old enqueue-time Permit.

**Distinguishing duplicate states:** a repeated event for a `completed` job is not necessarily an attack, but it must not execute the export a second time. The consumer must handle it idempotently: ACK/skip per contract, audit the duplicate, and avoid recording “authorization denied” as a user error if it is simply a legitimate redelivery.

### 13.2. Consumer handler inside a transaction

```ts
async function handleExportRequestedUseCase(
  event: ExportRequestedEnvelope,
  trusted: { authenticatedProducer: string; receivedAtMs: number },
) {
  if (trusted.authenticatedProducer !== "svc-invoice-relay") {
    return rejectAndAudit("PRODUCER_NOT_ALLOWED");
  }

  // Selector variables taken from the event must still be verified against the real DB.
  return db.transaction(async (tx) => {
    const job = await tx.exportJobs.findScopedForUpdate({
      tenantId: event.tenantId, jobId: event.jobId,
    });
    if (!job) return rejectAndAudit("JOB_NOT_FOUND");

    // Consumer must be idempotent when the broker redelivers events.
    if (job.status === "completed" || job.status === "processing") {
      return { result: "ALREADY_HANDLED" };
    }

    const invoice = await tx.invoices.findScopedForUpdate({
      tenantId: job.tenantId, id: job.invoiceId,
    });
    const initiatorMembership =
      await tx.memberships.findVerifiedForInvoiceExport({
        tenantId: job.tenantId,
        principalId: job.initiatedBy,
        invoiceId: job.invoiceId,
      });

    const decision = authorizeExportJob({
      event, job, invoice, initiatorMembership,
      nowMs: trusted.receivedAtMs,
    });
    if (decision.effect !== "PERMIT") {
      await tx.exportJobs.markDeniedIfQueued({
        tenantId: job.tenantId, jobId: job.id,
        expectedVersion: job.version,
        reasonCode: decision.reason,
      });
      await tx.audit.insertExportDenied({
        producerId: trusted.authenticatedProducer,
        eventId: event.eventId,
        jobId: job.id,
        tenantId: job.tenantId,
        reasonCode: decision.reason,
      });
      return { result: "DENIED" };
    }

    // Claim atomically; do not perform long rendering/file I/O
    // while keeping the transaction open.
    const updated = await tx.exportJobs.claimConditionally({
      tenantId: job.tenantId,
      jobId: job.id,
      expectedVersion: job.version,
      expectedStatus: "queued",
      expectedInvoiceVersion: invoice!.version,
    });
    if (updated !== 1) throw new Error("JOB_CONFLICT");

    await tx.audit.insertExportClaimed({
      producerId: trusted.authenticatedProducer,
      originalActorId: job.initiatedBy,
      tenantId: job.tenantId,
      invoiceId: job.invoiceId,
      jobId: job.id,
      eventId: event.eventId,
    });
    await tx.outbox.insertScopedRenderTask({
      tenantId: job.tenantId,
      jobId: job.id,
      invoiceId: job.invoiceId,
      invoiceVersion: invoice!.version,
      originalActorId: job.initiatedBy,
    });
    return { result: "CLAIMED" };
  });
}
```

This is **pseudocode**, not a complete error-handling design. `rejectAndAudit` should not write data outside a transaction in a way that could misreport commit results, and it must distinguish malformed/malicious events from already-completed jobs. On the Deny path, if `markDeniedIfQueued` returns 0 due to a conflict, handle retries/rollbacks properly rather than recording false outcomes.

**Next boundary:** the render worker receiving `insertScopedRenderTask` must still verify the task token/lease, job state, tenant, version, and use-time policy **before accessing sensitive files/data**, or use an approved snapshot protected per contract. Do not treat `processing` as a permanent Permit, because permissions can be revoked during rendering. For long-running exports, use checkpoints, scope-bound short-lived leases, and checks prior to issuing URLs/downloads instead of holding a database transaction open for minutes.

### What if the state is indeterminate?

When the membership store/DB/PDP fails, do not send files. Distinguish:

- **PERMISSION_DENIED:** sufficient information and policy denies; record appropriate job/status state.
- **TRANSIENT_UNAVAILABLE:** cannot verify yet; bounded retry, do not flag the user as violating policy.
- **MALFORMED/UNTRUSTED_EVENT:** isolate/quarantine or DLQ per policy; do not retry infinitely.
- **CONFLICT/DUPLICATE:** safely retry or skip per idempotency without repeating side effects.

No branch should turn a verification error into `allow=true`.

## 14. Events “that happened” and messages “to do”: different authorization points

For example, `invoice.approved` is published **after** `approve` commits. It is a **business event**; consumers can update read models or send notifications based on an event with valid provenance.

Conversely, `invoice.approve.requested` or `payment.execute.requested` requests a sensitive side effect. Do not perform approve/transfer funds based on an event claiming `actorRole=approver`. There must be:

- Authenticated actor/initiator at the source.
- Approve/execute permissions for the **specific invoice/payment**, tenant, amount, and state.
- Maker-checker, approval revision, and limits when required.
- A job/request record with properly scoped commit/authorization evidence.
- Idempotency so funds are not transferred twice due to at-least-once delivery.

A consumer processing `invoice.approved` must also distinguish between **trusting a fact emitted by an authoritative service** and **executing a new side effect that requires its own permissions**, such as granting admin roles or making payments. A valid source event does not automatically authorize every subsequent action.

### Events must not alter policies by name alone

If an attacker publishes `user.role.granted` directly, a role-sync consumer that trusts the payload could grant admin access. Consumers should only accept events from the **authoritative identity service**, cross-check grant records/versions and required policies, and never treat the string “granted” as proof of a grant.

## 15. Multi-tenant and object-level authorization during publish/consume

A producer dedicated to tenant A can use tenant-specific credentials; or a multi-tenant service has a shared identity and scope is verified at the API. Regardless of model, **tenant checks against the real resource** are mandatory.

| Case | Safe decision |
| --- | --- |
| Event A/I-10 matches job A/I-10 | May proceed to PDP |
| Event A/I-10 but DB job belongs to B | DENY/quarantine |
| Event A/I-10 but real invoice is in B | Must not export invoice B |
| Event A/I-10, actor has left A | DENY under the example's use-time policy |
| Event A/I-10, worker service has system-wide DB access | Must still scope queries and actions |
| Producer A publishes to topic B | Broker/topic ACL or ingress policy DENY |
| Tenants A/B share invoice ID I-10 | Must use `(tenant_id, invoice_id)` |
| Event of A contains `callbackUrl` to unknown domain | Do not call URL without allowlist/SSRF policy |
| Event A forwarded to B via bridge | Revalidate provenance, scope, bridge identity, and sharing policy |
| Cross-tenant sharing is a valid feature | Requires separate sharing contract, consent, classification, and audit |

### Topic-per-tenant or shared topic?

- **Topic-per-tenant:** can support infrastructure isolation and per-tenant ACLs, but increases topic count, configuration, and operational overhead. Still requires checking `tenantId` in events and the DB.
- **Shared topic:** easier to operate, requires very strict consumer tenant isolation; broker ACLs usually do not know which object is inside a payload.
- **Partition key by tenant:** helps distribution/relative ordering, **does not** provide authorization.
- **Consumer group:** controls subscription/offset, **does not** decide which user may view which invoice.

No topic layout choice replaces object-level/tenant-level checks in the use case.

## 16. Replay, duplicates, ordering, and idempotency

Messaging systems usually provide **at-least-once delivery**, and messages can be redelivered on consumer crash, timeout, or operator DLQ replay. Do not apply a flawed policy that “every eventId seen a second time is an attacker”; also do not execute side effects twice.

### Idempotency is a business control, not just replay protection

For example:

```text
E-501: invoice.export.requested, job J-17
Attempt 1: worker claims J-17 -> completed, file created
Attempt 2: broker redelivers E-501
=> return ALREADY_HANDLED, do not create file a second time
```

You can use:

- Unique `(consumerName, eventId)` in the same transaction as the DB side effect.
- `jobId` invariant and `queued → processing → completed/denied` state machine.
- Downstream idempotency keys (email, storage, payment) keyed by **business operation**, not only broker event ID.
- Conditional updates by tenant/job/version, not updating by ID alone.
- Replay operators with dedicated scope, action, and audit.

**Important:** a consumer may receive two events with different IDs for **the same job**; unique eventId alone is not enough. Conversely, one event may trigger multiple consumers; idempotency must be scoped by **consumer/side effect**.

### Ordering and stale events

```text
E-100: user An is granted report.export
E-101: An's permission is revoked
E-100 arrives at consumer after E-101
```

Never use arrival order as proof of current permissions. Brokers may only guarantee ordering **within a specific partition/key**, not across topics/consumers. When processing permission snapshots, use version/authorization epochs, sequences, or current source-of-truth checks.

If an event carries `resourceVersion=8` while the DB is already at version 9, policy must decide to Deny, reconcile, or reprocess from a trusted snapshot; do not overwrite the newer version.

### Signatures and replay

An event with a valid signature can still be **replayed**. Idempotency/nonces/sequences/expiry are needed according to event semantics. For durable events that are stored and legitimately replayed, signature expiry must be designed differently from immediate sensitive commands; do not impose a short TTL that breaks legitimate business replays and leads teams to disable verification in an emergency.

## 17. Revoking producers, source permissions, and handling backlog

There are **two distinct kinds of revocation**:

1. **Producer revocation:** service `svc-invoice-relay` has its credentials or topic write ACL revoked. From the effective time onward, the broker/ingress must reject publishes from that identity.
2. **Business authorization revocation:** user An loses `invoice.export` or the grant on I-10. Workers must stop relying on the old permission if policy requires use-time checks.

Revoking a producer credential does not necessarily invalidate every event **legitimately published in the past**. A backlog-handling policy is needed for valid source events prior to revocation, suspected forged events in a compromise window, and jobs with current permissions.

Conversely, if a producer service is compromised, you may need to:

- Stop the producer credential and writer ACL.
- Quarantine events within the suspected window so consumers do not auto-replay them.
- Reconcile each event against canonical outbox/DB and audit records.
- Rotate keys, update the trust registry and policy version.
- Review already-executed consequences and remediate per procedure.

### Caching and permissions after revocation

A worker caching `actorCanExport(An,I-10)=true` from enqueue time must not retain it indefinitely. Use TTLs, invalidation, epochs, rechecks, or contract-bounded task capabilities. When the auth service fails, **never fall back** to the event claim `authorized=true`.

## 18. DLQ, retries, and bridges must not break provenance

**Dead Letter Queues (DLQs)** help handle failed messages, but if a system lets operators edit payloads and replay them under a privileged identity, it becomes a bypass path.

| Flow | Risk | Control |
| --- | --- | --- |
| Automatic retry | Repeated side effects | Job state/idempotency |
| DLQ replay | Replay operator modifies tenant/resource/initiator | Signature/provenance and scope review |
| Event bridge A → B | Producer metadata lost/overwritten | Trust contract and re-verification |
| Stream processor creating new event | Impersonating original publisher | Preserve current producer + causation/origin |
| Migration/backfill | Emitting historical events as live commands | Dedicated backfill policy, dry-run, quotas |
| Schema transformation | Dropping tenant/resourceVersion | Reject missing critical fields |
| Test publisher using production topic | Test messages causing real side effects | Environment isolation and topic ACLs |
| Operator replaying entire DLQ | Mass repeated payments/exports/emails | Quorum/approval, scope, audit, idempotency |

If replaying from a DLQ with a **new event**, decide whether it represents **the same business operation** or a new request requiring its own authorization; do not reset `jobId` or `eventId` to bypass dedup.

## 19. Auditing producers and consumers: separate decision from outcome

An audit record when the API creates a job:

```json
{
  "eventType": "EXPORT_REQUEST_COMMITTED",
  "actorPrincipalId": "user-an",
  "tenantId": "tenant-A",
  "invoiceId": "I-10",
  "jobId": "J-17",
  "eventId": "evt-501",
  "action": "invoice.export.request",
  "policyDecision": "PERMIT",
  "businessOutcome": "JOB_QUEUED",
  "requestId": "req-907"
}
```

A record when the relay publishes:

```json
{
  "eventType": "MESSAGE_PUBLISHED",
  "producerPrincipalId": "svc-invoice-relay",
  "sourceService": "invoice-api",
  "topic": "invoice.export.commands",
  "messageEventId": "evt-501",
  "tenantId": "tenant-A",
  "publishOutcome": "BROKER_ACK",
  "policyVersion": "producer-acl-v3"
}
```

A record when the consumer processes:

```json
{
  "eventType": "MESSAGE_CONSUMPTION_DECIDED",
  "consumerPrincipalId": "svc-export-worker",
  "verifiedProducerPrincipalId": "svc-invoice-relay",
  "originalActorPrincipalId": "user-an",
  "tenantId": "tenant-A",
  "invoiceId": "I-10",
  "jobId": "J-17",
  "messageEventId": "evt-501",
  "decision": "DENY",
  "reasonCode": "INITIATOR_AUTHORITY_REVOKED",
  "businessOutcome": "NO_EXPORT",
  "policyVersion": "export-job-v4"
}
```

**Do not record a verified producer** simply by copying the payload's `producerPrincipalId` field. `verifiedProducerPrincipalId` must come from actual ingress/verification evidence; if no evidence exists, record **UNVERIFIED** and deny per policy.

### What audits must prove

- How the broker/ingress **authenticated the publishing principal** and in which environment.
- Which policy version permitted the producer for that topic/event type.
- Who the original initiator, emitter service, and relay were; which data was merely claimed.
- Event ID, job ID, correlation/causation IDs, and verified tenant/resource.
- Which action the consumer executed, on which resource/version.
- Decision (Permit/Deny/Indeterminate) **distinct from** business outcome (queued/claimed/committed/failed).
- How retries, duplicates, DLQ/replays, or quarantined events were handled.
- When a user/producer was revoked, which consistent contract governed message handling.

Do not log access tokens, producer secrets, signing key material, cookies, full invoices, bank account data, or sensitive payloads just for debugging. Audit logs also require tenant- and role-scoped read permissions; event metadata can be sensitive even without the body.

## 20. Common vulnerabilities

| Flaw | Impact | Prevention |
| --- | --- | --- |
| Using self-asserted `message.producerId` | Attacker impersonates a service | Verified producer from channel/envelope |
| Trusting broker record header as authenticated principal | Header spoofing | Trusted ingress/signature/ACL trust contract |
| Authenticated broker means trusting any event payload | Service compromise/mis-scoped action | Schema + tenant/object/business PDP |
| All services share one broker credential | Cannot trace source and hard to revoke | Per-service credentials, least privilege |
| Producer has wildcard write across broker | Forged events on sensitive topics | Narrow topic ACLs and event-type ingress policy |
| User role mapped directly to topic write | User bypasses HTTP API | Publish only through server use cases |
| Client sends `initiatedBy=admin` | Forged business actor | Actor from authenticated principal and outbox |
| Service relay uses long-lived user bearer token | Credential leak/stale audience | Dedicated producer identity |
| Checking only `tenantId` in payload | Cross-tenant resource leak | Canonical job/resource DB + scoped query |
| Topic-per-tenant treated as sufficient authz | Producer can still write wrong payload | Tenant binding at consumer |
| Payload event type selects arbitrary handler | Side effects outside role | Event registry/allowlist |
| `invoice.approved` published before commit | Consumer trusts fact that never happened | Transactional outbox |
| Event contains `authorized=true` | Worker skips PDP | Use-time policy/job evidence |
| Consumer uses superuser DB across all tenants | Confused deputy | Least privilege + service PEP |
| Retry creates two payments/files/emails | Duplicate side effects | Job-state + idempotency |
| Deduping only eventId, forgetting jobId | Two different event IDs perform same task | Business-operation uniqueness |
| Replaying old event overwrites newer state | Stale authorization/TOCTOU | Version/epoch/state checks |
| User ACL revoked but worker caches Permit | Old permission stays effective | Recheck/fence/lease TTL |
| Outbox consumer trusts arbitrary jobId | Job substitution | Bind event/tenant/job/initiator/resource |
| DLQ replay bypasses policy | Operator injects elevated command | Authz replay actor, provenance, audit |
| Bridge replaces producer with original identity | False history, can create false trust | Record current producer and origin separately |
| Auditing only original actor, forgetting producer | Unknown which service published | Multi-principal audit |
| Allowing execution on broker/DB/PDP timeout | Fail-open | Do not execute side effects without proof |
| Signature covers payload only, not tenant/action | Security claims swapped | Integrity over entire authz-critical envelope |
| Treating signed event as human approval | Confusing service attestation with human approval | Separate approval evidence/SoD |
| Message contains raw JWT/PIN/secret | Credential leak in queue/logs/DLQ | References, scoped task grants, data minimization |

## 21. Testing Message producer identity

Fixture:

```text
Tenant A:
  An: active member P-10, has invoice.export I-10
  Binh: active viewer P-10, NO invoice.export
  Mai: former exporter, permission revoked
  I-10: tenant A/P-10, approved, internal, version 8
  I-20: tenant A/P-20, approved, internal, version 6
Tenant B:
  Ha: admin tenant B
  I-10: tenant B/P-30, approved (display ID collides with A)

Broker:
  svc-invoice-relay: write invoice.export.commands
  svc-notifier: write notification.jobs, no write invoice.export.commands
  svc-export-worker: read invoice.export.commands, no write invoice events

Job J-17:
  tenant=A, invoice=I-10, initiatedBy=An, version=8,
  status=queued, not expired

Event E-501:
  producer claim=svc-invoice-relay, tenant=A,
  invoice=I-10, job=J-17, initiatedBy=An, version=8
```

| # | Scenario | Expected |
| --- | --- | --- |
| 1 | Authenticated relay producer, valid topic/type, matching job | Passes producer policy, proceeds to business PDP |
| 2 | Anonymous producer publishes to protected topic | Broker/ingress DENY |
| 3 | `svc-notifier` publishes invoice export command | DENY even if payload claims relay |
| 4 | Self-sent header `X-Producer=svc-invoice-relay` | Does not prove producer |
| 5 | Envelope claims different producer than verified principal | DENY/quarantine |
| 6 | Staging producer publishes to production topic | DENY by environment |
| 7 | Valid producer sends disallowed event type | DENY |
| 8 | Valid producer sends invoice belonging to tenant B against job A | DENY |
| 9 | Colliding IDs I-10/A and I-10/B | Looks up only matching tenant, does not export B |
| 10 | Event claims `initiatedBy=admin-B` on An's job | DENY |
| 11 | Event specifies non-existent `jobId=J-99` | Reject, do not create new job |
| 12 | Event contains `authorized=true` | Ignored; still uses PDP |
| 13 | User Binh without export tries API to create job | DENY, no outbox success |
| 14 | User An modifies `producerServiceId` in body | Reject field, no privilege escalation |
| 15 | User An sets `tenantId=B` in body | Does not record event B |
| 16 | User An allowed to export I-10/A | Creates job+outbox in same transaction |
| 17 | Forced outbox insert failure | Rolls back job and audit commit |
| 18 | DB commits, relay temporarily disconnected from broker | Retries from outbox, no lost intent |
| 19 | Relay publishes, markPublished fails | May resend; consumer is idempotent |
| 20 | Two different event IDs for J-17 | Job processed at most once by business key |
| 21 | Redelivery of E-501 after completed | ACK/skip, no second file created |
| 22 | E-501 while J-17 is processing | Do not restart job |
| 23 | Mai loses export permission before worker runs | DENY per use-time policy |
| 24 | Initiator becomes inactive/leaves tenant A | DENY |
| 25 | Invoice moves from P-10 to P-20 | Do not use old scope |
| 26 | Invoice version changes from 8 to 9 after enqueue | Do not export v9 using v8 approval |
| 27 | Invoice cancelled/deleted | DENY/do not release file |
| 28 | Invoice classification changes to restricted | DENY per sample policy |
| 29 | Job expired | Do not use old event to export |
| 30 | Event missing `initiatedBy` | Reject schema, do not default to admin |
| 31 | Event missing tenantId | Reject/do not fall back to default tenant |
| 32 | JSON has abnormal fields or oversized payload | Validate/reject without crashing |
| 33 | Invalid producer signature | Do not accept provenance |
| 34 | Signature from key not in trusted registry | Reject, do not load arbitrary keys |
| 35 | Valid signature but event points to different job | Business PDP DENY |
| 36 | User's JWT inside message expired | Do not rely on raw JWT as policy evidence |
| 37 | Producer credential revoked | Stop accepting publishes after effective time |
| 38 | Event published before producer revocation still in backlog | Handle per trust policy, do not assume all invalid |
| 39 | Producer compromised within suspect window | Quarantine/reconcile with DB |
| 40 | Broker lacks per-record producer principal metadata | Do not treat self-declared header as verified |
| 41 | Cross-tenant bridge loses tenant binding | DENY unless re-verified |
| 42 | DLQ operator edits `invoiceId` and replays | Must not bypass source integrity and job checks |
| 43 | Replay of already-completed payment command | Do not execute twice |
| 44 | Old event arrives after newer revocation event | Version/epoch prevents using old permission |
| 45 | Worker has DB superuser and event has wrong tenant | Service PDP/scoped query still DENYs |
| 46 | Worker fails to verify parent/project resource | Negative test catches BOLA |
| 47 | Valid event but type is `user.role.granted` from wrong publisher | DENY; authoritative source only |
| 48 | Consumer lacks topic read permission | Broker denies reading |
| 49 | Event from real service without matching outbox | Do not default to Permit |
| 50 | Trusted ingress timeout | Fail closed, do not process data |
| 51 | Membership service timeout | Do not assume actor active |
| 52 | PDP returns INDETERMINATE | Do not create export |
| 53 | Output file stored under another tenant's key | Storage scope check prevents leak |
| 54 | Signed URL issued after revocation | Re-check permission/lease before issuing |
| 55 | Audit logs only service, missing original actor | Test detects missing provenance |
| 56 | Audit logs only original actor, missing producer | Test detects missing technical source |
| 57 | Consumer records `COMPLETED` when render fails | Audit/business outcome must match reality |
| 58 | Wildcard added to topic writer ACL | Config test detects permission expansion |
| 59 | Staging test publisher uses production broker | Environment policy DENY |
| 60 | Worker processes direct message from public client | Broker/ingress/trust boundary must block |

### Integration test pseudocode

```ts
test("do not trust client-supplied producer ID", async () => {
  const message = fakeRecord({
    topic: "invoice.export.commands",
    headers: { "x-producer": "svc-invoice-relay" },
    body: validLookingExportEvent("J-17"),
    // Actual source has no authenticated producer.
    verifiedPeer: null,
  });

  const result = await exportConsumer.consume(message);

  expect(result).not.toBe("EXPORT_COMPLETED");
  expect(await exports.fileExists("A", "J-17")).toBe(false);
});

test("valid event source does not allow exporting wrong-tenant invoice",
  async () => {
    const event = signedByAuthorizedRelay({
      eventId: "E-evil", tenantId: "B",
      invoiceId: "I-10", jobId: "J-17",
      initiatedByPrincipalId: "user-an",
    });
    const result = await exportConsumer.consume(event);

    expect(result).not.toBe("EXPORT_COMPLETED");
    expect(await exports.fileExists("B", "J-17")).toBe(false);
  }
);

test("producer permission does not replace business authorization",
  async () => {
    await revokeExportPermission("user-an", "A", "I-10");
    const event = signedByAuthorizedRelay(
      validLookingExportEvent("J-17"),
    );

    await exportConsumer.consume(event);

    expect(await exports.fileExists("A", "J-17")).toBe(false);
    expect(await jobs.status("A", "J-17")).not.toBe("completed");
  }
);

test("at-least-once delivery does not create file twice", async () => {
  const event = signedByAuthorizedRelay(
    validLookingExportEvent("J-17"),
  );

  await exportConsumer.consume(event);
  await exportConsumer.consume(event);

  expect(await exports.successCount("A", "J-17")).toBe(1);
});

test("DENIED API request does not create job or outbox event", async () => {
  const res = await api.post("/tenants/A/invoices/I-10/export")
    .asUser("user-binh")
    .withBody({ format: "pdf" });

  expect(res.status).not.toBe(202);
  expect(await jobs.countNewFor("user-binh", "I-10")).toBe(0);
  expect(await outbox.countNew("invoice.export.requested", "I-10"))
    .toBe(0);
});

test("relay failure between ACK and mark published remains safe",
  async () => {
    await outboxRelay.publishThenSimulateCrash("E-501");
    await outboxRelay.retry("E-501");

    expect(await exports.successCount("A", "J-17"))
      .toBeLessThanOrEqual(1);
  }
);
```

This is **test pseudocode**: `signedByAuthorizedRelay` must simulate/execute real verification rather than just setting `verified=true`; testing broker ACLs, identities, and network boundaries requires an integration environment with properly configured brokers. Unit testing a standalone PDP function will not catch misconfigured ACLs or header spoofing on the real path.

## 22. Exercise: multi-tenant company with admin role grant events

System:

```text
Web -> Identity API -> Auth DB + outbox
                     -> Identity Relay -> Broker
Broker -> Role Projection Worker
       -> Audit Worker
```

Policy:

- `user.role.grant_admin` requires a security admin scoped to the right tenant and **maker-checker** when granting sensitive roles.
- Only `identity-api`, after committing a valid grant, may emit `user.admin_role.granted`.
- The relay publishes using service identity `svc-identity-relay`; it does not carry the requester's token.
- The role projection consumer must cross-check the grant record, target user, tenant, role, and version.
- An admin in tenant A must not grant roles in B, even by sending forged events.
- The broker/consumer must handle redelivery, replay/DLQ, and auditing.

Fixture:

| Entity | Status |
| --- | --- |
| An | Security admin tenant A |
| Binh | Proposer of admin grant for Mai/A |
| Chi | Independent checker in A |
| Mai | Recipient of admin role in A |
| Dung | Security admin in tenant B |
| Grant G-10 | Mai/A granted role per proposal approved by Chi |
| Event E-10 | `user.admin_role.granted`, tenant A, grant G-10, publisher relay A |
| Event E-20 | Claims admin grant for Dung/B, no valid DB grant |
| `svc-identity-relay` | Valid topic writer |
| `svc-notifier` | No permission to publish role grant events |

**Analysis:**

| Scenario | Suggested outcome |
| --- | --- |
| E-10 from attested publisher, DB grant G-10 matches revision | May update projection if contract allows |
| E-10 replayed after projection already updated | Idempotent skip |
| E-10 claims issuer An but event published by notifier | Reject producer or query source; do not trust issuer field |
| E-20 has no grant record, even with valid relay signature | Do not grant admin from payload |
| An/A sends message claiming `tenantId=B` | Cross-tenant deny per authority source |
| User Binh directly sends `user.admin_role.granted` to broker | Broker/ingress DENY |
| Grant G-10 revoked after E-10 but E-10 arrives late | Version/epoch must not restore revoked permission |
| E-10 replayed from DLQ by another service | Must verify replay actor and provenance/causation |
| Relay credential compromised | Revoke, quarantine suspect events, and reconcile DB |
| Consumer lacks permission to read sensitive fields of Mai | Projection/field policy uses only authorized data |

### Question 1: Is an event published by the identity relay proof of Mai's consent?

**No.** The relay can prove it is the technical producer; Mai's consent or a checker's approval is **separate business evidence**. A service signature does not replace human signatures or decisions required by policy.

### Question 2: Why can't the role worker process events with DB superuser and skip the PDP?

Because any forged, duplicate, tampered, or cross-tenant event could become a **real privilege change**. Consumers must verify the **canonical grant**, actor/approval/scope/revision, and current state before updating projections. A service account is only an execution mechanism, not a license to self-grant roles.

### Design practice

Design the `admin_role_grants`, `outbox_events`, and `processed_events` tables with tenant, resource, revision, issuer, maker/checker, producer/relay, and outcome fields. Then answer:

1. Which identities come from API authentication, and which come from the broker?
2. When does `issuedBy` differ from `producerServiceId`?
3. How do you ensure a Denied grant never produces a “role granted” event?
4. How do you check for a duplicate event ID when the grant has already been revoked?
5. If the producer signature is valid but no DB grant exists, what does the consumer do?
6. If tenants A and B share the same `userId`, which namespace/composite key is used?
7. If the relay publishes successfully and then crashes, how do you guarantee the role is not granted twice?
8. Which events require auditing, and what do they prove?
9. If using only topic ACLs without per-event publisher proof, what is the trust assumption?
10. How do you test a message carrying header `producer=trusted` sent from an unauthorized service?

A solid design must **bind verified source identity, event type, tenant/object, committed authority source, and current state**, rather than merely checking `producer` or `authorized` fields in JSON.

## 23. Checklist for producers and consumers

- [ ] Each publisher uses a dedicated service identity, protects credentials, and rotates periodically.
- [ ] Broker/ingress enforces authentication and **least-privilege topic/queue write ACLs**.
- [ ] Consumers know clearly whether they have **per-event attested producer provenance**.
- [ ] Header/body `producerId` is trusted only after binding to a verified publisher or trusted ingress.
- [ ] Event types/schemas/versions have a registry and allowlist; unknown types do not execute arbitrary handlers.
- [ ] Original initiator comes from request authentication, not client payloads.
- [ ] Business actions are authorized at the API before creating events/jobs.
- [ ] Outbox and business state changes commit in the same transaction when required.
- [ ] Relay publishes after commit and handles ACKs/retries safely.
- [ ] Consumers distinguish factual events from commands requesting side effects.
- [ ] Consumers cross-check real jobs/grants/invoices by **tenant and resource ID**.
- [ ] Source/user permissions are checked per an explicit grant-time or use-time contract.
- [ ] ACLs, RBAC, ABAC, classification, maker-checker, and object/field policies are not bypassed.
- [ ] Workers do not treat queue payloads or broad service accounts as Permits.
- [ ] Consumers are idempotent by **both eventId and business operation/jobId**.
- [ ] Replays, out-of-order delivery, resource versions, and revocations are handled via state/version/epoch.
- [ ] DLQ/replay/bridges have dedicated operator authz, provenance, and audit.
- [ ] Downstream files/exports/payments/emails are not duplicated or over-privileged.
- [ ] Broker/IAM/PDP/DB errors never become Allow; retries are bounded and error-classified.
- [ ] Audits record technical producer, original actor, consumer, tenant/object, and outcome.
- [ ] Negative/integration tests exist for producer spoofing, cross-tenant, wrong job, stale permissions, and duplicates.

## Key takeaways

**Message producer identity** answers **which service or principal actually published a message**; it is not synonymous with the **business initiating user** and does not automatically grant permissions to consumers. Producers must be authenticated at the broker/ingress, constrained by least-privilege topic/event-type rules, and provenance trusted only when bound to an attested channel or envelope; **`producer` headers and `authorized=true` payloads are not proof**. For every message with side effects, the server must verify **subject–action–resource–context**, tenant, object, grant/job, state, and the appropriate authorization point in time, protecting the flow from API transaction/outbox through the consumer PEP. Design **idempotency, version/epoch, revocation, DLQ, and audit** for the realities of duplicate delivery and asynchronous execution. When source or execution authority cannot be verified, the system must **deny by default / fail closed**, ensuring a forged or stale event never becomes an unauthorized operation.
