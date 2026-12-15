# Message tenant context: preserving tenant context in messages and events

A SaaS platform sends messages to a queue to process invoices. The API for tenant **T-ALPHA** performs authorization properly and creates an **ApproveInvoice** job for invoice **I-101**. However, the consumer takes **tenantId** from the JSON to open a database connection and uses a service account with system-wide privileges. A replayed or forged message with **tenantId=T-BETA, invoiceId=I-201** can cause the consumer to update another tenant's invoice, even though no HTTP endpoint permits that action.

The problem is **message tenant context**: the system must propagate, verify, maintain, and enforce tenant boundaries across **message brokers, event buses, schedulers, outboxes, stream processors, webhooks, and workers**, where the original HTTP request no longer exists. Tenant context in a message is not a permission, and having a **tenantId** field in the payload does not make it trustworthy.

**Core principle:** Every consumer wishing to read or mutate a resource must determine **which user or workload requested it**, **which tenant is verified**, **which action is allowed**, **which tenant the real resource belongs to**, **whether the context/permission version is still valid**, and then enforce through a **server-side PEP**, with **default deny** when proof is missing. A message is only a request or evidence of an event; it **never grants access on its own**.

This lesson belongs to the **Messaging and events** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, aimed at mastering the **subject – action – resource – context** model, distinguishing authentication from authorization decisions, and practicing RBAC, ABAC, object-level authorization, tenant isolation, policy governance, auditing, and testing unauthorized access paths. All accounts, data, and code in this lesson are illustrative.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain **message tenant context** and why request context can be lost, altered, or go stale as it crosses queues.
2. Distinguish **claimed tenant**, **verified tenant**, **resource tenant**, **producer tenant scope**, and the tenant used for database writes.
3. Distinguish **producer workload**, **origin human actor**, **effective/delegated subject**, **consumer workload**, and **event owner**.
4. Design message envelopes containing **tenantId, messageId, schemaVersion, actor provenance, action, resource, correlation/causation, expiry, policy/grant version** without leaking tokens.
5. Check producer authentication and broker topic ACLs without confusing **publish permission** with **business processing permission**.
6. Authorize at enqueue, at consumer execution, and identify cases requiring reauthorization/freshness.
7. Build tenant-scoped repositories, conditional SQL, RLS transaction contexts, outboxes, and idempotent consumers.
8. Handle shared-topic/per-tenant-topic routing, DLQs, retries, replays, batches, fan-out, and event sourcing without mixing tenants.
9. Verify the tenant of real resources, metadata, attachments, event history, output files, and audits.
10. Test actor spoofing, cross-tenant payload tampering, stale grants, wrong-topic routing, cache/RLS leakage, duplicates/replays, and zero side effects on Deny.

## 2. What is message tenant context?

**Tenant** is the data and permission boundary of a customer/organization in a multi-tenant system. **Tenant context** is the verified set of information used to evaluate and enforce permissions, for example:

~~~text
verifiedTenantId = T-ALPHA
originActorId    = U-17
originActorType  = human
action           = invoice:approve
resourceType     = Invoice
resourceId       = I-101
resourceTenant   = T-ALPHA
requestId        = REQ-901
policyVersion    = policy-v13
~~~

When placing an operation onto a queue, some information is packed into a message. However, **a message envelope is transport data, not a trusted execution context by default**. Consumers must verify provenance, producer/service bindings, tenant/resource, and appropriate policies before executing.

### 2.1. Context layers to distinguish

| Concept | Example | Security meaning |
|---|---|---|
| **Claimed tenant** | Body says T-BETA | Sender-declared value, potentially forged |
| **Verified tenant** | T-ALPHA | Tenant verified via AuthN/membership/delegation |
| **Producer tenant scope** | Service billing-api allowed to publish T-ALPHA jobs | Restricts workload and topic |
| **Resource tenant** | Invoice I-101 belongs to T-ALPHA | Derived from authoritative metadata |
| **Consumer execution tenant** | DB transaction sets T-ALPHA | Must match verified tenant |
| **Actor** | User U-17 | Human initiating the action |
| **Producer workload** | billing-api | Principal actually publishing to broker |
| **Consumer workload** | billing-worker | Principal actually receiving and processing |
| **Effective subject** | User represented under delegation/OBO | Does not replace the real actor |
| **Policy context** | membershipVersion v8, grantVersion v4 | Basis evaluated, with freshness contract |

### 2.2. Tenant context is not “setting a global variable”

A thread-local or request-scoped **`currentTenant`** variable can be convenient in HTTP, yet workers run multiple jobs/tenants on the same process, thread, or connection pool. Without strict setup and cleanup, a consumer processing job B might accidentally reuse tenant A from the previous run. Context must be created **per message**, passed explicitly through functions with clear contracts, and never reused unverified.

### 2.3. Tenant context does not grant business permissions

Setting **`tenantId=T-ALPHA`** does not prove U-17 holds **`invoice:approve`**. A caller may belong to the tenant yet lack the role, object permission, SoD, or ABAC conditions. Tenant is only one required attribute; **final Permit must still depend on subject – action – resource – context**.

## 3. Commands, events, and jobs: differences in authorization

| Message type | Example | Meaning | Authorization enforcement point |
|---|---|---|---|
| **Command** | ApproveInvoice(I-101) | Requests executing an action | Consumer must authorize before writing |
| **Domain event** | InvoiceApproved(I-101) | Event that already occurred | Event producer guards write; consumer guards new side effects |
| **Integration event** | PaymentSettled | Data emitted across bounded contexts | Verify producer, mapping, and tenant; never trust as permission |
| **Job** | GenerateInvoicePDF | Unit of work that may run later | Submission gate + worker execution gate |
| **Notification event** | DocumentShared | Triggers email/webhook | Recipient/tenant/data minimization before sending |
| **Scheduled message** | MonthlyExportDue | Scheduled trigger | Workload/system policy + resource scope |
| **Retry/DLQ replay** | Reprocess Message M-901 | Re-sends old request/event | Never bypass freshness and idempotency |

**Commands** only express intent; a committed **Domain event** does not permit consumers to perform another unrelated action automatically. For example, **InvoiceApproved** can trigger an email, yet the email must go only to valid tenant recipients without attaching another tenant's files.

### 3.1. Event names do not prove events are real

An actor permitted to publish to a topic might send JSON **`eventType=InvoiceApproved`** that was never written to the domain DB. Consumers should verify producer authorization/schema, event provenance, expected aggregate/version, and—depending on risk—reconcile against the source of truth before side effects. Broker acceptance does not confirm a domain transaction committed.

### 3.2. At-least-once delivery does not create new permissions

A broker may deliver a command twice. Consumers must be idempotent on messageId/operationId within **tenant scope** so they never approve or charge twice. Never handle retries merely because “it was allowed the first time”; account for policy/revocation at retry time and actual domain state.

## 4. Running scenario: invoices across two tenants

Suppose tenants and principals are:

| Principal | Identity | Scope |
|---|---|---|
| **U-17 / An** | Human | FinanceApprover T-ALPHA/P-10 |
| **U-29 / Binh** | Human | FinanceViewer T-ALPHA/P-20 |
| **U-70 / Dung** | Human | FinanceApprover T-BETA/P-90 |
| **W-API** | Workload billing-api | Accepts HTTP, creates jobs with controls |
| **W-WORKER** | Workload billing-worker | Executes permitted approvals per tenant/job |
| **W-NOTIFY** | Workload notification-service | Sends scoped notifications |

Invoice data:

| Invoice | Tenant | Project | Amount | Status |
|---|---|---|---:|---|
| **I-101** | T-ALPHA | P-10 | 3,000,000 VND | pending |
| **I-102** | T-ALPHA | P-20 | 12,000,000 VND | pending |
| **I-201** | T-BETA | P-90 | 2,000,000 VND | pending |

Illustrative policy: **`invoice:approve`** requires role/permission in the tenant and project, a pending object, sufficient limit, no self-approval, and no applicable explicit Deny. Workloads may process jobs if granted **`job:execute_invoice_approval`** and the business actor/grant remains valid per policy.

### 4.1. Valid message at enqueue time

~~~json
{
  "messageId": "M-901",
  "messageType": "ApproveInvoice",
  "schemaVersion": 1,
  "tenantId": "T-ALPHA",
  "originActorId": "U-17",
  "producerWorkloadId": "W-API",
  "action": "invoice:approve",
  "resourceType": "Invoice",
  "resourceId": "I-101",
  "requestId": "REQ-901",
  "correlationId": "COR-901",
  "createdAt": "2026-12-01T09:00:00Z"
}
~~~

This message must still be **verified** by the consumer, because JSON is data. If `tenantId` or `invoiceId` is altered when creating, proxying, or replaying the message, the worker must not select the tenant from the body and update directly.

### 4.2. Scenarios that must be blocked

| Scenario | Potential flaw | Safe behavior |
|---|---|---|
| M-901 has tenantId changed to T-BETA | Job runs under wrong tenant | Reject mismatch with resource/provenance |
| Only resourceId changed to I-201 | Cross-tenant object write | Scoped metadata lookup + PDP Deny |
| U-29 lacks approve permission yet publishes command | Function-level bypass | Producer gate and consumer gate |
| U-17 loses role after enqueue | Stale authorization | Reauthorize/lease per consistency contract |
| Worker uses super-privileged service account | Privilege escalation | Mandatory workload scope and business policy |
| Queue delivers M-901 twice | Double approve | Idempotency + state/version checks |
| DLQ replay after revocation | Re-executing unauthorized command | Reject/reauthorize on replay |
| Tenant B event accidentally reaches notification subscriber A | Data leak via email | Recipient/tenant checks before sending |
| Cache retains tenant A while processing tenant B | Mixed queries/results | Per-message context, pool reset/tx-local RLS |

### 4.3. Do not infer permissions from tenant membership

A user in T-ALPHA is not automatically allowed to approve every invoice in T-ALPHA. I-102 belongs to a different project/limit, and might have the same creator as the user. PEPs must check object/ABAC rules just like HTTP APIs.

## 5. Threat model: message flows dropping trust boundaries

~~~mermaid
flowchart TD
  CLIENT["Authenticated User/Client"] --> API["HTTP API PEP"]
  API --> PDP1["PDP / PIP: authorize enqueue"]
  PDP1 --> OUTBOX["DB transaction + trusted outbox"]
  OUTBOX --> PUB["Publisher workload"]
  PUB --> BROKER["Message broker / topic ACL"]
  BROKER --> CONS["Consumer workload + PEP"]
  CONS --> CTX["Verify tenant/actor/resource context"]
  CTX --> PDP2["PDP/PIP: authorization at execution"]
  PDP2 --> DB["Tenant-scoped DB / RLS / transaction"]
  DB --> AUD["Audit and outcome outbox"]
  BROKER --> DLQ["Retry / DLQ / replay gate"]
  DLQ --> CONS
~~~

At every boundary, ask:

1. Who can **publish** to the topic/queue?
2. Who can **consume**, replay, inspect, purge, or route messages?
3. Which principal created the payload, and could it be altered in transit?
4. How was the tenant initially verified, and is it still valid?
5. Does the consumer use the **real actor** or default to a super-privileged worker?
6. Which action does the message want to perform on which resource?
7. Which tenant does the real resource belong to, and what is its current state/version?
8. Is this a replay after revocation or stale policies/attributes?
9. Could the consumer leak payloads to wrong-tenant topics, DLQs, traces, alerts, or outputs?
10. Are external side effects like emails, file exports, and webhooks protected?

**Broker ACLs and application authorization are two different layers.** Broker ACLs may let W-API publish to topic A, yet never evaluate whether U-17 may approve I-101.

## 6. Identity model in messages: never equate actor with workload

A message can carry:

~~~text
Authenticated HTTP caller   = User U-17
Origin real actor           = User U-17
Producer workload           = billing-api W-API
Effective subject           = none (or a represented subject)
Consumer transport identity = billing-worker W-WORKER
Business tenant             = T-ALPHA
Resource                    = Invoice I-101
~~~

When a worker executes U-17's job, **W-WORKER does not replace U-17 in business authorization**, nor does it become a second approver under SoD.

### 6.1. Origin actor is provenance that needs verification

**originActorId=U-17** has no inherent value if the producer lets users supply it freely. The API must derive it from AuthN context and persist job/trusted event records. Consumers must verify the message arrived from an authorized source securely bound to the request/job; if a source permits publishing arbitrary JSON, actor fields can still be spoofed.

### 6.2. Effective subject and impersonation/delegation

If support agent U-S01 impersonates U-17 to create a job, audits must preserve:

- **realActorId=U-S01**, the actual human operating.
- **effectiveSubjectId=U-17**, the represented subject.
- **impersonationSessionId=IMP-701**, scope/expiry/version.
- **producerWorkloadId=W-API** and **executorWorkloadId=W-WORKER**.
- **verifiedTenantId=T-ALPHA**, checked action/resource.

Do not treat an OBO token's subject as proof the original user acted personally, and never let read-only impersonation enqueue write jobs.

### 6.3. System-task workloads

A scheduler can emit **RecalculateTenantUsage** with no human origin actor. In that case, the business principal is the workload with its own **system action scope**; never invent a fake userId. Audits must clearly state the action was system-initiated, target tenant, policy, and job identity.

### 6.4. Two-person rules and auditing

When two approvers are required, **W-API** and **W-WORKER** are not two human approvers. Identities used for SoD must resolve to verified real human IDs, even when delegated/impersonated accounts are involved.

## 7. Message envelope: recommended fields and meanings

An illustrative envelope:

| Group | Fields | Purpose |
|---|---|---|
| Identity | messageId, messageType, schemaVersion | Message kind, dedup, and schema validation |
| Routing | tenantId, partitionKey, topicName | Routing hints, **not permissions** |
| Actor | originActorId, originHumanId, effectiveSubjectId | Who initiated / on whose behalf |
| Producer | producerWorkloadId, producerServiceVersion | Verifiable origin |
| Scope | action, resourceType, resourceId, intendedTenantId | Binds domain operation |
| Grant | delegationId, impersonationId, grantVersion | Specific authority source if applicable |
| Authorization | policyVersionAtSubmit, authzDecisionRef | Evidence checked at enqueue, not execute Permit |
| Timing | createdAt, notBefore, expiresAt | Prevents running outside valid windows |
| Correlation | requestId, correlationId, causationId, traceId | Links request/event/job |
| Concurrency | aggregateVersion, expectedResourceVersion | Blocks replay/TOCTOU |
| Payload | typed business data | Excludes client-defined identity/permission fields |
| Integrity | producer signature/attestation reference | Verifies origin/integrity when required by design |
| Audit | purposeCode, supportCaseId, approvalId | Policy/audit conditions when relevant |

**Not every message must pack the entire table into JSON.** The crucial fields are those bound and verified through authoritative sources, with schema versions and provenance; private payloads should be minimized.

### 7.1. Naming claimed tenant vs verified tenant intentionally

Upon receiving a message, name it **`claimedTenantId = envelope.tenantId`**. Only after verifying producer/job bindings and the resource tenant should you construct **`VerifiedTenantContext`**. Never assign a variable named `verifiedTenantId` straight after `JSON.parse`, as that is merely renaming, not verifying.

### 7.2. Tenant metadata in headers and body

Some brokers support message attributes such as **tenant-id**, partition keys, and group IDs. **Headers are also producer-supplied data**, not independent AuthN evidence. If header `tenant=T-ALPHA` while body `tenant=T-BETA`, handle conflicts per schema: **reject/quarantine** rather than picking whichever is convenient.

### 7.3. Message IDs prevent duplicates, not grant permissions

**M-901** can be replayed by the same producer or anyone with publish privileges. Idempotency keys curb double side effects without replacing AuthN/AuthZ. If the key namespace omits tenant/action, a tenant A message can collide with or block tenant B's state.

### 7.4. Never put bearer tokens into queues

Access/refresh tokens, session cookies, API keys, and signed URLs generally do not belong in messages. They can be logged, replayed, read by multiple consumers, and persist in retention/DLQs. Keep **principal references + grant/job IDs + scope/version**, letting consumers verify against trusted sources. If a system requires forwarding delegated tokens, use token exchange, audience/expiry/replay protection, and dedicated secure storage per threat model.

## 8. Trust model: producer, broker, envelope, and consumer

**An authenticated producer** does not automatically guarantee valid business payloads. Trust layers:

1. **User → API:** API verifies session/token, tenant membership, action, and resource; never trusts client-declared tenant/actor.
2. **API → Outbox:** Domain transaction records job/event with verified identity, tenant, and object metadata.
3. **Outbox → Broker:** Publisher workload has ACLs to publish to the right topic; messages have traceable origin.
4. **Broker → Consumer:** Consumer verifies broker origin/topic, schema, and message integrity; never trusts actor/tenant merely because the message arrived from the broker.
5. **Consumer → Domain:** Consumer resolves tenant/resource and reauthorizes per policy; performs scoped operations.
6. **Consumer → Output:** Events, notifications, files, and DLQs never leak data cross-tenant.

### 8.1. What do broker ACLs protect?

Broker ACLs can restrict **publish/subscribe, topics/queues, consumer groups, and retention/admin APIs** by service identity. They do not know invoice owner/amount/project or SoD. Therefore **`broker:publish`** is a transport permission, not synonymous with **`invoice:approve`**.

### 8.2. Message integrity

Where producers/proxies could spoof messages, use signed envelopes, mTLS, authenticated broker connections, strict producer ACLs, immutable job records, or outbox event sources to protect provenance. **A signature only confirms data was unchanged after signing by a trusted key; it does not prove the signer had proper business authorization** if they could sign arbitrary payloads.

### 8.3. From external events to internal tenants

A payment webhook carries **`merchantAccountId`** or an external account. Map that value to a canonical tenant via a backend-managed mapping table, verify issuer/signature/audience/timestamp/replay, and check event source. **Never take a free-form `tenantId` from a webhook to update data**, even when the webhook signature is valid.

### 8.4. Tenant in partition keys

Partition keys help ordering per tenant/aggregate, such as **`T-ALPHA:I-101`**. Yet this is a **routing hint**, not an authorization check. A tenant A partition key does not guarantee the payload contains a tenant A resource or that the producer was authorized; consumers must match and block mismatches.

## 9. Evaluation points: enqueue vs execute

An async request has at least two checkpoints:

- **Submission/Enqueue PEP:** Is user U-17 permitted to issue `ApproveInvoice` and submit a job for I-101?
- **Execution PEP:** Is W-WORKER permitted to execute that action? Are actor/delegation/tenant/resource/policy still valid when the job runs?

### 9.1. Revocation after enqueue example

~~~text
09:00 U-17 holds FinanceApprover; API enqueues M-901
09:02 Security revokes U-17's invoice:approve role
09:05 Worker receives M-901
~~~

Under typical reauthorization models, the worker must verify current permissions and **Deny/Block** if the actor was revoked. Never treat “the message was queued while the actor still had permissions” as a permanent Permit.

### 9.2. Can snapshot authorization be valid?

Some business domains use authorization snapshots or approval leases: submission-time decisions bind scope, expiry, revocation, and approved risk level. For example, an approved funds transfer might need to execute as approved even if the requester later changes roles; this is a **dedicated business policy**, not a queue default. When using snapshots, explicitly record approved status, authority source, resource set, version, time limits, and invalidation mechanisms.

### 9.3. NotBefore and ExpiresAt

**notBefore** only controls scheduling; **expiresAt** blocks expired jobs. Consumers must compare using a trusted clock, not rely on a scheduler emitting an Expired event on time. Once a job expires, never extend it via client-modified timestamps or message replays.

### 9.4. Resource state can also change

I-101 may have been approved, cancelled, or moved to another project by the time the message arrives. Conditional updates must check current status, tenant, resource version, business policies, SoD, and idempotency. **An old Permit on version v7 does not carry over to object v8** if policy depends on version/state.

## 10. An async pipeline with two-sided PEPs

~~~mermaid
sequenceDiagram
  participant U as User U-17
  participant A as Billing API / PEP
  participant P as PDP / PIP
  participant D as Domain DB
  participant O as Transactional Outbox
  participant B as Message Broker
  participant W as Worker / PEP
  participant AD as Audit
  U->>A: POST approve I-101
  A->>P: Check enqueue + actor/tenant/resource
  P-->>A: Permit or Deny
  alt Permit
    A->>D: Transaction record approved intent/job
    D->>O: JobSubmitted trusted context
    O->>B: Publish after commit
    B->>W: Deliver message, maybe retry
    W->>W: Verify producer, tenant, schema, identity
    W->>P: Recheck action/object/grant/policy
    P-->>W: Permit or Deny/Indeterminate
    alt Permit at execute
      W->>D: Conditional tenant-scoped update
      D->>AD: Domain outcome via outbox
    else Not Permit
      W->>AD: JobBlocked no side effect
    end
  else No Permit at submit
    A-->>U: 403/404/503, no job
  end
~~~

**Important:** An ideal sequence diagram does not guarantee distributed transactions between broker and DB. Transactional outbox commits domain writes/intents and outbox rows together, publishers retry/broker dedups, and consumers enforce idempotency. Never claim end-to-end exactly-once merely because the broker offers an exactly-once mode in one segment of the pipeline.

### 10.1. Audit Submitted differs from Executed

**JobSubmitted** states the API accepted the request and saved a job. **JobExecuted(COMMITTED)** exists only when the domain update truly occurs. **PDP Permit** is not **commit** either, and HTTP 202 Accepted does not prove money moved or the invoice was approved.

### 10.2. The consumer is a real PEP

Workers do not merely “run commands”; they must **fail closed** when schemas/identities/tenants/resources are untrusted, policies Deny, or the PDP is unavailable. If a consumer skips checks assuming “the producer probably authorized it,” an internal publish path, replay, or bug can bypass all permissions.

## 11. TypeScript: tenant context types must separate claimed from verified

TypeScript helps model **trusted contexts** and **message envelopes**. Type safety reduces mistakes in code reviews, yet **no TypeScript type verifies JSON at runtime**.

~~~ts
type Effect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";

type Actor = {
  id: string;
  type: "human" | "workload";
  humanId?: string;
};

type MessageEnvelope = {
  messageId: string;
  messageType: "ApproveInvoice";
  schemaVersion: 1;
  tenantId: string;           // Claimed from message until verified.
  originActorId: string;
  producerWorkloadId: string;
  resourceType: "Invoice";
  resourceId: string;
  action: "invoice:approve";
  expectedResourceVersion: number;
  jobId: string;
  correlationId: string;
  createdAt: string;
  expiresAt: string;
};

type VerifiedTenantContext = {
  readonly verifiedTenantId: string;
  readonly originActor: Actor;
  readonly producerWorkloadId: string;
  readonly executorWorkloadId: string;
  readonly action: "invoice:approve";
  readonly resourceId: string;
  readonly jobId: string;
  readonly messageId: string;
  readonly correlationId: string;
  readonly sourceJobVersion: number;
};

type InvoiceMetadata = {
  id: string;
  tenantId: string;
  projectId: string;
  amountMinor: number;
  createdByHumanId: string;
  status: "pending" | "approved" | "canceled";
  version: number;
};

type AuthzDecision = {
  effect: Effect;
  decisionId: string;
  reasonCode: string;
  policyVersion: string;
  validUntilMs?: number;
  requiredResourceVersion?: number;
};

type Result =
  | { kind: "COMMITTED"; invoiceId: string }
  | { kind: "BLOCKED"; reasonCode: string }
  | { kind: "RETRYABLE"; reasonCode: string }
  | { kind: "ALREADY_DONE"; invoiceId: string };
~~~

### 11.1. Do not export trusted context constructors to untrusted adapters

Casting an object **`as VerifiedTenantContext`** performs no runtime checks. To curb misuse, build trusted contexts via a **dedicated factory/module**, only after:

- Parsing the message against an allowlisted schema.
- Verifying the producer/job record origin.
- Binding the original actor and submission permissions via an authoritative record.
- Confirming message tenant matches the job and real resource.
- Confirming the consumer workload is permitted to process this tenant/action.

**Never accept `VerifiedTenantContext` straight from JSON**; never let callback code pass an arbitrary `tenantId` and label it trusted.

### 11.2. Never mutate another job's tenant context

Workers using `Promise.all` across messages execute concurrently; a module-global **`currentTenantId`** variable will be overwritten between jobs. Pass `ctx` as an explicit function argument, keep it immutable, and configure separate DB sessions/transactions per operation.

### 11.3. Actor is not consumer

**Origin actor** evaluates business policies and auditing; **consumer workload** evaluates queue read and DB/service call permissions. Both must satisfy their respective policies when acting on behalf of a user. Never replace `actorId=worker-service` to obtain broader privileges.

## 12. TypeScript: verifying messages and tenant bindings before authorization

Architectural example of a consumer backed by an **authoritative** job record from the database and an authenticated broker channel. Function names are illustrative, not prebuilt implementations.

~~~ts
async function verifyIncomingMessage(
  raw: unknown,
  delivery: BrokerDeliveryContext,
  worker: AuthenticatedWorkload
): Promise<VerifiedTenantContext> {
  // parseStrict rejects schemas/types/fields outside convention.
  const message: MessageEnvelope = parseStrictApproveInvoice(raw);

  if (!worker.enabled || !worker.allowedActions.has("job:execute_invoice")) {
    throw new PolicyDeny("WORKLOAD_NOT_AUTHORIZED");
  }
  if (delivery.topic !== "billing.approval-commands") {
    throw new PolicyDeny("WRONG_TOPIC");
  }

  // Broker delivery does not automatically prove producer per message.
  // Cross-check immutable job record generated by API after AuthN/AuthZ.
  const job = await jobStore.findById(message.jobId);
  if (!job || job.state === "revoked") {
    throw new PolicyDeny("JOB_NOT_ACTIVE");
  }
  if (job.messageId !== message.messageId ||
      job.messageType !== message.messageType ||
      job.tenantId !== message.tenantId ||
      job.resourceId !== message.resourceId ||
      job.originActorId !== message.originActorId ||
      job.expectedResourceVersion !== message.expectedResourceVersion) {
    throw new PolicyDeny("MESSAGE_JOB_BINDING_MISMATCH");
  }

  if (!delivery.channelAuthenticated) {
    throw new PolicyDeny("UNTRUSTED_BROKER_CHANNEL");
  }
  if (trustedClock.nowMs() >= Date.parse(message.expiresAt)) {
    throw new PolicyDeny("MESSAGE_EXPIRED");
  }
  if (!await workloadPolicy.mayExecuteForTenant(
    worker.id, job.tenantId
  )) {
    throw new PolicyDeny("WORKLOAD_TENANT_SCOPE_DENIED");
  }

  return trustedContextFactory.fromVerifiedJob({
    verifiedTenantId: job.tenantId,
    originActor: job.actor,
    producerWorkloadId: job.producerWorkloadId,
    executorWorkloadId: worker.id,
    action: "invoice:approve",
    resourceId: job.resourceId,
    messageId: job.messageId,
    correlationId: job.correlationId,
    sourceJobVersion: job.version,
    jobId: job.id
  });
}
~~~

**Important assumption:** The example trusts **`jobStore`** only if rows are created exclusively through a trusted submission path binding tenant, action, actor, and scope without allowing arbitrary services to edit/insert jobs. Production also needs full checks on time, scope, policy/revocation, integrity sources, and all field schemas; this snippet omits detailed handling for every PIP error.

### 12.1. Can the broker prove which producer sent each message?

Not every broker exposes an authenticated producer identity per stored record. A topic ACL only proves an account could publish to the topic; a consumer may not know which principal emitted a specific record. Never fabricate **`producerAuthenticated=true`** from JSON fields. Cross-check **authoritative job/outbox records** or use signed envelopes/attestations when strong provenance is required.

### 12.2. Signatures do not prove business Permit

If a signed envelope is minted by a service authorized to sign yet that service lets anyone pick arbitrary tenants/actions, a valid signature still certifies an unauthorized request. Ensure **signing occurs after trusted authorization/validation**, separate signing keys from policy administration, and check message schemas/resource context at the consumer.

### 12.3. Reject, retry, and quarantine differ

- **Malformed schema / binding mismatch / cross-tenant:** Block, never retry indefinitely; route to protected quarantine/DLQ.
- **PDP/PIP timeout / temporary storage outage:** Do not commit; bounded retry per policy, preserving causal context.
- **Business conflict / expired / revoked:** Do not execute; record terminal blocked/failed per workflow.
- **Same operationId already processed:** Return ALREADY_DONE, never double side effects.

Do not treat every exception as retryable, because forged messages could clog queues, fill DLQs, or flood logs.

## 13. TypeScript: consumer PEP, PDP, and conditional transaction

Skeleton implementation for `ApproveInvoice`:

~~~ts
async function handleApproveInvoice(
  raw: unknown,
  delivery: BrokerDeliveryContext,
  worker: AuthenticatedWorkload
): Promise<Result> {
  let ctx: VerifiedTenantContext;
  try {
    ctx = await verifyIncomingMessage(raw, delivery, worker);
  } catch (error) {
    await securityTelemetry.recordRejectedMessageSafely({
      messageRef: safeMessageReference(raw),
      workerId: worker.id,
      reasonCode: classifyWithoutLeaking(error)
    });
    return { kind: "BLOCKED", reasonCode: "UNTRUSTED_MESSAGE" };
  }

  // Query only within verified tenant; never load cross-tenant objects.
  const meta = await invoiceRepo.findMetadataWithinTenant({
    tenantId: ctx.verifiedTenantId,
    invoiceId: ctx.resourceId
  });
  if (!meta) {
    return { kind: "BLOCKED", reasonCode: "NOT_FOUND_OR_OUT_OF_SCOPE" };
  }

  let decision: AuthzDecision;
  try {
    decision = await authorization.decide({
      subject: {
        originActor: ctx.originActor,
        executorWorkloadId: ctx.executorWorkloadId
      },
      action: ctx.action,
      resource: meta,
      context: {
        verifiedTenantId: ctx.verifiedTenantId,
        jobId: ctx.jobId,
        sourceJobVersion: ctx.sourceJobVersion
      }
    });
  } catch {
    return { kind: "RETRYABLE", reasonCode: "AUTHORIZATION_UNAVAILABLE" };
  }

  if (decision.effect !== "Permit") {
    await audit.recordBlockedSafely({
      tenantId: ctx.verifiedTenantId,
      messageId: ctx.messageId,
      jobId: ctx.jobId,
      actorId: ctx.originActor.id,
      decisionId: decision.decisionId,
      effect: decision.effect,
      reasonCode: decision.reasonCode
    });
    return decision.effect === "Indeterminate"
      ? { kind: "RETRYABLE", reasonCode: "AUTHORIZATION_INDETERMINATE" }
      : { kind: "BLOCKED", reasonCode: decision.reasonCode };
  }

  try {
    return await database.transaction(async tx => {
      // Repository must lock/verify job state, grant status,
      // resource tenant/version/status, SoD, and freshness contract.
      const previouslyDone = await tx.processedMessages.find({
        tenantId: ctx.verifiedTenantId,
        messageId: ctx.messageId
      });
      if (previouslyDone) {
        return { kind: "ALREADY_DONE", invoiceId: meta.id };
      }

      const changed = await tx.invoices.approveIfAuthorizedState({
        tenantId: ctx.verifiedTenantId,
        invoiceId: meta.id,
        expectedInvoiceVersion: meta.version,
        expectedJobVersion: ctx.sourceJobVersion,
        jobId: ctx.jobId,
        originActorId: ctx.originActor.id
      });
      if (!changed) throw new ConflictError("STATE_OR_GRANT_CHANGED");

      await tx.processedMessages.insert({
        tenantId: ctx.verifiedTenantId,
        messageId: ctx.messageId,
        resourceId: meta.id
      });
      await tx.outbox.insert({
        eventType: "InvoiceApproved",
        tenantId: ctx.verifiedTenantId,
        invoiceId: meta.id,
        actorId: ctx.originActor.id,
        executorWorkloadId: ctx.executorWorkloadId,
        correlationId: ctx.correlationId,
        sourceMessageId: ctx.messageId,
        decisionId: decision.decisionId,
        policyVersion: decision.policyVersion
      });
      return { kind: "COMMITTED", invoiceId: meta.id };
    });
  } catch {
    return { kind: "RETRYABLE", reasonCode: "NOT_COMMITTED" };
  }
}
~~~

This is **pedagogical code, not drop-in production**. **`approveIfAuthorizedState`** must genuinely enforce tenant, resource state/version, job state/version, owner/project, SoD, and required policy conditions. If the repository ignores **`expectedJobVersion`**, passing that argument **has zero security effect**. The final `catch` must also separate terminal conflicts, retryable DB outages, and audit failures; a single **`NOT_COMMITTED`** code is simplified.

### 13.1. Scope of Permit at the consumer

Decisions must bind **actor + action + verified tenant + resource + state/version + context**. A Permit for I-101 cannot approve I-201; a read Permit cannot approve; a Permit held by worker W-WORKER does not replace U-17's business permissions.

### 13.2. State changing between PDP and UPDATE

Jobs/metadata may be revoked or invoices may change state after the check. Conditional updates and/or transaction locks, resource version fencing, minimum policy versions, and near-commit reauthorization per your consistency contract reduce TOCTOU. **Locking the invoice DB does not lock permissions in a separate IAM service**; never promise strong consistency where architecture does not support it.

### 13.3. Avoid marking messages processed before side effects

If a marker enters **`processedMessages`** before the domain update and the transaction rolls back, consumers might skip retries and drop the action. Place markers, business writes, and outbox rows **in the same transaction** whenever possible. For side effects outside the DB, use sagas/reconciliation and separate idempotency keys.

### 13.4. Result BLOCKED is not an arbitrary ack

Ack/NACK/retry/parking behavior depends on the broker. When security blocks malformed or cross-tenant messages, do not execute them, preserve evidence, and avoid endless retries. On DB outages, retry within a budget. Separate the handler's return result from the consumer adapter's physical ack decision.

## 14. PostgreSQL: tenant-scoped jobs and event outbox

The schema assumes real UUIDs; readable labels like T-ALPHA/I-101 in the text map to UUIDs in implementation.

~~~sql
CREATE TABLE invoices (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  project_id uuid NOT NULL,
  created_by_human_id uuid NOT NULL,
  amount_minor bigint NOT NULL,
  status text NOT NULL CHECK (
    status IN ('pending', 'approved', 'canceled')
  ),
  version bigint NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE approval_jobs (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  message_id uuid NOT NULL,
  invoice_id uuid NOT NULL,
  origin_actor_id uuid NOT NULL,
  producer_workload_id text NOT NULL,
  state text NOT NULL CHECK (
    state IN ('submitted', 'approved', 'revoked', 'completed', 'blocked')
  ),
  expected_invoice_version bigint NOT NULL,
  policy_version_at_submit text,
  version bigint NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL,
  PRIMARY KEY (tenant_id, id),
  UNIQUE (tenant_id, message_id),
  FOREIGN KEY (tenant_id, invoice_id)
    REFERENCES invoices(tenant_id, id)
);

CREATE TABLE processed_messages (
  tenant_id uuid NOT NULL,
  message_id uuid NOT NULL,
  resource_id uuid NOT NULL,
  processed_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, message_id)
);

CREATE TABLE event_outbox (
  event_id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  aggregate_type text NOT NULL,
  aggregate_id uuid NOT NULL,
  event_type text NOT NULL,
  schema_version integer NOT NULL,
  payload_json jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  published_at timestamptz
);

CREATE INDEX event_outbox_by_tenant
ON event_outbox (tenant_id, created_at)
WHERE published_at IS NULL;
~~~

**Example limits:** Foreign keys guard tenant integrity between invoices and jobs, yet **do not check user permissions**. **`processed_messages`** has a unique key on tenant + messageId. If an operation can span multiple message IDs representing one business request, add a business idempotency key/operationId properly scoped by tenant and action to stop repeated side effects.

### 14.1. Querying data inside the verified tenant

~~~sql
SELECT i.id, i.tenant_id, i.project_id,
       i.amount_minor, i.status, i.version
FROM invoices AS i
WHERE i.tenant_id = :verified_tenant_id
  AND i.id = :invoice_id;
~~~

This query fetches metadata for the PDP; **it is not a Permit for `invoice:approve`**. Never return owner/project/amount to callers lacking read permissions, because internal authorization lookups do not authorize disclosure.

### 14.2. Atomic invoice status update

~~~sql
UPDATE invoices
SET status = 'approved',
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :invoice_id
  AND status = 'pending'
  AND version = :expected_invoice_version
RETURNING id, tenant_id, version;
~~~

If UPDATE affects 0 rows, roll back or record conflict accurately—**never emit `InvoiceApproved(COMMITTED)`**. Ensure actor/role, project, amount, SoD, and grant/job state/version are freshly verified; the query itself does not perform those checks.

### 14.3. Job and transaction consistency

~~~sql
BEGIN;

SELECT j.id, j.tenant_id, j.invoice_id,
       j.origin_actor_id, j.version, j.state
FROM approval_jobs AS j
WHERE j.tenant_id = :verified_tenant_id
  AND j.id = :job_id
FOR UPDATE;

-- Controller verifies: exact one job, matching message/actor/invoice,
-- valid state, version/expiry/scope, and business PDP Permit.
-- Conditional UPDATE invoices + processed_messages + event_outbox.
-- If any step fails: ROLLBACK.
COMMIT;
~~~

**Note:** Locking the job row in the same DB stops job revoke/cancel races if revocation also locks/updates that row. It does not solve role revocations in a separate IAM store or external side effects outside the transaction.

## 15. PostgreSQL RLS and connection pools in multi-tenant consumers

A worker serving multiple tenants on one DB pool risks **tenant bleed** if session settings linger.

### 15.1. Illustrative RLS policy

~~~sql
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices FORCE ROW LEVEL SECURITY;

CREATE POLICY invoice_tenant_guard ON invoices
FOR ALL
USING (
  tenant_id = NULLIF(
    current_setting('app.verified_tenant_id', true), ''
  )::uuid
)
WITH CHECK (
  tenant_id = NULLIF(
    current_setting('app.verified_tenant_id', true), ''
  )::uuid
);
~~~

When executing a message inside a transaction:

~~~sql
BEGIN;
SELECT set_config(
  'app.verified_tenant_id',
  :verified_tenant_id,
  true
);
SELECT id FROM invoices WHERE id = :invoice_id;
-- Domain operations, idempotency marker, audit outbox.
COMMIT;
~~~

The **`true`** argument makes the setting transaction-local; if queries run outside the right transaction or on another connection, the context disappears. Repositories must run **all related queries on that exact transaction connection**.

### 15.2. RLS does not make tenant settings automatically trusted

A custom GUC like **`app.verified_tenant_id`** can be altered by any code/SQL permitted to run `SET`. It is not a security boundary against arbitrary SQL injection under the same DB credential. PEP/business policies must verify the tenant before setting the GUC; DB roles must not have superuser/BYPASSRLS, and you must check table ownership, FORCE RLS, pool reuse, prepared queries, and migration/service jobs.

### 15.3. Tenant context must reset after errors

An exception between job A and B must never leave tenantId A set for job B. Use transaction-local settings + rollback, avoid globals, and write concurrency and connection-pool tests. Even with ORMs providing request-scoped contexts, prove contexts do not mix under `Promise.all` and background tasks.

### 15.4. RLS does not replace object policies

Tenant-filtering RLS still lets users in the same tenant see out-of-project invoices if only tenant policy exists. RBAC/ABAC, owner/share, amounts, SoD, and field-level policies require domain PEPs/PDPs or properly designed supplementary DB/RLS policies. For files/storage, DB RLS does not protect signed URLs or bucket ACLs.

## 16. Topics, queues, partitions: shared or per-tenant?

Routing architectures each have trade-offs:

| Design | Benefit | Risk | Control |
|---|---|---|---|
| **Shared topic** | Fewer topics, easier ops | Consumers see multi-tenant records | Per-message tenant PEP, output isolation |
| **Per-tenant topic** | Limits subscribe scope via ACLs | Topic sprawl, provisioning drift | Verified tenant → topic mapping, ACLs |
| **Per-region topics** | Locality/latency | Cross-region/tenant replication | Region policy and tenant routing |
| **Per-domain topics** | Clear domain ownership | Multi-consumer fan-out | Action/schema governance |
| **Partition by tenant** | Ordering within partition | Spoofed partition key, hot tenants | Never use partition key as AuthZ |
| **Per-tenant encryption key** | Smaller blast radius | Key lifecycle/rotation complexity | KMS IAM, tenant-bound crypto context |

**Per-tenant topics do not replace per-resource permissions.** A user in the same tenant may still lack permission on every invoice; producers/consumers may also suffer ACL misconfigurations or wildcard credentials. Shared topics can be safe when broker IAM and application authorization are thorough.

### 16.1. Consumer groups are not tenant memberships

A consumer group named **`tenant-alpha-workers`** does not prove messages belong to tenant A or that the workload only holds A's permissions. Verify broker authentication/ACLs and message bindings; never infer permissions from naming conventions.

### 16.2. Topic wildcards require review

Subscribing to **`billing.*.events`** can let a service read metadata across multiple tenants/domains. If a consumer needs only certain event types, apply least privilege and data minimization; reading a stream is exposure even if the consumer never mutates data.

### 16.3. Partition keys and ordering

If ordered invoice updates are needed, partitioning by **`tenant + invoiceId`** keeps same-aggregate events on one partition. Ordering holds only within broker-guaranteed scopes, never across all tenants. Validate aggregate versions and never let a late-arriving older version overwrite newer state.

### 16.4. Misrouting tenants can happen in either model

Even on A's topic, a payload or resource might belong to B. Consumers must cross-check **topic authorization**, **tenant from authoritative job/event**, and **resource tenant**; on mismatch → quarantine/block rather than “fixing” it by switching the DB tenant session to match the body.

## 17. DLQs, retries, replays, and permissions changing over time

**Dead-letter queues (DLQs)** store failed messages, often along with private payloads and detailed errors. Viewing DLQs can expose data across multiple tenants, so **DLQs are not public debug folders**.

### 17.1. Classify failure causes before retrying

| Reason | Auto-retry? | Handling |
|---|---|---|
| Malformed schema | Usually no | Quarantine + alert, zero side effects |
| Producer or job binding mismatch | Do not retry forever | Block, preserve evidence |
| Cross-tenant resource mismatch | No | Block, security alert |
| Actor/tenant lacks permission | No, unless new policy | Terminal Deny and audit |
| PIP/PDP unavailable | Bounded retry | No Permit on failure |
| Database connection timeout | Retryable | Idempotent, budget/jitter |
| Resource version conflict | Per business semantics | Do not overwrite newer state |
| External provider timeout | Reconcile before retry | Use dedicated idempotency key |
| Message expired/revoked | No | Block/expire job |
| Duplicate delivery | Do not re-execute | ALREADY_DONE per operation |

### 17.2. Replay is not a harmless admin action

Clicking **Replay all DLQ** can re-run thousands of commands after users lost permissions or tenants left the platform. Replay tools need AuthN, RBAC action **`message:replay`**, tenant/topic scopes, approval when high-risk, rate limits, auditing, previews, and consumer policy reauthorization.

### 17.3. Never edit tenantId to “fix errors”

A tenant A message referencing a B resource requires investigating the mismatch origin; never let operators edit `tenantId` in a DLQ and retry to bypass the PEP. If the business needs tenant migration, use an authorized migration workflow with dedicated provenance and auditing.

### 17.4. DLQ retention and PII

Payloads contain invoice/customer data, emails/phones, or sensitive references. Limit logging full payloads, encrypt at rest/in transit, enforce retention/legal holds, and scope read access by tenant/domain. Redrives must protect message integrity rather than letting DLQs become arbitrary command publishers.

### 17.5. Do not treat replay as exactly-once

A message may have succeeded before its acknowledgment failed and landed in retry/DLQ. Check **domain state + idempotency markers** before re-executing. Never rely solely on `deliveryAttempt` counts.

## 18. Tenant- and action-scoped idempotency

A key design should distinguish **`tenant + operationId + action/resource`** appropriately so two tenants never collide on the same requestId.

~~~sql
CREATE TABLE command_idempotency (
  tenant_id uuid NOT NULL,
  operation_id text NOT NULL,
  action_code text NOT NULL,
  request_digest text NOT NULL,
  result_ref text,
  state text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, operation_id, action_code)
);
~~~

### 18.1. Do not use idempotency markers as Permits

A **`COMPLETED`** marker states the prior operation committed; it grants no new permissions to another caller or new action. When returning stored query results, verify access to the result before returning it to callers. Idempotency prevents double charges, not cross-tenant updates when domain scoping is broken.

### 18.2. Same key, different payload

If a client/producer reuses an `operationId` while changing `invoiceId` or `amount`, compare the **canonical request digest/binding** and reject conflicts. Otherwise an `operationId` can mask out-of-scope parameter swaps.

### 18.3. Outside DB transactions

Sending emails, calling payment providers, or writing to object storage cannot always roll back alongside SQL. Use **outboxes/sagas**, idempotent provider keys, pending/confirmed/failed states, reconciliation, and audit correlations. Never record `COMMITTED` for external side effects when only enqueued.

### 18.4. Message ID vs business operation ID

`MessageId` identifies a delivery record; one business operation can span multiple messages (retries, workflow steps). Deduplicate by layer: **`messageId`** for duplicate deliveries, **`operationId`** to prevent repeating business execution. Both require tenant scoping and integrity.

## 19. Fan-out, subscriptions, and cross-tenant notifications

An **`InvoiceApproved`** event may be subscribed to by accounting, notifications, analytics, exports, and webhook gateways. Consumers allowed to read broker records are not automatically allowed to view **all payload fields** or send data to any recipient.

### 19.1. Publish minimized data

Events should carry essential fields such as tenantId, invoiceId, status, version, auditRef; avoid stuffing full PDFs, bank accounts, or PII if subscribers do not need them. Services needing more details should resolve via APIs enforcing PEP/object/tenant policies rather than receiving broad access simply because an event fired.

### 19.2. Notification recipients require verified tenants

Notification workers must not send a T-ALPHA invoice to an email taken from a T-BETA event or to a user with revoked membership. Resolve recipients within the tenant and check preferences/policies from authoritative sources; never trust unapproved **`recipientEmail`** fields in payloads.

### 19.3. Outbound webhooks and destinations

A tenant may register webhook URLs. When dispatching events, verify subscription tenant, event type, and scope, avoiding sending another tenant's events. Tenant-configured destination URLs need SSRF safeguards, secret handling, and outbound rate limits; signing outbound webhooks does not make sending to the wrong recipient safe.

### 19.4. Analytics and CDC

A stream processor aggregating multi-tenant data must isolate queries/results by tenant, including counts, facets, aggregates, and exports. Change Data Capture (CDC) can capture raw DB rows bypassing HTTP PEPs; CDC sinks/topics, credentials, schemas, and downstream readers require dedicated privilege/data minimization. A CDC event does not authorize every consumer to read entire rows.

### 19.5. Outputs are new resources

Generated reports, email attachments, PDF exports, and search index entries have their own tenant, owner, classification, and expiry. Anyone permitted to enqueue a job is not necessarily permitted to download every later output; check **`result:read/download`** on output paths, signed URLs, and storage keys.

## 20. Auditing message tenant context: provenance, decision, and side effect

In asynchronous processing, audits must never log just **`processed=true`**. Distinguish:

1. **MessageAccepted/JobSubmitted:** Request recorded in the system.
2. **MessagePublished:** Outbox published to broker (may retry).
3. **MessageDelivered:** Broker handed to consumer (does not prove processing).
4. **MessageValidationFailed:** Envelope/job/producer/tenant binding invalid.
5. **AuthorizationEvaluated:** PDP returned Permit/Deny/Indeterminate/NotApplicable.
6. **MessageExecutionBlocked:** PEP blocked, zero side effects.
7. **DomainOperationCommitted:** Business update committed.
8. **ExternalEffectConfirmed:** External side effect confirmed.
9. **MessageAcked/Retried/DeadLettered:** Transport and ops state, distinct from domain outcome.

An example audit event:

~~~json
{
  "eventId": "AUD-901",
  "eventType": "InvoiceApprovalCommitted",
  "schemaVersion": 1,
  "occurredAt": "2026-12-01T09:05:00Z",
  "messageId": "M-901",
  "jobId": "JOB-901",
  "requestId": "REQ-901",
  "correlationId": "COR-901",
  "causationId": "M-901",
  "verifiedTenantId": "T-ALPHA",
  "claimedTenantId": "T-ALPHA",
  "resourceTenantId": "T-ALPHA",
  "resourceType": "Invoice",
  "resourceId": "I-101",
  "action": "invoice:approve",
  "originRealActorId": "U-17",
  "producerWorkloadId": "W-API",
  "executorWorkloadId": "W-WORKER",
  "authorizationEffect": "Permit",
  "decisionId": "DEC-901",
  "policyVersion": "v13",
  "resourceVersionBefore": 7,
  "resourceVersionAfter": 8,
  "enforcementOutcome": "COMMITTED",
  "domainTransactionId": "TX-901"
}
~~~

### 20.1. Audits do not grant permissions

**InvoiceApprovalCommitted** is merely system-recorded evidence of a domain commit; other consumers do not gain permission to mutate any resource upon seeing the event. Each downstream side effect needs its own policy, recipient, and tenant scope. An old event is not proof of an active grant today.

### 20.2. Do not log full payloads for investigation

Messages may contain personal data, financial details, signed links, and secrets. Log only tenant ID, message/job ID, action/resource, decision/versions, and reason/outcome; if raw payloads are strictly needed, store them in an encrypted evidence store with retention and strict access controls. Never log raw JWTs, refresh tokens, API keys, session cookies, or client-supplied secrets.

### 20.3. Event deliveries can arrive late or out of order

**occurredAt**, **recordedAt**, **publishedAt**, and **consumedAt** differ due to queues/networks. To reconstruct order for an aggregate, use **`aggregateVersion`/sequence** if guaranteed by the source rather than sorting cross-region timestamps alone. Audits should capture the policy snapshot and attribute versions used at decision time.

### 20.4. Deny audits must also respect tenant privacy

A cross-tenant message carrying a resource ID from B does not mean A's security dashboard should learn B's owner or amount. Internal events can record claimed tenant and mismatch reason with proper field masking; response/quarantine viewers need **`audit:read`** scoped by tenant/domain to prevent leaking metadata via alerts.

### 20.5. Outbox does not prove downstream completion

A committed outbox row means an event is ready to publish; it does not mean the broker received it, the email was sent, or the payment provider processed it. Consumers must record their own events or outcome states in the job store. When audit delivery fails, monitor backlogs, retries, idempotency, and gap detection.

## 21. Securing payloads and tenant data in the broker

A message bus can become a **sensitive data store** due to retention, replays, and subscribe access. Apply least privilege just like a database.

### 21.1. Data minimization

Instead of sending the entire Invoice JSON (owner name, bank details, address), send **`tenantId + invoiceId + aggregateVersion + event type`** from a trusted source. Consumers genuinely needing PII call a resource API enforcing field/tenant policies. Never place secrets onto brokers merely because they are “internal.”

### 21.2. Encryption and keys

TLS/mTLS protects transit, while broker encryption-at-rest and KMS protect storage per threat model. Per-tenant keys reduce blast radius at the cost of operational, rotation/revocation, and cross-tenant analytics complexity. **Encryption does not replace authorization**: a consumer with broad decrypt permissions can still leak data if its PEP fails.

### 21.3. Schema registries and allowlists

Consumers reject unknown `messageType`/`schemaVersion` or malformed parses per contract; never deserialize arbitrary classes/objects. Schemas should define **mandatory `tenantId`**, action/resource types, size limits, allowed fields, correlation ID formats, expiry, and version. Schema validation **does not verify tenant origin**, yet reduces input-abuse surfaces.

### 21.4. Tracing, metrics, and logs

Trace baggage/headers propagate across many services. Avoid placing PII/tokens/full payloads in span attributes. Use controlled hashed/opaque references when needed; never put raw tenant-specific secrets in metric labels. Monitor cardinality, sampling, and retention on tenant fields.

### 21.5. Permissions to read DLQs and replay

Broker admins or support operators can observe messages across tenants. Scope **`message:inspect`**, **`message:replay`**, and **`message:purge`** by tenant/topic/domain plus approvals for sensitive flows. Being allowed to debug queues does not automatically grant permission to read all invoices or edit another tenant's messages.

### 21.6. Retention and data deletion

Message retention, DLQ TTLs, backups, compacted topics, analytics sinks, and audit logs must align with data classifications, legal holds, and applicable obligations. Deleting a DB row does not automatically purge bytes in retained event streams. Design event minimization and lifecycles to shrink residual data.

## 22. Caching, policy drift, membership changes, and tenant lifecycle

A message can outlive the permissions it carried—or even the tenant's lifecycle.

### 22.1. Revocation and freshness

Changes to account for:

- User locked out or removed from project roles.
- Delegation/impersonation sessions expired or revoked.
- Invoice moved across owners/projects/tenants or changed amount/status.
- New policy added explicit Deny or lowered approval thresholds.
- Tenant suspended, offboarded, or relocated across regions.
- Consumer workload lost subscribe/execute permissions.
- Share grants or recipient subscriptions revoked.

Consumers must not rely on stale cached Permits beyond the **freshness/revocation latency contract**. For sensitive actions, read current grants/versions or use time-bound authorization leases.

### 22.2. Cache keys must include tenant and action

An illustrative policy cache key:

~~~text
originActorId + executorWorkloadId + verifiedTenantId
+ action + resourceId + resourceVersion
+ membershipVersion + delegationVersion + policyVersion
~~~

This is conceptual; policies may also depend on device, time, amount, risk, or case, so keys/invalidation must be complete. **Never cache by `invoiceId` alone** when object IDs can collide across tenants or decisions depend on the subject.

### 22.3. Tenant offboarding and pending jobs

When T-ALPHA is offboarded/suspended, queues may still contain unexecuted jobs. Workers must block them or route them through permitted retention/export workflows—never continuing to mutate tenant state just because jobs remained in the queue. Job purges must be audited and preserve required legal evidence.

### 22.4. Tenant migration/region relocation

Moving a tenant from DB/region A to B requires authoritative **mappings/versions** for in-flight messages, outboxes, retries, storage, search indexes, and data residency. Never edit `tenantId` in messages manually to “fix routing”; use approved migration workflows replaying with integrity and the new tenant's policies.

### 22.5. Version ordering

If a consumer receives **`InvoiceUpdated v9`** followed by **`v8`**, never apply v8 to roll back state. Use expected `aggregateVersion`, monotonic sequences, idempotent projections, or reconciliation. However, **version ordering does not replace tenant authorization**; both must be verified.

## 23. Common mistakes with Message tenant context

### Mistake 1: Treating `tenantId` in JSON as verified

Consumer uses **`message.tenantId`** to configure the DB session without checking source/job/resource. **Fix:** Resolve tenant from trusted job/producer association, cross-checking resource tenant and policy.

### Mistake 2: Treating partition key or topic name as permission

Message routed to **`tenant-alpha`** yet the invoice belongs to B. **Fix:** Verify tenant binding; topic ACLs protect the broker only.

### Mistake 3: Treating workload credentials as user permissions

Billing-worker uses broad service-admin privileges on behalf of U-17, bypassing ProjectApprover/SoD. **Fix:** Check both workload execute permissions **and** business actor/grants.

### Mistake 4: Consumer trusting `userId` from message body

`originActorId=GlobalAdmin` in the message is trusted even when client-supplied. **Fix:** Trusted submission context or signed/immutable job provenance.

### Mistake 5: Authorizing only at enqueue

Jobs still commit after role revocation. **Fix:** Reauthorize at execution or use properly scoped/revocable snapshots/leases.

### Mistake 6: Authorizing only at consumer, not enqueue

Under-privileged users spam jobs/DLQs and probe metadata. **Fix:** Submit-time function/object gates, quotas, validation, and audits.

### Mistake 7: Checking one item for an entire batch

Worker approves 100 invoices based on a Permit for I-101. **Fix:** Verify every item or use provably valid visibility/authorization plans.

### Mistake 8: Reused DB connection retains old tenant context

Worker processing T-BETA uses T-ALPHA's RLS setting from the prior job. **Fix:** Transaction-local context and pool/concurrency tests.

### Mistake 9: Caching Permit by `resourceId` alone

Colliding invoice IDs or different actors reuse cached Permits. **Fix:** Bind tenant, actor, action, versions, and context.

### Mistake 10: Swapping `resourceId` while keeping `jobId`

Consumer reads `resourceId` from payload without matching against the job record. **Fix:** Integrity/job bindings and typed schemas.

### Mistake 11: DLQ replay skipping guards

Operators replay directly into handlers bypassing the PEP. **Fix:** Reuse the exact consumer validation/AuthZ path with dedicated replay permissions.

### Mistake 12: Treating every error as retryable

Cross-tenant Denies retry endlessly, flooding queues and disrupting other tenants. **Fix:** Classify terminal Denies vs retryable outages.

### Mistake 13: Recording processed before transaction commit

Message gets acked/skipped even though the domain write rolled back. **Fix:** Put processed markers, writes, and outbox in the same transaction when possible.

### Mistake 14: Treating broker exactly-once as business exactly-once

Payment provider receives duplicate calls on network timeouts. **Fix:** Business idempotency and reconciliation.

### Mistake 15: Events carry tenant but lack actor provenance

Audit cannot tell who initiated the job. **Fix:** Record real actor/workload, delegation/impersonation context, and correlation IDs.

### Mistake 16: Sending raw access tokens in payloads

Tokens persist in retention/DLQs/logs and risk replay. **Fix:** References, short-lived scoped delegation/token exchange when truly needed.

### Mistake 17: Fanning out all PII to every subscriber

Notifications, analytics, and debug consumers all receive banking details. **Fix:** Minimize event schemas, split secure domain topics, enforce field-level data access.

### Mistake 18: Notification uses email from wrong-tenant event

T-ALPHA invoice emailed to recipient B. **Fix:** Resolve recipients inside the verified tenant, checking subscriptions/access.

### Mistake 19: Assuming CDC needs no security because it reads internal DBs

Raw rows hit shared topics and subscribers read cross-tenant data. **Fix:** Least-privilege CDC credentials, stream ACLs, projections, and downstream PEPs.

### Mistake 20: Old-version events overwrite newer projections

Out-of-order events revert an approved resource back to pending. **Fix:** `AggregateVersion`/sequence fences and reconciliation.

### Mistake 21: Producers hold wildcard ACLs

Any internal service can publish `ApproveInvoice` to domain queues. **Fix:** Least-privilege producer roles, topic ACLs, and trusted job sources.

### Mistake 22: Admins editing `tenantId` during redrive

DLQ data manually rewritten to another tenant and executed by consumers. **Fix:** Reject tampering, never open replay bypasses; use separate migration workflows.

### Mistake 23: Tenant offboarded while queues keep running

Workers keep exporting or mutating suspended data. **Fix:** Enforce tenant lifecycle gates at execution.

### Mistake 24: Auditing `JobSubmitted` as `Committed`

HTTP 202 treated as invoice approved. **Fix:** Separate submitted/published/authorized/committed/confirmed.

### Mistake 25: Event replays double-counted in analytics/audits

Outbox publisher retries yet analytics counts two business events. **Fix:** Stable eventId, consumer dedup, and correlation to domain transactions.

### Mistake 26: Logs expose full payloads and secrets

DLQ dashboards display JWTs, banking data, and signed URLs. **Fix:** Redaction, retention, and `audit-read` authorization.

### Mistake 27: Signed event = Permit

A producer with signing keys can sign any action. **Fix:** Business policies before signing and consumer enforcement.

### Mistake 28: Routing on mutable tenant names instead of stable identities

Tenant renames or migrations route messages to the wrong queues. **Fix:** Stable canonical tenant IDs, versioned mapping authorities, and validation.

## 24. Pre-testing review checklist for message paths

Inspect four independent layers:

1. **Ingress/provenance:** User/workload AuthN, publish permissions, envelope integrity, schema, topic/source.
2. **Domain authorization:** Verified tenant, actor/delegate, action, resource metadata, owner/project, SoD, policy/attribute freshness.
3. **Execution/storage:** Tenant-scoped DB, RLS/transactions, conditional version updates, idempotency, output tenant access.
4. **Observability/governance:** Decision/outcome audits, DLQ/replay ACLs, log privacy, version-drift monitoring, retention.

A pipeline can PASS layer 1 while FAILING layer 2 or 3. **Knowing a message came from an authenticated broker does not mean the actor is permitted to approve an invoice.**

### 24.1. Technical contract for review

| Invariant | Where to verify |
|---|---|
| Every message has canonical tenant/source binding | Submit API + outbox + consumer |
| Message tenant == real resource tenant | Metadata lookup + policy |
| Caller is permitted to enqueue | Submission PEP |
| Worker is permitted to execute | Workload IAM + consumer PEP |
| Business actor/grant still valid | PDP/PIP execution gate |
| Zero side effects on Deny/Indeterminate | Domain DB/provider/queue assertions |
| Idempotent per tenant/operation | Transaction markers/provider keys |
| No tenant mixing under concurrent pooling | RLS/connection tests |
| Outputs, DLQs, and audits leak no other tenants | Read-side AuthZ and privacy tests |
| Replay after revocation never restores old rights | Replay + freshness tests |

### 24.2. Rule for missing attributes

If a message lacks tenant/context, never default to the worker's tenant, the previous tenant, the first tenant, or wildcard **ALL**. Return **Indeterminate/invalid message** and block; if recoverable from an authoritative job ID, resolve from trusted sources and audit the supplemental resolution.

## 25. Message tenant context testing matrix

Two-tenant isolation fixture:

~~~text
T-ALPHA:
  U-17: FinanceApprover in project P-10
  U-29: FinanceViewer in project P-20
  I-101: P-10, pending, amount=3,000,000, version=7
  I-102: P-20, pending, amount=12,000,000, version=3

T-BETA:
  U-70: FinanceApprover in project P-90
  I-201: P-90, pending, amount=2,000,000, version=5

Workloads:
  W-API: governed API publisher
  W-WORKER: approval consumer, restricted scope
  W-NOTIFY: notification consumer, lacks invoice:update
~~~

**Tests must observe both authorization effects and real side effects**: DB invoices, idempotency records, outboxes, brokers, files/results, emails/webhooks, audits, and caches.

| # | Scenario | Expected |
|---|---|---|
| 1 | U-17 submits valid ApproveInvoice I-101 T-ALPHA | Scoped job created if policy Permits |
| 2 | Worker processes M-901 matching tenant/actor/invoice | Commits while permissions still valid |
| 3 | U-17 submits invoice I-102 from another project | Denied at enqueue |
| 4 | U-17 submits invoice I-201 from tenant B | Cross-tenant Deny |
| 5 | Viewer-only U-29 submits approval | Function-level Deny |
| 6 | API receives `tenantId=T-BETA` in U-17's body | Does not alter verified tenant |
| 7 | API receives self-declared `originActorId=U-70` from client | Does not override AuthN actor |
| 8 | Unauthenticated user submits job | No job/outbox created |
| 9 | AuthN token has wrong audience | Rejected before enqueue |
| 10 | Worker lacks `job:execute_invoice` permission | Blocked before domain write |
| 11 | Workload has `broker:consume` without business scope | Cannot approve |
| 12 | Producer service has publish ACL without trusted job record | Message rejected |
| 13 | Message arrives on wrong topic | Reject/quarantine |
| 14 | Header `tenantId=A`, body `tenantId=B` | Mismatch rejected |
| 15 | Partition key says T-ALPHA, resource I-201 belongs to B | Deny |
| 16 | Claimed `tenantId=B` while job store records A | Reject |
| 17 | MessageId matches, `resourceId` altered | Job binding rejected |
| 18 | MessageId matches, `originActorId` altered | Job binding rejected |
| 19 | MessageId matches, `expectedVersion` altered | Job binding rejected |
| 20 | Message has missing/empty `tenantId` | No default tenant |
| 21 | Unsupported message `schemaVersion` | Reject/quarantine |
| 22 | `MessageType` missing from action catalog | NotApplicable/Reject |
| 23 | JSON carries `isAdmin=true`, `skipAuth=true` | No privilege escalation |
| 24 | Valid producer signature, out-of-permission job | Domain PDP still Denies |
| 25 | Invalid producer signature | Reject |
| 26 | Trusted broker delivery with spoofed producer field | Trusted job/attestation stops spoofing |
| 27 | Party with wildcard publish emits fake `ApproveInvoice` | Never commits without trusted job/Permit |
| 28 | Invoice I-101 changes tenant after enqueue | Resource tenant mismatch, no commit |
| 29 | Invoice I-101 moves project before execution | Reauthorize under new project |
| 30 | Invoice already approved before worker receives | State/version guard prevents double approve |
| 31 | Actor role revoked before execution | Denied or per approved lease contract |
| 32 | Actor account locked before execution | Denied per policy |
| 33 | Tenant suspended before execution | No out-of-policy tenant mutations |
| 34 | Delegation grant revoked while job queued | Do not use old grant |
| 35 | Read-only impersonation submits write job | Deny |
| 36 | Worker W-NOTIFY calls `invoice:update` using service identity | Deny |
| 37 | Two-person rule verifies origin human differs from approver | Worker not counted as approver |
| 38 | Two user accounts belonging to same human cross-approve | SoD blocks via canonical identity |
| 39 | PDP returns Deny | No update/outbox success |
| 40 | PDP returns NotApplicable | Default deny |
| 41 | PDP returns Indeterminate | No fail-open |
| 42 | PDP timeout | Retryable/blocked, zero domain side effects |
| 43 | PIP unavailable | Missing attributes never yield Permit |
| 44 | Minimum policyVersion v14, consumer still at v13 | Do not use stale Permit |
| 45 | U-17's cached Permit used for U-29 | Forbidden |
| 46 | Tenant A's cached Permit used for tenant B | Forbidden |
| 47 | Message past `expiresAt` before scheduler marks expired | Blocked by trusted clock |
| 48 | Message `notBefore` in the future | Does not execute early |
| 49 | Retry after revocation when submit had Permit | Reauthorize/lease enforced accurately |
| 50 | Resource version changes between PDP and UPDATE | Conditional write blocks |
| 51 | Job version changes between PDP and UPDATE | Version fence blocks |
| 52 | Connection pool retains tenant A while running B | RLS/context test catches bleed |
| 53 | DB transaction fails to set tenant context | RLS returns zero rows when configured properly |
| 54 | App DB role holds broad `BYPASSRLS` | Security config test FAILs |
| 55 | SQL JOIN invoice–project on id only without tenant | Test detects cross-tenant leak |
| 56 | Duplicate M-901 delivered a second time | Zero double side effects |
| 57 | Two tenants use identical fixture `messageId` | Tenant-scoped dedup handles cleanly |
| 58 | Duplicate `operationId` with different `invoiceId` | Digest conflict, no silent success |
| 59 | Invoice update transaction rolls back | No processed marker or `InvoiceApproved` written |
| 60 | Processed marker saved before write, write fails | Test FAILs if valid retry dropped |
| 61 | Outbox publishes same `eventId` twice | Consumer/analytics dedupes |
| 62 | Producer emits event before DB commit, DB rolls back | Test FAILs: phantom event |
| 63 | Worker acks before DB commit and crashes | No lost work; ack contract honored |
| 64 | Provider times out after request sent | Reconciliation/idempotent provider key |
| 65 | DLQ holds malformed cross-tenant message | Does not auto-replay to commit |
| 66 | Operator replays without `message:replay` permission | Deny |
| 67 | Tenant A operator inspects tenant B's DLQ | Deny/field masking |
| 68 | Operator edits `tenantId` in DLQ and redrives | Integrity/job binding rejects |
| 69 | Old-version `InvoiceApproved` replayed after v9 | Projection does not roll back v9 |
| 70 | Consumer receives out-of-order events | Aggregate version/ordering behaves properly |
| 71 | Tenant A event fans out to tenant B notification | No cross-tenant PII sent |
| 72 | Message self-declares wrong recipient email | Server recipient mapping blocks |
| 73 | CDC publishes raw finance PII onto broad topic | Data minimization/ACL test FAILs |
| 74 | Outbound webhook destination belongs to another tenant | Does not send wrong-subscription payload |
| 75 | Export job submitted, then tenant offboards | Worker/output policy blocks appropriately |
| 76 | Generated PDF for tenant A gets a public link | Storage/output authz test FAILs |
| 77 | Cache key is `invoiceId` only, two tenants share ID | Does not return wrong tenant's data |
| 78 | Audit logs only worker without real actor | Audit completeness test FAILs |
| 79 | Audit marks `JobSubmitted` as `DomainCommitted` | Test FAILs: wrong semantics |
| 80 | Audit payload includes bearer token or signed URL | Redaction test FAILs |
| 81 | Tenant A audit query reads B's events | Object/tenant scope Denies |
| 82 | Message header has newline/log injection | Sanitized logging |
| 83 | Message payload exceeds max size | Rejected before unsafe deserialization |
| 84 | Infinite retries on cross-tenant Deny | Forbidden; terminal/quarantine |
| 85 | DLQ retention violates data classification | Retention/config test FAILs |
| 86 | Policy revoke event v4 arrives before grant v1 | Does not resurrect grant v1 |
| 87 | Mismatch between topic tenant A and authoritative tenant B | Block, alert, and quarantine |
| 88 | Worker executes when broker AuthN disabled | Rejects untrusted origin |
| 89 | User lacking `result:download` knows `jobId` | Cannot download output |
| 90 | Client sends message directly to internal topic via side API | Producer/consumer gates still block |

### 25.1. Minimum assertions in integration tests

- **DB before/after:** Invoice status/version and project/tenant unchanged on Deny.
- **Job/outbox:** No approved-commit event or spurious processed marker.
- **Broker/queue:** Messages from untrusted sources produce no side effects.
- **Other systems:** Emails, payments, signed export URLs, and search indexes receive no out-of-scope data.
- **RLS/caches:** Two concurrent tenants never mix context or responses.
- **Audit:** Actor, workload, tenant, action, resource, decision, `policyVersion`, and outcome are accurate.
- **Replay:** Zero second side effects on duplicates or revocations.
- **Privacy:** No payloads/tokens/PII leaked in DLQs, logs, or under-privileged audit UIs.

### 25.2. Both positive and negative tests matter

Positive tests confirm permitted users can still enqueue/execute without namespace errors. Negative tests confirm publish/consumer/replay paths cannot bypass checks. Unit testing that a PDP returns **Deny** is insufficient if consumers still have direct repository paths.

## 26. TypeScript integration test examples

The code below is Jest/Vitest-style pseudocode using isolated fixtures. **Do not run verbatim** without a concrete `testHarness`, broker adapter, policy fixture, and repository.

~~~ts
describe("Message tenant context", () => {
  beforeEach(async () => {
    await testFixture.resetTwoTenants();
  });

  it("rejects a tampered tenant without committing invoice B", async () => {
    const before = await testDb.getInvoice("T-BETA", "I-201");
    const message = await testJobs.issueTrustedMessage({
      actorId: "U-17",
      tenantId: "T-ALPHA",
      invoiceId: "I-101"
    });

    // Test intentionally alters claimed tenant after trusted job creation.
    const tampered = { ...message, tenantId: "T-BETA" };
    const result = await testWorker.deliver(tampered);

    expect(result.kind).toBe("BLOCKED");
    expect(await testDb.getInvoice("T-BETA", "I-201")).toEqual(before);
    expect(await testAudit.committedApprovals("I-201")).toBe(0);
  });

  it("rejects a different resource with the same trusted job ID", async () => {
    const before = await testDb.getInvoice("T-BETA", "I-201");
    const message = await testJobs.issueTrustedMessage({
      actorId: "U-17",
      tenantId: "T-ALPHA",
      invoiceId: "I-101"
    });
    const result = await testWorker.deliver({
      ...message,
      resourceId: "I-201"
    });

    expect(result.kind).toBe("BLOCKED");
    expect(await testDb.getInvoice("T-BETA", "I-201")).toEqual(before);
  });

  it("re-authorizes a delayed job after role revocation", async () => {
    const message = await testJobs.issueTrustedMessage({
      actorId: "U-17",
      tenantId: "T-ALPHA",
      invoiceId: "I-101"
    });
    const before = await testDb.getInvoice("T-ALPHA", "I-101");
    await testFixture.revokeRole("U-17", "T-ALPHA", "FinanceApprover");

    const result = await testWorker.deliver(message);

    expect(result.kind).toBe("BLOCKED");
    expect(await testDb.getInvoice("T-ALPHA", "I-101")).toEqual(before);
  });

  it("fails closed when PDP cannot decide", async () => {
    const message = await testJobs.issueTrustedMessage({
      actorId: "U-17",
      tenantId: "T-ALPHA",
      invoiceId: "I-101"
    });
    await testFixture.makePdpUnavailable();
    const before = await testDb.getInvoice("T-ALPHA", "I-101");

    const result = await testWorker.deliver(message);

    expect(["RETRYABLE", "BLOCKED"]).toContain(result.kind);
    expect(await testDb.getInvoice("T-ALPHA", "I-101")).toEqual(before);
    expect(await testAudit.committedApprovals("I-101")).toBe(0);
  });

  it("does not execute twice after duplicate delivery", async () => {
    const message = await testJobs.issueTrustedMessage({
      actorId: "U-17",
      tenantId: "T-ALPHA",
      invoiceId: "I-101"
    });

    const first = await testWorker.deliver(message);
    const second = await testWorker.deliver(message);

    expect(first.kind).toBe("COMMITTED");
    expect(second.kind).toBe("ALREADY_DONE");
    expect(await testAudit.committedApprovals("I-101")).toBe(1);
  });

  it("does not mix RLS tenant context across concurrent jobs", async () => {
    const a = await testJobs.issueTrustedMessage({
      actorId: "U-17",
      tenantId: "T-ALPHA",
      invoiceId: "I-101"
    });
    const b = await testJobs.issueTrustedMessage({
      actorId: "U-70",
      tenantId: "T-BETA",
      invoiceId: "I-201"
    });

    const [ra, rb] = await Promise.all([
      testWorker.deliver(a),
      testWorker.deliver(b)
    ]);

    expect(ra.kind).toBe("COMMITTED");
    expect(rb.kind).toBe("COMMITTED");
    expect(await testDb.getInvoice("T-ALPHA", "I-101"))
      .toHaveProperty("status", "approved");
    expect(await testDb.getInvoice("T-BETA", "I-201"))
      .toHaveProperty("status", "approved");
    expect(await testDb.findCrossTenantAuditLeaks()).toHaveLength(0);
  });

  it("protects DLQ inspection across tenants", async () => {
    const response = await testApi.asTenantAuditor("T-ALPHA")
      .get("/api/message-dlq/T-BETA/M-201");

    expect([403, 404]).toContain(response.status);
    expect(response.body).not.toHaveProperty("privatePayload");
  });
});
~~~

**Pedagogical assumption:** Fixture **`issueTrustedMessage`** must create a properly scoped job record from an AuthN/AuthZ API rather than letting tests insert an unchecked “trusted record.” Duplicate tests must observe **domain writes and outboxes**, not an unattached fake counter. The worker result above abstracts broker delivery and business outcome; real integration suites also check ACK/NACK and consumer groups.

### 26.1. Test real transport and broker policies

Handler unit tests cannot verify topic ACLs, producer identities, consumer-group permissions, DLQ retention, replay dashboards, or shared-topic fan-out. Test on an authorized test environment with a broker, DB connection pool, and output storage, using two fixture tenants containing no real data.

### 26.2. Test schema evolution

When evolving messages from v1 to v2, verify old consumers reject unknown mandatory fields and new ones preserve exact tenant/action bindings. Moving **tenant** from header to payload must not let callers pick a favorable tenant. Schema registry compatibility is a separate requirement, not a replacement for runtime AuthZ.

### 26.3. Test delivery order and policy changes

Deliver v9 before v8, revoke roles while jobs wait, revoke jobs right after PDP Permit before commit, and move a resource's tenant after metadata reads. Assert conditional writes/version fences and audit outcomes produce zero unauthorized commits.

## 27. Practice exercise: cross-tenant write incident over a queue

A billing API has this code:

~~~ts
// WRONG: does not verify actor/tenant against job record.
queue.on("ApproveInvoice", async message => {
  const db = dbPool.forTenant(message.tenantId);
  await db.invoices.update(
    message.invoiceId,
    { status: "approved" }
  );
});
~~~

Test data:

~~~text
T-ALPHA:
  Actor U-17: invoice:approve in P-10
  I-101: T-ALPHA, P-10, pending
T-BETA:
  Actor U-70: invoice:approve in P-90
  I-201: T-BETA, P-90, pending

Message 1:
  messageId=M-901
  tenantId=T-ALPHA
  originActorId=U-17
  invoiceId=I-101

Message 2 (tampered):
  messageId=M-901
  tenantId=T-BETA
  originActorId=U-17
  invoiceId=I-201
~~~

### 27.1. Questions

1. Why is `tenantId` in the message not a verified tenant?
2. What happens when the worker has global DB credentials without a domain PEP?
3. If Message 2 carries a signature created by an internal service, has the signature proved U-17 has permission on I-201?
4. Design a trusted job record to compare against the message envelope.
5. Distinguish **origin actor**, **producer workload**, and **consumer workload** in audits.
6. Write submission authorization for `ApproveInvoice` at the API; state what differs at the consumer.
7. Rewrite the pseudocode following **verify message → resolve resource tenant → PDP → conditional update**.
8. How do you prevent double approvals if the broker delivers M-901 twice?
9. If U-17's role is revoked after enqueue, what freshness/lease policy is required?
10. If a worker reuses a tenant A DB connection while processing B, what test catches it?
11. When message B is Denied, what should DLQ/retry and audits record without exposing B's data to tenant A?
12. If `InvoiceApproved` triggers an email, how do you verify recipient and tenant?
13. Distinguish `JobSubmitted`, `DomainCommitted`, and `OutboundWebhookDelivered`.
14. Propose 10 negative tests checking cross-tenant, forged headers, policy outages, and replays.
15. On tenant offboarding, what happens to queues, DLQs, export results, and audit retention?

### 27.2. Suggested answers

**1.** Message payloads are producer-controlled; they must be verified against trusted origin, job records, tenant membership, and resource tenant. A `tenantId` string is not a permission.

**2.** The worker can UPDATE I-201 even though U-17 does not belong to T-BETA, causing BOLA/cross-tenant authorization bypass. **An internal broker** does not automatically enforce business policies.

**3.** No. A signature proves the envelope was unchanged after the signing key holder created it, yet the producer might have been tricked into signing an unauthorized request. Business authorization is mandatory before enqueueing and at execution per contract.

**4.** A job with ID, message ID, tenant, resource, action, actor, producer, status, version, expiry, and grant/policy references created after submit AuthN/AuthZ, locked against edits, and validated by the consumer.

**5.** Actor U-17 is the requesting human; W-API publishes; W-WORKER executes. Audits must not record W-WORKER as the approver in U-17's place.

**6.** The submit gate checks `invoice:approve`, project, status, amount, SoD, and verified tenant. The consumer gate checks provenance, actor/grant/workload, resource scope, current versions, freshness, and Deny.

**7.** The consumer uses the verified job/tenant, loads the invoice within the tenant, calls the PDP, executes conditional UPDATE on tenant/status/version, and inserts processed markers/outbox in the same transaction; Denies and outages are handled separately.

**8.** Unique idempotency by tenant/messageId/operationId, transactions, and audit dedup; never treat delivery count as exactly-once.

**9.** Usually reauthorize at execution; if using an approved authorization snapshot, enforce explicit scope, expiry, and revocation. Never retain Permit solely from old tokens or enqueue state.

**10.** Concurrent worker tests for A and B, transaction-local RLS context, asserting pre/post tenant rows and zero cross-tenant audit/output leaks.

**11.** Terminal blocked or quarantine on mismatch, no infinite retries; audit claimed vs verified tenant with field access controls and zero side effects. DLQ viewers only see within their own scope.

**12.** Resolve verified tenant subscriptions/recipients at the notification service; never use arbitrary out-of-scope `recipientEmail`; outbound webhooks/attachments have dedicated policies.

**13.** `JobSubmitted` records intent only; `DomainCommitted` is a committed DB change; `WebhookDelivered` needs its own provider/destination outcome.

**14.** Test spoofed tenant, forged actor, resource mismatch, wrong topic, missing job record, stale grant, PDP down, duplicates, DLQ replay, connection pool bleed, and output leaks.

**15.** Block invalid pending jobs, clean up queues/exports per retention, preserve audits/legal holds, check migration/suspension states, and never auto-run via global workers.

## 28. Rollout roadmap for an existing system

1. **Build an inventory:** All producers, topics, consumer groups, scheduled jobs, webhooks, DLQ/replays, and sinks.
2. **Build a threat model:** Cross-tenant read/write, confused deputy, privilege escalation, replays, data leakage.
3. **Standardize tenant context:** Claimed vs verified, actor/workload, action/resource, correlation/version.
4. **Place AuthN/AuthZ at submit:** Without permission, never enqueue side-effecting commands.
5. **Create trusted job/outbox sources:** Never let clients insert arbitrary command rows.
6. **Enforce consumer PEPs:** Verify broker/job bindings then resource/tenant/action PDP.
7. **Harden the DB:** Composite tenant keys, scoped queries, conditional writes/RLS where appropriate.
8. **Add idempotency and outbox:** Transaction consistency, dedup, and event ordering.
9. **Protect downstream sinks:** Notifications, exports, files, search, webhooks, and CDC.
10. **Harden the broker:** Producer/consumer/replay/inspect ACLs, secret storage, private DLQs, and retention.
11. **Enforce version/freshness:** Role/delegation/resource/policy/tenant lifecycles and revocation latency.
12. **Write two-tenant tests:** Direct publishes, wrong topics, forged payloads, races, retries, and output leaks.
13. **Deploy canary/shadow telemetry:** Never use shadow Permits to open access.
14. **Monitor outcomes:** PDP latency, broker lag, blocked messages, DLQs, audit gaps, and data drift.
15. **Enforce review and operations:** Every new action, topic, and subscriber has an owner, policy, and tests.

### 28.1. Rollout without allow-all

When switching legacy consumers to default deny, some valid jobs may be blocked for lacking provenance. **Supply trusted context and scoped Permits**—never add a wildcard **`allowAnyTenant=true`** just to let old jobs through.

### 28.2. Do not fix just one consumer

Fixing one consumer while retry workers, admin redrive tools, or import scripts still call raw repositories leaves the bypass intact. Your inventory must map **every path to side effects** and enforce at the appropriate domain operation/DB layer.

### 28.3. Production incident response

If a command is found to have written cross-tenant, preserve message/job/audit/transaction evidence, halt the offending consumer or block the producer within authorized operational bounds, assess actual mutated data, reconcile domain state, audit DLQs/replays, and patch with a negative regression test. Never alter old audit events to “Deny” to hide committed transactions.

## 29. Message tenant context implementation checklist

- [ ] Clearly define `claimedTenantId`, `verifiedTenantId`, `resourceTenantId`, and execution tenant.
- [ ] Never treat producer-declared `tenantId`, headers, `partitionKey`, or `topicName` as permissions.
- [ ] Subject, action, resource, and context are the inputs to authorization.
- [ ] Distinguish human origin actors, effective subjects, producer workloads, and consumer workloads.
- [ ] Verify AuthN and tenant membership before enqueueing user commands.
- [ ] Every command has a policy-governed canonical action and resource type.
- [ ] Producer/topic ACLs use least privilege, avoiding unnecessary broad wildcards.
- [ ] Broker AuthN/topic ACLs do not replace consumer business PEPs.
- [ ] Use trusted job record/outbox bindings or verifiable envelope attestations.
- [ ] Enforce schema validation and message type/version/size allowlists.
- [ ] Reject/quarantine if body/header/topic/authoritative tenant disagree.
- [ ] Never default to nearest tenant, worker tenant, or wildcard ALL.
- [ ] Consumers construct immutable per-message verified contexts; no mutable globals.
- [ ] Scope all resource lookups to the verified tenant without leaking out-of-scope metadata.
- [ ] Workers verify both workload execute permissions and actor/grant business permissions.
- [ ] Enforce submit- and execute-time authorization per workflow/freshness contracts.
- [ ] Policy Deny/NotApplicable/Indeterminate never fail open.
- [ ] PolicyVersion, membershipVersion, delegationVersion, and resourceVersion have freshness contracts.
- [ ] Handle job revocation, expiry, suspension, and tenant offboarding at execution time.
- [ ] SoD evaluates real human actors, never counting workloads as second approvers.
- [ ] Design SQL composite tenant keys, JOINs, conditional updates, and FKs properly.
- [ ] Enforce least-privilege RLS/DB roles, transaction-local tenant contexts, and pool tests.
- [ ] Zero raw repository bypasses in workers, replay tools, or admin scripts.
- [ ] Batch/partial/atomic semantics enforce per-item authorization.
- [ ] Idempotency binds tenant + operation/action and request digests.
- [ ] Commit processed markers, domain writes, and outboxes atomically when sharing a DB.
- [ ] External side effects use idempotent provider keys, reconciliation, and audited outcomes.
- [ ] Clear retry budgets/classifications; cross-tenant Denies never retry infinitely.
- [ ] DLQ inspect/replay/purge have AuthN, scoped RBAC, and dedicated audits.
- [ ] Replays go through identical validation/PDP/PEP without restoring old grants.
- [ ] Shared topics, per-tenant topics, and partitions all verify tenant bindings at the consumer.
- [ ] Event sourcing/projections use `aggregateVersion` and never overwrite with older events.
- [ ] CDC, analytics, subscriptions, and fan-out enforce data minimization and access rules.
- [ ] Notification/webhook destinations verify matching tenants and recipients.
- [ ] Output files/reports/exports have their own ownership, tenant, download policies, and TTLs.
- [ ] Never log raw JWTs, tokens, passwords, signed URLs, or full PII payloads.
- [ ] Audits record actor/workload, tenant, messageId, action/resource, decision, and real outcomes.
- [ ] Monitor broker lag, DLQs, policy drift, replay anomalies, tenant mismatches, and audit gaps.
- [ ] Negative tests always inspect DB/queues/outputs after Deny.
- [ ] Test concurrent two-tenant execution, producer spoofing, DLQ replays, and revocation races.
- [ ] Policy/topic/consumer changes require review, ownership, canaries, and rollback plans.

## Key takeaways

**Message tenant context is a security boundary spanning asynchronous systems, not a `tenantId` field in JSON.** An HTTP request authenticated at ingress can lose actor provenance across a broker; a published, partitioned, or signed `tenantId` does not prove caller permissions either. Consumers must verify **producer/job origin, verified tenant, origin actor/delegation, workload identity, action, resource tenant, and policy/attribute freshness**, blocking whenever no valid Permit exists.

Enforce both **submit** and **execute** checkpoints, tenant-scoped databases/RLS, conditional transactions, idempotency/outboxes, scoped DLQs/replays, cross-tenant-safe outputs/notifications/CDC, and audits separating **submitted, delivered, evaluated, and committed**. **Final criterion:** A forged, replayed, or tenant-altered message **must never cause a consumer to read, write, or emit data outside its granted scope**, even in the presence of internal service accounts, queue retries, stale caches, or operational redrive tools.
