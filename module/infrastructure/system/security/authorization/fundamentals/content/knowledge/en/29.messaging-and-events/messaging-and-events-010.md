# Event handler authorization — Authorization for message and event handlers

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, access decisions are based on **subject, action, resource, and context**. The **Event handler authorization** lesson in the **Messaging and events** chapter explains how to protect a system when work is executed asynchronously across message brokers, queues, event streams, internal webhooks, and background workers.

In synchronous applications, an HTTP request typically passes through middleware/controllers before updating data. In event-driven architectures, a producer may emit a message and finish the request; a consumer processes it later using a service account or workload identity. If the consumer trusts every field in the payload such as `actorId`, `tenantId`, `isAdmin`, or `authorized=true`, a compromised producer or forged message can cause the worker to perform unauthorized actions.

For example: Bob submits a request to approve invoice `invoice_a7` in `org_a`. The API puts a command onto a queue; the worker picks up the command a few seconds later. During that time, Bob's role may have been revoked, the invoice may have been cancelled, or the command may be replayed. The worker needs to verify **who requested it, which service is executing, which action is permitted, the real resource/tenant, the current state, and proof of message provenance** before causing any side effect.

> **Core principle:** A message broker delivers data; it does not grant business authorization on its own. Consumers must authenticate the workload/producer, verify provenance and schema, bind tenant/resource, and then apply the appropriate policy **before any side effect**. For a command requesting a new action, check authorization at execution time. For a domain event recording an already-committed action, verify evidence of the decision at emission time and check the consumer's authorization for subsequent reactions.

This lesson uses a multi-tenant SaaS with an invoice workflow, queues, and domain events. The TypeScript/SQL code consists of architectural examples for learning; interfaces and infrastructure must be implemented according to the actual system.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **commands**, **domain events**, notifications, and internal messages.
2. Distinguish producer identity, workload/consumer identity, original principal, and represented actor.
3. Design separate permissions for publishing, subscribing/consuming, reading resources, and executing business actions.
4. Verify event envelopes, issuers, tenants, aggregates, correlation, causation, schemas, and commit status.
5. Avoid trusting self-declared claims from producers or clients unless authenticated and bound to a trusted source.
6. Decide when to **reauthorize under current policy** and when to use authorization evidence from the time the event was committed.
7. Apply RBAC/ABAC/object-level/tenant policies, service capabilities, outbox/inbox, idempotency, replay protection, and transactional guards.
8. Protect retries, dead-letter queues, event replays, sagas, workers, and cache invalidation.
9. Write tests for forged messages, wrong tenants, revoked permissions, duplicates, out-of-order delivery, and unauthorized side effects.

## 2. Commands and domain events are not the same

Distinguishing these two message types is the first step in choosing the right authorization timing.

| Type | Meaning | Example | What the consumer must check |
| --- | --- | --- | --- |
| **Command** | Requests an action not yet performed | `ApproveInvoiceCommand` | Caller/authority, action, resource, tenant, context, and current state |
| **Domain event** | Event describing something that already happened/committed | `InvoiceApproved` | Provenance, commit evidence, event-time authorization, and consumer permission to process |
| **Notification** | Notification or signal directed to a recipient | `InvoiceReadyForReview` | Sender source, audience/recipient, and permission to view the sent content |
| **Integration event** | Event published for other systems | `InvoiceApprovedV1` | Contract, data minimization, publisher identity, consumer scope, and version |

### Command: the consumer is executing an action

```text
Bob -> API: "Approve invoice_a7"
API -> Queue: ApproveInvoiceCommand
Worker -> DB: transition invoice from submitted to approved
```

A command may be emitted while Bob still holds the role, but by the time the worker processes it, Bob has lost the role or the invoice has changed state. If policy requires authorization to remain valid **when the action is executed**, the worker must re-evaluate authority and business state before committing. The fact that the API previously returned `202 Accepted` does not by itself prove the command will be permitted to execute later.

### Domain event: the consumer is reacting to a committed fact

```text
Bob -> API: request approve
API/PEP -> PDP: check invoice:approve
Transaction: invoice APPROVED + outbox InvoiceApproved
Outbox publisher -> Broker: InvoiceApproved
Consumer -> Email service: send notification per policy
```

`InvoiceApproved` is evidence that a transaction was committed through the source workflow. The email consumer **should not re-decide whether Bob can approve at the time of sending the email**, because Bob's role might have been revoked after the valid transaction committed. Instead, the consumer verifies that the event is genuine, committed, and backed by appropriate authority evidence, and then checks **whether the service is permitted to send this notification type and whether the recipient is authorized to know its contents**.

If the consumer intends to create a new business side effect—such as granting document access to the recipient or exporting the entire invoice—that is a **new action** and requires corresponding authorization. Do not infer new permissions just because the old event was valid.

### Rules for choosing timing

| Question | Command | Committed domain event |
| --- | --- | --- |
| Does it request a new action? | Yes | No; the event describes an action that already happened |
| When is original permission checked? | At consumer/commit per policy | Producer/PEP at business commit time |
| Does the consumer need its own authority? | Yes, for the workload and executed action | Yes, for the read/write/send/side effect the consumer performs |
| Can revocation after enqueue block it? | Yes, if policy requires current authorization | Does not retroactively undo a committed event; can block subsequent actions |
| Is the payload the sole source of truth? | No | No; trusted provenance/commit evidence is required |

## 3. Distinct identities in an event flow

Do not collapse all identities into a single `userId` field:

| Identity | Question | Example |
| --- | --- | --- |
| **Producer workload** | Which service published the message? | `invoice-api` |
| **Authenticated principal** | Who logged in/sent the original request? | `user_bob` |
| **Effective actor** | On whose behalf is the action performed? | `human_bob` or valid delegate |
| **Consumer workload** | Which service is receiving and processing? | `invoice-worker` |
| **Service principal** | What capabilities is the consumer granted? | `invoice.approval-worker` |
| **Tenant** | Which organization owns the business data? | `org_a` |
| **Resource/aggregate** | Which object is being acted upon? | `invoice_a7` |

For example, a worker has technical credentials to write to the invoice table. That credential **does not mean the worker is allowed to approve every invoice in every tenant**. It only allows infrastructure-level DB connectivity; business authorization must still constrain action, tenant, resource, and actor.

### Workload identity must be verified

Consumers should authenticate using an appropriate workload identity mechanism such as mTLS/service certificates, SPIFFE identities, cloud workload identities, or short-lived platform-issued credentials. Do not trust `producerName` in JSON to decide which service sent the message.

Similarly, the original principal must come from the authentication/authorization context recorded and protected by the producer. A self-declared `actorId` field in the message is not proof of identity. If on-behalf-of or delegation is used, preserve **both the executing workload and the represented principal** along with the chain proving delegation.

## 4. Four authorization layers in messaging architectures

A message flow has at least four independent questions:

1. **Publish authorization:** Is the producer permitted to emit this event/command type to this topic/stream?
2. **Consume authorization:** Is this workload allowed to subscribe/consume this topic or consumer group?
3. **Business authorization:** Is the actor/command permitted to perform the action on the specific resource/tenant?
4. **Downstream authorization:** Is the consumer allowed to read fields, send notifications, write to DB, call APIs, or create subsequent artifacts?

| Layer | Control example | What does it NOT prove? |
| --- | --- | --- |
| Broker/topic ACL | `invoice-api` can publish to `invoice.commands` | Whether Bob is allowed to approve `invoice_a7` |
| Consumer group ACL | `invoice-worker` can consume the command topic | Whether the worker is allowed any action in the payload |
| Domain PEP/PDP | Bob is permitted `invoice:approve` in `org_a` | Who the email consumer may send `privateNotes` to |
| Downstream PEP | Notification service may send approved template and fields | Whether the recipient has permission to download files or read the full invoice |

**Broker ACLs are necessary but insufficient.** Brokers typically understand workloads/topics/groups; they do not inherently understand owners, tenant roles, SoD, limits, classifications, or relationships between users and invoices.

## 5. Running example: asynchronous invoice approval

The SaaS has:

```text
Tenant org_a:
  Bob: finance_approver, limit 50 million VND
  Alice: invoice creator
  Invoice invoice_a7:
    status = submitted
    amountVnd = 12_000_000
    creatorId = Alice

Tenant org_b:
  Lan: finance_approver@org_b
  Invoice invoice_b9:
    status = submitted
```

Illustrative policy:

- `invoice:approve` is only for approvers in the invoice's exact tenant.
- The approver must not be the creator (maker–checker).
- Approval limits and MFA must be valid.
- The invoice must be `submitted` and not cancelled/approved.
- The worker is allowed to handle `ApproveInvoiceCommand` within its configured scope; service capabilities never open other tenants automatically.
- After commit, the `InvoiceApproved` event carries only data needed by consumers.
- The email consumer may send notifications to verified recipients, but does not grant content read permissions automatically.

If Lan@org_b sends a command for `invoice_a7`, the worker must not use her tenant B approver role to permit it. If Bob sends a valid command but is later revoked, handling depends on the published command policy: for example, this lesson chooses **reauthorization at commit time**.

## 6. Message envelope: provenance, scope, and correlation

A standardized envelope might contain:

```json
{
  "eventId": "evt_8d71",
  "messageType": "InvoiceApproved",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T08:30:00Z",
  "publishedAt": "2026-11-28T08:30:01Z",
  "producer": {
    "workloadId": "invoice-api",
    "environment": "production"
  },
  "tenantId": "org_a",
  "aggregate": {
    "type": "invoice",
    "id": "invoice_a7",
    "version": 18
  },
  "actor": {
    "principalId": "user_bob",
    "effectiveHumanId": "human_bob",
    "principalType": "user"
  },
  "action": "invoice:approve",
  "authorization": {
    "decisionId": "dec_441",
    "effect": "Permit",
    "policyVersion": "invoice-policy-v8",
    "authorityRevision": "membership-219",
    "evaluatedAt": "2026-11-28T08:30:00Z"
  },
  "correlationId": "corr_901",
  "causationId": "cmd_120",
  "data": {
    "invoiceId": "invoice_a7",
    "status": "approved",
    "amountVnd": 12000000
  }
}
```

This is an **illustrative envelope**, not a universal standard. The `authorization` field is only evidence if issued within a trust boundary and integrity-protected; an untrusted producer could write `effect=Permit` itself. Consumers must verify provenance/attestation or look up trusted decision records/outbox entries, while also checking business state according to event semantics.

### Key fields

| Field | Purpose | Checks |
| --- | --- | --- |
| `eventId` | Unique identifier, deduplication | Unique within the issuing system scope |
| `messageType/schemaVersion` | Select contract/handler | Allowlist type/version, runtime validation |
| `producer.workloadId` | Service attribution | Derived from transport identity or attestation |
| `tenantId` | Business scope | Cross-check against actual aggregate/resource |
| `aggregate.id/version` | Target object and change ordering | Check tenant, version, duplicate/stale |
| `actor` | Requester/represented principal | Verify from auth context/decision record |
| `action` | Original or requested action | Map to an explicit policy action |
| `authorization` | Decision/policy at origin time | Verify source, version, resource, tenant, outcome |
| `correlationId/causationId` | Request/chain tracing | Never use as a substitute for authorization |
| `occurredAt/publishedAt` | Business and publish timestamps | Do not trust client clocks; preserve provenance |

**Never put access tokens, cookies, passwords, CSRF tokens, private keys, or credentials into messages.** Long-lived tokens in queues, logs, retries, and DLQs are easily exposed; pass minimal identity/decision references and let consumers verify via trusted mechanisms.

## 7. Payloads do not become trusted data automatically

Even when the broker only accepts authenticated workloads, business fields still require validation:

- `tenantId` must match the aggregate/resource tenant in the DB or event store.
- `aggregate.id` must exist in the verified tenant and have the expected resource type.
- `actorId` must match the actor in the verified decision/command provenance.
- `amountVnd` must not replace the authoritative DB amount when policy requires the current value.
- `status` in a command must not be used by the caller to force a state transition on the server.
- `schemaVersion` must be validated; unknown fields or unsupported types must never be silently interpreted with elevated privileges.
- Text, URLs, HTML, filenames, and metadata remain untrusted input for SQL, templates, logs, and notifications.

**A signed message does not mean all contents are valid business-wise.** Signatures/provenance prove origin and integrity under the key model; schema validation, resource lookup, and policy checks are still necessary.

## 8. Verifying producer, broker, and consumer

A defense flow can be divided as follows:

```mermaid
flowchart TD
  A["Producer workload"] --> B["Broker authentication"]
  B --> C{"Is producer allowed to publish type/topic?"}
  C -->|No| X["Reject publish + audit"]
  C -->|Yes| D["Broker ACL / topic"]
  D --> E["Consumer workload authentication"]
  E --> F{"Allowed to consume topic/group?"}
  F -->|No| Y["Do not deliver/process"]
  F -->|Yes| G["Verify envelope + schema + provenance"]
  G --> H{"Message valid and correct tenant/resource?"}
  H -->|No| Z["Reject/quarantine/DLQ per policy"]
  H -->|Yes| I["Business PEP/PDP per command/event semantics"]
  I --> J{"Permit/valid event?"}
  J -->|No| K["No side effect; audit"]
  J -->|Yes| L["Transaction/inbox/idempotency"]
  L --> M["Business outcome + outbox"]
```

### Controls needed at the broker

- Producer and consumer authentication via workload identity.
- Publish ACLs by topic/namespace and message type when supported by the broker.
- Subscribe/consume ACLs by consumer group.
- Separate administrative permissions for topics, retention, replay, purge, and DLQs.
- TLS/mTLS, encryption at rest if required, secret rotation, and network boundaries.
- Rate/size quotas, schema registry permissions, and auditing of ACL changes.

### Controls needed in the application

- Verify message type/schema/version and provenance.
- Verify tenant/resource/action and authorization source.
- Check idempotency, state transitions, versions, and side effects.
- Apply field-level controls/data minimization when consumers read or re-emit data.
- Audit business decisions/outcomes and handle poison messages safely.

## 9. PEP/PDP/PIP in consumers

A consumer handler is a **policy enforcement point**. Depending on the architecture:

- **PEP:** handler/command service, where execution stops when permissions are insufficient.
- **PDP:** authorization service or policy module evaluating the action.
- **PIP:** identity, membership, resource, tenant, owner, ACL, state, and context.
- **PAP:** centrally managed policies and versions.
- **Broker ACL:** transport protection layer independent of the business PDP.

Do not write consumer code like this:

```ts
// ANTI-PATTERN: trusting a self-declared authorized flag in the payload.
async function handleMessage(message: any) {
  if (message.authorized === true) {
    await invoices.approve(message.invoiceId);
  }
}
```

A boolean sent by a producer/client does not prove actor, tenant, resource, policy version, or commit outcome. Instead, handlers must use verified workload context, provenance, and authoritative data sources.

## 10. Decisions for commands at execution time

For commands, consumers must verify:

1. The message comes from a producer permitted to send that command type.
2. The original principal is authenticated and traceable.
3. The actor/delegation chain is valid and unrevoked per policy.
4. The actual tenant/resource matches the command.
5. Action mapping is exact, not taken from an arbitrary string in the payload.
6. Current permissions, roles/ACL/ABAC, SoD, and explicit denies.
7. Business state/version allows the transition.
8. The consumer workload has capability to execute the operation within scope.
9. All guards remain true at commit.

### Policy-time semantics must be published

Some commands may be accepted under an **authority snapshot at enqueue time** if the business needs to preserve the initial decision. However, that must be an explicit design:

- The producer issues an immutable attestation bound to command ID, actor, action, resource, tenant, policy version, expiry, and decision.
- The consumer verifies the attestation, issuer, and scope; do not trust self-declared JSON.
- Policy explicitly states whether post-enqueue revocation blocks the command or not.
- Mandatory commit-time conditions (e.g., state, tenant, SoD, or fraud holds) are still checked.
- Capabilities must not expand to other resources/actions and must have appropriate expiration/revocation controls.

This lesson chooses **reauthorizing current authority at commit time** for the invoice approval command. Therefore, if a role is revoked before the worker commits, the command is not executed. Systems choosing snapshot semantics must explain and test the different policy; never leave behavior arbitrary per worker.

## 11. Domain events: verifying a decision already occurred

For domain events, producers typically emit events **after business commit**. Consumers must:

- Authenticate that the producer/event stream is permitted to emit that event type.
- Verify the event was created from a committed transaction (e.g., transactional outbox or authoritative event store).
- Check tenant, aggregate ID/version, event ID, and provenance.
- Verify authorization attestation/decision record at the time of the original action if policy requires it for audit.
- Never interpret an event as a new command beyond its semantics.
- Check whether the consumer is permitted to read fields and perform its own side effects.

### Do not mechanically reauthorize the past

Suppose Bob validly approved an invoice at 08:30; Bob's role is revoked at 08:35; the event is delivered to the reporting consumer at 08:36. The consumer should not reject recording the **committed event** just because Bob no longer has the role at 08:36. Doing so would corrupt business history.

However, if the consumer intends to send the entire invoice and private notes to an email recipient, **current** permission/consent/audience rules must be checked for the outgoing information. Proof that Bob was allowed to approve does not grant the recipient permission to read the data.

### Three states that must be separated

| State | Meaning | Behavior |
| --- | --- | --- |
| `COMMAND_AUTHORIZED_AND_COMMITTED` | Command was authorized and the business transaction committed | Emit domain event/outbox |
| `EVENT_PROVENANCE_VALID` | Event is valid with commit evidence | Consumer may process according to its own permissions |
| `CONSUMER_ACTION_DENIED` | Consumer lacks permission for the downstream action | Do not send/write/export; handle event per retry/DLQ policy |

Valid event provenance does not automatically make every downstream operation permitted.

## 12. TypeScript command handler example

Simplified model:

```ts
type ApproveInvoiceCommand = {
  commandId: string;
  tenantId: string;
  invoiceId: string;
  requestedAction: "invoice:approve";
  actorPrincipalId: string;
  causationId: string;
  issuedAt: string;
};

type WorkloadIdentity = {
  serviceId: "invoice-worker";
  active: boolean;
};

type InvoiceFacts = {
  id: string;
  tenantId: string;
  creatorId: string;
  status: "draft" | "submitted" | "approved" | "cancelled";
  amountVnd: bigint;
  version: number;
};

type CommandDecision =
  | { effect: "Permit"; policyVersion: string; authzRevision: string }
  | { effect: "Deny"; reason: string }
  | { effect: "Indeterminate"; reason: string };

const MAX_APPROVAL_VND = 50000000n;
```

These types describe parsed contracts; incoming broker messages remain `unknown` and must undergo runtime validation before casting. `actorPrincipalId` in the command must be cross-checked against verified provenance/decision records, never trusted merely because it appears in JSON.

### Illustrative handler

```ts
// Pseudocode: dependencies are application interfaces, not ready-made libraries.
async function handleApproveInvoiceCommand(
  rawMessage: unknown,
  workload: WorkloadIdentity
) {
  const message = parseApproveInvoiceCommand(rawMessage);
  if (!message) throw new InvalidMessage("INVALID_COMMAND");

  if (!workload.active || workload.serviceId !== "invoice-worker") {
    throw new ConsumerNotAuthorized("INVALID_WORKLOAD");
  }
  await brokerPolicy.requireConsume(
    workload.serviceId, "invoice.commands"
  );

  const provenance = await commandProvenance.verify({
    commandId: message.commandId,
    producerType: "invoice-api",
    actorPrincipalId: message.actorPrincipalId,
    tenantId: message.tenantId,
    resourceType: "invoice",
    resourceId: message.invoiceId,
    action: "invoice:approve"
  });
  if (!provenance.valid) {
    throw new InvalidMessage("UNVERIFIED_PROVENANCE");
  }

  const invoice = await invoices.loadTrusted(
    message.tenantId, message.invoiceId
  );
  if (!invoice || invoice.tenantId !== message.tenantId) {
    throw new InvalidMessage("RESOURCE_SCOPE_MISMATCH");
  }

  const decision: CommandDecision = await authorization.evaluate({
    subjectId: message.actorPrincipalId,
    action: "invoice:approve",
    resource: invoice,
    context: {
      tenantId: invoice.tenantId,
      workloadId: workload.serviceId,
      authorizationTime: "commit-time"
    }
  });
  if (decision.effect !== "Permit") {
    await auditCommandDecision({
      commandId: message.commandId,
      actorId: message.actorPrincipalId,
      tenantId: invoice.tenantId,
      invoiceId: invoice.id,
      effect: decision.effect,
      reason: decision.reason,
      outcome: "NOT_EXECUTED"
    });
    throw new CommandRejected(decision.effect);
  }

  return db.transaction(async tx => {
    // Recheck mutable facts/versions at commit. The service must
    // include membership/role/SoD guards under its consistency model.
    const result = await tx.approveInvoiceWithGuards({
      tenantId: invoice.tenantId,
      invoiceId: invoice.id,
      actorId: message.actorPrincipalId,
      expectedInvoiceVersion: invoice.version,
      expectedAuthzRevision: decision.authzRevision,
      policyVersion: decision.policyVersion,
      commandId: message.commandId
    });
    if (!result.committed) {
      throw new StateOrAuthorizationChanged();
    }

    await tx.insertOutbox({
      eventId: newEventId(),
      eventType: "InvoiceApproved",
      tenantId: invoice.tenantId,
      aggregateId: invoice.id,
      aggregateVersion: result.newVersion,
      causationId: message.commandId,
      actorId: message.actorPrincipalId,
      policyVersion: decision.policyVersion
    });
    return result;
  });
}
```

This is **architectural pseudocode**. Interfaces such as `parseApproveInvoiceCommand`, `commandProvenance`, `authorization`, `tx.approveInvoiceWithGuards`, `brokerPolicy`, and auditing must be implemented. Mandatory points:

- Do not treat `tenantId` from the command as proof; cross-check against the actual invoice/aggregate.
- Do not let the payload switch the action to a higher-privileged worker action.
- The worker workload needs its own capability for the exact command topic and business operation.
- Current-time authorization is evaluated per the lesson's policy; commit guards must protect against concurrent changes to roles/revisions/state/SoD.
- DB state and outbox must commit atomically; if rolled back, do not emit `InvoiceApproved`.
- Rejected commands must record no business side effects, but require appropriate auditing/quarantine.
- PIP/PDP errors must not turn into `Permit`; retry only per error classification, without infinite retries or bypassing policy.

## 13. Domain event consumer example

The notification consumer is responsible for sending **a minimal notification** once an invoice has been approved. It does not re-execute the approval itself.

```ts
type InvoiceApprovedEvent = {
  eventId: string;
  eventType: "InvoiceApproved";
  schemaVersion: 1;
  tenantId: string;
  aggregateId: string;
  aggregateVersion: number;
  actorId: string;
  action: "invoice:approve";
  policyDecisionId: string;
  occurredAt: string;
  causationId: string;
};

async function handleInvoiceApprovedNotification(
  raw: unknown,
  workload: { serviceId: string; active: boolean }
) {
  const event = parseInvoiceApprovedEvent(raw);
  if (!event) throw new InvalidMessage("INVALID_EVENT");
  if (!workload.active || workload.serviceId !== "invoice-notifier") {
    throw new ConsumerNotAuthorized("INVALID_WORKLOAD");
  }

  const verified = await eventVerifier.verifyCommittedEvent({
    eventId: event.eventId,
    eventType: event.eventType,
    producerWorkload: "invoice-api",
    tenantId: event.tenantId,
    aggregateId: event.aggregateId,
    aggregateVersion: event.aggregateVersion,
    actorId: event.actorId,
    action: event.action,
    decisionId: event.policyDecisionId
  });
  if (!verified.valid || !verified.committed) {
    throw new InvalidMessage("EVENT_NOT_COMMITTED_OR_UNTRUSTED");
  }

  await brokerPolicy.requireConsume(
    workload.serviceId, "invoice.domain-events"
  );
  await notificationPolicy.requirePermit({
    serviceId: workload.serviceId,
    action: "notification:send-invoice-approved",
    tenantId: event.tenantId,
    resourceId: event.aggregateId
  });

  const recipients = await recipientsForInvoice.loadAuthorizedRecipients({
    tenantId: event.tenantId,
    invoiceId: event.aggregateId,
    notificationType: "approval-complete"
  });

  // Send minimal content only; do not attach invoice or private notes.
  for (const recipient of recipients) {
    await recipientPolicy.requirePermit({
      recipientId: recipient.id,
      tenantId: event.tenantId,
      action: "notification:receive-approval-status",
      resourceId: event.aggregateId
    });
    await notifications.send({
      recipientId: recipient.id,
      template: "invoice-approved",
      data: { invoiceReference: recipient.safeReference }
    });
  }
}
```

This is pseudocode. `eventVerifier` must verify the authoritative outbox/event-store record, cross-checking **actor, action, tenant, aggregate, version, and decision ID** against the source record rather than merely reading a self-declared `committed=true` field in the message. `producerWorkload: "invoice-api"` is a configuration allowlist; the implementation must bind it to outbox provenance or verified publisher identity/attestation, rather than treating a string literal in code as proof from the broker. `recipientPolicy` must derive the audience from a trusted source; never accept arbitrary email lists from the payload. If a notification includes amounts, vendor details, line items, or download links, each field/recipient requires corresponding policy checks.

**Do not re-check whether Bob still holds the approval role at the time the consumer sends email** merely to decide if the historical event is valid. However, the notifier service and recipients must still have current permission for downstream actions/data. This is the crucial boundary between event-time authorization and consumer-time authorization.

## 14. Tenant isolation in topics, partitions, and handlers

A topic `invoice.events` may contain events from multiple tenants. A partition key `tenantId` supports ordering/scaling but **is not authorization**.

### Guarantees to enforce

- Producers only emit events for tenants/resources over which they have authority.
- Envelope tenant matches the verified aggregate tenant; do not accept arbitrary tenant headers.
- Consumers query data using the verified `(tenantId, aggregateId)` pair or verified unique key.
- Broker/topic ACLs restrict which workloads may publish/consume; business PEPs still verify tenant/action.
- Broker-side tenant event filtering is only an optimization, never a replacement for consumer-side verification.
- Never write tenant B data into a shared cache/key/index under tenant A.
- If using per-tenant topics, guessing a topic name must not grant permission; ACLs and workload scopes remain mandatory.
- DLQs, replay tools, schema registries, and admin consoles also require appropriate tenant/role authorization.

### Anti-pattern: tenant from the message body

```ts
// WRONG: the message self-declares org_a so the worker queries org_a.
const invoice = await db.invoices.findById(
  message.tenantId, message.invoiceId
);
```

This remains wrong if the message is unauthenticated and unbound to a valid command/event. **Verified tenant** must come from an authenticated producer/attestation and be cross-checked against the resource store. On mismatch, reject/quarantine and audit; never fall back to searching other tenants "until found".

## 15. Event types and action mappings must be allowlisted

Never let producers specify arbitrary handlers or methods:

```json
{
  "handler": "runAdminCleanup",
  "action": "tenant:delete",
  "resourceId": "org_b"
}
```

Consumers must map **registered message types** to fixed handlers:

```ts
const handlers = {
  ApproveInvoiceCommand: handleApproveInvoiceCommand,
  InvoiceApproved: handleInvoiceApprovedNotification,
  InvoiceRejected: handleInvoiceRejectedNotification
} as const;
```

Runtime parsers must reject unsupported types, unsupported versions, and invalid schemas. Never use `eval`, dynamic imports from payloads, arbitrary class names, or reflection to invoke service methods from non-allowlisted strings.

### Event type permissions

A workload allowed to consume `InvoiceApproved` is not automatically allowed to consume `PayrollChanged`. Define permissions by:

```text
service identity
  + topic/stream
  + event type
  + tenant scope
  + permitted consumer operation
```

If a topic carries multiple event types, consumers must check the message type **before** deep deserialization or dispatch. Broker schema registry ACLs can restrict schema publication; handlers must still verify type/version.

## 16. Data minimization: messages are not database replicas

An overly broad payload:

```json
{
  "invoice": {
    "id": "invoice_a7",
    "tenantId": "org_a",
    "vendorBankAccount": "...",
    "privateNotes": "...",
    "allLineItems": ["..."],
    "ownerEmail": "...",
    "accessToken": "...",
    "sessionCookie": "..."
  }
}
```

Queues have retention, replication, replay, consumer logs, and DLQs. The broader the payload, the wider the blast radius of exposure.

### What should be sent?

- Event and aggregate/resource IDs.
- Verified tenant and version.
- Action/event type along with schema version.
- Actor reference and decision reference if needed for audit.
- Correlation/causation IDs.
- **Minimal** snapshot fields that the consumer genuinely needs and is authorized to use.

### When to use a snapshot vs. reloading the resource?

| Need | Appropriate approach | Risks to manage |
| --- | --- | --- |
| Send "invoice approved" notification | ID + minimal status/event facts | Recipient authorization and email contents |
| Point-in-time reporting at event time | Approved snapshot fields | Integrity, data classification, retention |
| Execute approve command | Load current resource/state and reauthorize | TOCTOU, consistency |
| Rebuild projection | Trusted event history with schema/provenance | Replay, tenant scope, version |
| Generate export | Load authorized fields at export time or bounded capability | Current permission, output/download policy |

**Do not reload data using broad service account privileges and serialize everything.** Consumers must have dedicated field projections and action scopes.

## 17. Outbox pattern: emitting events after commit

A common bug is publishing an event before the DB transaction commits:

```text
1. Worker publishes InvoiceApproved.
2. DB transaction rolls back.
3. Consumer sends "Invoice approved" email.
4. DB still shows submitted.
```

This is a false event about the business outcome. The **transactional outbox** solves this by writing business state and the event record in the same transaction:

```mermaid
flowchart TD
  A["Command handler + authorization Permit"] --> B["DB transaction"]
  B --> C["UPDATE invoice APPROVED"]
  B --> D["INSERT outbox InvoiceApproved"]
  C --> E["COMMIT"]
  D --> E
  E --> F["Outbox publisher"]
  F --> G["Broker"]
  G --> H["Authorized consumers"]
```

If the transaction rolls back, both the business update and outbox record roll back together. The publisher reads the outbox and retries on failure; because the broker may receive duplicates, consumers must still be idempotent.

### Outbox does not enforce permissions on its own

- PEP/PDP must still evaluate before command commit.
- The outbox publisher workload may only publish within its authorized event/topic scope.
- Outbox records must be created by trusted domain transactions, never written directly by clients.
- Event envelopes must attach tenant/resource/version/decision evidence.
- Publishers must never turn a row created by one tenant into an event with an arbitrary issuer.
- Read/retention/purge permissions on the outbox table also need restriction.

## 18. Inbox, idempotency, and duplicate suppression

Message brokers commonly provide at-least-once delivery semantics; the same event may arrive multiple times. Never assume a handler runs only once.

An inbox table:

```sql
CREATE TABLE consumer_inbox (
  consumer_name TEXT NOT NULL,
  event_id UUID NOT NULL,
  tenant_id UUID NOT NULL,
  processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  outcome TEXT NOT NULL,
  PRIMARY KEY (consumer_name, event_id)
);
```

Processing example:

```ts
async function processOnce(
  tx: Transaction,
  consumerName: string,
  eventId: string,
  tenantId: string
) {
  const inserted = await tx.inbox.insertIfAbsent({
    consumerName,
    eventId,
    tenantId
  });
  if (!inserted) return { duplicate: true };
  return { duplicate: false };
}
```

`processOnce` must run inside the appropriate transaction **alongside the business side effect**. If marked processed before sending/writing and the side effect fails, the event may be lost. If the side effect commits while the inbox insert fails to commit, the event may be processed twice. For external side effects (email/payment/APIs), downstream idempotency keys or transactional workflows/reconciliation are required; a standalone inbox does not provide end-to-end exactly-once semantics.

### Idempotency does not replace authorization

An event processed successfully for Bob does not mean a similar event from Alice or another tenant is permitted. Inbox keys must bind consumer/event identity; business authorization is still checked at the proper boundary.

## 19. Replay, ordering, and stale events

Replay is useful for rebuilding projections, but can also:

- Re-create payments/emails/exports.
- Use stale policies or revoked actors.
- Inject another tenant's data into a projection.
- Overwrite newer state with an older event.
- Re-trigger a dangerous command.

### Distinguishing domain event replay from command replay

| Replay type | Handling |
| --- | --- |
| Rebuild projection from committed events | Verify event origin, tenant, sequence/version; side effects should be pure/idempotent |
| Resend notification | Idempotency per event/recipient; check recipient and content policy |
| Replay unexecuted command | Verify command provenance, expiry, current authority, and current resource state |
| Re-run admin action | Requires fresh authorization for operator, scope, and reason; do not replay like a normal service |
| Redrive DLQ | Check message type, tenant, age, consumer version, and policy before re-running |

### Ordering

Use `aggregateVersion` or an authoritative sequence to detect stale/gapped events. Partition keys can assist ordering within one partition but do not guarantee global ordering or tenant permissions. Handlers must define:

- Event version lower than processed state: ignore/audit per contract.
- Next expected version: process if valid.
- Version gap: buffer/retry/reconcile instead of guessing state.
- Same version with different event ID: detect conflict or producer bug.

## 20. Retries and dead-letter queues (DLQ)

Not every error should be retried the same way:

| Error | Recommended handling |
| --- | --- |
| Temporary broker/DB outage | Retry with backoff, cap, and jitter |
| PIP/PDP unavailable | No side effect; retry per SLA and policy |
| Permanent authorization Deny | Do not retry infinitely; audit/quarantine per procedure |
| Invalid signature/provenance | Reject/quarantine, investigate sender |
| Unsupported schema | DLQ/version migration; never skip validation |
| Resource state changed | Conflict/business outcome; do not repeat old action blindly |
| Duplicate event | Idempotent no-op |
| Stale/out-of-order event | Buffer, ignore, or reconcile per aggregate version |

### DLQs hold sensitive data

- Only authorized workloads/operators may read/redrive the DLQ.
- Restrict by tenant and event type; do not let every support operator view all payloads.
- Apply retention, encryption, masking, and auditing to DLQ access.
- Redrives must preserve original event ID/provenance, or carry explicitly linked new redrive metadata.
- Never manually edit payloads to turn Deny into Permit.
- When redriving commands, reauthorize per policy; when redriving domain events, verify commit provenance and consumer action.

**Never route every authorization Deny into infinite retries.** Doing so can trigger queue storms and repeatedly attempt unauthorized actions.

## 21. Delegation and on-behalf-of in events

A service may act on behalf of an original principal. When doing so, represent the chain:

```text
Human Alice
  -> API workload invoice-api
  -> approved command/decision reference
  -> worker invoice-worker
  -> downstream payment-service
```

Each hop must prove:

- The calling workload is authenticated.
- Original principal and effective actor are properly bound.
- Action/resource/tenant/audience are within delegation scope.
- Tokens/capabilities cannot be reused for another action or tenant.
- Expiry/revocation and policy semantics are applied per message type.
- Consumers do not abuse broad technical permissions to act outside actor/delegation scope.

### Do not attribute every event to a system account

If every event only records `actor=system`, audits cannot trace who requested the action. If every event only records `actor=Alice`, it becomes unclear which workload actually processed it. Preserve **principal/effective actor**, **producer workload**, and **consumer workload**, along with necessary decision/correlation references.

### Nested delegation

If the original principal delegates across multiple hops, events should reference a verified grant chain or attestation. Do not simply record `delegatedBy` as a person's name and treat that as proof. Consumers must verify that the grant chain remains valid when policy requires it; never combine actions/resources across different grant paths.

## 22. Confused deputy in workers

A report worker holds technical credentials to read all tenants. Carol@org_a sends an event requesting an invoice export in `org_b`. The worker checks only its workload credential and executes the query with service account privileges.

```text
Carol -> command queue: export invoice_b9@org_b
Worker identity: report-service (technical access across tenants)
Handler: trust workload only
Result: export org_b data for unauthorized caller
```

This is a **confused deputy**: the service uses its privileges to execute a request outside the caller's business authorization.

Mitigation:

1. Authenticate the workload while also verifying the original actor/command provenance.
2. Map a fixed action such as `invoice:export`.
3. Verify the real tenant/resource and current permission/capability.
4. Scope queries/DTOs by tenant/field.
5. Check permissions of the recipient/download consumer.
6. Audit caller, workload, and resource; never use a service admin as the sole actor.

## 23. Permission to read an event does not grant arbitrary database reads

An `invoice-reporting` consumer is permitted to consume `InvoiceApproved` events with `invoiceId` and `status` fields. It is not automatically permitted to read:

- Vendor bank accounts.
- Private notes.
- Employee personal data.
- ACL/grant histories.
- Attachment bytes.
- Other invoices in the same tenant.

The consumer needs its own capability, for example:

```text
service:invoice-reporting
  consume event: InvoiceApproved
  read fields: invoiceId, status, amountVnd
  tenant scope: assigned reporting tenants
  write target: reporting_projection
  forbidden: privateNotes, bankAccount, cross-tenant scan
```

This illustrates least privilege. If the projection needs another field, it must go through explicit approval/policy rather than opening up a full DB role for coding convenience.

### Subscription filtering is not final authorization

Broker filtering by tenant/type reduces unnecessary messages, but handlers must still verify:

- The message genuinely belongs to a permitted topic/type.
- Tenant/resource are valid.
- The consumer is permitted to use each field/side effect.
- The message was not forged/replayed via an invalid path.

Never allow arbitrary `tenantId` values in payloads to drive partition/subscription routing to access another tenant's data.

## 24. Webhooks and messages from external systems

External webhooks present the same problem across a different boundary:

- Verify signatures using the correct sender's secret/key and rotation policy.
- Check timestamps/nonces or delivery IDs to prevent replay per contract.
- Allowlist event types and schemas/versions.
- Do not trust `X-User-Id`, `tenantId`, `role`, or `authorized` inside payloads.
- Bind the sender to registered integrations/tenants/resources.
- Separate webhook authentication from business authorization.
- Validate callback URLs/SSRF protections and never automatically call URLs in payloads without policy.
- Enforce retry limits/idempotency and auditing.

A webhook with a valid signature only proves the payload came from the integration holding the matching key; it does not automatically grant that integration permission to perform arbitrary actions on a tenant.

## 25. Sagas and compensation also require authorization

A saga might consist of:

```text
InvoiceApproved
  -> ReserveBudget
  -> SchedulePayment
  -> PaymentSettled
```

If a later step fails, the saga may emit compensations:

```text
PaymentFailed
  -> ReleaseBudget
  -> MarkInvoicePaymentFailed
```

Compensation is a new action, requiring:

- Trusted saga/workflow identity and event causation.
- Service capability matching action/tenant/resource.
- Valid state transitions, idempotency, and version guards.
- Prevention of forged messages triggering refunds or data deletion simply by mimicking a compensation event name.
- Auditing of the original action, failure, compensation decision, and outcome.

**"Compensate" is not an authorization bypass.** Only authorized workflows/services may perform defined compensations; manual operator intervention requires a separate procedure and authority.

## 26. Cache invalidation and event-driven permission changes

A system may emit:

```text
MembershipRevoked
DocumentGrantRevoked
TenantSuspended
PolicyVersionChanged
```

Consumers using events to invalidate caches/indexes must:

- Verify event origin and tenant/resource.
- Only invalidate caches/projections that the workload is permitted to manage.
- Prevent forged revocation events from wiping another tenant's data or disrupting service.
- Use reconciliation/version checks if events arrive late or are lost; never treat the event stream as an infallible sole source.
- Equip authorization caches with revisions/expirations; event invalidation is an assist, not a replacement for current checks at the PEP.

If permissions are revoked while the invalidation consumer lags, sensitive APIs must still enforce permissions per their consistency contract; never rely solely on stale caches.

## 27. Auditing: decisions, message delivery, and business outcomes

An event-driven audit must separate stages:

| Stage | Audit example |
| --- | --- |
| Publish attempt | Producer/workload, topic, message type, tenant scope |
| Publish accepted/rejected | Broker result and ACL |
| Consume/delivery | Consumer group/workload, event ID, attempt |
| Provenance validation | Issuer, signature/attestation, schema, tenant, aggregate |
| Authorization decision | Subject, action, resource, context, policy version, Permit/Deny/Indeterminate |
| Business execution | Transaction ID, state before/after, version, outcome |
| Downstream action | Consumer capability, recipient/resource, data category, result |
| Retry/DLQ/replay | Operator/workload, reason, original event ID, redrive identity |

### Audit decision example

```json
{
  "eventType": "COMMAND_AUTHORIZATION",
  "commandId": "cmd_120",
  "requestId": "req_901",
  "producerWorkload": "invoice-api",
  "consumerWorkload": "invoice-worker",
  "actorPrincipalId": "user_bob",
  "tenantId": "org_a",
  "resourceType": "invoice",
  "resourceId": "invoice_a7",
  "action": "invoice:approve",
  "decision": "Permit",
  "policyVersion": "invoice-policy-v8",
  "enforcementOutcome": "COMMITTED",
  "aggregateVersion": 18
}
```

This is illustrative data. Do not log credentials/tokens/private keys or entire sensitive payloads. `COMMITTED` must only be logged after the transaction actually commits; a PDP `Permit` followed by a transaction rollback must record a different outcome.

### Prevent offending actors from altering evidence

Audit stores, inboxes, outboxes, and DLQs require separate read/write permissions. Business workers should not have permission to edit or delete their own decision history. Append-only/WORM storage, tamper-evident digests, or isolated storage can be used depending on requirements; a hash stored in the same DB editable by the same admin does not guarantee immutability by itself.

## 28. Protecting secrets, PII, and payloads in logs

Do not log raw messages when:

- Payloads contain email addresses, phone numbers, bank accounts, access tokens, sessions, or private notes.
- Messages contain base64 attachments or document contents.
- DLQs contain personal/financial data.
- Error serializers print full objects on schema validation failures.

Log event IDs, schemas, producer/consumer identities, minimal tenant/resource references, policy/decision references, and error codes. If investigations require message contents, store payloads in an encrypted, access-controlled repository with separate retention and audit controls.

**Error messages returned to producers/consumers** must not leak ACLs or other tenants' information. Detailed reasons belong in internal audits.

## 29. Error and response matrix

| Case | Recommended response | Side effect |
| --- | --- | --- |
| Unauthenticated workload | Reject, security audit | None |
| Producer lacks publish ACL | Broker rejects | None |
| Consumer lacks subscribe/consume ACL | Do not deliver or reject | None |
| Invalid signature/provenance | Quarantine/DLQ and alert | None |
| Unsupported schema/type/version | Reject/DLQ per migration policy | None |
| Tenant/resource mismatch | Reject/quarantine | None |
| Command denied | Permanent reject/audit | None |
| PDP/PIP unavailable | Bounded retry or hold | None |
| Domain event lacks commit evidence | Do not process side effect | None |
| Consumer lacks downstream capability | Deny/quarantine per contract | None |
| Duplicate event | Idempotent no-op | No duplicate |
| Stale/out-of-order event | Buffer/ignore/reconcile | No wrong state applied |
| DB conflict | Conditional retry or dead-letter | No partial commit |
| Email/provider outage | Idempotent retry | No duplicate send |
| Unauthorized DLQ redrive | Reject and audit | None |

Never use a catch-all:

```ts
// ANTI-PATTERN: authorization errors are swallowed and execution continues.
try {
  await authorize(message);
} catch {
  // continue anyway
}
await performSideEffect(message);
```

**Fail closed:** errors when verifying authority/provenance must never turn into permission. However, distinguish transient errors to retry from permanent Denies to avoid retry storms.

## 30. TypeScript: inbox and business commit in the same transaction

A conceptual pattern:

```ts
async function handleDomainEvent(raw: unknown, workload: Workload) {
  const event = parseInvoiceApprovedEvent(raw);
  if (!event) throw new InvalidMessage("SCHEMA_INVALID");

  const verified = await eventVerifier.verifyCommittedEvent(event);
  if (!verified.valid) throw new InvalidMessage("PROVENANCE_INVALID");

  await db.transaction(async tx => {
    const claimed = await tx.inbox.insertIfAbsent({
      consumerName: "invoice-reporting",
      eventId: event.eventId,
      tenantId: verified.tenantId
    });
    if (!claimed) return;

    await brokerPolicy.requireConsume(
      workload.serviceId, "invoice.domain-events"
    );
    await servicePolicy.requirePermit({
      serviceId: workload.serviceId,
      action: "reporting:append-approved-invoice",
      tenantId: verified.tenantId,
      resourceId: verified.aggregateId
    });

    await reportingProjection.applyApprovedEvent(tx, {
      tenantId: verified.tenantId,
      invoiceId: verified.aggregateId,
      aggregateVersion: verified.aggregateVersion,
      eventId: event.eventId
    });
    await tx.auditOutcome({
      eventId: event.eventId,
      consumer: workload.serviceId,
      outcome: "COMMITTED"
    });
  });
}
```

This is pseudocode. If broker ACLs or service policies make external network calls outside the transaction, avoid holding DB transactions open for long; checks can run beforehand, followed by revision/guard rechecks inside the transaction. Crucially, never mark the inbox as processed when side effects have not committed. For external side effects, apply appropriate outbox/idempotency/reconciliation patterns.

## 31. Event handler authorization test matrix

Test in permitted broker/test environments with synthetic data. Every test must verify **ack/retry/DLQ**, database state, outbox/inbox, side effects, and audits.

| # | Scenario | Expectation |
| --- | --- | --- |
| 1 | Valid producer publishes permitted command type | Broker accepts |
| 2 | Producer lacks publish ACL | Reject, no event processed |
| 3 | Workload spoofs producer name in payload | Fails identity verification |
| 4 | Consumer lacks consume ACL | Cannot consume topic/group |
| 5 | Consumer has broker ACL but lacks business capability | No side effect |
| 6 | Command actor Bob holds permission at processing time | Can commit if state/context suffice |
| 7 | Bob is revoked after enqueue, before commit | Denied per lesson's current-time policy |
| 8 | Actor ID in payload differs from provenance | Reject/quarantine |
| 9 | Tenant in message differs from aggregate tenant | Reject, do not query/write wrong tenant |
| 10 | Resource ID exists in another tenant | Do not switch scope to find resource |
| 11 | Command action altered from approve to delete | Reject/schema/action mapping fails |
| 12 | Payload sends `authorized=true` | Ignore claim, still evaluate policy |
| 13 | Amount in payload differs from DB | Use authoritative source per policy |
| 14 | Invoice already cancelled | Do not commit approval |
| 15 | Creator self-approves | SoD Deny |
| 16 | Reviewer limit insufficient | ABAC Deny |
| 17 | MFA/assurance no longer valid | Denied per policy |
| 18 | PDP/PIP timeout | Indeterminate; no side effect |
| 19 | Domain event has valid outbox commit | Consumer processes per its own capability |
| 20 | Forged domain event claims `committed=true` | Untrusted, provenance fails |
| 21 | Actor role revoked after event commit | Do not rewrite history; consumer still checks downstream authority |
| 22 | Consumer sends private notes to unauthorized recipient | Deny/do not send |
| 23 | Consumer workload not permitted to send notification type | Deny |
| 24 | Recipient list supplied by payload | Untrusted; load audience from trusted source |
| 25 | Event contains access token/session cookie | Schema reject/redact; do not log secrets |
| 26 | Unsupported event schema version | Reject/DLQ per migration policy |
| 27 | Event missing required eventId/correlation/aggregate version | Invalid message |
| 28 | Tenant B event reaches consumer A | Do not write to projection/cache A |
| 29 | Duplicate eventId | Inbox deduplicates; side effect does not repeat |
| 30 | Same event delivered concurrently to two consumer instances | Single commit via idempotency guard |
| 31 | Stale event with lower aggregateVersion | Do not overwrite newer state |
| 32 | Aggregate version gap | Buffer/reconcile, do not guess |
| 33 | Outbox transaction rolls back | Do not publish domain event |
| 34 | Publish succeeds but publisher not yet marked sent | Retry causes no business duplicate |
| 35 | Consumer crashes after side effect before ack | Idempotency/outbox protects against duplicate |
| 36 | Consumer crashes after inbox insert before projection commit | Inbox and projection roll back together |
| 37 | External email timeout | Retry with idempotency/provider key |
| 38 | Authorization Deny retried infinitely | No retry storm; permanent handling |
| 39 | DLQ operator lacks tenant scope | Cannot read/redrive payload |
| 40 | DLQ redrive of command after revocation | Reauthorize, do not reuse old decision |
| 41 | Replay domain event to rebuild projection | Verify provenance/version; idempotent side effects |
| 42 | Replay old command | Check expiry/current authority/resource state |
| 43 | Forged saga compensation event | Do not invoke compensation |
| 44 | Broad service account processes another tenant's request | Confused deputy test must fail |
| 45 | Invalid or replayed webhook signature | Reject/quarantine |
| 46 | Consumer uses payload URL for outbound call | SSRF/allowlist protection |
| 47 | Forged permission-revoked event attempts to flush another tenant's cache | Reject per producer/tenant scope |
| 48 | Valid event but consumer lacks field permission | Use permitted fields only |
| 49 | Audit records Permit while DB rolls back | Outcome must not be COMMITTED |
| 50 | Audit/outbox failure on mandatory action | Fail closed/reconcile per policy |
| 51 | Handler receives unknown message type for dynamic dispatch | Reject, do not call arbitrary method |
| 52 | Event payload contains malicious HTML/script in notification | Output encode/sanitize for context |
| 53 | Consumer group shared across tenants | Business tenant isolation still enforced |
| 54 | Broker topic filter misses tenant | Consumer verifies scope itself |
| 55 | DLQ contains PII/secrets | Encryption, masking, retention, access audit |
| 56 | Valid notification event but recipient lost view access | Do not send restricted content/links |

### Testing side effects after Deny

Before and after a rejected message, verify:

- Invoice/status/version remain unchanged.
- No successful outbox domain event is created.
- No unauthorized payment, email, webhook, or file export is sent.
- No new grant/ACL/job is created.
- The inbox is not marked processed in a way that drops the message if policy requires retry.
- Audits record the decision/outcome accurately and never falsely log `COMMITTED`.

## 32. Scenario exercises with solutions

### Scenario A — Valid broker ACL but unauthorized user

`invoice-api` is permitted to publish to `invoice.commands` and `invoice-worker` is permitted to consume it. Bob is a viewer and sends `ApproveInvoiceCommand`. The worker checks only the broker ACL and approves.

**Answer:** Wrong. Broker ACLs verify workload/topic permissions, not that Bob has `invoice:approve`. The consumer must verify command provenance, actor, tenant, resource, SoD, limits, state, and current authorization per policy.

### Scenario B — Role revoked after enqueue

Bob was permitted when creating the command at 08:00, his role was revoked at 08:01, and the worker processed it at 08:02. Which semantics does this lesson choose?

**Answer:** Reauthorize at commit time. The worker rejects the command because current authority is no longer Permit. If a system chooses snapshot authorization at enqueue time, immutable capabilities/attestations and explicit revocation policies are required; never rely on payload booleans.

### Scenario C — Valid event but actor left the company

Bob validly approved at 08:00; the event committed and the outbox entry was written in the same transaction. Bob was disabled at 08:05; the reporting consumer received the event at 08:06. Should the historical event be dropped?

**Answer:** Not solely because Bob is now disabled. The consumer verifies that the event committed validly at origin time and updates projections within its own scope. If the downstream action sends private content or grants new access, evaluate current recipient/service policies separately.

### Scenario D — Payload declares a different tenant

An event signed by a valid producer has `tenantId=org_b` in its payload, while the actual aggregate belongs to `org_a`. What should the consumer do?

**Answer:** Reject/quarantine and audit the mismatch. A signature verifies origin/payload integrity, not that the producer had authority over aggregate B or A; tenant/resource must be bound using authoritative data sources.

### Scenario E — Forged committed domain event

A producer sends `InvoiceApproved` with `committed=true`, but there is no transaction/outbox/event-store record. May the email be sent?

**Answer:** No. Self-declared message fields are insufficient. The event verifier must confirm commit evidence from the outbox/event store or trusted attestation; without it, perform no side effects.

### Scenario F — Duplicate delivery

The broker delivers the same event twice and the notifier sends two emails. What is needed?

**Answer:** An inbox/idempotency key scoped by consumer + event ID + recipient, or provider-side idempotency. Record the inbox entry and business outcome consistently; external providers must support idempotency or reconciliation.

### Scenario G — Over-privileged worker

`report-worker` has DB credentials to read all tenants. A command from Carol@org_a requests exporting an invoice in tenant B. The worker only checks that its workload is active.

**Answer:** Confused deputy. Verify actor/command, the `invoice:export` action, the real tenant/resource, delegation/capabilities, field scope, and download policy; workload credentials do not replace business authority.

### Scenario H — DLQ redrive

A denied command is placed in the DLQ. An admin operator wants to redrive it one week later, after the actor has been revoked. Can the original decision be reused?

**Answer:** Under this lesson's semantics, the command must reauthorize current authority at execution time. The operator also needs redrive permission in the exact tenant/scope plus an audited reason. Never edit payloads to turn Deny into Permit.

### Scenario I — Saga compensation

The payment service receives a forged `PaymentFailed` event and triggers a refund automatically. Because this is compensation, can authorization checks be skipped?

**Answer:** No. Compensation is a new action requiring event provenance, saga causation, tenant/resource checks, state/version guards, and proper service capabilities. Forged events must never trigger refunds.

## 33. Event handler authorization implementation checklist

- [ ] Distinguished commands, domain events, notifications, and integration events in contracts?
- [ ] Producer and consumer workloads authenticated with trusted identities?
- [ ] Broker ACLs separate publish, subscribe/consume, admin, replay, and DLQ?
- [ ] Business PEP still checks action/resource/tenant/context beyond broker ACLs?
- [ ] Original/effective actor and workload identities stored separately with verified provenance?
- [ ] Tenant/resource/aggregate/version cross-checked against authoritative data sources?
- [ ] Event envelopes include event ID, type/schema, producer, actor/decision references, and causation/correlation?
- [ ] Never trust self-declared `authorized`, `isAdmin`, `tenantId`, or `committed` in payloads?
- [ ] Commands reauthorized at commit time or backed by snapshot capabilities with explicitly defined semantics?
- [ ] Committed domain events verified via trusted outbox/event-store/attestation?
- [ ] Consumers have separate permissions for downstream read/write/send/export; recipients verified?
- [ ] Minimal payloads with no tokens/cookies/secrets or full raw entities?
- [ ] Outbox written in the same transaction as business state?
- [ ] Inbox/idempotency handles duplicates, crashes, and external side effects?
- [ ] Ordering/version/replay/stale event rules defined?
- [ ] Retries distinguish temporary failures, Denies, invalid provenance, and conflicts?
- [ ] DLQ/replay/redrive enforces tenant scope, operator identity, retention, and auditing?
- [ ] Saga compensation and cache invalidation enforce separate authorization?
- [ ] Audits separate decision, delivery, and committed outcome?
- [ ] Negative tests verify zero DB mutations, outbox entries, emails, payments, jobs, or exports on Deny?
- [ ] Consumers/producers/service accounts granted least privilege and prevented from becoming confused deputies?

## 34. Conclusion

**Event handler authorization** requires protecting both the messaging channel and the business actions taken after delivery. Broker ACLs determine which workloads may publish/consume topics; **business authorization** must still evaluate principal/actor, action, resource, tenant, and context. For **commands**, the consumer is executing a new action and must verify authority according to execution/commit-time semantics. For **committed domain events**, consumers verify provenance and the origin-time decision, and then check their own permissions for the downstream operations they perform.

Combining **workload identity, verified event envelopes, tenant binding, PEP/PDP/PIP, outbox/inbox, idempotency, replay/DLQ controls, transaction guards, data minimization, auditing, and no-side-effect testing** reduces the risks of forged messages, confused deputies, cross-tenant access, and duplicate processing. This is how **least privilege**, **deny by default**, and **fail closed** are applied to asynchronous systems.
