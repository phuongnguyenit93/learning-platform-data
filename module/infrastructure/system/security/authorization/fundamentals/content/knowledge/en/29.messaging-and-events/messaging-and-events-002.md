# Message consumer identity: identifying and authorizing consumers in messaging and event systems

A user named Minh submits a request to export a financial report for tenant A. The API authenticates Minh, checks permission to create the request, and publishes `ExportReportRequested` to a queue. A few minutes later, a worker using a database credential with read access across multiple tenants processes the message. If the worker simply reads `tenantId` and `requestedBy` from the JSON and runs the query, Minh could abuse a mis-scoped or forged message to read tenant B's data. Conversely, if the worker records every action as `system`, the system completely loses track of **who actually requested the report export**.

**Message consumer identity** is the verifiable identity of the **consumer/workload that actually receives and processes the message**. This identity answers the question “**which service is executing?**”. It is **distinct** from producer identity (“who sent the message to the broker?”), initiator identity (“who initiated the business task?”), effective principal (“whose permissions are being evaluated?”), and the target resource owner. A consumer being allowed to subscribe/receive from a queue **does not implicitly** grant permission to perform every business action requested by the payload.

This lesson belongs to the **Messaging and events** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. The focus is on the **subject – action – resource – context** authorization model, distinguishing authentication from authorization, applying RBAC/ABAC, object/tenant permissions, server/worker-side enforcement, policy management, auditing, and testing privilege-escalation vulnerabilities in asynchronous systems.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish **consumer identity, workload/service principal, producer, initiator, effective principal, delegatee, executor, tenant principal**, and resource owner.
- Explain how **broker authentication/ACLs** differ from **business authorization** when a consumer processes a message.
- Design a **message envelope** with provenance, tenant binding, schema version, job/event ID, correlation/causation IDs, and bounded authorization evidence.
- Determine when a worker must **re-authorize the initiator**, when to use a **system principal**, and when delegation/approval evidence is required.
- Prevent consumers from becoming a **confused deputy** that uses broad service credentials to perform actions the sender is not allowed to do.
- Protect consumers against forged messages, replays, duplicate deliveries, dead-letter reprocessing, payload tampering, and tenant/object mapping errors.
- Enforce PEP/PDP at **execution time**, applying fail-closed, deny-by-default, roles/ACLs/SoD, and audit/redaction obligations.
- Coordinate outbox/inbox, idempotency, transactions, version fencing, and commit/acknowledge so permissions and side effects do not diverge.
- Apply TypeScript examples, SQL, policies, and negative test matrices to Kafka, AMQP/queues, or managed messaging services using the same principles.

## 2. Running example: asynchronous report export

Suppose a multi-tenant application has:

```text
Tenant A:
  Minh = account-24, tenant principal tp-A-24
  Role = finance_analyst
  Permission = report:request_export for project A1

Tenant B:
  Minh has no membership.

API:
  POST /tenants/A/reports/R42/export
  Action = report:request_export

Message:
  ExportReportRequested(jobId=job-501)
  tenantId=A
  reportId=R42
  initiator=account-24
  initiatorPrincipal=tp-A-24

Consumer:
  service principal = report-export-worker
  broker permission = consume report-export-jobs
  database technical capability = read reporting tables

Resource:
  report R42 belongs to tenant A, project A1
```

At the time of receiving the job, the worker must prove:

1. **It itself** is an authorized workload allowed to receive this message type and invoke the report service.
2. The message comes from an **authorized producer/integration**; the message ID and job record are not forged.
3. The initiator or system principal holds **business authority** under the action's policy.
4. Tenant, report, project, classification, destination, and field projection are within scope.
5. Job/resource state and permission freshness satisfy the **execution-time policy**.
6. After Permit, side effects are committed/idempotent, artifacts are protected, and audit records **both the executor and the initiator**.

If Minh loses export permission while the job is queued, the outcome depends on the **contract**: typically the worker must check permissions at execution time for sensitive data. If the product uses an **approval/signed intent** allowing approved work to complete despite certain subsequent changes, it must have explicit expiry/scope/revocation rather than turning a queue message into a permanent Permit.

## 3. Identity map: “who” can be multiple people or services

| Identity | Answers the question | Verification source |
| --- | --- | --- |
| **Producer identity** | Which service/integration published the message? | AuthN to broker, credentials/certs, ingress/integration registry |
| **Consumer identity** | Which workload receives/processes the message? | mTLS, workload identity, IAM role, broker principal, service token |
| **Executor principal** | Which service executes downstream side effects? | Service-to-service AuthN at call time |
| **Initiator actor** | Who initiated the business request? | API authentication and canonical job/audit record |
| **Tenant principal** | Which tenant does the initiator belong to, with what roles/grants? | Identity/membership store, versioned |
| **Effective principal** | Whose permissions are being evaluated? | Trusted delegation/impersonation/session context |
| **Delegator/recipient** | Who delegated, and who received the authority? | Delegation grant source of truth |
| **Resource owner** | Who owns the target object? | Authoritative resource DB/PIP |
| **Approver** | Who approved the workflow/exception? | Approval history recorded from an authenticated actor |
| **Broker admin** | Who administers queues/topics, ACLs, and policies? | Messaging infrastructure IAM/PAP |

Identities may overlap in some cases, but **their meanings must not be conflated**. For instance, `export-worker` is both consumer and executor; Minh is the initiator; Lan is the owner of R42. If the workflow runs on Lan's behalf via delegation, there is also an effective principal and grant.

### Visualizing the identity flow

```mermaid
flowchart LR
    U["Minh / initiator"] --> API["Report API / producer"]
    API --> JOB["Authorized canonical job"]
    JOB --> BROKER["Broker / topic / queue"]
    BROKER --> W["report-export-worker / consumer"]
    W --> PDP["PDP + PIP: identity/action/resource"]
    W --> DB["Reporting DB / execution"]
    W --> STORE["Private artifact storage"]
    W --> AUDIT["Audit: initiator + producer + executor"]
```

The broker knows an authenticated consumer received the message, but usually **does not know** whether Minh is allowed to export R42. That is the job of application authorization in the worker/domain service.

## 4. Broker authentication differs from business authorization

A consumer may have already:

- Authenticated successfully via mTLS, SCRAM, IAM, or broker-specific credentials.
- Been granted `SUBSCRIBE`/`READ` on topic `report-export-jobs`.
- Received permission to receive, ack, commit offsets, or publish result events.

None of these **imply**:

- The worker has permission to read any report across all tenants.
- The worker is allowed to alter roles/owners from message content.
- Minh has permission to export report R42.
- The worker is allowed to release an artifact with all PII fields.
- The worker is allowed to call a downstream API with global admin privileges on the initiator's behalf.

| Layer | Question | How it is checked |
| --- | --- | --- |
| **Broker authentication** | Which service is connecting? | Credentials and workload identity |
| **Broker resource authorization** | Which topics/queues may this service consume? | IAM/ACL/topic permissions |
| **Message provenance/integrity** | Are the event's origin and contents trustworthy? | Trusted producer, schema, signed/bound envelope, or canonical job |
| **Application action authorization** | Which business function is allowed to run? | `report:export`/`invoice:approve` policy |
| **Tenant/object authorization** | Which report, belonging to which tenant, may be acted on? | Canonical resource PIP + RBAC/ABAC/ACL |
| **Enforcement** | Which side effects are allowed to commit? | Protected use case/transaction/obligations |

**Example:** a Kafka ACL allowing principal `report-worker` to read a topic does not inspect each `reportId` in the payload. RabbitMQ queue/exchange permissions likewise do not replace invoice-level permission decisions. A managed queue service using IAM for `ReceiveMessage` does not make a message record authoritative for data access.

## 5. Consumer identity must be a dedicated workload identity

Never let every worker share a credential named `admin` or an engineer's personal account. A good identity typically has:

- A stable ID bound to the service/deployment/service account, never using hostnames as proof.
- Authentication to the broker and downstream services using infrastructure standards.
- Topic/queue scopes sufficient only to subscribe/consume, ack, and publish required results.
- Service-to-service permissions sufficient only to invoke protected business use cases.
- Managed rotation/revocation/expiry and credential distribution.
- Separation of development/staging/production; tenant/environment separation when risk requires it.
- Auditing of service principal, deployment/release version, consumer group/job/trace.

### A consumer group is not a principal

In Kafka, a **consumer group** coordinates partitions/offsets and can be an ACL target; it **does not prove** a process's identity. Workload credentials used for authentication must still be managed. Two processes with different identities could try to use the same group ID if broker/ACLs and network allow it; restrictive policies and auditing are required.

In competing-consumer queues, a queue may have multiple workers. `worker instance ID`, `pod name`, or `consumer tag` are useful for tracing, but **must not be treated as credentials**. Brokers may dispatch across different connections/channels; accountable identity must come from authentication and deployment controls.

### Avoid shared credentials

If `report-export-worker` and `refund-approval-worker` share a single super-privileged API key, compromising one service lets an attacker read both queues and invoke downstream services beyond its function. Separate service principals, topic ACLs, and business actions; never let unrelated workers consume sensitive events.

## 6. Producer identity is who published, not necessarily who requested

For example, when Minh clicks export:

```text
Producer workload identity = report-api-service
Initiator human actor = account-24 (Minh)
Tenant principal = tp-A-24
Consumer identity = report-export-worker
Executor identity = report-export-worker
```

If the broker verifies the message was published by `report-api-service`, this **does not prove** that `initiator=admin` in the payload is genuine. The API might have accepted `initiatorId` from the client without verification, or the message might have been replayed from history improperly.

### Producers must also authorize before publishing commands

Before creating `ExportReportRequested`, the API must:

1. Authenticate the real actor and tenant principal.
2. Check the **request export** action and scope/destination.
3. Resolve the canonical report by `tenant+reportId`.
4. Create a job record with actor/action/resource/evidence **from trusted context**.
5. Persist job + outbox or ensure publishing with transaction semantics.
6. Never enqueue a message if the request is Denied.

**Consumers must still re-verify at execution time** per the revocation/consistency contract. “Producer already checked” does not mean every state or permission remained immutable while queued.

## 7. Events differ from commands: required identities differ

| Message type | Meaning | Example | Authorization focus |
| --- | --- | --- | --- |
| **Command** | Requests executing an action | `ApproveInvoice`, `ExportReport` | Who requested/authorized executing the action? |
| **Domain event** | Announces an event that already happened | `InvoiceApproved`, `ReportCreated` | How is the consumer allowed to react? |
| **Integration event** | Transfers information across systems | `PaymentSettled` | Are integration source and tenant mapping trustworthy? |
| **System/scheduled command** | Workload self-initiated by policy | `ArchiveExpiredDocs` | System principal and policy state/scope |
| **Result/notification event** | Announces a side effect completed | `ExportFinished` | Who is allowed to receive the payload/artifact/result? |

A domain event `InvoiceApproved` **is not automatically a command to “pay now”**. Consumers must map event type → permitted reaction according to the state machine and integration policy; if a payload says `approved=true` but the source event lacks approval authority, do not legitimize an approval.

### Event-driven ≠ “no authorization needed”

A consumer updating a search index may be allowed to process `DocumentUpdated`, but that does not mean it may push all confidential fields into an index searchable by every tenant. A notification consumer may be allowed to receive an event, yet it must filter recipients and fields rather than sending content to users who no longer have access.

## 8. Four common execution-authority models

No single model uses the initiator for every message:

| Model | Authority source | Scenario | Risk |
| --- | --- | --- | --- |
| **On-behalf-of user** | Initiator + valid delegation/session | Export/report/approve requested by a user | Service credential acting in place of user causes confused deputy |
| **Workload-as-self** | Consumer service principal granted the action | Index sync, cleanup within bounded scope | Overly broad `system_admin` usage |
| **Approved business intent** | Job/approval granted at t1 with validity contract | Pre-approved settlement | Using expired or out-of-scope intent |
| **Mixed authority** | Service has permission to run, initiator has data permission | Scheduled export per user subscription | Skipping one of the two checks |

### Choosing based on business semantics

A notification worker sending a confirmation email for a committed event can rely on a **system principal** and a verified event without requiring the user to still hold request-creation permissions. Conversely, a worker exporting data for a new request usually must re-check the **initiator's current rights** before querying or releasing files. Failing to separate semantics can either break legitimate workflows or open vulnerabilities.

### A worker may support multiple modes, but must select explicitly

```text
messageType=ExportRequested:
  executionMode=ON_BEHALF_OF_USER
  requiredInitiatorAction=report:export

messageType=InvoiceApprovedEvent:
  executionMode=SYSTEM_EVENT_REACTION
  requiredConsumerAction=ledger:record_approval
  requiredSourceEvent=verified invoice workflow

messageType=RetentionSweep:
  executionMode=SYSTEM_SCHEDULED
  requiredConsumerAction=retention:archive_expired
```

`executionMode` must not be freely chosen by clients to turn a user job into a system job. Mapping must be configured and checked at the consumer based on **trusted message type and source**.

## 9. Message envelope for traceability and authorization

An illustrative internal envelope:

```json
{
  "messageId": "msg-8001",
  "messageType": "ReportExportRequested",
  "schemaVersion": 3,
  "occurredAt": "2026-11-28T04:00:00Z",
  "correlationId": "corr-913",
  "causationId": "request-501",
  "tenantId": "tenant-A",
  "jobId": "job-501",
  "producerServiceId": "report-api-service",
  "executionMode": "ON_BEHALF_OF_USER",
  "initiator": {
    "accountId": "account-24",
    "tenantPrincipalId": "tp-A-24",
    "authenticationSessionRef": "session-24"
  },
  "requestedAction": "report:export",
  "resource": {
    "type": "report",
    "id": "R42",
    "projectId": "project-A1"
  },
  "requestPolicyVersion": "authz-v13",
  "jobRevision": 5
}
```

**This is a sample contract**, not a universal standard for Kafka, AMQP, CloudEvents, or JSON Schema. Identity/action/resource fields are **claimed values** until the consumer verifies the source and cross-checks against the canonical job/policy. `requestPolicyVersion` only describes the snapshot at request time; it **does not grant permission at execution time**.

### Which fields matter?

| Field | Role | What to verify |
| --- | --- | --- |
| `messageId` | Idempotency/replay detection | Uniqueness within the right producer/type/tenant scope |
| `messageType` | Handler/action selection | Source/type allowlist; do not dispatch raw method names |
| `schemaVersion` | Parsing and validation | Reject unsupported or dangerous downgrades |
| `tenantId` | Requested tenant context | Match against canonical job/resource/integration mapping |
| `producerServiceId` | Claimed message origin | Does not replace authenticated publisher identity |
| `initiator` | Trace requester | Cross-check trusted job, session/delegation |
| `requestedAction` | Business action | Consumer determines action via trusted handler mapping |
| `resource` | Target object locator | Load canonical state/owner/classification from DB |
| `jobRevision` | Optimistic version/fencing | Compare against current job record |
| `correlationId`/`causationId` | Link traces and audits | Do not treat IDs as credentials |

**Do not use hard-to-guess `messageId`, `jobId`, or correlation IDs as bearer authorization.** They can act as locators; permissions must rely on verified principals and policies.

## 10. Trusted envelope does not mean trusted payload

Even when the broker authenticates the producer, data can still be wrong because:

- The producer accepted `requestedBy`, `role`, or `tenantId` directly from an untrusted request.
- The producer is compromised or holds overly broad publish permissions.
- The queue/topic permits unrelated services to publish.
- A message was replayed from a dead-letter queue or retention log after permissions were revoked.
- The consumer parses the wrong schema version or uses dangerous default fields.
- An integration event is signed, yet the merchant/tenant mapping in the DB differs from the payload.

### Canonical job pattern

Instead of trusting JSON carrying full permissions:

```text
Message:
  type = ReportExportRequested
  tenantId = A
  jobId = job-501
  revision = 5

Worker:
  verify authenticated source + message kind
  load job by (tenantId, jobId) from authoritative DB
  verify producer/job ownership, actor, action, resource, state
  re-evaluate current policy
  perform guarded execution
```

A job record is not automatically a Permit either if it can be tampered with, lacks state/version, or was created through an unchecked API. Still, it separates authoritative business data from payloads that may be forwarded repeatedly and tampered with.

### Message signatures and limitations

Message signing/MACs can prevent payload tampering and prove the signer if keys are properly managed, but **a valid signature only authenticates origin/integrity**—it does not prove the signer has permission for every object or action. When using signatures, verify audience, key identity/rotation, and timestamp/replay scope; if a signing key is compromised, have a revocation response ready.

## 11. Trust boundaries from client to consumer

```mermaid
sequenceDiagram
    participant U as User Minh
    participant A as API Producer
    participant J as Job DB
    participant B as Broker
    participant W as Consumer Worker
    participant P as PDP/PIP
    participant D as Report DB
    U->>A: POST export R42
    A->>A: Authn actor, tenant, request action
    A->>J: Commit trusted job + outbox
    A-->>U: Job accepted
    J->>B: Publish job reference
    B->>W: Deliver message
    W->>W: Authenticate workload, source/schema/job
    W->>J: Load canonical job and initiator
    W->>P: Current action/resource/tenant checks
    P-->>W: PERMIT or DENY
    W->>D: Authorized query/side effect only on PERMIT
    W->>J: Persist outcome + audit
```

**Trust is not “automatically inherited” across hops.** Broker ACLs govern publish/consume channels, the API PEP checks requests at enqueue time, the worker PEP checks actions at processing time, and the DB/storage enforces resource/scope at use time. A single flawed hop can turn the consumer into a privilege-escalation path.

## 12. Consumer entry points need explicit PEPs

Each handler must be mapped to an action/permission by **message type and context**, never relying on a client-filled `requestedAction`:

| Consumer handler | Service action | Human/initiator check | Resource |
| --- | --- | --- | --- |
| `handleReportExportRequested` | `report:execute_export_job` | `report:export` per execution policy | Report/project/fields |
| `handleInvoiceApprovalCommand` | `invoice:process_approval_command` | `invoice:approve`, SoD, workflow | Invoice |
| `handleInvoiceApprovedEvent` | `ledger:record_approved_invoice` | Verified upstream workflow event | Ledger transaction |
| `handleDocumentUpdated` | `search:update_index` | Event producer/source; index visibility policy | Document, authorized fields |
| `handleRetentionSweep` | `retention:archive_expired` | System principal; no human initiator | Documents with retention state |
| `handleAccountDisabled` | `session:revoke_for_account` | Verified identity service event | Account/sessions |
| `handleNotificationRequested` | `notification:dispatch` | Verified job/event and recipient policy | User/channel/message |

A handler may require **consumer method permissions**, **initiator actions**, **resource object permissions**, **context/SoD conditions**, and **obligations**. Having a row in a table does not mean all rows are evaluated identically; define clear contracts for testing.

### Do not let messages choose handlers via reflection

```ts
// DANGEROUS: calling method/role names taken from payload.
await handlers[message.methodName](message.payload);
```

Safer is a server-managed allowlist/schema dispatch:

```ts
const handlers = {
  ReportExportRequested: handleReportExportRequested,
  InvoiceApprovedEvent: handleInvoiceApprovedEvent,
  RetentionSweep: handleRetentionSweep
} as const;
```

Even with an allowlist, **each handler** must still verify source, consumer identity, and business authorization; do not treat the registry as a Permit.

## 13. How is workload identity verified?

In real deployments, consumers can obtain identity via:

- Kubernetes service accounts mapped to cloud/workload identities with appropriate audience and trust policies.
- mTLS certificates issued by a workload identity system with scope and expiration.
- IAM roles on compute instances, containers, or serverless functions.
- OAuth client credentials with a service principal and tokens scoped to the right resource server.
- Broker-specific client certificates/SASL mechanisms governed specifically for topics/queues.

**No single mechanism is mandatory for every broker.** What matters is that **identity is authenticated at every trust boundary**, bound to the running workload, free of overly broad static secrets in source code, and never trusting a `consumerId` field in a message.

### Runtime identity must not be inferred from image names

A container named `report-worker` could run with different credentials or be reconfigured by an operator. Policies should never check `process.env.SERVICE_NAME === "report-worker"` as proof of identity. Consumers must authenticate to the broker/downstream using credentials issued to that service principal; claims must be checked by the verifier for issuer/audience/expiry/signature per contract.

### A consumer calling downstream services

```text
report-export-worker (executor service identity)
  -> ReportService.QueryData (downstream)
  -> ObjectStorage.WritePrivateArtifact
  -> NotificationService.NotifyInitiator
```

Each target service can enforce **method-level service authorization** alongside tenant/resource/initiator authorization. Broker consume permission **must not turn into system-wide admin privilege** across the entire chain.

## 14. Consumer identity and tenant principals are not in the same namespace

A user may have multiple tenant principals:

```text
account-24 (Minh)
  ├─ tenant A / principal tp-A-24 / role finance_analyst
  └─ tenant B / not a member

report-export-worker:
  workload service principal svc-report-export
  technical capability read warehouse data
```

The worker must distinguish:

- **The tenant in which the job/request is allowed to operate:** verified from canonical job and object.
- **The human initiator's tenant principal:** `tp-A-24`, never using a role from the account in another tenant.
- **The workload service principal:** `svc-report-export`, verified in infrastructure and downstream.
- **The resource tenant:** fetched from the report DB/metadata, never unconditionally from the JSON payload.

### Do not use a “cross-tenant service” as a bypass

A service allowed to scan multiple tenants may be a **valid system principal**, but it must have its own actions and tenant-selection policies. For user-initiated exports, running a workload with cross-tenant technical access does not mean the user may export across all tenants.

```text
PERMIT(user-initiated export R42) =
  WorkloadCanExecuteExport(svc-report-export)
  AND InitiatorCanExport(tp-A-24, R42)
  AND JobTenantMatchesResource(A, R42)
  AND DestinationAndFieldsAllowed
  AND CurrentStateAndContextAllowed
```

A system may support system-authorized workflows with no human initiator, but it must use an **explicitly declared model**, never turning `initiator=null` into `admin` or `system_allow_all`.

## 15. Authenticating external producers and events

Webhooks or external integrations may be turned into messages for consumers:

```text
External Provider -> Webhook API -> Internal Broker -> Payment Worker
```

At the webhook boundary, source authentication can include signature/MAC, timestamp, and replay checks per the provider contract; the application then maps the provider identity to a server-configured **integration account/merchant/tenant**.

The consumer must distinguish:

1. **Provider identity** verified by the webhook ingress.
2. **Internal producer service** that published the message after validation.
3. **Merchant/tenant/resource** the event is allowed to affect.
4. **Consumer workload identity** executing the state transition.

```json
{
  "providerEventId": "evt-730",
  "providerAccountRef": "merchant-591",
  "tenantId": "tenant-B",
  "paymentId": "P42",
  "eventType": "payment.settled"
}
```

Do not trust `tenantId`/`paymentId` merely because the webhook signature is valid; resolve `merchant-591` and the canonical payment belonging to that integration/tenant. A provider trusted to confirm settlement **must not** be able to request `role:assign` or `invoice:approve` through an arbitrary event type.

### Internal re-publishing does not “sanitize” bad input

When a webhook ingress re-publishes through a producer service with valid mTLS, the message can still carry bad data. Trusted producers must actually validate payloads, bind tenants, and write canonical event records. Consumers must still enforce resource/action/state checks rather than arguing “internal messages are always right.”

## 16. Delegation and impersonation must not erase the real actor

A support agent Minh uses an impersonation session to act on behalf of Lan:

```text
Authenticated actor = support-minh
Effective subject = customer-lan / tp-A-17
Impersonation session = imp-238
Consumer executor = report-export-worker
Job action = report:export
```

If the message only records `requestedBy=customer-lan`, the worker and audit log may attribute the action to Lan even though Minh initiated it. The envelope/job should preserve:

```json
{
  "actorAccountId": "support-minh",
  "effectiveTenantPrincipalId": "tp-A-17",
  "impersonationSessionId": "imp-238",
  "initiatorAction": "report:export",
  "executorServiceId": "report-export-worker"
}
```

These values are trustworthy only after the consumer **resolves the job, session, and grants** against authoritative sources. If the impersonation session expires or is revoked, the job must be handled per the execution-time contract. Do not use a worker to leak data beyond a `VIEW_AS` scope or perform actions forbidden under impersonation.

### Delegation grants

A user may grant `report:export` to a delegatee in project A1. The worker needs to:

- Look up the exact grant ID/chain, delegator/delegatee, tenant, action, object scope, and expiry.
- Check that the grant is still valid under policy when the job is processed.
- Never accept `delegated=true` or `onBehalfOf=admin` from the payload as a Permit.
- Never use someone else's grant just because the consumer holds a privileged technical account.
- Audit the authenticated initiator, effective principal, grant revision, and executor.

### Delegation revoked between enqueue and execution

```text
t1: Minh holds D-101 and enqueues the job.
t2: Lan revokes D-101.
t3: Worker processes the job.
```

If policy requires a current delegation at execution time, the job must be Denied at t3. If the domain uses an **approved intent** valid independently of the grant post-approval, it must have explicit scope, expiry, revocation mechanism, and audit; **do not treat a message snapshot as permanent authority**.

## 17. RBAC, ABAC, ACL/ReBAC, and object conditions at the consumer

Example of invoice approval via messaging:

```text
Consumer = invoice-approval-worker
Initiator = Minh / tp-A-24
Action = invoice:approve
Invoice = P42 / tenant A / project A1
State = SUBMITTED
Amount = 23,000,000 VND
Creator = Minh
```

Minh having the `approver` role is not enough: if **maker–checker SoD** forbids the same actor from creating and approving P42, the worker must block it. Evaluation model:

```text
CanProcessApproval =
  ServiceCanExecute(invoice-approval-worker)
  AND InitiatorAuthenticatedAndScoped
  AND HasActionPermission(initiator, invoice:approve)
  AND TenantAndObjectScopeAllowed
  AND StateAndAmountPolicySatisfied
  AND ActorNotConflictingMakerOrSubmitter
  AND Delegation/ImpersonationRestrictionsSatisfied
  AND ObligationsSatisfied
```

**Do not infer owner, creator, amount, tenant, or state from the message to decide** if the business DB may have changed; the worker must load the canonical resource at check/commit time. Messages may reference an expected version to detect conflicts.

### An assigned RBAC role does not mean an active role

If the system uses Dynamic Separation of Duties (DSD), permissions must be based on **role/session activation or approved action context** per policy, not the union of all assigned roles of a user. For long-running jobs, define explicitly whether a session role activation snapshot still applies at execution time; never legitimize an approval job if the actor later switched roles and policy requires current permissions.

### ReBAC/ACLs can change while queued

Minh belonged to project A1 at enqueue time but was removed from the project before the worker ran. If policy enforces current ACLs, the worker must Deny. `projectId=A1` in the payload does not guarantee Minh still has membership; the object may also have moved to another project.

## 18. Evaluating authorization at execution time

A request has at least two moments in time:

```text
t_request: API checks permission to create the job.
t_enqueue: job + outbox commit.
t_receive: worker receives the message.
t_check: worker resolves job/resource/policy.
t_commit: worker writes side effect or releases artifact.
t_ack: worker acknowledges processing the message.
```

**Two decisions may legitimately differ** if principal, policy, resource state, or scope changes. Define:

- Permission **at request time** to prevent unauthorized messages from being enqueued.
- Permission **at worker execution time** to satisfy revocation/freshness.
- Conditions **at commit time** to prevent TOCTOU.
- Semantics for jobs with **durable approval** (if allowed to run after revocation).

### Revocation example

```text
t1: Minh has report:export on R42, job accepted.
t2: Minh's project membership is revoked.
t3: Worker receives job, trusts only requestPolicyVersion from t1.
t4: Worker exports report containing sensitive data.
```

If the contract requires current permissions at t3/t4, this is a security flaw. **A `job accepted` message is not an immutable Permit.**

### Choosing a consistency contract

| Level | Meaning | What must be proven |
| --- | --- | --- |
| **Strong revocation** | No new side effects based on revoked permissions after effective time | Online recheck/locking/version fencing |
| **Bounded delay** | Maximum published staleness window | Cache TTL/invalidation/telemetry |
| **Approved intent** | Approved job carries independent authority until expiry/abort | Approval token/record, scope, state, revocation mechanism |

Do not claim strict revocation when data is only eventually consistent. For payments or sensitive data exports, prefer sufficiently fresh checks close to commit/file release.

## 19. Consumers need dedicated policies for sensitive operations

Workload action lists can differ from initiator actions:

| Workload | Business operation | Workload action | Initiator/source check |
| --- | --- | --- | --- |
| `export-worker` | Export report | `report:execute_export_job` | `report:export` or approved intent |
| `approval-worker` | Approve invoice | `invoice:execute_approval` | `invoice:approve` + SoD |
| `notification-worker` | Send notification | `notification:send_for_event` | Event source/recipient scope |
| `indexer` | Index document | `search:index_document` | Verified domain event, field visibility |
| `retention-worker` | Archive expired | `retention:archive_expired` | System principal, state/hold |
| `billing-worker` | Record settlement | `ledger:record_settlement` | Verified provider event + state machine |

**Workload actions** prevent a consumer authorized for `search:index_document` from calling `role:assign` downstream merely because it holds a valid service certificate. Likewise, a user with `report:export` cannot run retention or admin scripts.

### Downstream call permissions

For example, `report-export-worker` calling `ReportService.ExportJob`:

```text
Request authentication:
  callerService = report-export-worker
  audience = report-service

Authorization:
  callerService can invoke ExportJob
  AND canonical job authorized and current
  AND data/tenant/field constraints satisfied
```

Do not let downstream services trust `X-Service-Name`/`X-Actor-Id` sent arbitrarily by clients; use verified credentials/bound context.

## 20. Event-reaction consumers still have bounded permissions

A search indexer receives `DocumentUpdated` from the Documents service. It may legitimately run using only a service principal:

```text
Producer = documents-domain-service
Consumer = search-indexer
Action = search:update_index
Document = doc-A-42
Index policy = exclude internalNotes, redact PII
```

The indexer does not need to impersonate the **document author** to operate; however, it still must:

- Authenticate the upstream producer and event provenance.
- Read the document from an authoritative source within the right tenant.
- Index only policy-permitted fields; never fetch `full_row` and publish the index for all users.
- Protect search results with **query-time authorization**, since ACLs can change after indexing.
- Log the event/job outcome and downstream service identity.

### Notification consumers

A consumer sending `InvoiceApproved` to a recipient must check who may receive the notification and which fields it may contain. An event published by a trusted domain service **does not make customer B's email deliverable to customer A**. Check canonical recipient/tenant/template and field redaction; do not trust `emailTo` from a message if the sender is not authorized to choose recipients.

### Valid event, changed resource

A `DocumentUpdated` event is published while D42 belongs to A1; before the indexer runs, D42 moves to project A2. The consumer must know whether it indexes event-time snapshots or current state; if a snapshot contains newly restricted data, it must not accidentally expose it under old visibility. Explicit event/version semantics and ACL freshness are required.

## 21. Broker ACLs, topic/queue segregation, and least privilege

Beyond business authorization, restrict which principals can:

- Publish/produce message types/topics or exchanges.
- Consume/subscribe from queues/topics.
- Commit offsets/ack/delete messages.
- Create/delete topics/queues and modify ACLs.
- Replay/reprocess from DLQs.
- Read historical payloads or retention logs.
- Publish privileged events such as `RoleGranted` or `PaymentSettled`.

**Conceptual policy example**, not specific ACL syntax:

| Principal | Consume | Produce | Admin/replay |
| --- | --- | --- | --- |
| `report-api-service` | Should not consume export queue | `report.export.requested` | No |
| `report-export-worker` | `report.export.requested` | `report.export.completed` | No |
| `invoice-domain-service` | Workflow commands per contract | `invoice.approved` | No |
| `notification-worker` | Verified `*.notification_eligible` | Delivery result | No |
| `security-operator` | Per approved investigative scope | Cannot arbitrarily emit finance events | Limited break-glass |

Broker-wide wildcards `*` expand access beyond expectations. Scope ACLs strictly by **environment, topic, consumer group, and action**, supporting rotation, review, revocation, and configuration drift auditing.

### A topic is just a transport channel

A topic named `tenant-A-events` helps isolate traffic, but **does not replace tenant/resource checks inside the consumer**. Multi-tenant topics must preserve tenant binding even more strictly, and a worker allowed to read multiple topics is not automatically allowed to view all customer data.

## 22. Replay, retries, and at-least-once delivery must not multiply authority

Common messaging systems can deliver a message multiple times due to retries, timeouts, rebalancing, or lost acks. Consumers must assume this can happen:

```text
message M delivered
worker commits DB side effect
worker crashes before ack
message M redelivered
```

When handling `RefundRequested`, running twice could issue two refunds even though the original action was valid only once. **Idempotency must be bound to action/resource/tenant and the state machine**, not just returning the same HTTP status.

### At-least-once, exactly-once, and external side effects

A broker offering exactly-once within a specific transaction/stream-processing boundary **does not guarantee** exactly-once across every external database, email provider, payment gateway, and object storage. Outbox/inbox patterns, idempotency keys, unique constraints, and domain compensating actions are required.

### Replays also require execution-time authorization

A `ExportRequested` message from last month may still exist in the retention log. When an operator replays it after a role revocation, the consumer must not rely on the old `requestWasAuthorized=true` to release data against policy if the contract demands current permissions.

### Idempotency namespaces

A key `messageId=123` may appear from two producers or two tenants. Never dedupe with a global key if IDs are not truly global/canonical; design:

```text
dedupeKey =
  trustedProducerId + messageType + tenantId + messageId
```

This is **one option**, not a sufficient formula for every domain: you may also need canonical job ID, effect ID, action version, approval round, recipient, and expected resource state. Deduplication must not skip authorization and must not let tenant A “swallow” tenant B's messages.

## 23. SQL: canonical job, producer, and identity audit

An abbreviated PostgreSQL model for requester-bound jobs:

```sql
CREATE TABLE tenant_principals (
    tenant_id UUID NOT NULL,
    principal_id UUID NOT NULL,
    account_id UUID NOT NULL,
    status TEXT NOT NULL CHECK (
      status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')
    ),
    entitlement_version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, principal_id),
    UNIQUE (tenant_id, principal_id, account_id)
);

CREATE TABLE export_jobs (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    initiator_account_id UUID NOT NULL,
    initiator_principal_id UUID NOT NULL,
    requested_action TEXT NOT NULL
      CHECK (requested_action = 'report:export'),
    report_id UUID NOT NULL,
    project_id UUID NOT NULL,
    destination_ref TEXT NOT NULL,
    delegation_id UUID,
    state TEXT NOT NULL CHECK (
      state IN (
        'QUEUED', 'PROCESSING', 'DENIED',
        'COMPLETED', 'FAILED', 'CANCELLED'
      )
    ),
    version BIGINT NOT NULL DEFAULT 1,
    expected_report_version BIGINT,
    policy_version_at_request TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMPTZ NOT NULL,
    lease_owner TEXT,
    lease_until TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (
      tenant_id, initiator_principal_id, initiator_account_id
    ) REFERENCES tenant_principals (
      tenant_id, principal_id, account_id
    ),
    UNIQUE (tenant_id, initiator_account_id, idempotency_key),
    CHECK (expires_at > created_at)
);

CREATE TABLE messaging_outbox (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    aggregate_id UUID NOT NULL,
    aggregate_version BIGINT NOT NULL,
    message_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ
);

CREATE TABLE messaging_inbox (
    consumer_service_id TEXT NOT NULL,
    trusted_producer_id TEXT NOT NULL,
    message_id UUID NOT NULL,
    tenant_id UUID NOT NULL,
    message_type TEXT NOT NULL,
    processing_state TEXT NOT NULL CHECK (
      processing_state IN ('CLAIMED', 'COMPLETED', 'REJECTED')
    ),
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMPTZ,
    PRIMARY KEY (
      consumer_service_id, trusted_producer_id,
      message_id, tenant_id, message_type
    )
);

CREATE TABLE export_job_audit (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    job_id UUID NOT NULL,
    initiator_account_id UUID NOT NULL,
    executor_service_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    action_code TEXT NOT NULL,
    resource_id UUID NOT NULL,
    policy_version TEXT,
    decision TEXT NOT NULL,
    outcome TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (tenant_id, job_id)
      REFERENCES export_jobs (tenant_id, id)
);
```

**This schema is for learning, not a complete production system.** It omits report/project tables, destination ACLs, resource owners, entitlement snapshot governance, approval chains, webhook sources, outbox claim/locking, inbox retry leases, artifact states, audit immutability, and transaction isolation details. Job `tenant_id` needs foreign keys/validation against reports in the same tenant; `idempotency_key` needs retention and semantics per effect. `lease_owner` is a diagnostic/lease key, **not proof of workload identity**.

### Why record both initiator and executor?

`initiator_account_id` and `initiator_principal_id` record who made the request under the tenant context. `executor_service_id` in the audit records which workload executed it. Storing only `created_by=system` makes it impossible later to find the human initiator. Storing only `created_by=Minh` obscures which worker and deployment version produced the artifact.

### What if the DB identity is no longer active?

A foreign key only guarantees a principal row exists, **not** that it is still `ACTIVE`. The worker must check current membership, roles/grants, delegation, and policy per the execution contract. A `policy_version_at_request` column is historical evidence, **not an automatic Permit**.

## 24. Transactional outbox: avoid orphan messages

Two dangerous operations:

```text
1. API publishes message before committing job to DB.
   -> Worker receives a non-existent / unapproved job.

2. API commits job to DB first, then direct publish fails.
   -> User gets job accepted, but no message exists for workers to run.
```

**Transactional outbox** places the job and the event to publish **within one DB transaction**:

```sql
BEGIN;

-- Authorization step has already verified principal, action, report,
-- and policy. Write data using trusted tenant/account values.

INSERT INTO export_jobs (
  tenant_id, id,
  initiator_account_id, initiator_principal_id,
  requested_action, report_id, project_id,
  destination_ref, state, policy_version_at_request,
  idempotency_key, expires_at
) VALUES (
  :verified_tenant_id, :new_job_id,
  :authenticated_actor_id, :verified_tenant_principal_id,
  'report:export', :canonical_report_id, :verified_project_id,
  :validated_destination_ref, 'QUEUED', :policy_version,
  :idempotency_key, :expires_at
);

INSERT INTO messaging_outbox (
  id, tenant_id, aggregate_id,
  aggregate_version, message_type, payload
) VALUES (
  :outbox_id, :verified_tenant_id, :new_job_id,
  1, 'ReportExportRequested', :minimal_job_ref_jsonb
);

COMMIT;
```

The outbox publisher runs under a **dedicated workload identity** permitted to read/publish only the designated queues/event types; it only sends after transaction commit, with retries and idempotency. The same event may be published multiple times if the publisher crashes after publishing but before updating `published_at`; consumers must still handle duplicates.

### Outbox does not enforce permissions by itself

If a producer lets users send `tenantId=B` unchecked, the outbox merely makes that mistake durable. Request authorization must complete before creating the job/outbox, and canonical data must bind actor + tenant + resource.

### API success is not job success

A `202 Accepted` response should describe “request accepted” and return a job ID. It **does not mean** the report was exported under policy. The job may transition to `DENIED` if permissions are revoked before execution. Protect the status API with tenant/object checks so guessing a job ID does not expose another user's results.

## 25. Inbox, idempotency, and “when to ack?”

Consumers can receive duplicate messages due to retries, partition rebalances, or visibility timeouts. An inbox tracks processing state for a **specific consumer effect**:

```text
Receive M
  -> Authenticate service/source, parse schema
  -> Check canonical job
  -> Claim work atomically
  -> Authorize action at execution time
  -> Execute guarded effect
  -> Commit job outcome + audit/inbox state
  -> Ack/commit offset once durable state is established
```

**This order is a logical model.** Depending on the broker, `ack`, offset commits, visibility timeouts, transactions, and partition ordering work differently. Do not equate a DB transaction with a broker transaction unless a coordination mechanism exists.

### If the side effect committed but ack failed

The message arrives again; the worker must detect that the **effect has already completed** and not re-run a refund/approval/export depending on domain rules. Use unique effect IDs/state guards/idempotency keys. Return `already completed` after checking **job scope/identity**—never treat a duplicate as a reason to skip authentication.

### If authz returns Deny, ack or retry?

Distinguish:

- **Permanent authorization denial:** grant revoked, user lacks permission, tenant mismatch → do not retry infinitely hoping it turns into Allow; record `DENIED`/audit and ack/quarantine per policy.
- **Transient PDP/PIP outage:** do not execute; retry with backoff, TTL, and dead-letter handling per operations.
- **Malformed/unknown message:** reject/quarantine; never auto-dispatch under admin privileges.
- **Concurrency conflict:** re-evaluate or stop per idempotency/expected version; never drop guards to force success.

Do not “convert” a Deny into business success; you may ack **message delivery** once a durable `DENIED` outcome has been recorded to prevent infinite reprocessing, while the business system records that the action **was not executed**.

### Managing processing leases

A `CLAIMED` inbox row can be abandoned if a worker crashes. If another worker is allowed to claim after a timeout, use **fencing tokens/lease generations** so an old worker waking back up cannot commit concurrently. `lease_owner="pod-7"` is just a string; you need workload authorization, canonical claims, and version guards.

## 26. SQL: claiming jobs and preventing concurrent processing

Example of a lease-based job claim transaction:

```sql
UPDATE export_jobs
SET state = 'PROCESSING',
    lease_owner = :verified_executor_service_instance_ref,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '2 minutes',
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :canonical_job_id
  AND expires_at > CURRENT_TIMESTAMP
  AND (
    state = 'QUEUED'
    OR (
      state = 'PROCESSING'
      AND lease_until < CURRENT_TIMESTAMP
    )
  )
  AND version = :expected_job_version
RETURNING id, state, version, lease_until;
```

If `RETURNING` is empty, the worker must not assume “claimed successfully” or proceed directly to creating artifacts. A long lease does not replace execution-time authorization; an expired lease **does not guarantee** the old worker has stopped running.

### Completion guard

```sql
UPDATE export_jobs
SET state = 'COMPLETED',
    lease_owner = NULL,
    lease_until = NULL,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :job_id
  AND state = 'PROCESSING'
  AND version = :claimed_job_version
  AND lease_owner = :claimed_lease_owner
  AND lease_until > CURRENT_TIMESTAMP
RETURNING id, version;
```

This is only **one layer against lost updates**. If an artifact was already released externally before the completion `UPDATE`, a failed DB guard still cannot “recall” released data. Design **private staging artifact → commit job authorization/result → guarded publication/download** with matching idempotency.

### Races with revocation

Suppose a worker checks permission at t1, Minh's role is revoked at t2, and the worker writes a file to a public location at t3. A job version guard **is insufficient** because role state changed in another table/service. Revalidation and a consistency/revocation contract are required: locks, entitlement versions, valid canonical policy snapshots, or checks prior to releasing data. If the current system cannot guarantee strict consistency, do not claim permissions are revoked instantaneously.

## 27. TypeScript: distinguishing VerifiedConsumer and VerifiedInitiator

Types help reduce errors from confusing actor and executor:

```ts
type VerifiedWorkload = Readonly<{
  kind: "WORKLOAD";
  serviceId: string;
  brokerAudience: string;
  deploymentEnvironment: "production" | "staging";
  sessionRef: string;
}>;

type VerifiedInitiator = Readonly<{
  kind: "HUMAN";
  accountId: string;
  tenantPrincipalId: string;
  tenantId: string;
  entitlementVersion: number;
}>;

type VerifiedSystemAuthority = Readonly<{
  kind: "SYSTEM";
  serviceId: string;
  policyGrantId: string;
  tenantScopeId: string;
}>;

type TrustedJobContext = Readonly<{
  executor: VerifiedWorkload;
  initiator: VerifiedInitiator | VerifiedSystemAuthority;
  producerServiceId: string;
  tenantId: string;
  jobId: string;
  messageId: string;
  messageType: "ReportExportRequested";
  action: "report:export";
  requestId: string;
}>;
```

**TypeScript types do not verify identity at runtime.** Never let any consumer do `JSON.parse(payload) as TrustedJobContext` and trust these fields. A trusted context may only be constructed after:

1. Broker/workload authentication via infrastructure sources.
2. Verifying producer/source and message type/schema/integrity.
3. Resolving the canonical job/initiator/tenant from the DB.
4. Resolving current membership/delegation/approval via the PIP.
5. Mapping the required action from a governed handler policy.

### Distinguish initiator type for system jobs

Do not fabricate `VerifiedInitiator {accountId: "system"}` to bypass user authentication. A system job has its own **VerifiedSystemAuthority**, dedicated action/method/tenant scope; consumers Permit only if policy explicitly allows the service to do so.

## 28. TypeScript: building trusted context from a message

Pseudocode for an adapter:

```ts
type RawDelivery = Readonly<{
  body: unknown;
  brokerDeliveryId: string;
  authenticatedSubscriberServiceId: string;
  authenticatedPublisherServiceId?: string;
}>;

async function resolveExportJobContext(
  delivery: RawDelivery,
  runtime: ConsumerRuntimeIdentity
): Promise<{
  context: TrustedJobContext;
  job: CanonicalExportJob;
}> {
  // Runtime/workload credentials already verified with broker.
  const executor = await workloadIdentity.verifyConsumerRuntime({
    runtime,
    allowedServiceId: "report-export-worker",
    requiredQueue: "report-export-jobs"
  });

  const msg = parseAndValidateExportMessage(delivery.body);
  if (msg.type !== "ReportExportRequested") {
    throw new PermanentMessageRejection("UNKNOWN_TYPE");
  }

  const source = await messageSourceVerifier.verify({
    delivery,
    expectedProducerServiceId: "report-api-service",
    messageId: msg.messageId,
    expectedSchemaVersion: msg.schemaVersion
  });
  if (!source.verified) {
    throw new PermanentMessageRejection("UNTRUSTED_PRODUCER");
  }

  const job = await exportJobs.findCanonical({
    tenantId: msg.tenantId,
    jobId: msg.jobId
  });
  if (!job || job.version !== msg.jobRevision) {
    throw new PermanentMessageRejection("JOB_NOT_CURRENT");
  }
  if (job.requestedAction !== "report:export") {
    throw new PermanentMessageRejection("UNEXPECTED_JOB_ACTION");
  }

  const principal = await identities.findTenantPrincipal({
    tenantId: job.tenantId,
    principalId: job.initiatorPrincipalId,
    accountId: job.initiatorAccountId
  });
  if (!principal) throw new AuthorizationDeniedError();

  return {
    job,
    context: {
      executor,
      initiator: {
        kind: "HUMAN",
        accountId: principal.accountId,
        tenantPrincipalId: principal.id,
        tenantId: principal.tenantId,
        entitlementVersion: principal.entitlementVersion
      },
      producerServiceId: source.verifiedProducerId,
      tenantId: job.tenantId,
      jobId: job.id,
      messageId: msg.messageId,
      messageType: "ReportExportRequested",
      action: "report:export",
      requestId: source.correlationId
    }
  };
}
```

**These interfaces/helpers are hypothetical, not drop-in production code.** Some brokers do not provide `authenticatedPublisherServiceId` per message after storage, so `messageSourceVerifier` must rely on real architectural mechanisms: signed envelopes, trusted ingress, job DBs, topic producer ACLs, audit provenance, and tamper-proof boundaries. Never invent a non-existent field and claim the producer was authenticated.

**Version nuance:** if job revision increments on claim/heartbeat, checking `msg.jobRevision === job.version` would reject valid duplicates. Production needs to separate `requestRevision` (immutable intent reference) from `processingVersion`/lease, or have the handler look up the job's terminal state/idempotency on stale messages rather than “one version for everything.”

## 29. TypeScript: consumer PEP for user-initiated export

```ts
async function handleExportRequested(
  delivery: RawDelivery,
  runtime: ConsumerRuntimeIdentity
) {
  const { context, job } =
    await resolveExportJobContext(delivery, runtime);

  const report = await reports.findCanonical({
    tenantId: context.tenantId,
    reportId: job.reportId
  });
  if (!report || report.projectId !== job.projectId) {
    throw new AuthorizationDeniedError();
  }

  // This handler only processes user-initiated exports; system jobs use a separate policy.
  if (context.initiator.kind !== "HUMAN") {
    throw new AuthorizationDeniedError();
  }

  const currentPrincipal = await identities.requireActiveTenantPrincipal({
    tenantId: context.tenantId,
    accountId: context.initiator.accountId,
    principalId: context.initiator.tenantPrincipalId
  });

  // Must check both service permissions and initiator permissions.
  const decision = parseValidatedDecision(await pdp.evaluate({
    subject: {
      executorServiceId: context.executor.serviceId,
      initiatorAccountId: currentPrincipal.accountId,
      initiatorPrincipalId: currentPrincipal.id,
      tenantId: context.tenantId
    },
    action: "report:export",
    resource: {
      type: "report",
      id: report.id,
      tenantId: report.tenantId,
      projectId: report.projectId,
      classification: report.classification,
      ownerPrincipalId: report.ownerPrincipalId,
      version: report.version
    },
    context: {
      messageId: context.messageId,
      jobId: context.jobId,
      destinationRef: job.destinationRef
    }
  }));

  if (decision.effect !== "PERMIT") {
    await exportJobs.markDeniedAndAudit({
      tenantId: context.tenantId,
      jobId: job.id,
      initiatorId: currentPrincipal.accountId,
      executorServiceId: context.executor.serviceId,
      decision
    });
    return;
  }

  const obligations = obligationEnforcer.validate(decision.obligations);
  await obligationEnforcer.requireBeforeExecution(obligations);

  await exportWorkflow.executeWithCurrentAuthorization({
    context,
    jobId: job.id,
    expectedJobRevision: job.version,
    reportId: report.id,
    expectedReportVersion: report.version,
    requiredObligations: obligations,
    authorizationEvidence: decision
  });
}
```

**This code illustrates architecture and is not complete for production.** Guard `context.initiator.kind === "HUMAN"` separates user-initiated jobs from system jobs; production also needs fail-closed handling for PDP/PIP/timeouts, changing user permissions, and consumer/job claims. `executeWithCurrentAuthorization` must recheck necessary conditions at commit/artifact release; **never treat function names or `expectedVersion` arguments as security guarantees**.

### Workers must not derive authority from the broker alone

An unsafe branch:

```ts
// WRONG: receiving the message => automatically allow exporting data.
if (brokerMessageReceived && consumerHasDbCredential) {
  await reports.exportAll(message.tenantId, message.reportId);
}
```

A broker subscription and database connection do not prove the initiator has `report:export`, nor do they prove `reportId` belongs to that `tenantId`.

## 30. Illustrative Rego v1 policy: executor and initiator

A **Rego v1** policy describing minimum conditions for a user-initiated report export:

```rego
package messaging.export

import rego.v1

default allow := false

trusted_executor if {
  input.executor.authenticated == true
  input.executor.service_id == "report-export-worker"
  input.executor.allowed_action == "report:execute_export_job"
}

trusted_message if {
  input.message.source_verified == true
  input.message.canonical_job_verified == true
  input.message.message_type == "ReportExportRequested"
  input.message.job_tenant_id == input.resource.tenant_id
}

valid_initiator if {
  input.initiator.account_active == true
  input.initiator.tenant_membership_active == true
  input.initiator.tenant_id == input.resource.tenant_id
  input.initiator.can_export_this_report == true
}

valid_resource if {
  input.action == "report:export"
  input.resource.state == "READY"
  input.resource.project_scope_allowed == true
  input.resource.classification_allowed == true
}

allow if {
  trusted_executor
  trusted_message
  valid_initiator
  valid_resource
  input.context.destination_allowed == true
  input.context.obligations_supported == true
}
```

**This policy is for teaching only**, not complete production Rego. Flags like `authenticated`, `source_verified`, `canonical_job_verified`, `can_export_this_report`, `project_scope_allowed`, and `obligations_supported` **must be computed from verified server/PIP sources**, never read directly from client/message JSON. A real implementation can evaluate checks directly in data/policy instead of Boolean trust flags.

### Missing data must not Permit

Rego's `default allow := false` prevents Allow when rules do not match, yet the PEP must still distinguish engine errors, malformed inputs, timeouts, and policy version mismatches. A `PDP unavailable` error must never be converted to `allow=true` because “the job needs to finish on time.”

### System events need a different policy

Do not reuse `initiator.can_export_this_report` for `RetentionSweep` with no human user. Create a dedicated policy for `system principal + retention state + legal hold + tenant scope`. Never add `OR executor.isAdmin` to skip data checks for all messages.

## 31. Retries, DLQs, and replays are privileged entry points

A failed message may move to a **Dead-Letter Queue (DLQ)** and later be replayed by an operator or automated tool. Replay permission **differs from status-read permission** and ordinary consume permission:

```text
Normal flow:
  report-export-jobs -> report-export-worker

Failure flow:
  report-export-jobs -> report-export-dlq

Operations:
  inspect DLQ
  modify/replay selected message
  replay batch
  force complete/cancel job
```

If an operator can edit `initiatorId`, `tenantId`, or `messageType` and replay under a broadly privileged service identity, the operations tool becomes a **privilege-escalation path**.

### Block arbitrary operations

- Define separate `message:inspect_dlq`, `message:replay`, `job:cancel`, and `job:force_transition` actions scoped by tenant/topic/type.
- Replay only **canonical messages/jobs** or reconstruct envelopes from validated data; do not trust raw JSON edited outside controls.
- Never allow `forceRetry=true` or `skipAuthz=true` in a user body to bypass the PDP.
- Re-evaluate initiator/system authority, resource state, revocation, and TTL on the new attempt.
- Log the operator actor, reason, ticket/approval, message/job IDs, old/new versions, and outcome.
- Limit replay batch sizes, rates, and effect scopes; handle dedup/idempotency.
- Do not let DLQ readers view raw PII/secrets beyond the `message:read_payload` policy.

### Poison messages and infinite retries

Messages with invalid schemas or unauthorized scope tampering should not be hot-retried thousands of times. Quarantine them permanently with a reason code; for dependency timeouts, use bounded backoff and observability. **Retry policies must never turn Deny into Permit**, nor rewrite payloads to `initiator=system` to “make it run.”

## 32. Revocation, authorization caches, and backlogged jobs

A consumer may hold a cached decision:

```text
t1: Check(Minh, report:export, R42) = PERMIT.
t2: Minh loses project A1 membership.
t3: Another worker uses cached user+action = true to export R42.
```

Cache key `Minh:report:export` fails to distinguish tenant, report, project, policy version, and membership revision. A key/version strategy should consider:

```text
executorServiceId
  + initiatorAccountId
  + initiatorTenantPrincipalId + effectiveTenant
  + action
  + resourceType/resourceId/resourceVersion
  + role/ACL/delegation/entitlement revision
  + policyVersion
  + relevant context/destination
```

These are **dimensions to consider**, not a mandatory key formula. Even if a cache relies on other invalidation mechanisms, it must meet the freshness SLA. **Never share a Permit across two tenants, two differently scoped jobs, or service/system users.**

### A stale access token

A JWT carrying a role claim snapshot may still be valid in signature and `exp`, even after tenant permissions were revoked. If a worker carries an old enqueue-time user token and treats it as current permission evidence, it can violate the revocation SLA. Check entitlement/session/grant versions, introspection, or current policy evaluation; tokens should not sit raw in queues long-term unless required.

### Large backlogs

If a queue lags for hours, thousands of jobs were accepted under old policy conditions. Consumers must **check at execution time** or rely on an approved intent mechanism with defined expiry/revocation; a single pre-enqueue permission check is insufficient. Monitor backlog age, stale-authority rejects, and worker processing delays.

## 33. TOCTOU at the worker: permissions changing between check and commit

A vulnerability:

```text
t1: Worker claims job, PDP PERMIT.
t2: Admin revokes Minh's report:export.
t3: Report classification changes INTERNAL -> RESTRICTED.
t4: Worker writes artifact to a broadly downloadable URL.
```

If execution policy requires current permissions through t4, **revalidation or fencing** is needed right at the release point. Measures include:

1. Attach resource version and membership/ACL/policy versions to decision evidence.
2. Re-check canonical resource and authority before commit/report query/download publication.
3. Within the same DB, row locks/version guards can ensure consistency; with distributed policy stores, an explicit consistency protocol is needed.
4. Write private artifacts first, issuing download rights only after confirming the user is allowed to receive them.
5. If authorization cannot be verified during an outage, fail closed for protected releases.
6. For long-running jobs, break work into checkpoints/batches and check permission changes between checkpoints.

### Do not equate “file created” with “data released”

A temporary private artifact may be created under service privileges while awaiting verification, but issuing a link/download to a user is **another enforcement point**. If a file is written to a public bucket prior to the permission check, a DB rollback cannot retract leaked data.

### Concurrency with cancellation

```text
Worker: PROCESSING job-501, lease version 9.
User: CANCELLED job-501, version 10.
Worker: try mark COMPLETED with expected version 9.
```

The update guard must fail; the worker must not release the artifact as completed after cancellation. If an external side effect already occurred, dedicated compensation/cancellation semantics are required. Never retry by dropping `expectedVersion` or resetting state to PROCESSING.

## 34. Full identity auditing across messages and side effects

An internal event:

```json
{
  "eventType": "message_authorization_evaluated",
  "messageId": "msg-8001",
  "jobId": "job-501",
  "correlationId": "corr-913",
  "causationId": "request-501",
  "messageType": "ReportExportRequested",
  "verifiedProducerServiceId": "report-api-service",
  "executorServiceId": "report-export-worker",
  "initiatorActorId": "account-24",
  "initiatorTenantPrincipalId": "tp-A-24",
  "tenantId": "tenant-A",
  "action": "report:export",
  "resourceType": "report",
  "resourceId": "R42",
  "policyVersion": "authz-v13",
  "decision": "DENY",
  "reasonCode": "PROJECT_MEMBERSHIP_REVOKED",
  "enforcementOutcome": "ARTIFACT_NOT_RELEASED",
  "attempt": 2
}
```

**Illustrative format.** Depending on the system, add deployment build ID, consumer group, partition/offset, queue receipt/message key, authorization dependency revisions, job/resource versions, lease generation, and DLQ route. These details help investigate **which worker instance and hop** handled a message, without bloating audits or leaking secrets.

### Three event types that must be linked

| Stage | Meaning | Core fields |
| --- | --- | --- |
| **Request accepted/denied** | Did the API allow creating the job? | actor, tenant, action, resource, policy |
| **Message delivered/processed** | Which workload received it, which producer was verified? | message ID, executor, source, attempt, trace |
| **Side effect committed/released** | Did data/approval/payment actually occur? | resource version, outcome, initiator, executor |

A `PDP DENY` log does not prove data is safe if a file or signed URL was still issued. A `COMPLETED` log recording only the service identity is insufficient for attributing human initiators when actions originated from a user.

### Be careful with correlation IDs

`correlationId` and `causationId` link traces, not credentials. Clients can supply fake or colliding request IDs; servers should normalize or mint internal IDs. Never use `traceId` as authorization evidence or to query another tenant's data.

### Privacy and audit integrity

Message payloads can contain PII or financial data. Do not log raw tokens, secrets, full reports, attachment contents, or entire bodies just for debugging. Scope `audit:read` by tenant/object and preserve appropriate immutable/append-only evidence; job executors should not be able to delete their own logs. Retention and deletion must follow organizational policy.

## 35. Operational observability for consumer identity

A multi-consumer system needs visibility into:

| Metric | Question |
| --- | --- |
| Consumer authn failures | Which workloads failed to authenticate with the broker/downstream? |
| Unauthorized topic access | Which services tried to consume/publish unassigned topics? |
| Producer provenance failures | Which messages could not verify their source? |
| Missing initiator context | Which user-initiated jobs lack actor/tenant principal? |
| Tenant/resource mismatch | Which jobs requested out-of-tenant resources? |
| Policy Deny/Indeterminate count | Are there attacks, misconfigurations, or valid revocations? |
| Job backlog age | How stale might enqueue-time permissions be? |
| Grant/role version lag | Which workers are using overly stale entitlement/policy revisions? |
| Duplicate delivery/effect | Are replays causing duplicate side effects? |
| DLQ/replay count | Which operators replayed what, why, and in which tenant? |
| Unauthorized artifact releases | Was data released after Deny/cancel/revoke? |
| Audit provenance completeness | How many effects lack initiator or executor? |

Do not put `accountId`, `reportId`, or full `messageId` in high-cardinality metric labels; object-level details belong in access-controlled traces/audits. Alert on new consumers accessing sensitive topics, overly broad service credentials, missing actor identities, or cross-tenant anomalies.

### Independent reconciliation

Periodically compare:

```text
export_jobs COMPLETED
  ↔ audit events committed
  ↔ object storage artifacts published
  ↔ notification events
  ↔ verified initiator permissions/evidence
```

If a job's status is `DENIED` yet a downloadable artifact exists, that is an enforcement incident, not a mere UI bug.

## 36. Typical implementation mistakes

**1. Treating consumer group ID as identity.** A string group ID does not replace workload authentication.

**2. Sharing one broker credential across all workers.** One compromised service can read/publish unrelated topics.

**3. Assuming topic consume permission implies all business permissions.** Broker ACLs do not verify individual actions or objects.

**4. Setting `requestedBy=system` on every message.** Loses the real initiator and opens user tasks to run under service privileges.

**5. Trusting `initiatorId` in the payload.** Clients can spoof actor/tenant/role at enqueue time.

**6. Assuming an authenticated producer always sends valid payloads.** Producers can accept unvalidated input or be compromised.

**7. Using `requestedAction` for reflection dispatch.** Payloads can invoke privileged methods outside an allowlist.

**8. Worker not loading canonical job/resource.** Scope/report/state in the message may be wrong or stale.

**9. Ignoring tenant principals.** Roles in tenant A get used to access tenant B's data.

**10. Consumer holding DB admin credentials skips ACLs.** Confused deputy when processing user requests.

**11. Not checking SoD.** Maker creates an invoice and queues it for self-approval under the worker's identity.

**12. Delegation expired yet the job still runs.** Not revalidating grants/sessions at execution.

**13. Storing user tokens long-term in messages.** Credentials leak and role claims go stale.

**14. Queue retries treat `accepted` as a permanent Permit.** Revoked permissions still export data.

**15. Not separating system scheduled jobs from on-behalf-of jobs.** Missing initiator silently falls back to `system-admin`.

**16. Checking only at enqueue, not at processing.** Resources/ACLs/tenants change after the request.

**17. Checking early without fencing at commit.** TOCTOU between authz and side effect.

**18. Acking before durable effects.** Messages are lost if the worker crashes, leaving jobs stuck.

**19. Side effect commits, then retries create duplicates.** Missing idempotency/state guards.

**20. Dedupe keys are not tenant-scoped.** Tenant A messages accidentally swallow or corrupt tenant B processing.

**21. DLQ replay tools allow editing actor/tenant unchecked.** Operators turn messages into privileged commands.

**22. Event source authenticated, but tenant mapping wrong.** Provider events from merchant A alter payment B.

**23. Notifications/indexers expose private fields.** Trusted event leads to wrong output recipient or index visibility.

**24. Signed URL issued before final job authorization.** Data leaks cannot be rolled back.

**25. Caching Permit by user ID alone.** Reusing decisions across tenants/actions/resources.

**26. PDP unavailable → Allow to avoid backlog.** Fail-open on protected actions.

**27. Role/workload revoked, yet old credentials remain valid indefinitely.** Missing lifecycle and revocation SLA.

**28. Retrying by dropping state/version guards.** Overwrites cancellations or policy changes.

**29. Audit logs only the consumer name.** Missing initiator, delegator, producer, and reason.

**30. Audit logs Deny while DB/queue side effects already occurred.** Failing to assert actual enforcement outcomes.

## 37. Security testing matrix for Message consumer identity

### Test data and policy

- Tenant A has Minh (`account-24`, `tp-A-24`), allowed `report:export` in project A1; Lan (`tp-A-17`) is the owner of report R42; Hoa (`tp-A-31`) is a properly scoped auditor.
- Tenant B has `report-B-9`. Minh has no membership in B.
- `job-501`: Minh requested export of R42 in A1, pending, message `msg-8001` with canonical job reference; `job-502` is for an out-of-scope report.
- `report-export-worker` has a workload identity and broker permissions only to consume `report.export.requested` and publish results.
- `invoice-approval-worker` is another workload with its own actions; it must not consume/export reports.
- An indexer consumer, notification worker, webhook provider, and retention scheduled worker each have dedicated policies.
- Simulate role revocation, project membership revocation, stale messages, duplicate delivery, lease expiration, cancelled jobs, DLQ replay, PDP outages, forged broker credentials, and external side effects.

| Case | Scenario | Expected |
| --- | --- | --- |
| 1 | `report-export-worker` authenticates to broker with valid identity | Allowed to consume only assigned topics/queues |
| 2 | Consumer uses forged credential or wrong issuer/audience | Broker/downstream rejects |
| 3 | `invoice-approval-worker` attempts to consume export queue | Broker ACL blocks per policy |
| 4 | Staging workload uses production credentials | No cross-environment access |
| 5 | Two workloads share a consumer group ID, only one has credentials | Unauthenticated process cannot consume via group ID alone |
| 6 | Workload allowed to consume lacks downstream Export call permission | Downstream Denies |
| 7 | Workload allowed to consume lacks permission to export R42 | Does not execute business action |
| 8 | Message `msg-8001` arrives from valid producer source and canonical job | Passes provenance verification |
| 9 | Producer not on allowlist for message type | Reject/quarantine |
| 10 | Client self-declares `producerServiceId=report-api-service` | Does not become verified producer |
| 11 | Consumer trusts `authenticatedPublisherServiceId` not provided by broker | Test catches false assumption, does not grant access |
| 12 | Payload signature tampered or signer invalid | Reject per integrity contract |
| 13 | Valid signature, but producer is not allowed to affect tenant B | Do not process tenant B object |
| 14 | Payload missing required `schemaVersion` | Do not default to privileged action |
| 15 | Unsupported schema version | Reject/quarantine, no side effects |
| 16 | Payload has `requestedAction=role:assign` | Do not dispatch outside handler catalog |
| 17 | Payload has `methodName="deleteAllUsers"` | Do not use reflection/raw method dispatch |
| 18 | Message fakes `initiator=admin` while canonical job is Minh's | Use Minh from trusted job, ignore payload claim |
| 19 | Message fakes `tenant=B` while job R42 belongs to A | Reject tenant mismatch |
| 20 | Message contains job ID from tenant B received in A | Do not load/execute job B |
| 21 | Minh sends export request for R42 within A1 scope | API creates job/outbox if policy passes |
| 22 | Minh requests export of out-of-scope report | Do not create authorized job/outbox |
| 23 | Minh requests tenant B report | Deny cross-tenant immediately at API |
| 24 | Worker receives R42 and Minh still holds `report:export` | May Permit if all other conditions pass |
| 25 | Minh has assigned role that is inactive under DSD | Do not infer Permission from all assigned roles |
| 26 | Minh suspended in tenant A before execution | Do not use old job to export |
| 27 | Minh loses A1 membership while job is queued | Recheck/deny per execution contract |
| 28 | Minh's direct permission revoked before processing | Do not use stale Permit |
| 29 | Cached Permit for R42 used for report R99 | Do not reuse |
| 30 | Cached Permit for tenant A used for tenant B | Do not reuse |
| 31 | User token in message is unexpired, but role was revoked | Do not treat stale JWT as current permission |
| 32 | Delegation D-101 revoked while job queued | Block if execution requires current grant |
| 33 | Delegation chain has an expired ancestor | Do not Permit based on that chain |
| 34 | Impersonation session ended before execution | Do not use session authority against contract |
| 35 | Real actor is support Minh, effective is Lan | Audit retains actor/effective/executor |
| 36 | Actor is maker of P42, approval worker runs under service role | SoD blocks self-approval |
| 37 | Invoice transitions `SUBMITTED→CANCELLED` before processing | Do not approve invoice in invalid state |
| 38 | Invoice amount changes after PDP precheck | Version/amount recheck before commit |
| 39 | Report R42 moves from project A1→A2 | Job does not proceed under old project A1 |
| 40 | Report classification elevated from INTERNAL to RESTRICTED | Recheck field/classification policy |
| 41 | System retention job with no human initiator | Allow/deny under dedicated system principal |
| 42 | User command lacks initiator and sets `executionMode=SYSTEM` | Reject, do not escalate privileges |
| 43 | Retention worker attempts `role:assign` | Deny out-of-scope action |
| 44 | Event indexer receives `DocumentUpdated` from invalid source | Do not index |
| 45 | Indexer receives valid event, but `internalNotes` is not indexable | Do not push secrets into shared index |
| 46 | Notification event contains `recipientEmail` in tenant B | Check canonical recipient/tenant, do not leak |
| 47 | Invalid webhook signature | Ingress rejects, does not publish canonical event |
| 48 | Valid webhook, but merchant maps to wrong payment | Do not update out-of-scope payment |
| 49 | Provider replays same event ID | Idempotent, do not record duplicate settlement |
| 50 | API commits job, outbox publish fails | Outbox retries, job not lost |
| 51 | Publisher publishes twice after crash | Consumer does not create effect twice |
| 52 | Worker commits DB and crashes before ack | Redelivery does not duplicate side effect |
| 53 | Worker acks before durable state and crashes | Test catches lost job or outbox inconsistency |
| 54 | Two workers receive same message / lease contention | Only one valid effect via fencing/idempotency |
| 55 | Lease expires while old worker keeps running | Fencing prevents stale worker commit/publication |
| 56 | Job `CANCELLED` while worker is processing | Do not mark COMPLETED or release artifact |
| 57 | `COMPLETED` job receives redelivery | Do not re-run effect on second delivery |
| 58 | Same dedupe key ID across tenants A/B | Namespace separation prevents dropping job B |
| 59 | Expired message replayed after TTL | Reject/require new approval per contract |
| 60 | Job authorized at enqueue, PDP times out at execution | Fail closed / no protected effect |
| 61 | PDP returns `NOT_APPLICABLE` | Do not convert to Permit |
| 62 | PDP returns malformed response | Do not Permit |
| 63 | PIP fails to return report tenant/owner/classification | Do not assume favorable values |
| 64 | Mandatory audit obligation cannot be written | Do not release data if obligation unsatisfied |
| 65 | Worker creates private temp file, then job Denied at final check | Do not issue URL; clean up per retention |
| 66 | Signed URL issued before final authorization | Test fails because protected capability leaked |
| 67 | User downloads artifact using another tenant's job ID | Download PEP blocks BOLA |
| 68 | Job status API returns out-of-scope report name | Do not leak metadata via status check |
| 69 | DLQ replayer lacks `message:replay` | Cannot replay |
| 70 | DLQ replayer edits tenant/initiator in JSON | Does not become authorized intent |
| 71 | DLQ payload holds raw credential/PII, low-scoped auditor | Cannot read payload beyond permission |
| 72 | Permanent Deny retried repeatedly like dependency outage | Test catches incorrect retry classification |
| 73 | Transient PIP outage retries with backoff | No side effects before Permit |
| 74 | Refund approval replayed multiple times | No multiple refunds thanks to effect identity/state |
| 75 | Consumer logs `consumerGroupId` as sole audit actor | Regression detects missing service/human identity |
| 76 | Consumer uses hostname from env as credential | Host label not accepted as authentication |
| 77 | Worker logs Deny but already enqueued data-bearing notification | Test catches unauthorized side effect |
| 78 | Job completed, audit missing initiator account | Regression detects provenance gap |
| 79 | Job completed, audit only says “system” | Insufficient accountability for user-initiated action |
| 80 | Producer role revoked, credential keeps publishing | Enforce credential/ACL revocation within SLA |
| 81 | Queue topic ACL broadened in config change | Monitoring/review detects privilege expansion |
| 82 | Consumer tries replaying retention log into another tenant | Cannot validate cross-scope job |
| 83 | SSE/WebSocket receives another user's job-finished event | Subscriber/recipient policy blocks |
| 84 | Message event `correlationId` matches another tenant | Do not treat correlation ID as permission |
| 85 | Queue poison message triggers parser error before PEP | Quarantine/reject, no admin fallback |
| 86 | Broker delivery duplicated after partition rebalance | Do not issue duplicate payment/report |
| 87 | Kafka consumer commits offset before DB commits | Test detects possible lost effect |
| 88 | Indexer reads stale ACL and puts private chunk into RAG | Do not expose beyond permission at retrieval |
| 89 | Consumer sends raw data to observability on crash | Logs/traces redact PII/secrets |
| 90 | New message type has no handler/policy mapping | Default deny / CI gate |

### Verifying actual state after each test

For a Deny case, do not stop at `workerStatus=FAILED`. Verify:

- **Job DB:** state, version, lease, tenant, creator/initiator, and outcome.
- **Broker:** message was acked/retried/DLQ'd with the right reason; no extra privileged messages emitted.
- **Resource DB:** report/payment/role/ACL unchanged.
- **Storage:** no public files, signed URLs, or out-of-scope data releases.
- **External providers:** no invalid payments, refunds, or emails.
- **Audit:** human actor, producer, executor, tenant, action, object, decision, enforcement outcome.
- **Cache/search:** no stale Permits, sensitive index entries, result leaks, or metadata leaks.
- **Version/freshness:** no stale role/ACL/grant/policy used past the SLA.

Test suites should use **real broker identities and ACLs** at the integration level rather than merely mocking a Boolean `brokerAuthenticated=true`. A test that only mocks the PDP returning Deny does not prove the real handler lacks a direct DB path bypassing the authorization boundary.

## 38. Property-based invariants for message consumer identity

```text
Invariant 1 — Authentic executor:
  Protected message processing
  => consumer workload is authenticated and allowed
     to consume the right queue/type and invoke the right service action.

Invariant 2 — Producer provenance:
  Successful message publish does not turn payload claims
  into authenticated initiator/resource authority.

Invariant 3 — Initiator separation:
  User-initiated actions must preserve actor and tenant principal
  distinct from the consumer/executor service identity.

Invariant 4 — System job:
  Missing initiator must never fall back to
  system-admin; system authority must have its own grant.

Invariant 5 — Tenant isolation:
  Job tenant != Resource tenant
  => no cross-tenant execution, unless explicit policy with proof.

Invariant 6 — Business action:
  Consumer allowed to subscribe to queue
  DOES NOT imply initiator is allowed to perform action on object.

Invariant 7 — Anti-confused-deputy:
  A workload with technical DB capabilities
  must not use them to skip user/object/SoD authorization.

Invariant 8 — Delegation:
  Job using delegated authority
  => grant/chain/scope/expiry/freshness satisfy execution contract.

Invariant 9 — Current resource:
  Object state/amount/owner/classification/version changes
  => decision/commit uses sufficiently fresh data per contract.

Invariant 10 — Fail closed:
  Unable to prove identity, producer, job, or PDP/PIP
  => protected side effects == 0.

Invariant 11 — Idempotent effect:
  Repeat(message, retry, replay)
  => never multiplies protected effects beyond business rules.

Invariant 12 — Lease fencing:
  Stale worker after lease/version change
  => cannot commit or release new artifacts.

Invariant 13 — No privilege escalation by replay:
  DLQ/replay must not swap actor/tenant/action
  to turn an invalid intent into system-authorized.

Invariant 14 — Revocation:
  Grant/role/membership/session revoked
  => no stale Permit used beyond enforcement SLA.

Invariant 15 — Output visibility:
  Completed events/files/notifications/search indexes
  release data only to valid principals/recipients.

Invariant 16 — Audit provenance:
  Every protected effect has traceable producer, executor,
  initiator (if any), tenant/action/resource, and policy/commit outcome.

Invariant 17 — Transport independence:
  HTTP, queue, DLQ replay, scheduled jobs, and internal RPCs
  must not bypass protected domain policies via alternate paths.

Invariant 18 — Obligations:
  Mandatory MFA/approval/audit/redaction unsatisfied
  => no protected side effects or data releases.
```

**These invariants are conditions for building tests**, not a complete policy algorithm. For instance, the definition of “protected effect” depends on the business domain; sending a notification about a Denial might be allowed, whereas sending report contents or marking a report exported is not.

## 39. TypeScript test: consumer does not trust forged initiator

The following are **Jest/TypeScript pseudocode**, requiring the project's broker, job DB, policy, and storage fixtures:

```ts
it("does not adopt a forged initiator from message body", async () => {
  const job = await fixtures.createExportJob({
    tenantId: "tenant-A",
    initiatorAccountId: "account-24",
    reportId: "R42",
    state: "QUEUED"
  });

  const message = fixtures.createBrokerMessage({
    messageType: "ReportExportRequested",
    tenantId: "tenant-A",
    jobId: job.id,
    initiatorAccountId: "super-admin-account"
  });

  await testConsumer.deliverAs({
    consumerServiceId: "report-export-worker",
    producerServiceId: "report-api-service",
    message
  });

  const outcome = await db.exportJobs.findById({
    tenantId: "tenant-A", jobId: job.id
  });
  expect(outcome.initiatorAccountId).toBe("account-24");
  expect(await audit.hasExecutorUsingInitiator({
    executorServiceId: "report-export-worker",
    initiatorAccountId: "super-admin-account",
    jobId: job.id
  })).toBe(false);
});
```

**Note:** the test need not require a forged message to succeed on the job. Safe behavior can be **rejecting source mismatch** as soon as the payload initiator differs from the canonical job, rather than silently ignoring the forged field; tests must verify zero elevation/side effects and accurate auditing. Never use a “trusted producer” fixture that skips real source verification in the integration suite.

### Cross-tenant test

```ts
it("rejects cross-tenant export despite workload DB access", async () => {
  const before = await storage.countPublished({
    tenantId: "tenant-B"
  });
  const job = await fixtures.createExportJob({
    tenantId: "tenant-A",
    initiatorAccountId: "account-24",
    reportId: "report-B-9",
    state: "QUEUED"
  });

  await testConsumer.deliverCanonicalExportJob(job);

  expect(await storage.countPublished({
    tenantId: "tenant-B"
  })).toBe(before);
  expect(await audit.hasUnauthorizedExport({
    tenantId: "tenant-B",
    reportId: "report-B-9"
  })).toBe(false);
});
```

### Revocation test between enqueue and process

```ts
it("rechecks initiator permission when executing a queued job", async () => {
  const job = await fixtures.createAuthorizedExportJob({
    tenantId: "tenant-A",
    initiatorAccountId: "account-24",
    reportId: "R42"
  });
  await admin.revokeProjectMembership({
    tenantId: "tenant-A",
    accountId: "account-24",
    projectId: "project-A1"
  });

  await testConsumer.deliverCanonicalExportJob(job);
  const actual = await db.exportJobs.findById({
    tenantId: "tenant-A", jobId: job.id
  });
  expect(actual.state).toBe("DENIED");
  expect(await storage.hasDownloadableArtifact({
    tenantId: "tenant-A", jobId: job.id
  })).toBe(false);
});
```

**The test assumes policy requires permissions to remain valid at processing time.** If a product uses an independently valid approved intent, adjust fixtures/expectations to verify the authority record, scope, and expiry rather than silently dropping the check.

### Duplicate delivery test without double effects

```ts
it("does not duplicate the protected effect on redelivery", async () => {
  const job = await fixtures.createAuthorizedExportJob({
    tenantId: "tenant-A",
    initiatorAccountId: "account-24",
    reportId: "R42"
  });

  await testConsumer.deliverCanonicalExportJob(job);
  const afterFirst = await storage.countFinalArtifacts({
    tenantId: "tenant-A", jobId: job.id
  });
  await testConsumer.redeliverSameMessage(job);
  const afterSecond = await storage.countFinalArtifacts({
    tenantId: "tenant-A", jobId: job.id
  });

  expect(afterSecond).toBe(afterFirst);
  expect(await db.exportJobs.state({
    tenantId: "tenant-A", jobId: job.id
  })).toBe("COMPLETED");
});
```

These tests must inspect **actual DB/queue/storage state**, not merely check `consumerReturnedSuccess`. If a consumer sends emails or calls a payment provider, the test environment must include mocks/contract verification for external effect counts and idempotency keys.

## 40. Case study: worker with broad database privileges

An application allows users to export their own data:

```ts
async function apiExport(req, res) {
  requireLogin(req);
  queue.publish("export", {
    tenantId: req.body.tenantId,
    reportId: req.body.reportId,
    initiatedBy: req.body.userId
  });
  res.status(202).json({ accepted: true });
}

async function exportWorker(message) {
  const report = await db.queryReport({
    tenantId: message.tenantId,
    reportId: message.reportId
  });
  const url = await storage.createPublicUrl(report);
  await email.send(message.initiatedBy, url);
}
```

Analysis:

1. `requireLogin` is only authentication; it does not check `report:export`.
2. `tenantId`, `reportId`, and `userId` come from the body and can be forged/cross-tenant.
3. No **canonical job** binding actor + tenant principal + report is created.
4. No verification of producer/broker identity, message schema/integrity, or message type authorization.
5. The worker can use broad DB capabilities in place of user permissions, creating a confused deputy.
6. No object/field/project/classification policy for the report.
7. No revalidation when ACL/role/delegation changes before execution.
8. No checks on output destination, recipient, or signed URL expiry.
9. `PublicUrl` is created before final authorization and cannot be rolled back once leaked.
10. No job state, version, claim/lease, or cancellation.
11. No idempotency; retries can generate multiple artifacts/emails.
12. No audit of producer, executor, human initiator, or enforcement outcome.
13. No handling of PDP/PIP failures, DLQ, poison messages, or dedupe.
14. No protection on status/download APIs against guessing job IDs.
15. No transactional outbox; message publish and job acceptance are not guaranteed consistent.

### Corrected design

```text
HTTP producer:
  authenticate actor
  -> resolve active tenant principal
  -> load canonical report/tenant
  -> authorize report:request_export + requested scope/destination
  -> transaction job + audit + outbox
  -> 202 Accepted(jobId)

Outbox publisher:
  workload identity with limited broker Produce permission
  -> publish canonical job reference

Consumer:
  verify workload identity + allowed queue + producer/message
  -> load canonical job and initiator
  -> check job state/expiry and claim with lease
  -> reauthorize report:export + tenant/object/field/SoD
  -> private export + final access/revocation guard
  -> commit result/audit/outbox
  -> ack safely, retries idempotently

Downloader:
  authenticate requested recipient
  -> check artifact/job ownership and current download rights
  -> return short-lived/proxied capability with audit
```

Not every report export requires the exact same role, yet **every entry path** needs a subject/action/resource/context model and proper verification of authority sources.

## 41. Message consumer identity implementation checklist

- Are **producer workload, consumer workload, executor service, initiator actor, tenant principal, effective subject, delegator, and resource owner** clearly distinguished?
- Are broker authentication/ACLs and **business authorization** modeled as two distinct layers?
- Does each consumer have its own workload identity, scoped credentials, lifecycle/revocation, and separated deployment environments?
- Are consumer group IDs, pod names, queue names, and `serviceName` **never treated as credentials**?
- Does the producer authorize before publishing commands and persist actor/action/tenant/resource from trusted context?
- Are message types/schemas/sources verified, and are handlers dispatched via an allowlist rather than raw payload method names/roles?
- Does the consumer have a **canonical job/event source of truth** or verified evidence to cross-check initiator/tenant/action/resource?
- Are there protections against a valid event producer emitting payloads with wrong tenant/merchant/resource mappings?
- Are workload service permissions checked on downstream calls, not only when consuming from the broker?
- When acting on behalf of a user, is **initiator action permission checked** rather than bypassing via the executor's DB privileges?
- For system/scheduled events, are **dedicated system principals/actions** used instead of fabricating `initiator=admin`?
- Are tenant principals, role activation, ACL/ReBAC, ABAC, object owner/state/classification, and SoD checked on canonical data?
- Do delegation/impersonation record both the real actor and effective subject and validate grants/sessions per the execution contract?
- Is it explicitly defined when a job requires **current authorization**, when an approved intent remains valid, and how revocation works?
- Do outbox/inbox/idempotency prevent orphan jobs, duplicate deliveries, replay effects, and tenant key collisions?
- Do job claims/leases use versions/fencing, with ack/offset commits aligned to durable state?
- Do retries distinguish permanent Deny, transient PDP/PIP outages, conflicts, and malformed/poison messages?
- Are DLQ inspection/replay scoped by action/tenant/topic, audited per operator, and prevented from arbitrary identity/action edits?
- Do caches/role/grant/token snapshots enforce versions/freshness and invalidation matching the revocation SLA?
- Is TOCTOU between Check and commit/artifact release mitigated via a consistency contract and conditional state/version guards?
- Are downloads/files/exports/notifications/search results protected by recipient, field projection, tenant, and signed URL policies?
- Does the audit trail capture producer, consumer/executor, initiator, job/message, action, tenant/resource, policy decision, and actual side effects?
- Does telemetry detect source spoofing, credential overreach, denied job side effects, stale decisions, DLQ replay abuse, and provenance gaps?
- Have broker ACLs, message tampering, cross-tenant BOLA, confused deputy, self-approval, duplicates/replays, revocation, PDP timeouts, and artifact leakage been tested?
- When testing Deny, have **DB, broker, storage, external effects, audit, and cache** been verified—not just job status/ack?

## Summary

**Message consumer identity** first answers **which workload is receiving and executing a message**, yet that is only part of asynchronous authorization. **Producer identity** verifies the service sending the message, **initiator identity** traces who requested the action, **effective tenant principal/grant** establishes business authority, and **resource owner, tenant, and context** determine exactly which object may be acted upon. Broker ACLs permitting topic consumption **do not equate** to permission to approve, export, change roles, or access every tenant using service credentials.

A trustworthy consumer must **authenticate the workload and message source, resolve the canonical job/resource, separate user-initiated from system-authorized actions, evaluate RBAC/ABAC/ACL/ReBAC/SoD per policy, enforce fail-closed at the server, and guard side effects through commit**. With **outbox/inbox, idempotency, lease/version fencing, revocation freshness, DLQ/replay controls, and producer–initiator–executor auditing**, systems can handle duplicate or delayed deliveries without turning workers into a **confused deputy** or losing accountability during incidents.
