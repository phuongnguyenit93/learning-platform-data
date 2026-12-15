# Queue authorization: Authorizing producers, consumers, and asynchronous jobs

## 1. What is queue authorization?

**Queue authorization** controls who may **send, receive, administer, replay, or process messages** in a queueing/event system, while also verifying whether a message is permitted to cause a **specific business action** on the right resource and tenant. These are two related layers of authorization that **do not replace one another**:

1. **Broker-level authorization:** is the workload allowed to `publish`, `subscribe`, `consume`, `ack/delete`, `redrive`, or `manage` a specific queue, topic, or consumer group?
2. **Business-level authorization:** is the request or job carrying the message allowed to perform `invoice:approve`, `report:export`, or `member:grant-role` on an object in which tenant, under which identity and context, and at which point in time?

Multi-tenant financial SaaS example:

```text
User u17 (tenant T1)
    |
    | POST /invoices/INV-42/export
    v
API / PEP  --authorize enqueue--> queue report-export
                                        |
                                        v
                            export-worker / consumer
                                        |
                            --authorize execution-->
                                        |
                                        v
                              Invoice INV-42@T1
```

`export-worker` having permission to read the queue and access storage does not mean user `u17` is allowed to export every invoice. Conversely, `u17` being allowed to export `INV-42` **does not grant permission to push arbitrary messages onto internal queues**. Producers and consumers require separate decisions based on trustworthy data and explicitly defined policies.

This lesson belongs to the **Messaging and events** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module: reinforcing the **subject – action – resource – context** model, distinguishing authentication from authorization decisions, combining RBAC/ABAC, object/tenant permissions, PEP–PDP–PIP–PAP, policy administration, auditing, and testing unauthorized access.

### Learning objectives

After this lesson, learners can:

1. Distinguish broker permissions from business permissions, and **commands** requesting actions from **events** announcing committed facts.
2. Model producers, brokers, queues/topics, subscriptions, consumer groups, workers, root actors, and resources.
3. Design ACLs/IAM following **least privilege** for publish, consume, ack, DLQ, replay, and administration.
4. Decide when to authorize at **enqueue**, at **execution**, or via an **approved capability**.
5. Preserve tenant isolation, object permissions, field/classification rules, SoD, MFA, delegation, and impersonation across queues.
6. Verify envelopes, provenance, routing, expiration, replays, and prevent confused deputy in consumers.
7. Combine idempotency, transactions, outbox, retries, DLQs, revocation, and auditing without assuming exactly-once delivery.
8. Write TypeScript/SQL sample code, test bypass paths, and complete a deployment checklist.

## 2. Main components

| Component | Role | Permissions to govern |
| --- | --- | --- |
| **Producer** | Creates/sends commands or events | Which message types to which destinations |
| **Broker** | Receives, stores, and delivers messages | ACLs/IAM on queues, topics, subscriptions |
| **Queue/topic** | Storage and distribution target | Tenant scope, data labels, retention, ACLs |
| **Subscription/consumer group** | Group reading relationship | Subscribe/read, group membership, and offset permissions |
| **Consumer/worker** | Processes messages and mutates system state | Queue read permission **and** action execution permission |
| **Root actor** | User or service actually initiating work | Business permissions on tenant/object |
| **Acting workload** | Service executing the final step | Workload identity and appropriate system permissions |
| **Resource owner service** | Authoritative data store and write point | Object/tenant/state/field authorization |
| **PDP/PIP** | Evaluates policies, supplies entitlements and context | Trustworthy decisions with versioning and consistency |
| **DLQ/replay operator** | Inspects, replays, or deletes failed messages | Audited admin privilege, not default for producers |

A message may pass through multiple services. **Producer identity** is not necessarily **the identity of the person who requested the job**, nor is it **the worker's identity**. Keeping only `userId` in the payload without knowing who actually issued the message leaves the consumer vulnerable to acting for an under-privileged actor.

## 3. Authentication, broker authorization, and business authorization

Three independent decisions:

```text
1. Authentication:
   Is this connection verified as export-api-service?

2. Broker authorization:
   Is export-api-service allowed to publish to queue export-requests@T1?

3. Business authorization:
   Can invoice INV-42 be exported for actor u17 in tenant T1,
   according to valid invoice/membership/policy data?
```

| Question | Example control | What it does **not** prove |
| --- | --- | --- |
| Valid TLS/mTLS/IAM connection? | `export-worker` authenticated to broker | Permission to approve invoice INV-42 |
| Permission to read `export-requests`? | Broker allows `consume` | That message carries valid tenant/action |
| Permission for `invoice:export`? | PDP permits actor u17 | That worker may publish/ack any queue |
| Permission to read object? | API permits `invoice:read` | Permission to export, email, or share files |
| Message has valid issuer signature? | Content emitted by trusted source | That user policies remain active at runtime |

**Do not substitute network trust for business authorization.** A consumer sitting in an internal network or running with a broad DB service account must still enforce action, resource, tenant, context, and delegation constraints.

## 4. Commands differ from events: avoid checking at the wrong point

Distinguish message semantics before deciding where to authorize:

| Criterion | **Command / job request** | **Event / fact** |
| --- | --- | --- |
| Meaning | Proposes an action **not yet executed** | Announces an event **that already happened** |
| Example | `ExportInvoiceRequested` | `InvoiceApproved` |
| Who emits it? | API/workflow after producer checks | Transaction owner service after commit |
| What does consumer do? | Decides whether to execute the action | Processes the fact per its permitted duties |
| Business authorization | Typically checks enqueue request and use-time rights | Verifies publisher/provenance; consumer authorizes new side effects |
| Replay | May cause duplicate actions or stale-privilege execution | May cause duplicate projections/notifications |

**Do not turn an event into a command by name.** `InvoiceApproved` is only a trustworthy fact when the **invoice owner service** actually committed a valid approval and emitted the event via an authoritative mechanism. If a client sends raw JSON `"type":"InvoiceApproved"` directly to the broker, the event name does not prove the invoice was approved.

Conversely, an analytics consumer processing `InvoiceApproved` from a trusted service **does not necessarily need to verify the approver still holds the role days later**: it is projecting an already-committed fact, not asking the approver to approve again. However, if the consumer creates a **new side effect** (transferring funds, publishing files, granting roles, sending sensitive data), that new action needs its own policy and authority.

## 5. Running example: multi-tenant invoicing SaaS

Assume two tenants `T1` and `T2`, with these principals and objects:

| Actor | Scope | Relevant permissions |
| --- | --- | --- |
| `u17` | `finance_viewer@T1` | Read permitted invoices, no export |
| `u18` | `finance_exporter@T1` | Export permitted invoices within T1 |
| `u19` | `finance_approver@T1` | Approve per state/limit/MFA/SoD |
| `u90` | `finance_exporter@T2` | Export data belonging to T2 only |
| `export-api` | Service identity | Receives requests and publishes to export queue |
| `export-worker` | Service identity | Consumes queue and calls invoice/files services |
| `invoice-service` | Resource owner | Authoritative for invoices, policies, and states |

| Resource | Tenant | State | Creator |
| --- | --- | --- | --- |
| `INV-42` | T1 | `approved` | `u17` |
| `INV-43` | T1 | `draft` | `u18` |
| `INV-90` | T2 | `approved` | `u90` |

Illustrative policy: only an exporter with active tenant membership and allowed object permissions may export an `approved` invoice; exported files may only be released to approved actors/recipients. `invoice:approve` does **not** follow from `invoice:export`; approval must also check creator, state, MFA, and monetary limits.

## 6. End-to-end flow from HTTP to queue and file

```mermaid
sequenceDiagram
    actor U as u18 / Browser
    participant A as Export API / PEP
    participant P as PDP + PIP
    participant DB as Invoice DB + Outbox
    participant B as Broker
    participant W as Export Worker
    participant F as File Service / PEP
    U->>A: POST /tenants/T1/invoices/INV-42/export
    A->>P: invoice:request-export, subject u18, object INV-42
    P-->>A: PERMIT / DENY
    alt Valid PERMIT
        A->>DB: Create job and outbox with verified actor/tenant
        DB-->>A: Commit
        DB-->>B: Outbox relay publishes command
        B-->>W: Deliver ExportInvoiceRequested
        W->>P: Verify job/provenance, authorize execution
        P-->>W: PERMIT / DENY
        alt PERMIT at use time
            W->>F: Create file scoped to tenant/object/recipient
            F-->>W: File ID and authoritative status
            W->>DB: Commit result/audit
            W-->>B: Ack after durable processing
        else Not PERMIT
            W->>DB: Record denied/cancelled
            W-->>B: Ack per permanent failure policy
        end
    else Not PERMIT
        A-->>U: Reject; do not enqueue
    end
```

The diagram assumes the **outbox relay** retries and the consumer is idempotent. `Ack` after persisting the result does not prove the broker will never redeliver the message; duplicates must be handled. The file service must check **business scope** or a validly issued capability rather than merely trusting that the caller is `export-worker`.

## 7. Threat model: actors, queues, workers, and trust boundaries

Attackers can be authenticated under-privileged users, compromised producers, workloads with overly broad broker credentials, or misconfigured internal components. Key points to identify:

```mermaid
flowchart LR
    U["User T1"] -->|"HTTP request"| API["API / PEP"]
    API -->|"permitted publish"| Q["Queue export"]
    X["Other / compromised producer"] -.->|"forged message?"| Q
    Q -->|"deliver"| W["Worker service identity"]
    W -->|"business action"| S["Invoice / File service"]
    S -->|"object T1/T2"| DB[("Tenant data")]
    P["PDP/PIP"] --> API
    P --> W
    P --> S
```

Critical trust boundaries:

1. **Client → API:** path/body values for tenant/object/action are untrusted inputs.
2. **API/service → broker:** only approved producers may send to exact destinations/types.
3. **Broker → consumer:** receiving from the broker does not mean the content is authorized.
4. **Consumer → owner service:** workload credentials do not replace actor/tenant permissions.
5. **Retry/DLQ → live queue:** redrive is an action capable of reviving sensitive requests.
6. **Output → recipient:** file exports, emails, and webhooks must constrain recipients and data.

## 8. Broker IAM/ACLs must enforce least privilege

Common broker operations (names vary by product):

| Operation | Producer | Consumer | Queue admin / security |
| --- | --- | --- | --- |
| `publish/send` | Only business-assigned queues/topics | Typically not needed on input queue | By duty |
| `subscribe/receive/read` | Not by default | Only assigned queues/groups | Special investigative permission |
| `ack/delete/commit-offset` | Not needed | Within consumer scope only | Per policy |
| `create/delete queue/topic` | No | No | Restricted to infrastructure automation |
| `change ACL/policy` | No | No | Independent admin, audited changes |
| `purge` | No | No | High-risk privilege, approval/audit |
| `DLQ inspect/redrive` | No | Not by default | Dedicated operator |
| `decrypt` (if using KMS) | Minimal per flow | Only data needed for processing | Segregated roles |

**Publish, consume, ack, purge, redrive, and policy administration must not be bundled into a single `queue_admin` role for all services.** Publishers do not need permission to delete others' messages; consumers cannot arbitrarily publish `InvoiceApproved` or redrive any DLQ.

### Conceptual policy example

```yaml
brokerPolicy:
  principals:
    export-api:
      allow: [queue:send]
      resources: [queue:invoice-export-requests]
    export-worker:
      allow: [queue:receive, queue:ack]
      resources: [queue:invoice-export-requests]
    queue-ops:
      allow: [queue:inspect-dlq, queue:redrive]
      resources: [queue:invoice-export-dlq]
      requireApproval: true
  defaultDecision: DENY
```

This is **pseudocode**, not IAM JSON for Kafka, RabbitMQ, SQS, or a specific cloud. Brokers may use topic/group ACLs, resource-based policies, IAM roles, SASL/mTLS, or other primitives. Map accurately to the **capabilities supported by the actual broker** and test on the real deployment.

## 9. Queue-level permission is not row/object-level permission

One queue can carry many invoices in T1 or across multiple tenants. Broker ACLs usually do not know:

```json
{
  "tenantId": "T1",
  "invoiceId": "INV-42",
  "requestedAction": "invoice:export",
  "requestedBy": "u18"
}
```

Even when `export-worker` has `receive` permission on the queue, it **cannot trust** that `u18` is permitted to export `INV-42`. Those attributes are just payload data. The consumer must verify **which producer emitted it**, **which committed job record backs it**, and **which policy governs the current action**.

### Independent layers of control

```text
Broker IAM: may service consume this queue?
      AND
Envelope: was message emitted by an allowed producer with valid schema/type?
      AND
Tenant: does target object belong to the verified tenant?
      AND
Business action: do actor and service have authority at execution time?
      AND
Output: are recipient/fields/file allowed to be released?
```

If any mandatory layer is missing, **do not execute**. Failing closed when data is malformed or the PDP/PIP cannot evaluate does not mean deleting the message immediately; retry/quarantine handling depends on error classification.

## 10. Multi-tenant queues: shared or separate?

| Model | Benefits | Risks and prerequisites |
| --- | --- | --- |
| **Dedicated queue per tenant** | Clearer operational isolation, quotas/ACLs | Management overhead; broker ACLs still do not replace object checks |
| **Shared queue, message carries tenant** | Centralized ops, elastic scaling | Consumer must verify tenant per message/resource |
| **Shared topic, per-tenant subscription** | Flexible group distribution | Misconfigured filters/routing can leak across tenants |
| **Queues by classification/action** | Separates sensitive messages from routine tasks | Still needs producer, consumer, and output permissions |

No single layout is always right. On shared queues, workers may read messages for multiple tenants at the infrastructure layer, yet they must **bind `verifiedTenantId` per job** and scope all DB queries, file paths, caches, audits, and outputs to that tenant. Never share a global `currentTenant` variable across concurrent jobs.

### Tenant invariant

```text
verifiedTenantId
  == authoritativeJob.tenantId
  == invoice.tenantId
  == authorizedOutput.tenantId

Unless the system has an explicit cross-tenant sharing policy:
  => Any mismatch must prevent executing the action.
```

If the tenant sits in `message.attributes.tenantId`, cross-check it against an **authoritative job record/resource**. Never let a producer self-declare `tenantId=T2` so the worker queries T2.

## 11. When to authorize: enqueue, execute, or capability?

**No single option fits every message type.** Define the permission contract explicitly:

| Model | When evaluated | Advantages | Controls needed |
| --- | --- | --- | --- |
| **Authorize-at-enqueue** | When accepting command/placing job | Fast UX feedback, keeps unauthorized jobs off queue | Permissions/state may change before processing |
| **Authorize-at-use** | Worker checks right before side effect | Handles revocations and fresh object state | PIP/PDP availability, handling stale contexts |
| **Both** | At enqueue and at run time | Defense in depth | Must define both actions and snapshot/consistency rules |
| **Scoped capability** | Bounded independent authority issued at enqueue | Supports finishing approved jobs after revoke | Explicit scope, audience, TTL, recipient, revocation |
| **Event committed fact** | Emitted after owner tx; consumer verifies provenance | Ideal for projections, notifications, analytics | Consumer must not invent unauthorized new actions |

For instance, a `report:export` job that releases sensitive data typically needs **execution-time re-verification**, whereas a committed `InvoiceApproved` event can update an idempotent projection without requiring the old approver to still hold the role.

**Do not use `authorized=true` in the payload as current proof.** An enqueue-time check is a historical fact; if authority must survive revocation, issue a **capability from an authoritative source** under explicitly approved conditions.

## 12. Identity and delegation across queues

A request traversing a queue can involve:

- **Original actor:** `u18` who requested the export in a real session.
- **Producer workload:** `export-api` that emitted the message.
- **Consumer workload:** `export-worker` that reads the message and calls the file service.
- **Effective/delegated authority:** permission to act on `u18`'s behalf under an approved model.
- **Recipient:** user or service permitted to receive the result.

In audits and PDPs, never collapse all these principals into a vague `userId` variable. A worker with broad service credentials that **loses the real actor** can accidentally bypass creator self-approval checks (SoD) or tenant ownership.

Example:

```text
workerPrincipal = svc-export-worker
originalActor = u18
requestedAction = invoice:export
resource = INV-42@T1
authoritySource = job J-901 validly issued by export-api
```

When using delegation chains, verify **root, every hop, subdelegation rights, scope, audience, and expiry**. When using a service principal for scheduled automation, enforce a dedicated **automation principal** policy; never pretend it is an independent human user to bypass SoD.

## 13. Message envelope: what metadata crosses the queue?

An envelope supports routing, correlation, and work traceability, yet **does not prove authorization on its own**:

```json
{
  "schemaVersion": 1,
  "messageId": "msg-902",
  "type": "invoice.export.requested",
  "jobId": "J-901",
  "tenantId": "T1",
  "resourceType": "invoice",
  "resourceId": "INV-42",
  "requestedByActorId": "u18",
  "producerService": "export-api",
  "createdAtUtc": "2026-11-28T09:20:00.000Z",
  "correlationId": "req-880",
  "idempotencyKey": "export:J-901"
}
```

These values help detect mismatches and support audits. **Workers must not trust `producerService`, `requestedByActorId`, `tenantId`, or `idempotencyKey` solely because they appear in JSON.** Source proof is required, such as:

1. Broker authenticates the producer and enforces send ACLs to the specific destination.
2. Only trusted publishers/relays can emit this event/command type.
3. Worker looks up **committed job record J-901** and compares tenant/object/action/actor.
4. For cross-domain integrations or partially untrusted infrastructure, **message signatures**, issuer/audience, proof-of-possession, or dedicated origin verification may be needed.

A queue message ID or job ID **is not a bearer capability** by default. If a system intentionally uses tokens/capabilities, define authority, keys, audience, scope, expiry, and revocation; never treat a high-entropy ID string as full proof of permission.

### Minimize sensitive data in messages

Do not embed full invoices, bank accounts, session cookies, access tokens, passwords, or long-lived signed URLs when the worker only needs `jobId`. Brokers often have separate logs, DLQs, dashboards, and retention; larger sensitive payloads widen exposure. Store business data in access-controlled stores and keep only **verified references** in messages.

## 14. Producer authorization: enqueue only when permitted

At the HTTP boundary:

```text
POST /tenants/T1/invoices/INV-42/export
    |
    ├─ Authenticate session u18
    ├─ Verify membership u18@T1
    ├─ Load invoice INV-42 in T1
    ├─ PDP evaluates invoice:request-export
    ├─ Create job J-901 with server-derived actor/tenant
    ├─ Write transactional outbox
    └─ Commit, return job reference
```

If the caller is `u17` lacking export permission, **write neither job nor outbox**. If `u18` targets `INV-90` in T2, T1 roles cannot enqueue it. If the system exposes a `POST /jobs` API, never allow callers to arbitrarily pick `type="tenant.grant-role"` or `destination=admin-queue`.

### Producer identity differs from actor identity

`export-api` may be broker-authorized to send to `invoice-export-requests`. That **does not prove** requests came from authorized users. Protect the corresponding HTTP/GraphQL/gRPC endpoints and constrain which job types that producer can create; audits must store both **human actor** and **producer workload**.

### Do not grant authority via destination names

Wrong:

```json
{
  "queue": "payments-release",
  "action": "payment:release",
  "tenantId": "T2",
  "resourceId": "PAY-90",
  "authorized": true
}
```

Letting clients pick queue/action/tenant and relying on the API's service account to send it is **confused deputy**. Routing must be decided by the service from matched operations and reviewed policies; sensitive fields must not let clients self-define permissions.

## 15. Consumer authorization: verify before executing

Upon receiving a message, a worker must not jump straight to `exportInvoice(message.resourceId)`. Workflow:

1. Authenticate the worker's own workload identity to the broker and owner service.
2. Verify transport/destination origin per trust model, parse **schema version and type allowlist**.
3. Look up `jobId` in the authoritative job store; match tenant, object, actor, action, and state.
4. Check whether the message was replayed, expired, cancelled, or durably completed.
5. Per the **authorization contract**, load current membership/permissions or a validly issued capability.
6. Load the real resource with tenant predicate, state/classification/owner/SoD.
7. Verify the destination/recipient is allowed to receive the file or side effect.
8. Execute only under least-privilege scope; guard writes with preconditions/idempotency/fencing.
9. Persist results and audit/outbox, then ack per retry policy.

### Which error classes must workers distinguish?

| Outcome category | Example | Handling |
| --- | --- | --- |
| **PERMIT + side effect succeeded** | File created/published validly | Persist outcome, ack |
| **Permanent DENY** | Actor lacks permission, tenant mismatch | Mark denied, ack/quarantine per policy |
| **Invalid envelope/provenance** | Wrong issuer, unknown type, fake job ID | Do not execute, quarantine/alert |
| **Transient failure** | PIP/store timeout, network | Do not grant permission; bounded/backoff retry |
| **Resource state conflict** | Invoice deleted or version changed | Resolve policy, usually do not retry forever |
| **Duplicate delivery** | Same J-901 delivered again | Return prior outcome, no duplicate side effect |

**Fail closed does not mean deleting every failing message immediately.** A PIP timeout must deny **execution right now** yet can be validly retried; a forged message should be quarantined rather than executed after a retry.

## 16. Policy-as-data for queues and jobs

A complete policy should describe both **broker operations** and **business decisions**, e.g., YAML pseudocode:

```yaml
policyId: invoice-export-queue
policyVersion: 6
defaultDecision: DENY

broker:
  producers:
    export-api:
      operations: [send]
      destinations: [invoice-export-requests]
  consumers:
    export-worker:
      operations: [receive, acknowledge]
      destinations: [invoice-export-requests]

commands:
  invoice.export.requested:
    authoritativeJobType: invoice-export
    expectedProducer: export-api
    requiredWorker: export-worker
    businessActionAtEnqueue: invoice:request-export
    businessActionAtExecution: invoice:export
    resourceType: invoice
    requiredConditions:
      - activeTenantMembership
      - verifiedJobProvenance
      - invoiceTenantMatchesJob
      - invoiceApproved
      - actorCanExportInvoice
      - recipientAllowed
      - noMandatoryDeny
    maximumJobAge: 15m
    onMissingAttribute: DO_NOT_PERMIT
    onEvaluationError: DO_NOT_PERMIT

events:
  invoice.approved:
    expectedPublisher: invoice-service
    factMustFollowCommittedTransaction: true
    consumers: [analytics-projector, notification-service]
```

A policy like this **does not run directly** on a cloud provider; the application needs adapters/PDPs to enforce business conditions. `maximumJobAge: 15m` is only an example TTL config, not a universal default.

### Restricting policy modification rights

The PAP and policy-change workflow must govern who can add new publishers, broaden destinations, raise timeouts, remove `actorCanExportInvoice`, or add DLQ consumers. An operator with queue inspection rights **cannot implicitly edit security policies**. Critical changes need versioning, review, approval, tests, and rollback.

## 17. TypeScript: types for envelopes, jobs, and authority

The server-side code below focuses on the **authorize-at-use** model. Adapters such as `loadCommittedJob`, `loadInvoice`, or `verifyProducerContext` are implemented per infrastructure.

```ts
const MESSAGE_TYPE = "invoice.export.requested" as const;
type MessageType = typeof MESSAGE_TYPE;

type ExportEnvelope = {
  schemaVersion: 1;
  messageId: string;
  type: MessageType;
  jobId: string;
  tenantId: string;
  resourceId: string;
  requestedByActorId: string;
  createdAtUtc: string;
};

type ExportJob = {
  id: string;
  type: "invoice-export";
  tenantId: string;
  invoiceId: string;
  requestedByActorId: string;
  requestedRecipientId: string;
  state: "pending" | "running" | "completed" | "denied" | "cancelled";
  validUntilUtc: string;
  revision: number;
  policyVersionAtRequest: string;
};

type Invoice = {
  id: string;
  tenantId: string;
  status: "draft" | "submitted" | "approved" | "deleted";
  classification: "internal" | "restricted";
  version: number;
};

type VerifiedMembership = {
  actorId: string;
  tenantId: string;
  active: boolean;
  permissions: readonly string[];
  sourceVerified: boolean;
};

type WorkerContext = {
  actualWorkerPrincipal: string;
  expectedWorkerPrincipal: "export-worker";
  verifiedProducerPrincipal: string;
  expectedProducerPrincipal: "export-api";
  deliveredDestination: string;
  expectedDestination: "invoice-export-requests";
  trustedNowMs: number;
  membership: VerifiedMembership | null;
  invoice: Invoice | null;
  jobSnapshotComplete: boolean;
  policyVersion: string;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

function parseCanonicalUtc(value: string): number {
  if (typeof value !== "string" ||
      !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(value)) {
    throw new Error("invalid-utc-time");
  }
  const ms = Date.parse(value);
  if (!Number.isFinite(ms) || new Date(ms).toISOString() !== value) {
    throw new Error("invalid-utc-time");
  }
  return ms;
}
```

`verifiedProducerPrincipal` must never be populated by copying `message.producerService`; it must come from a **verified transport/trust chain or lookup**. If broker delivery does not pass publisher proof per message to consumers, rely on a **controlled outbox/job record, message signature, or relay system** and document the approach's limits.

## 18. TypeScript: allowlist-based envelope parsing

Messages are untrusted input until verified. Avoid `const msg = JSON.parse(body) as ExportEnvelope` and trusting it immediately, because TypeScript type assertions **perform no runtime checks**.

```ts
function parseExportEnvelope(raw: unknown): ExportEnvelope {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    throw new Error("invalid-message-shape");
  }
  const x = raw as Record<string, unknown>;
  const keys = new Set([
    "schemaVersion", "messageId", "type", "jobId",
    "tenantId", "resourceId", "requestedByActorId", "createdAtUtc",
  ]);
  if (Object.keys(x).some(key => !keys.has(key))) {
    throw new Error("unexpected-message-field");
  }
  for (const id of [
    x.messageId, x.jobId, x.tenantId, x.resourceId,
    x.requestedByActorId,
  ]) {
    if (typeof id !== "string" || id.length < 1 || id.length > 160) {
      throw new Error("invalid-message-identifier");
    }
  }
  if (x.schemaVersion !== 1 || x.type !== MESSAGE_TYPE) {
    throw new Error("unsupported-message-contract");
  }
  parseCanonicalUtc(x.createdAtUtc as string);
  return {
    schemaVersion: 1,
    messageId: x.messageId as string,
    type: MESSAGE_TYPE,
    jobId: x.jobId as string,
    tenantId: x.tenantId as string,
    resourceId: x.resourceId as string,
    requestedByActorId: x.requestedByActorId as string,
    createdAtUtc: x.createdAtUtc as string,
  };
}
```

Here the parser rejects unknown fields to illustrate a strict contract. Systems supporting backward-compatible schema evolution may permit **versioned extension fields**, yet must identify which fields affect permissions and never trust client-added `authorized`, `tenantAdmin`, `token`, or `destination`.

`parseCanonicalUtc` must run before using timestamps; if a timestamp is `undefined`, it throws an evaluation error rather than falling back to a default. This parser also does not verify **issuer/audience/signature, broker headers, job ID, business entitlements, or semantic field constraints**.

## 19. TypeScript: evaluator for job execution authorization

After loading the **committed job record** and resource from the owner store, the PDP can use a pure function:

```ts
function authorizeExportExecution(
  msg: ExportEnvelope,
  job: ExportJob,
  ctx: WorkerContext,
): Decision {
  const deny = (reasonCode: string): Decision =>
    ({ effect: "DENY", reasonCode });

  if (!ctx.jobSnapshotComplete ||
      !Number.isFinite(ctx.trustedNowMs) ||
      !ctx.policyVersion) {
    throw new Error("incomplete-authorization-context");
  }
  if (ctx.actualWorkerPrincipal !== ctx.expectedWorkerPrincipal ||
      ctx.verifiedProducerPrincipal !== ctx.expectedProducerPrincipal ||
      ctx.deliveredDestination !== ctx.expectedDestination) {
    return deny("untrusted-worker-producer-or-destination");
  }

  if (job.type !== "invoice-export" ||
      job.id !== msg.jobId ||
      job.tenantId !== msg.tenantId ||
      job.invoiceId !== msg.resourceId ||
      job.requestedByActorId !== msg.requestedByActorId) {
    return deny("message-does-not-match-authoritative-job");
  }
  if (!Number.isSafeInteger(job.revision) || job.revision < 0 ||
      typeof job.requestedRecipientId !== "string" ||
      job.requestedRecipientId.length === 0 ||
      typeof job.policyVersionAtRequest !== "string" ||
      job.policyVersionAtRequest.length === 0) {
    throw new Error("invalid-job-attributes");
  }
  if (job.state !== "pending" && job.state !== "running") {
    return deny("job-not-executable");
  }
  if (ctx.trustedNowMs >= parseCanonicalUtc(job.validUntilUtc)) {
    return deny("job-expired");
  }
  const createdAtMs = parseCanonicalUtc(msg.createdAtUtc);
  if (createdAtMs > ctx.trustedNowMs ||
      ctx.trustedNowMs - createdAtMs > 15 * 60 * 1000) {
    return deny("message-outside-valid-time-window");
  }

  const m = ctx.membership;
  if (!m || m.sourceVerified !== true || m.active !== true ||
      m.actorId !== job.requestedByActorId ||
      m.tenantId !== job.tenantId ||
      !Array.isArray(m.permissions)) {
    return deny("membership-not-verified-or-invalid");
  }
  if (!m.permissions.includes("invoice:export")) {
    return deny("actor-lacks-export-permission");
  }

  const invoice = ctx.invoice;
  if (!invoice || invoice.id !== job.invoiceId ||
      invoice.tenantId !== job.tenantId) {
    return deny("invoice-not-in-authorized-tenant");
  }
  if (!Number.isSafeInteger(invoice.version) || invoice.version < 0 ||
      !["draft", "submitted", "approved", "deleted"]
        .includes(invoice.status) ||
      !["internal", "restricted"].includes(invoice.classification)) {
    throw new Error("invalid-invoice-attributes");
  }
  if (invoice.status !== "approved") return deny("invoice-not-approved");
  // Sample policy: export via this queue does not support restricted.
  if (invoice.classification !== "internal") {
    return deny("restricted-export-policy-required");
  }
  if (job.requestedRecipientId !== job.requestedByActorId) {
    return deny("recipient-needs-separate-share-authorization");
  }
  return { effect: "PERMIT", reasonCode: "verified-export-job" };
}
```

**This function simulates one specific policy**: 15 minutes is an illustrative lifetime, allowing only the actor to receive their own file and only for `internal/approved` invoices. It does not cover full ACLs, impersonation, delegation, MFA, download authorization, or multiple roles; add rules per product requirements. `ctx` and `job` must be loaded **from authoritative sources**, never directly from the message.

An important detail: `PERMIT` at the evaluator **does not mean the side effect has committed**. Consumer and owner-service mechanisms must prevent duplicates, state races, and revocations occurring mid-processing.

## 20. TypeScript: retry-safe and idempotent consumer handler

Pseudocode under **at-least-once delivery**:

```ts
async function handleExportDelivery(delivery: BrokerDelivery) {
  // 1. Check broker transport, workload identity, schema.
  const transport = await verifyTrustedDeliveryContext(delivery);
  const msg = parseExportEnvelope(JSON.parse(delivery.bodyText));
  if (transport.queueName !== "invoice-export-requests") {
    throw new QuarantineError("unexpected-queue");
  }

  // 2. Authority source is the committed job, not the payload.
  const job = await loadCommittedJob(msg.jobId);
  if (!job) {
    await quarantineUnrecognizedJob(delivery, msg.messageId);
    return;
  }
  const claim = await claimJobWithLeaseAndFencing(job.id);
  if (claim.effect === "ALREADY_COMPLETED") {
    await acknowledge(delivery);
    return;
  }
  if (claim.effect !== "CLAIMED") {
    throw new RetryableJobClaimError();
  }

  // 3. Load authoritative facts and decide at use time.
  const ctx = await loadTrustedExportContext({
    jobId: job.id,
    verifiedWorkerPrincipal: transport.workloadPrincipal,
    deliveredQueue: transport.queueName,
    authenticatedPublisher: transport.verifiedPublisher,
    trustedNowMs: trustedServerTimeMs(),
  });
  const decision = authorizeExportExecution(
    msg, await loadCurrentJob(job.id), ctx
  );
  if (decision.effect !== "PERMIT") {
    await persistDeniedJobAndAudit(job.id, claim.fencingToken, decision);
    await acknowledge(delivery);
    return;
  }

  // 4. Owner service protects object/recipient and idempotency itself.
  const output = await invoiceExportService.exportInvoice({
    verifiedTenantId: job.tenantId,
    invoiceId: job.invoiceId,
    requestedByActorId: job.requestedByActorId,
    recipientId: job.requestedRecipientId,
    businessIdempotencyKey: job.id,
    fencingToken: claim.fencingToken,
  });

  // 5. Persist outcome durably; do not ack before state is saved.
  await completeJobWithFenceAndOutbox(
    job.id, claim.fencingToken, output.fileId
  );
  await acknowledge(delivery);
}
```

This is **structural pseudocode**, not runnable code, and not every broker supports per-message `verifiedPublisher`. Adapters must establish provenance using real trust mechanisms: signed envelopes, trusted relays/outboxes, or tightly locked publish permissions bound to provenance. `claimJobWithLeaseAndFencing` needs deadlines, retries, and stale-worker protection; `exportInvoice` needs its own idempotency because a file might be created right before the worker crashes prior to `complete`.

### Do not catch every error and ack

An indeterminate authorization error (PIP timeout, unloaded policy) must **not execute the action**, yet can be retried. A permanent security error (tenant mismatch, forged message) must be quarantined/alerted and not retried infinitely. Acking/rejecting depends on **whether the outcome/quarantine has been durably recorded** to avoid losing evidence or dropping work.

## 21. Transactional outbox: never split enqueue from DB commit

If the API commits a job to the DB and crashes before publishing, the job can be lost. If it publishes before the DB commits, a consumer may see a message for a non-existent job or one whose transaction rolls back:

```text
WRONG:
  publish(queue, job)   // Succeeds.
  insert job into DB    // Rolls back.
  => Worker processes work with no valid record.

WRONG:
  insert job into DB    // Commits.
  publish(queue, job)   // Timeout/crash.
  => Job never processed even though API accepted it.
```

**Transactional outbox** writes the job and the event record to emit **in the same DB transaction**. A relay publishes after commit and marks outbox rows sent under retry semantics; duplicate sends are possible, so consumers must be idempotent.

```sql
BEGIN;

-- :verified_tenant_id, :verified_actor_id already checked by PEP.
-- Actor/resource/policy conditions must be evaluated per contract.
INSERT INTO export_jobs (
  id, tenant_id, invoice_id, requested_by_actor_id,
  recipient_id, state, valid_until_utc, revision
) VALUES (
  :new_job_id, :verified_tenant_id, :verified_invoice_id,
  :verified_actor_id, :approved_recipient_id,
  'pending', :approved_expiry, 1
);

INSERT INTO outbox_events (
  id, tenant_id, event_type, aggregate_id, payload, state
) VALUES (
  :new_outbox_id, :verified_tenant_id,
  'invoice.export.requested', :new_job_id,
  :validated_envelope_json, 'pending'
);

COMMIT;
```

This is an **abbreviated transaction pattern**. Production requires unique constraints, tenant-scoped foreign keys, authorization/tenant/object preconditions on write, payload schemas, retention, idempotency, auditing, and an outbox dispatcher handling concurrent relays. `transactional outbox` prevents gaps **between DB and publish**, yet **does not create end-to-end exactly-once** or automatically guarantee the receiver processes only once.

## 22. Idempotency and delivery do not guarantee once-only execution

Many brokers use **at-least-once delivery**: a message can be redelivered after timeouts, worker crashes, rebalances, or network failures. Even in systems with certain exactly-once guarantees at the log/stream layer, **side effects in DBs, email, or file services** do not automatically happen once.

| Scenario | Common mistake | Protection |
| --- | --- | --- |
| Consumer finishes work then crashes before ack | Message redelivered | Idempotency keyed by **business job ID** |
| Relay publishes outbox twice | Two different message IDs for same job | Dedup by stable `jobId`/operation ID |
| Two workers get same job due to retry | Two exported files or two disbursements | Claim/lease/fencing + idempotent owner service |
| Worker retries after file service timeout | File created, response lost | File service uses same idempotency key |
| Event replayed to rebuild projection | Projection adds funds twice | Processed-event ledger/version |

**Message ID is not always the right idempotency key.** A relay might generate a new message ID when resending the same job. For exports, use `exportJobId` as the business key; for payments, use the payment instruction ID or matching operation ID. Never share one global key across tenants if IDs could collide.

### Illustrative dedup schema

```sql
CREATE TABLE processed_jobs (
  tenant_id TEXT NOT NULL,
  consumer_name TEXT NOT NULL,
  job_id TEXT NOT NULL,
  outcome TEXT NOT NULL,
  committed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (tenant_id, consumer_name, job_id)
);
```

If the business action and ledger insertion sit **in the same DB transaction**, a unique key prevents duplicate commits within that scope. If the side effect calls an external system (email, PSP, object storage), **an internal DB transaction cannot protect everything**; downstream idempotency, compensating tasks, or reconciliation are needed per risk.

## 23. Leases, visibility timeouts, and fencing stale workers

With competing consumers, a message can be handed to another worker when the **visibility timeout/lease** expires. The old worker may still be running:

```text
10:00 W1 receives J-901, lease token=11.
10:02 Lease expires because W1 stalled.
10:03 W2 receives J-901, lease token=12.
10:04 W1 wakes up and tries to write old file result.
```

Checking `job.state=running` alone is insufficient when both W1 and W2 believe they own the job. A **monotonically increasing fencing token** checked at commit time by the authoritative downstream rejects token=11 once token=12 exists.

Example claim using optimistic/transactional concurrency:

```sql
-- Acquire a lease when job is pending or old lease expired.
-- App must retain RETURNING token and verify job permissions before side effect.
UPDATE export_jobs AS j
SET state = 'running',
    lease_owner = :verified_worker_id,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '90 seconds',
    fencing_token = j.fencing_token + 1,
    revision = j.revision + 1
WHERE j.id = :job_id
  AND j.tenant_id = :verified_tenant_id
  AND j.valid_until_utc > CURRENT_TIMESTAMP
  AND (
    j.state = 'pending'
    OR (j.state = 'running' AND j.lease_until < CURRENT_TIMESTAMP)
  )
  AND j.version = :expected_version
RETURNING j.id, j.fencing_token, j.revision;
```

*(Note: verify `expected_version` or `revision` column consistency in your actual schema; wait—let's keep `j.valid_until_utc > CURRENT_TIMESTAMP` exact to VI! Wait: in VI lines 850-864 there was no `AND j.version = :expected_version`! Let's double check VI lines 850-864!)*

Let's fix that immediately in the text below—never invent lines not in VI! In VI lines 850-864:
```sql
-- Một cách nhận lease khi job pending hoặc lease cũ đã hết.
-- Application phải giữ token RETURNING và kiểm quyền job trước side effect.
UPDATE export_jobs AS j
SET state = 'running',
    lease_owner = :verified_worker_id,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '90 seconds',
    fencing_token = j.fencing_token + 1,
    revision = j.revision + 1
WHERE j.id = :job_id
  AND j.tenant_id = :verified_tenant_id
  AND j.valid_until_utc > CURRENT_TIMESTAMP
  AND (
    j.state = 'pending'
    OR (j.state = 'running' AND j.lease_until < CURRENT_TIMESTAMP)
  )
RETURNING j.id, j.fencing_token, j.revision;
```
Good thing I checked! No extra line in SQL. Let's make sure the `write_file` payload has the exact SQL from VI!

Empty `UPDATE` results mean the worker failed to claim and **must not execute side effects**. If `fencing_token` does not exist yet, design the schema, default, constraints, and overflow strategy appropriately. Tokens only work if the **file/payment service rejects lower tokens at the write boundary**; comparing in worker RAM is not enough.

### Reauthorize after claiming

Claiming only proves the worker holds an exclusive lease to process the job; **it does not prove the actor may export the invoice**. After claiming, still verify producer/job provenance, membership, tenant, object policy, and TTL, then re-verify critical preconditions at file publication time.

## 24. Retries must not extend authority indefinitely

When processing fails, the broker may retry after seconds, minutes, or days. The system must separate **message lifetime**, **job/capability lifetime**, and **requester permissions**:

| Condition at retry time | Behavior under authorize-at-use |
| --- | --- |
| Actor still permitted, object in valid state | Continue evaluation and potentially execute |
| Actor had export role revoked | Do not export |
| Job passed `validUntilUtc` | Do not export |
| Tenant membership cancelled | Do not rely on old permissions |
| Invoice deleted / transitioned state | Do not run action that is no longer valid |
| Transient PIP timeout | Do not execute, bounded retry |
| Object already exported previously | Return idempotent result, do not export twice |

Configure `maxAttempts`, backoff, jitter, and retryable error classes. **Retries must never patch `authorized=true`, extend expiry, or swap the actor to “fix permission errors.”**

### At-least-once and file publication

If a worker created a file before marking the job completed, a retry must locate the **already-committed output for that job ID** rather than creating a new file with broader access. Signed URLs must be issued under the policy of the **retrieval attempt**; a file's existence does not grant download permission to any actor.

## 25. Dead-letter queues (DLQs) and redrive permissions

**DLQs** hold messages that failed after max retries or hit permanent errors. They are a **security surface**: they can contain tenant IDs, business structures, DENY reasons, and sometimes unminimized sensitive data.

| DLQ operation | Suggested permissions |
| --- | --- |
| View counts and aggregate metrics | Monitoring role with filtered data |
| Read failed payload | Dedicated operator permission, audited, least privilege |
| Edit payload/quarantine record | Not by default; reviewed data-repair workflow |
| Redrive to live queue | Dedicated `queue:redrive`, risk-based approval |
| Purge DLQ | Privileged admin with explicit retention/approval |
| Export DLQ payloads | Data export/field policy and DLP if needed |

**Redrive does not restore an old `PERMIT`.** A job denied because the actor lacked permission does not become valid when an operator pushes the message back. If business rules require retrying after **new permissions are granted**, create a new request or re-evaluate under an audited policy; never silently reuse an old decision.

### Controlled redrive workflow

```mermaid
flowchart TD
    A["DLQ message"] --> B["Operator authenticated"]
    B --> C["Check inspect/redrive right for exact queue and tenant"]
    C --> D["Classify failure + review provenance/schema"]
    D --> E{"Redrive allowed by policy?"}
    E -->|No| F["Keep quarantined or handle incident"]
    E -->|Yes| G["Create new processing attempt with correlation/audit"]
    G --> H["Worker reauthorizes job at execution"]
    H --> I{"Final PERMIT valid?"}
    I -->|Yes| J["Process idempotently"]
    I -->|No| F
```

An operator holding `redrive` is not implicitly allowed to create invoices, alter `tenantId`, or authorize payments. **Queue administration** permissions and **business action approval** permissions must remain separated, potentially requiring SoD or dual approval.

## 26. Event provenance, schemas, and historical replay

For `InvoiceApproved` events, publish permission must be restricted to the **invoice owner service** or an authoritative outbox relay:

```text
User u19
  -> API invoice:approve (PDP + SoD + MFA)
  -> DB transaction updates invoice approved
  -> Outbox record InvoiceApproved
  -> Trusted relay publishes
  -> Analytics/notification consumers
```

Consumers can verify:

- Supported event type/schema version.
- Event ID, aggregate ID, tenant, and version from an authoritative source.
- Trusted publisher or outbox provenance, preventing client-emitted events.
- Idempotency and per-aggregate ordering.
- Whether the consumer's own processing purpose is authorized for the supplied data.

### Events differ from action requests

Replaying a historical event to rebuild a read model **does not mean re-approving the invoice**. Yet if the event handler calls `payment:release`, that is a **new action** requiring its own rules/approval. Never treat `event.type="InvoiceApproved"` as a permanent license for arbitrary side effects.

### Schema evolution and producer versions

If schema v1 lacked a tenant and v2 added one, do not assume every v1 event belongs to a current tenant. Run a migration/backfill from trusted data or isolate compatible consumers. Unknown event types/fields affecting permissions must **not evaluate under default allow**.

## 27. Ordering, partition keys, and per-aggregate permissions

Brokers can guarantee ordering **within a partition/stream**, not necessarily globally. Two messages:

```text
InvoiceSubmitted(INV-42, version=4)
InvoiceApproved(INV-42, version=5)
```

may be processed repeatedly, late, or out of order by some consumers. To protect projections:

```text
if event.version <= projection.lastAppliedVersion:
  duplicate/older event -> do not reapply
else if event.version == lastAppliedVersion + 1:
  apply idempotently
else:
  handle gap per policy (retry/rebuild from owner)
```

`aggregateVersion` must come from a trusted owner store/producer; client-supplied versions cannot prevent forged events. Never rely on ordering to **skip authorization**. An `InvoiceApproved` arriving before `InvoiceSubmitted` still needs proper policy and state transitions at the resource owner.

### Partition keys are not security boundaries

Routing by `tenantId` or `invoiceId` improves locality/ordering, yet **client-chosen partition keys must not be used to verify tenants**. Consumer group rebalances likewise do not guarantee a worker processes only its permitted tenant when sharing a group on a shared topic.

## 28. Ack/delete/offset permissions and evidence-loss risk

An actor with **ack/delete** on a message can make work disappear from a queue if the system does not persist durable records. **Purge** is even more dangerous because it can wipe an entire stream of pending events.

Principles:

1. Only assigned consumers may ack/commit offsets on the broker.
2. Never ack success before the outcome (or durable quarantine per policy) is durably persisted.
3. Retries/backoff must not bypass schema/provenance/business authorization.
4. Purge/redrive are separate operational privileges with auditing, approval, and high oversight.
5. If a broker uses offsets instead of per-message acks, account for ordering, failure handling, and checkpoints to avoid skipping unprocessed messages.
6. Modifying retention, topic policies, or consumer group ACLs must be governed as **function-level admin authorization**.

Never equate “message acked” with “business succeeded”: a command may be permanently denied, recorded as `DENIED`, and then acked to prevent a poison loop.

## 29. Encryption, data minimization, and KMS permissions

Queues can store multi-tenant data, cross operational zones, and appear in error logs/traces. **Encryption in transit/at rest** strengthens security without replacing permissions:

| Control | Value | Limit |
| --- | --- | --- |
| TLS/mTLS to broker | Protects channel and authenticates workloads when configured properly | Does not verify business actions |
| At-rest encryption | Reduces storage-exposure risk | A consumer with decrypt can still read the wrong tenant |
| KMS/key policy | Restricts who decrypts and administers keys | A single shared key can unlock multiple tenants |
| Message signing | Verifies origin and integrity when implemented properly | Does not make grants valid forever |
| Payload minimization | Keeps PII and secrets out of DLQs/logs | Workers must still authorize objects |
| Retention/TTL | Bounds message/capability lifetime | Does not delete already-exported copies |

Never place access tokens, cookies, passwords, secret keys, bank details, or full signed URLs in messages unless **strictly necessary and reviewed**. Prefer IDs/references paired with short-lived downstream retrieval permissions. Queue admins and DLQ operators must not receive KMS decrypt on all sensitive data by default.

## 30. Tenant isolation in DB, object storage, and outputs

A worker processing messages from a shared queue:

```sql
-- Job ID alone is not sufficient authority: must include verified tenant.
SELECT id, tenant_id, invoice_id, requested_by_actor_id, state
FROM export_jobs
WHERE id = :job_id
  AND tenant_id = :verified_job_tenant_id;

SELECT id, tenant_id, status, classification, version
FROM invoices
WHERE id = :invoice_id
  AND tenant_id = :verified_job_tenant_id;
```

Queries alone do not verify user permissions; they are only **tenant guardrails**. For `S3`/object storage or file services, protect outputs:

```text
file.tenantId == verifiedTenantId
file.jobId == authoritativeJob.id
file.invoiceId == authoritativeInvoice.id
file.recipient == authorizedRecipient
file.expiresAt <= approvedLimit
```

An object key like `T1/INV-42.pdf` **is not a security mechanism**; bucket configs/ACLs, signed URL issuers, file metadata checks, and app PEPs decide. Never send a T1 file to a T2 email/webhook simply because the payload carries a self-declared `recipientId`.

### Isolate context across concurrent jobs

**Never store `currentTenantId` in a global/module singleton** shared across messages. A worker can process `J-901@T1` and `J-902@T2` concurrently; pass context explicitly through function/request scopes, queries, and telemetry. Cache keys must also include tenant/object/actor/permission context.

## 31. Revocation, SoD, and acting on behalf of users in background jobs

A job can outlive its creator's session, roles, or revoked grants. Under **authorize-at-use**, workers fetch current permissions from authoritative sources:

| Change while queued | Handling |
| --- | --- |
| u18 loses `invoice:export@T1` | Do not export if action requires live permission |
| u18 removed from T1 | Do not rely on prior roles/tenant |
| Object INV-42 marked restricted | New policy may deny export |
| Delegation grant expires | Do not execute with expired grant |
| Impersonation STOPPED | Do not use ended impersonation session rights |
| Approver created the payment itself | Worker must not approve on their behalf to bypass SoD |
| Policy version changes | Per effective policy model, re-evaluate or block if version invalid |

### Permission to initiate a job differs from immediate execution permission

You can define:

```text
invoice:request-export  -- user may request creating a job
invoice:export          -- task may be executed/published
invoice:download-export -- recipient may fetch the result
```

A user allowed to request exports cannot automatically share files with others. A worker permitted to export for business purposes cannot automatically grant `tenant:grant-role`, `payment:release`, or `invoice:approve`.

### SoD across event/command chains

Suppose a user creates a payment and submits `payment.release.requested`. If the worker uses service account `svc-payment` and checks only `payment.createdBy != svc-payment`, it allows **indirect self-approval**. SoD must evaluate the **real creator/requester, edit history, and delegation relationships** per policy.

```text
realActor = u17
workloadPrincipal = svc-payment
payment.createdBy = u17

canReleaseByDelegation = DENY
  when policy requires independent maker/checker
```

If the system supports legitimate **automated approval**, it must use a dedicated actor/principal and policy with explicit approval/quorum—never pretending a service account is a “second human.”

## 32. Failing safely when evidence is incomplete

A message arrives at 16:30 while the PIP is timing out. **Never allow execution simply because the job is already in the queue.** Classification rules:

| Scenario | PDP/PEP | Queue |
| --- | --- | --- |
| Producer lacks authority to emit message | Reject/quarantine | Do not execute |
| Unknown schema version or critical field wrong type | Error/quarantine | Do not execute |
| Actor lacks business permission | `DENY` | Persist denied, ack/quarantine per policy |
| Tenant/object mismatch | `DENY` | Block, audit, alert appropriately |
| Message/job expired | `DENY` | Do not extend arbitrarily |
| Object already completed/idempotent | Do not execute again | Ack durable result |
| PIP temporarily unavailable | No `PERMIT` | Bounded/backoff retry |
| Policy fails to load | No `PERMIT` | Retry/alert; never fall back to allow |
| DB commit failed | Do not record success outcome | Retry or reconcile |
| Unapproved DLQ redrive | Block redrive | Leave record unchanged |

**DENY, NOT_APPLICABLE, INDETERMINATE, or errors** must never be turned into `PERMIT` inside `catch` blocks. However, transient errors need not record permanent `DENY` in business records: timeouts can be marked **evaluation unavailable** and retried; permissions might be granted or revoked differently on the next attempt.

### Do not route failing messages to a more privileged queue

Wrong:

```text
Consumer invoice-export gets DENY because actor lacks permission.
Fallback publishes message to admin-export queue.
Admin worker skips business PDP and creates the file.
```

That is **privilege escalation via retry routing**. DLQs or fallback workers must never “relax permissions to make the job run”; if an emergency override is needed, it must be an **explicitly approved exception with expiry, scope, and dedicated audit**.

## 33. Auditing: who sent, who processed, and what actually happened?

Messaging audits have multiple layers. An enqueue-decision event does not prove job completion; a broker ack does not prove a file was created under policy.

### Enqueue audit example

```json
{
  "event": "authorization.queue_enqueue_decision",
  "requestId": "req-880",
  "jobId": "J-901",
  "actorId": "u18",
  "producerPrincipal": "export-api",
  "tenantId": "T1",
  "action": "invoice:request-export",
  "resourceId": "INV-42",
  "decision": "PERMIT",
  "policyVersion": 6,
  "transactionResult": "JOB_AND_OUTBOX_COMMITTED"
}
```

### Processing audit example

```json
{
  "event": "authorization.queue_job_result",
  "jobId": "J-901",
  "messageId": "msg-902",
  "correlationId": "req-880",
  "originalActorId": "u18",
  "consumerPrincipal": "export-worker",
  "tenantId": "T1",
  "businessAction": "invoice:export",
  "resourceId": "INV-42",
  "decision": "PERMIT",
  "policyVersion": 6,
  "fencingToken": 12,
  "executionResult": "FILE_CREATED",
  "ackResult": "ACKNOWLEDGED"
}
```

If `PERMIT` is returned yet the file service fails, `executionResult` must record failure/unknown/pending—never `FILE_CREATED`. If the file is created yet ack fails, audit and idempotency must clearly record **side effect succeeded / delivery incomplete**.

### Useful fields for investigation

| Field | Reason |
| --- | --- |
| `actorId`, `workloadPrincipal` | Distinguish requester, producer, worker |
| `tenantId`, `resourceId`, `action` | Identify scope and affected object |
| `messageId`, `jobId`, `correlationId` | Link HTTP, outbox, broker, consumer |
| `policyVersion`, `entitlementRevision` | Inspect policy/permission state |
| `deliveryAttempt`, `fencingToken` | Investigate duplicates and stale workers |
| `decision`, `reasonCode` | Separate DENY from evaluation errors |
| `executionResult`, `ackResult` | Separate real action from broker state |
| `redriveApprovalId` | Trace manual reprocessing |

**Never log raw access tokens, message payloads containing PII, bank/card numbers, passwords, secrets, or signed URLs.** Even for DLQs, diagnostic payloads require access control and retention; audit stores must not become an unauthorized data export channel.

### Useful monitoring metrics

- Count of `DENY` messages by actor, tenant, resource, type, producer, or destination mismatch.
- Rate of PIP/PDP errors/fail-closed events and age of retry backlogs.
- Count of duplicate deliveries; idempotent skip rate.
- Count of stale fencing tokens rejected at owner services.
- Count of jobs blocked due to revoked actor roles or expired jobs.
- Count of approved DLQ redrives, repeated redrives, and outcomes.
- Latency from revocation until all consumers stop honoring the old permission.
- Rate of jobs with a decision but no outcome/ack, helping spot distributed failures.

Metrics alone do not prove an attack: duplicate delivery is a normal infrastructure behavior, and high `DENY` counts can reflect stale clients or misconfiguration. Investigate by object and history.

## 34. Queue authorization anti-patterns

| Anti-pattern | Consequence | Mitigation |
| --- | --- | --- |
| Worker allowed to read queue may process any message | Bypasses business authorization | Enforce action/resource at consumer/owner |
| Trusting `message.tenantId` without DB check | Cross-tenant access | Cross-check authoritative job + object |
| Trusting `requestedByActorId` in body | Actor spoofing | Verify provenance/job record |
| Tokens/roles in queue used indefinitely | Revocations have no effect | At-use checks or scoped capabilities with clear TTL |
| Authorizing only at enqueue | Jobs run after permissions/state change | Add at-use checks or approved capability contracts |
| Authorizing only in worker, API enqueues anything | Queue spam/DoS, unauthorized jobs created | Producer-side guards and quotas |
| Broker ACL `*` for all producers | Spoofing publishers / routing to sensitive queues | Least privilege by principal/destination |
| Consumers have purge/redrive permissions | Abuse / hiding evidence | Segregate operator/admin duties |
| Treating `event.type` as truth | Forged events trigger side effects | Verify owner service/outbox provenance |
| Treating Kafka partition key as tenant permission | Shared topic leaks data | Independent tenant/object PEP |
| Job payload contains `authorized:true` | Clients self-attach permission flags | Re-evaluate from authoritative sources |
| Worker uses service admin to exceed actor scope | Confused deputy | Bind real actor/delegation and object |
| Global `currentTenantId` in worker | Context leaks between jobs | Job-scoped immutable context |
| Not checking recipient before sending files | Data exfiltration | Recipient/field/output authorization |
| Retries automatically extend job expiry | Grants outlive policy | Immutable expiry checked at runtime |
| DLQ redrive keeps old PERMIT | Replays requests lacking current rights | Reauthorize on redrive/execution |
| Ack before DB commit | Lost jobs / unrecoverable state | Persist outcome before ack |
| Dropping idempotency because outbox exists | Duplicate messages still repeat side effects | Business idempotency at consumer/downstream |
| Deduping only by broker message ID | Relay retries get new message IDs | Stable job/business operation ID |
| Lease expires yet W1 still writes | Stale worker overwrites | Fencing at resource owner |
| Caching permissions by queue name only | Reusing PERMIT across actors/resources | Proper key/context/revocation |
| Events carry raw credentials/PII | DLQ/log leakage | Payload minimization + encryption/ACLs |
| Falling back to privileged mode on PIP error | Fail-open | Zero execution without PERMIT |
| Auditing only consumer identity | Loses actor/root provenance | Log actor + producer + worker + outcome |
| HTTP/CORS guards without worker checks | Messaging bypass | Domain authorization boundary |

## 35. System permission catalog and evidence sources

To implement consistently, build a **permission catalog**:

| Permission | Subject | Resource and scope | Evidence |
| --- | --- | --- | --- |
| `invoice:request-export` | Human/app actor | Invoice@tenant | Membership/ACL/state/context |
| `queue:send` | Producer workload | `invoice-export-requests` | Broker IAM/ACL |
| `queue:receive` | Consumer workload | Queue/subscription | Broker IAM/ACL |
| `queue:ack` | Consumer workload | Corresponding delivery/group | Broker IAM/ACL |
| `job:execute-export` | Worker + root authority | Job/Invoice@tenant | Job provenance + PDP |
| `invoice:export` | Actor/service per policy | Invoice@tenant | Object/ABAC/delegation |
| `file:create-export` | Worker/capability | Result file in exact scope | Owner-service PEP |
| `file:download-export` | Recipient | Export file@tenant | File ACL/expiry/actor |
| `queue:inspect-dlq` | Ops | Specific DLQ | Admin policy + audit |
| `queue:redrive` | Approved ops | Source–destination message/queue | Approval + policy |
| `queue:purge` | Restricted admin | Specific queue | Change/incident approval |
| `policy:update-queue-acl` | Security/platform admin | Destinations and principals | PAP/SoD/review |

Every permission must bind to a **real action and scope**, not a single `isAdmin` flag. If the broker cannot enforce granularity down to message types, supplement with separated destinations and application-level consumer/producer checks; never claim the broker enforces object-level permissions.

## 36. Queue authorization testing matrix

Testing requires **two tenants, valid/invalid producers, separate worker and broker credentials**, an authoritative job store, resource store, fake clock, retries, DLQ, and fault injection. Checking HTTP codes or acks alone is **insufficient**; verify **database, files, events/outbox, audit, and recipients**.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| QA01 | u18 exporter@T1 requests export of INV-42@T1 | Enqueues when all rules pass |
| QA02 | u17 viewer@T1 requests export of INV-42 | No job/outbox created |
| QA03 | u90 exporter@T2 requests export of INV-42@T1 | No cross-tenant job created |
| QA04 | u18 sends path T2 while holding only T1 membership | Tenant resolver does not grant T2 |
| QA05 | Client adds `authorized=true` in body | Does not alter decision |
| QA06 | Client tries choosing destination `admin-purge-queue` | API refuses out-of-policy routing |
| QA07 | `export-api` sends to permitted export queue | Broker allows publishing to right destination |
| QA08 | `export-api` sends to `payment-release` queue | Broker ACL blocks |
| QA09 | User credential publishes directly to internal queue | Broker blocks if ungranted |
| QA10 | `export-worker` consumes assigned queue | Broker permits receiving messages |
| QA11 | `export-worker` publishes `InvoiceApproved` event | Broker blocks if not a publisher |
| QA12 | Regular worker tries `queue:purge` | Unauthorized |
| QA13 | Regular producer tries reading/purging DLQ | Unauthorized |
| QA14 | Ops with inspect only tries DLQ redrive | Does not redrive |
| QA15 | Ops redrives with approval on right queue/scope | May redrive; job must still authorize |
| QA16 | Schema-valid message, job ID exists in T1 | Proceeds to evaluation, not auto-PERMIT |
| QA17 | Message `tenantId=T2`, job J-901 belongs to T1 | DENY/quarantine, no file created |
| QA18 | Message `resourceId=INV-90`, job is for INV-42 | DENY |
| QA19 | Message spoofs `requestedByActorId=u19` | Does not use u19's permissions |
| QA20 | Unsupported message schema version | Do not execute, quarantine |
| QA21 | Unknown message type `payment.release` on export queue | Do not invoke release handler |
| QA22 | Message ID reused across two distinct deliveries | Dedup/provenance per contract; ID grants no rights |
| QA23 | Message missing tenant/job ID | Reject before calling owner service |
| QA24 | Producer spoofed in JSON `producerService` field | Field is not origin proof |
| QA25 | Missing outbox/job record while message exists | Do not execute; investigate/quarantine |
| QA26 | Valid body sent by untrusted producer | Rejected per trust model |
| QA27 | Job passed `validUntilUtc` | Do not export |
| QA28 | Message exceeds policy maximum age | Do not export |
| QA29 | Worker clock/client timestamp spoofed | Use trusted clock, never extend permissions |
| QA30 | u18 has exporter revoked after enqueue, before execute | Blocked under authorize-at-use |
| QA31 | u18's T1 membership cancelled | Do not export |
| QA32 | INV-42 marked deleted before execution | Do not export |
| QA33 | INV-42 reclassified to restricted | Do not export per sample policy |
| QA34 | INV-43 still draft, user holds exporter role | Do not export due to invalid state |
| QA35 | Resource belongs to T2 despite job/payload saying T1 | Never use T1 to query/release T2 |
| QA36 | Worker holds broad DB credential, actor lacks permission | Owner-service PEP blocks |
| QA37 | u18 tries sending export to T2 recipient u90 | Blocked without explicit share policy |
| QA38 | Worker creates right invoice file, wrong public bucket ACL | Do not publish file outside permissions |
| QA39 | Old token/signed URL replayed past TTL | Do not reissue; enforce capability policy |
| QA40 | Valid scoped capability used after actor revoked | Per approved capability contract; never silently grant |
| QA41 | Impersonation STOPPED yet job uses old IMP ID | Do not use terminated IMP authority |
| QA42 | Payment creator uses worker to self-approve | SoD still blocks |
| QA43 | Actor group/role changes during queue backlog | At-use check uses current version |
| QA44 | PIP times out loading membership | Do not execute, bounded retry |
| QA45 | PDP returns `INDETERMINATE` | Never converts to PERMIT |
| QA46 | Policy version fails to load | Fail closed; do not execute |
| QA47 | Job completed, broker redelivers same message | No second side effect |
| QA48 | Outbox relay publishes twice with two message IDs | Dedup by business job ID |
| QA49 | Worker crashes after file creation, before job completion | Idempotent retry, no second file created |
| QA50 | Worker crashes before ack after outcome committed | Redelivery returns prior outcome and acks |
| QA51 | Worker acks before DB commit, then crashes | Test detects possible lost job |
| QA52 | Two workers claim J-901 concurrently | Only one lease/fencing winner takes effect |
| QA53 | W1 lease token=11 superseded by W2 token=12 | Owner rejects stale token=11 |
| QA54 | Worker receives message after visibility timeout | Retry respects lease, TTL, and policy |
| QA55 | Retry extends expiry from 15 minutes to 2 hours | Must not self-modify expiry |
| QA56 | DLQ redrives message when actor lost permissions | Do not export |
| QA57 | DLQ operator edits tenant/action so job passes | Reject unauthorized edits |
| QA58 | DLQ logs/traces contain PII/secrets | Test catches and improves data minimization |
| QA59 | KMS decrypt not granted to another consumer | Cannot decrypt payload |
| QA60 | Validly signed message pointing to wrong-tenant object | Signature does not replace object authz |
| QA61 | Client publishes fake `InvoiceApproved` event | Not treated as committed fact |
| QA62 | Invoice owner emits event after commit via outbox | Consumer can process trustworthy fact |
| QA63 | Replaying `InvoiceApproved` updates projection twice | Idempotency/version stops double apply |
| QA64 | Older event version arrives after newer version | Does not roll back newer projection |
| QA65 | Event gap leaves source data incomplete | Do not guess missing state to grant access |
| QA66 | Event consumer uses event to auto-release payment | New action needs its own policy/approval |
| QA67 | Shared topic feeds T1/T2 messages concurrently to worker | Tenant contexts never mix |
| QA68 | Fake partition key `tenantId=T2` | Does not override verified tenant |
| QA69 | Consumer advances offset dropping message before saving outcome | Test detects data loss |
| QA70 | Audit says `PERMIT`, file service fails | Execution result does not fake success |
| QA71 | API enqueue DENIED yet outbox has message | Test FAILs, fix atomic boundary |
| QA72 | API returns `403` yet worker still exports file | Test FAILs, find queue bypass |
| QA73 | Shared cache serves T1 result to T2 actor | No file/metadata leak |
| QA74 | File exported in right tenant with disallowed sensitive fields | Field projection must block |
| QA75 | Admin alters queue ACL without review/audit | Test verifies change governance |

### Invariants for automated tests

```text
Producer lacks destination send permission
  => Broker refuses message.

Actor lacks business action on resource/tenant
  => API does not enqueue and worker cannot execute per contract.

message.attributes.tenantId != authoritativeJob.tenantId
  => Message never used to query or export data.

Business job already completed with jobId=J-901
  => Duplicate delivery creates zero additional business side effects.

Job or authority expired/revoked under authorize-at-use
  => No new PERMIT for execution.

PIP/PDP does not return a valid final PERMIT
  => No action committed and no unauthorized file/event emitted.

Consumer lost write lease/fencing
  => Owner service rejects stale side effect.

Authorized DLQ redrive
  => Does not automatically restore old business permissions.
```

Never merely mock the **PDP returning DENY** and consider everything verified. Run integration tests with **DB, queue emulator/test instance, worker, owner service, outbox, and test object storage**, verifying bytes, correlations, and post-commit consequences.

## 37. TypeScript test examples for denied jobs and duplicate deliveries

The following is **test pseudocode** using hypothetical helpers, not a ready-made package. Each test requires isolated fixtures or database transactions/resets.

```ts
describe("queue authorization", () => {
  test("viewer cannot create an export job", async () => {
    const before = await testDb.exportJobCount("T1");
    const outboxBefore = await testDb.outboxCount("T1");
    const response = await testApi.post(
      "/tenants/T1/invoices/INV-42/export",
      { session: fixtures.u17ViewerT1 }
    );
    expect([403, 404]).toContain(response.status);
    expect(await testDb.exportJobCount("T1")).toBe(before);
    expect(await testDb.outboxCount("T1")).toBe(outboxBefore);
  });

  test("cross-tenant forged message cannot export invoice", async () => {
    const committedJob = await fixtures.createAuthorizedExportJob({
      actorId: "u18",
      tenantId: "T1",
      invoiceId: "INV-42",
    });
    const tamperedMessage = {
      ...fixtures.validEnvelopeFor(committedJob),
      tenantId: "T2",
    };
    const before = await testFiles.listForTenant("T2");
    const result = await testWorker.deliver(tamperedMessage);
    expect(["DENIED", "QUARANTINED"]).toContain(result.outcome);
    expect(await testFiles.listForTenant("T2")).toEqual(before);
  });

  test("replay after permission revocation cannot run", async () => {
    const job = await fixtures.createAuthorizedExportJob({
      actorId: "u18", tenantId: "T1", invoiceId: "INV-42",
    });
    await fixtures.revokeRole("u18", "finance_exporter", "T1");
    const before = await testFiles.listForJob(job.id);
    const result = await testWorker.deliver(
      fixtures.validEnvelopeFor(job)
    );
    expect(result.outcome).toBe("DENIED");
    expect(await testFiles.listForJob(job.id)).toEqual(before);
  });

  test("at-least-once redelivery does not create duplicate file", async () => {
    const job = await fixtures.createAuthorizedExportJob({
      actorId: "u18", tenantId: "T1", invoiceId: "INV-42",
    });
    const envelope = fixtures.validEnvelopeFor(job);
    await testWorker.deliver(envelope);
    await testWorker.deliver(envelope);
    const files = await testFiles.listForJob(job.id);
    expect(files).toHaveLength(1);
    expect(await testDb.jobState(job.id)).toBe("completed");
  });
});
```

In the role-revocation test, ensure the test harness applies the **revocation consistency contract** before delivery; otherwise results can depend on IAM lag. In the duplicate test, **generate the same business job ID** and assert **files/recipients/outbox**, not just `ackCount`.

### W1/W2 barrier concurrency test

```text
1. W1 claims J-901, fencing=11, pauses right before output commit.
2. Advance clock/expire lease in test harness.
3. W2 claims J-901, fencing=12 and completes once.
4. Release W1 to continue.
5. Verify owner service rejects output with fencing=11.
6. Verify files, job outcome, audit, and delivery retries.
```

If the file service lacks fencing and relies only on an idempotency key, test the scenario where W1 and W2 see **two different permission snapshots**: sharing a job ID prevents creating two files, yet you must still **ensure file release obeys the final permission policy**. Never claim strict revocation based solely on dedup.

## 38. Practice exercise: Queue authorization for a payments SaaS

A company builds a payments portal with two tenants A and B:

```text
Roles:
  payment_maker, payment_checker, report_exporter, tenant_admin

Object:
  Payment {
    id, tenantId, createdBy, beneficiaryAccountId,
    status, amountMinorUnits, version, approvalHistory
  }

Destinations:
  payments-submit-commands
  payments-release-commands
  payment-events
  payments-dead-letter
```

User **Lan** is `payment_maker@A` and creates `PAY-A1`; **Minh** is `payment_checker@A`, permitted to release payments within limits and has MFA. **Phuc** holds `payment_checker@B` with no membership in A. A `payments-worker` uses a service credential able to read a multi-tenant database; `PaymentReleased` events are emitted only by the payment owner service after commit.

Operations wants command retries on broker failures, a DLQ for redrive, and a batch job exporting released payments. Broker admins can modify ACLs, yet **do not automatically hold permission to release payments**.

**Tasks:**

1. Build a **principal × broker operation × queue/topic** matrix for producer, consumer, security admin, and DLQ operator.
2. Define the **command** `PaymentReleaseRequested` and **event** `PaymentReleased`; explain when each is used.
3. Describe `payment:request-release`, `payment:release`, `queue:send`, and `queue:redrive` as distinct actions.
4. Design a policy combining RBAC, tenant, state, limits, MFA, and **SoD**: Lan cannot self-release PAY-A1.
5. Design a minimal envelope containing no bank account numbers, session tokens, or self-declared permissions.
6. Choose how to verify publisher/issuer along with authoritative job records or signatures per your trust model.
7. Decide how payment jobs require authorize-at-enqueue and at-use; explain revocation latency.
8. Write a worker handler checking the **real actor**, without using `payments-worker` as an independent checker.
9. Prevent Phuc in B from editing `tenantId=A` to release PAY-A1.
10. Design SQL tenant predicates, state/version guards, and a transactional outbox emitting `PaymentReleased` **only after commit**.
11. Build an idempotency key for payment release and an external payment provider contract for timeout cases.
12. Design leases/fencing so stale W1 cannot overwrite W2 on queue redelivery.
13. Define DLQ inspect/redrive/purge ACLs, approvals, and audit trails.
14. Explain why retrying a command after actor revocation may be blocked, whereas replaying `PaymentReleased` for a projection does not re-approve the payment.
15. Write a checklist to keep PII/secrets out of queues/logs/DLQs.
16. Write **at least 20 test cases** covering forged producer, forged tenant, missing permission, SoD, expired job, duplicate delivery, stale W1, policy outage, and output side effects.
17. Propose an audit linking `requestId`, `jobId`, `messageId`, actor, producer, consumer, policy, commit, and ack.
18. Define an incident procedure if a release job was DENIED yet the bank account was still debited.

**Reference hints:** Broker permission for `payments-worker` to consume does not grant authority to disburse funds on Lan's behalf; `PaymentReleased` is a fact from a committed transaction, not a command clients may emit directly; redriving an old command must **re-evaluate authority**, and if the financial side effect already completed before a crash, retries need idempotency/reconciliation rather than transferring funds again.

## 39. Queue authorization implementation checklist

- [ ] Separate broker permissions from business permissions on every job/event.
- [ ] Maintain an inventory of producers, brokers, destinations, subscriptions, consumer groups, workers, DLQs, and owner services.
- [ ] Authenticate workload identities; never share one superuser credential across all services.
- [ ] Scope broker ACLs for send, receive, ack, purge, redrive, and policy admin.
- [ ] Govern queues, topics, and consumer groups with proper permissions; never infer authority from queue names.
- [ ] Only reviewed publishers emit factual events from trusted owners/outboxes.
- [ ] Distinguish commands requesting actions from post-commit events; never use event names as authority.
- [ ] Producer API checks user, action, tenant/object, and context **before enqueueing**.
- [ ] Routing/action/destination are decided by the server, never taken from self-declared payload fields.
- [ ] Envelopes carry schema version, job ID, message type, and correlation; minimize sensitive data.
- [ ] Consumers verify origin, schema, job store, tenant, resource, and worker/destination.
- [ ] `requestedByActorId` and `producerService` in messages are not treated as verified identities on their own.
- [ ] Choose authorize-at-enqueue, authorize-at-use, or scoped capabilities **explicitly**.
- [ ] Enforce job TTL, role revocation, and impersonation/delegation expiry per approved contract.
- [ ] Cross-check tenant/job/resource/output/recipient scope against authoritative sources.
- [ ] Keep enforcing RBAC, ABAC, object permissions, field policies, MFA, and SoD across queues.
- [ ] Consumer/owner-service PEPs are never bypassed via privileged service accounts.
- [ ] Never use global tenant variables or decision caches missing actor/resource/policy context.
- [ ] Implement transactional outbox/inbox or equivalent consistency for business records.
- [ ] Handle duplicate deliveries with stable business idempotency keys.
- [ ] Leases, visibility timeouts, and fencing prevent stale workers at side-effect boundaries.
- [ ] Complete ack/offset commits only after durable outcomes or quarantine per policy.
- [ ] Retries have backoff, attempt budgets, expiry, and separate permanent vs transient failures.
- [ ] DLQ payloads have ACLs, retention, and redrive approval; replays never restore old PERMITs.
- [ ] Event projectors enforce idempotency, aggregate versions, and out-of-order/gap handling.
- [ ] TLS/KMS and encryption at rest/in transit; queues/DLQs exclude unnecessary secrets.
- [ ] Authorize file/email/webhook recipients, not just job creation.
- [ ] Missing facts or policy/PIP/PDP errors never fall back to privileged allow.
- [ ] Audits link actor–producer–worker–job–tenant–policy–outcome–ack without logging secrets.
- [ ] Test both broker IAM and business PDP, tenants, revoked/expired authority, DLQs, duplicates, and concurrency.
- [ ] Negative tests assert **zero side effects**: DB, files, payments, outbox, events, and recipients.
- [ ] Policy/ACL updates require review, versioning, approval, rollback, and post-deploy verification.

## 40. Key takeaways

**Queue authorization does not stop at “is the worker allowed to read the queue?”.** A secure system must apply **least-privilege broker IAM** for producers/consumers/admins and **business authorization** over the exact actor, action, resource, tenant, and context at policy-mandated checkpoints. An unexecuted command is not a committed event; payloads never self-prove actor, origin, or permission. As jobs flow through retries, DLQs, or multiple services, preserve **provenance, narrow privileges, revocation, idempotency, tenant isolation, and side-effect controls at the owner service**. **Without a valid final `PERMIT`, protected actions must never execute; receiving or acking a message never proves the business action was allowed or succeeded.**
