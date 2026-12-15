# Dead-letter access

## Learning objectives

After this lesson, learners will be able to:

1. Explain what a **dead-letter queue (DLQ)** is and why **viewing, exporting, replaying, deleting, or purging** failed messages requires dedicated authorization policies.
2. Distinguish the permissions of an **investigating operator**, **task initiator**, **executing worker**, **approver**, and **broker**, while defining **subject – action – resource – context** boundaries.
3. Apply RBAC, ABAC, tenant isolation, object-level, and field-level authorization to protect **metadata, payloads, headers, sensitive contents, and replay permissions**.
4. Design **safe replay/redrive flows**: checking provenance, approvals, expirations, current business permissions, and preventing confused deputies, poison messages, duplicate retries, TOCTOU, and races.
5. Structure server-side PEP/PDP/PIP, broker least privilege, audit/outbox/retention, cross-tenant/BOLA/BFLA testing, and deny-by-default error handling.

## 1. What is dead-letter access?

An asynchronous system has producers, message brokers/queues, and consumers/workers. Messages that cannot be processed after the retry policy (or that are unrecoverably rejected) can be routed to a **dead-letter queue** for investigation, remediation, or manual handling.

**Dead-letter access** is the **permission to access and operate on messages placed in a DLQ**, encompassing very different capabilities:

- **List** counts/metadata of failed messages.
- **View payloads** or fields needed for investigation, which may contain PII, secrets, or customer data.
- **Replay/redrive** messages so a worker re-executes the task.
- **Update handling/quarantine notes** under a governed workflow.
- **Delete a single message**, delete in batches, or **purge** an entire DLQ.
- **Modify broker configuration**: retry policies, redrive destinations, retention, queue bindings.

Never conclude that “because an operator can open the DLQ screen,” they have permission to perform all of the actions above.

### Running example

A reporting platform serves two tenants: **North** and **South**.

```text
North:
  user:lan    editor@North, owner of report R17
  user:mai    operator@North, permitted to view DLQ metadata
  report:R17  active, tenant=North
  job:J17     created by Lan, action=report:export, resource=R17
  DLQ M17     export J17 failed because object storage was temporarily unavailable

South:
  user:hoa    editor@South, owner of report R77
  DLQ M77     export of a sensitive South document
```

Mai may be permitted to inspect `when M17 failed, at which step, and what failure category` to support operations. That **does not mean** Mai may read R17's exported file, view payloads containing report data, replay `report:export` under a privileged service account, or inspect South's M77.

**Core rule:** **Operational message-administration permission** does not automatically grant **business permission over the resources** referenced by the message.

## 2. Lifecycle from normal message to DLQ

```mermaid
flowchart LR
    A[Producer/API authorized] --> B[Trusted job + outbox]
    B --> C[Main queue]
    C --> D[Worker / consumer]
    D --> E{Processed successfully?}
    E -->|Yes| F[Commit outcome + ACK]
    E -->|Retriable failure| G[Bounded retry]
    G --> C
    E -->|Unprocessable / retries exhausted| H[Dead-letter queue]
    H --> I[Metadata inspect via PEP]
    I --> J{Replay permission?}
    J -->|No| K[Hold/quarantine + audit]
    J -->|Yes| L[Revalidate job / actor / tenant / resource]
    L --> M[Redrive with idempotency + worker authz check]
```

A DLQ can receive messages due to **exhausted retries**, incompatible schemas, invalid business preconditions, dependency outages, or poison messages. Classify **retriable vs non-retriable** failures to avoid infinitely replaying messages already known to be invalid.

**Not all brokers share the same semantics**: “peek”, “receive”, “ACK”, “redrive”, visibility timeouts, message IDs, and retention differ across Amazon SQS, RabbitMQ, Kafka-based DLQs, Azure Service Bus, and custom queues. This lesson presents a **broker-independent authorization model**; concrete operations must follow your SDK and deployment contract.

## 3. Assets and attack surfaces of a DLQ

| Asset/surface | Typical contents | Risk if under-protected |
| --- | --- | --- |
| **Queue-level metadata** | Queue name, tenant, error counts, lag, retry rates | Exposes security incidents, customer counts, activity patterns |
| **Message metadata** | messageId, queue, tenant, action, timestamp, attempts, errors | BOLA via IDs, tenant enumeration, exposing task identities |
| **Message payload** | Job inputs, recipient addresses, business contents | PII, credentials, sensitive document leaks |
| **Headers/attributes** | Correlation ID, routing key, traces, tenant claims | Spoofing metadata/tenants, sensitive info in headers |
| **Replay** | Re-introducing messages into processing flow | Executing actions without current rights, duplicate side effects |
| **Delete/quarantine** | Removing messages from DLQ | Destroying evidence, losing recoverability |
| **Purge** | Bulk/full message deletion | Broad data loss, breaking auditability |
| **Redrive policy/config** | Source/destination selection, max attempts, broker IAM | Routing data to wrong-tenant queues, privilege expansion |
| **DLQ export/download** | JSON/CSV/bulk dumps | Bypasses field-level rules, creates unrevocable copies |
| **Logs/search/metrics** | Error stacktraces, payload excerpts | Data leaks even when the DLQ API is locked down |

In multi-tenant systems, **list/count/search** can also leak data. An API like `GET /dlq/messages?tenant=South` or `?search=email` is unsafe even if raw payloads are not downloaded.

## 4. Principals that must be distinguished

| Principal | Example | Proper responsibility |
| --- | --- | --- |
| **Original requester** | Lan | Initiated export J17 while permitted at enqueue |
| **Producer workload** | reports-api | Wrote trusted job/outbox; never self-grants rights for users |
| **Consumer workload** | report-export-worker | Executes service-allowed actions **plus** job authorization |
| **DLQ operator** | Mai | Investigates failures within tenant/queue/message scope |
| **Approver/security officer** | Team lead or security reviewer | Approves payload access/replay/delete under SoD/JIT |
| **Broker/relay identity** | queue-relay service | Receives/sends/ACKs per queue policy, not a human user |
| **Target resource owner** | Lan owner of R17 | Permissions on report R17, not automatically DLQ owner |
| **Tenant admin** | North administrator | Permissions per explicit policy, not automatically reading all tenants' payloads |

**Investigating actor** differs from **original requester**. When Mai replays M17, audits must preserve **Mai (replay trigger)**, **Lan (job initiator)**, and **the worker (executing service)**; never collapse everything into `system/admin` or `user:lan`.

A job can also be **system-initiated** with no human requester; that requires a dedicated **service principal**, scheduler policy, and authority source. Never fabricate a `superadmin` requester just to “fill required fields” and skip checks.

## 5. Action taxonomy: keep permissions fine-grained

| Server-side action | Resource | Suggested conditions |
| --- | --- | --- |
| `dlq:queue:list` | List of queues in tenant | Operational permission in exact tenant |
| `dlq:metadata:read` | Specific message | Active membership + queue/message tenant scope |
| `dlq:payload:read` | Payload or sensitive fields | Separate permission + JIT approval/MFA + projection |
| `dlq:payload:export` | Bulk/export payloads | Dedicated export right, row/field/destination/TTL caps |
| `dlq:replay` | Single message/job | Operator permission + approval + current business authorization |
| `dlq:quarantine` | Message | Investigative/incident policy permission, audit |
| `dlq:delete` | Single message | Separate permission, reason, approval, retention policy |
| `dlq:purge` | DLQ or batch scope | Very high privilege, two-person control + safeguards |
| `dlq:config:update` | Broker queue/redrive config | Separate admin function, change approval and audit |

**Do not** use a single `dlq:admin` permission for read/replay/delete/purge unless strictly required by business needs with clear oversight. Someone needing metadata to troubleshoot errors should not be able to bulk-delete or export payloads.

**Server decides route/action mappings.** Sending `{"action":"dlq:metadata:read"}` in the body must never turn `POST /replay` into a read. APIs/workers must map routes or operations to actions, validate input schemas, and reject undefined actions.

## 6. Three scope layers: tenant, queue, and message

For message M17:

```text
Tenant scope: North
Queue scope: reports-export-dlq
Message scope: M17
Referenced job: J17
Referenced resource: report:R17@North
Original action: report:export
```

A `dlq:replay` request must simultaneously satisfy:

1. Operator is authenticated and holds `dlq:replay` in **North**.
2. Queue `reports-export-dlq` is on North's allowlist.
3. Message M17 is **confirmed by the server/broker** to belong to that queue/tenant; never rely on self-declared `tenantId` in raw payloads.
4. Message binds to **trusted job J17**, and action/report/tenant match the committed record.
5. Message is in a replay-eligible state and within retention/expiry; not quarantined, under legal hold, or already completed.
6. Business permissions at reprocessing time **remain valid**, or an explicitly approved exception workflow applies.

**Never trust queue names containing a tenant** like `north_dlq` alone. Queue→tenant mappings, envelope tenant attributes, and jobs/resources must be cross-checked against authoritative stores. If a DLQ is shared across tenants, add partitioning/access layers so broker credentials do not let operators read across tenants.

### BOLA/IDOR in DLQs

Mai knowing South's `messageId=M77` does not let her view `M77`. APIs must look up by **`messageId + tenantId + queueId`** and verify membership/capabilities in the right tenant, even when IDs are guessable or unguessable UUIDs.

## 7. Metadata access differs from payload access

An investigative API can return safe metadata:

```json
{
  "messageId": "M17",
  "queue": "reports-export-dlq",
  "tenantId": "North",
  "jobId": "J17",
  "failureCategory": "DEPENDENCY_TIMEOUT",
  "firstFailedAt": "2026-11-28T09:00:00Z",
  "attemptCount": 5,
  "replayEligible": false
}
```

**`replayEligible=false` is only a UI hint**; when the client clicks Replay, PEP/PDP must decide anew. `failureCategory` must be server-classified rather than echoing raw stacktraces containing secrets. Failed messages often carry emails, customer IDs, file URLs, payment references, or raw tokens even when workers do not need them.

For `dlq:payload:read`, policy may allow only a **sanitized payload projection** such as `reportId`, `requestedFormat`, and `failureCode`, withholding export bodies, signed URLs, or raw Authorization headers. **Field-level authorization** must apply across list, detail, search, export, audit, and file download APIs.

| Scenario | Outcome |
| --- | --- |
| Mai holds `dlq:metadata:read` but lacks `payload:read` | Returns granted metadata only |
| Mai appends `?includePayload=true` | Does not expose payload without dedicated policy |
| Mai searches `userEmail` across South messages | Returns zero cross-tenant matches/counts |
| Mai holds payload permission with expired approval | No longer permitted, even from stale caches |
| Admin views redacted payload then calls raw bulk export | Export needs its own action and projection |

## 8. DLQ payloads and headers are untrusted data

A message **sitting in an internal queue** does not make its bytes trustworthy. Producers may have emitted spoofed payloads, old messages may use different schemas, or brokers may have redriven messages altered or injected via side channels.

**Trust tiering:**

```text
Untrusted:
  rawPayload, free-form headers, body.userId,
  body.tenantId, body.permissions, client-supplied retryCount

Trusted only after verification:
  broker/source identity, server-owned envelope record,
  job DB record, immutable original requester binding,
  tenant/resource from DB, signed/validated event schema,
  authoritative policy and actor session
```

Payloads are **task inputs**, not proof that `Lan holds report:export`. Just because a broker can read a message does not mean any operator or service knowing the message ID is authorized to execute it.

**Never log raw payloads/headers** for convenient debugging; on parser failures, log message ID, classification, schema version, and sanitized error codes. Stack traces, serialization errors, and dead-letter reasons can contain sensitive values embedded by libraries into exceptions.

## 9. Read-only investigation mode and break-glass/JIT

Operational access typically splits into three tiers:

| Tier | Scope | Safeguards |
| --- | --- | --- |
| **Routine observation** | Queue health, aggregate errors, tenant-scoped metadata | Ops role + tenant scope + rate limits |
| **Sensitive data investigation** | Redacted payloads, filtered headers, search | Narrow permission + time-bound approval, MFA, reason/ticket, audit |
| **State-mutating operations** | Replay, quarantine, delete, purge, config | Dedicated actions, SoD/two-person control when needed, idempotency, revalidation |

A **JIT (just-in-time)** workflow may require Mai to submit a ticket targeting M17 and `dlq:payload:read` for 10 minutes. An authoritative approval binds **operator – tenant – queue – message – action – time – approver** and must forbid Mai from self-approving.

**Never treat a self-declared ticket ID as approval.** The server must load the approved record and check status, expiry, approver permission, and exact scope. If the approval changes or is revoked, access caches or queued worker commands must not keep permissions alive indefinitely.

## 10. Replay/redrive is not simply “re-sending a message”

Every replay requires at least **two authorization checks**:

1. **Control-plane permission:** Does Mai hold operational permission `dlq:replay` for M17/North's queue? Are approval, MFA, and purpose valid?
2. **Business-plane permission:** Is the `report:export` task for J17/R17 initiated by Lan **still allowed to execute** given current rights, object state, tenant, job TTL, cancellation, and current policies?

Never conflate **permission to request a replay** with **permission to execute the business task**. An operator with `dlq:replay` does not become R17's owner, and a worker with object storage access must never export unauthorized data on Lan's behalf.

### Two types of replay requiring different handling

- **Retry of the same approved task:** Keep the trusted job ID, original actor, action/resource/tenant, idempotency key, and TTL; **revalidate** per the consistency contract at replay enqueue and worker execution. If the initiator lost rights, the job expired, or the resource is archived, **DENY** rather than minting a new job under an admin identity.
- **Reprocessing with independent authority:** e.g., the system must repair accounting data/events after an incident without relying on the original user's permissions. Requires a dedicated service/admin workflow with its own policy, approval, scope/TTL, and audit—**never** silently rewriting `actorId=system` inside the message.

### Common misconceptions

| Misconception | Why it is wrong |
| --- | --- |
| “Authorized at enqueue so replay is always allowed” | Permissions/resources/tenants/sessions can change days later |
| “Service worker has DB access so it can export” | Workload permission does not replace requester permission |
| “M17 sits in North DLQ so action is safe” | Payloads and routing headers can be spoofed, jobs can become invalid |
| “Replayed once so idempotency isn't needed” | Brokers/clients can retry, ACKs can drop, workers can receive duplicates |
| “Admin approved purge/replay once” | Approvals must bind scope/message/action, never turn into wildcards |

**Principle:** A DLQ stores failed messages and operational requests; **it is not a vault of infinitely reusable permissions**.

## 11. Concrete policy model for our example

For hands-on practice, define an **illustrative** policy for `reports-export-dlq`:

| Condition | Read metadata | View payload | Replay | Delete |
| --- | --- | --- | --- | --- |
| Actor authenticated and active | Required | Required | Required | Required |
| Membership in right tenant | Required | Required | Required | Required |
| Action-specific permission | `dlq:metadata:read` | `dlq:payload:read` | `dlq:replay` | `dlq:delete` |
| Queue and message belong to tenant | Required | Required | Required | Required |
| JIT approval, no self-approval, ticket open | No | Yes | Yes | Yes |
| Step-up MFA within 5 minutes | No | Yes | Yes | Yes |
| Message lifetime/state | Within retention | Not deleted | Dead + retryable state | Dead/quarantined, no legal hold |
| Lan's business rights on R17 | Not needed for metadata | Does not open raw report data | **Must be re-verified** | Does not substitute for delete right |
| Returned data | Minimal metadata | **Filtered** payload | ACK/ticket for replay command | Receipt without payload |

In this model, Mai holds `dlq:metadata:read` for North. To replay M17, Mai needs `dlq:replay`, a ticket/JIT approval for **exact M17**, fresh MFA, a valid trusted job, and **Lan's active `report:export` permission**. Viewing a payload classified as `restricted` may be banned entirely for Mai or require stricter dedicated permissions; never let replay permission substitute for raw payload viewing.

**Do not assume these exact permissions apply to every DLQ.** Messages holding payment cards, health records, login tokens, or legal data may need stricter access/two-person controls and different retention policies.

In the exercise policy, `editor@North + owner R17 + exportAllowed` **maps to Lan's `report:export` permission**. Production systems with dedicated permission catalogs must fetch this permission from IAM/PIP rather than assuming all `editor` roles may export.

## 12. Decision flow for replay requests

```mermaid
sequenceDiagram
    actor M as Mai / DLQ operator
    participant API as DLQ Management API / PEP
    participant PIP as IAM + Approval + Job PIP
    participant PDP as PDP
    participant DB as Trusted job + DLQ ledger
    participant Q as Broker / Replay queue
    participant W as Report export worker
    M->>API: POST North/M17/replay, ticket ap-17
    API->>PIP: Verify Mai role/MFA/approval for M17
    API->>DB: Load M17@North/queue + J17/R17 + Lan
    API->>PDP: dlq:replay(Mai,M17,North,J17,R17)
    alt DENY, stale, untrusted, or not retryable
        PDP-->>API: DENY
        API-->>M: 403/404/409; no state change
    else PERMIT
        PDP-->>API: PERMIT with policy version
        API->>DB: Transactional recheck + CAS + replay intent/outbox
        DB-->>API: durable replay request
        API-->>M: 202 accepted for processing, not completed
        DB->>Q: Outbox relay publishes jobId/replayId
        Q->>W: Message delivered, possibly duplicated
        W->>DB: Claim + verify workload, job, requester, and TTL
        W->>PDP: Business authorization at execution
        W->>DB: Guarded side effect + outcome/audit
    end
```

**`202 Accepted` only says the replay command was durably persisted**; it must never be reported as the worker having succeeded. The worker may still reject due to newly revoked permissions, continued dependency failures, or job expiration.

## 13. TypeScript: defining authoritative facts

The code below is **TypeScript pseudocode** for study. No concrete broker, DB, HTTP framework, or JWT verifier is included; helpers must be implemented and verified separately. **TypeScript interfaces do not turn client JSON into trusted sources.**

```ts
type Effect = "PERMIT" | "DENY";
type DlqAction =
  | "dlq:metadata:read"
  | "dlq:payload:read"
  | "dlq:replay"
  | "dlq:delete";
// Queue-level actions (dlq:queue:list, dlq:purge,
// dlq:config:update) use SEPARATE PDP/approval schemas, never
// inferred from DlqAction scoped to an individual message.
type QueueName = "reports-export-dlq";

type Actor = {
  id: string;
  active: boolean;
};
type ActorSession = {
  subjectId: string;
  active: boolean;
  expiresAtMs: number;
  mfaVerifiedAtMs: number | null;
};
type Membership = {
  subjectId: string;
  tenantId: string;
  active: boolean;
  expiresAtMs: number;
  role: "operator" | "security" | "editor" | "viewer";
  permissions: readonly DlqAction[];
  version: number;
};
type Tenant = {
  id: string;
  status: "active" | "suspended";
};
type QueueRecord = {
  id: string; // Server-defined ID; client does not pick queue URL/name.
  name: QueueName;
  tenantId: string; // If physical queue is shared, this is logical scope.
  status: "active" | "disabled";
};
type DeadMessage = {
  id: string;
  tenantId: string;
  queueId: string;
  jobId: string;
  status: "dead" | "quarantined" | "replay_pending" | "deleted";
  classification: "internal" | "restricted";
  failureCategory: "DEPENDENCY_TIMEOUT" | "INVALID_SCHEMA" |
                   "POLICY_DENIED" | "UNKNOWN";
  deadAtMs: number;
  retentionUntilMs: number;
  attemptCount: number;
  redriveCount: number;
  version: number;
  legalHold: boolean;
  // True only after server checks trusted envelope/job provenance.
  provenanceVerified: boolean;
};
type OriginalJob = {
  id: string;
  tenantId: string;
  requesterId: string; // From trusted job record, not from payload.
  resourceType: "report";
  resourceId: string;
  action: "report:export";
  status: "failed" | "cancelled" | "completed";
  expiresAtMs: number;
  version: number;
};
type BusinessUser = {
  id: string;
  active: boolean;
};
type BusinessMembership = {
  subjectId: string;
  tenantId: string;
  active: boolean;
  role: "viewer" | "editor";
  expiresAtMs: number;
};
type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "active" | "archived";
  exportAllowed: boolean;
  version: number;
};
type Approval = {
  id: string;
  tenantId: string;
  queueId: string;
  messageId: string;
  operatorId: string;
  approverId: string;
  action: DlqAction;
  status: "approved" | "revoked" | "expired";
  ticketStatus: "open" | "closed";
  notBeforeMs: number;
  expiresAtMs: number;
  version: number;
};
type RequestContext = {
  verifiedActorId: string;
  tenantId: string;
  messageId: string;
  queueId: string;
  action: DlqAction; // Server route mapping, never reads body.action.
  nowMs: number;     // Trusted server/DB clock, consistent ms units.
};
type DlqFacts = {
  actor: Actor | null;
  session: ActorSession | null;
  membership: Membership | null;
  tenant: Tenant | null;
  queue: QueueRecord | null;
  message: DeadMessage | null;
  approval: Approval | null;
  originalJob: OriginalJob | null;
  requester: BusinessUser | null;
  requesterMembership: BusinessMembership | null;
  report: Report | null;
  context: RequestContext | null;
};
type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "dlq-access-v1";
const MAX_REDRIVES_PER_MESSAGE = 3;
const MFA_MAX_AGE_MS = 5 * 60 * 1000;
function decide(effect: Effect, reason: string): Decision {
  return { effect, reason, policyVersion: POLICY_VERSION };
}
function validTime(n: unknown): n is number {
  return typeof n === "number" && Number.isSafeInteger(n) && n >= 0;
}
function validId(n: unknown): n is string {
  return typeof n === "string" && n.length > 0 && n.length <= 128;
}
function hasPermission(m: Membership, action: DlqAction): boolean {
  return Array.isArray(m.permissions) &&
    m.permissions.every(p => typeof p === "string") &&
    m.permissions.includes(action);
}
function recentVerifiedMfa(
  verifiedAtMs: number | null, nowMs: number
): boolean {
  return validTime(verifiedAtMs) &&
    verifiedAtMs <= nowMs &&
    nowMs - verifiedAtMs <= MFA_MAX_AGE_MS;
}
```

### 13.1. Corresponding data sources

| Fact | Trusted source | Note |
| --- | --- | --- |
| `actor, session` | IdP/session verifier | Never take `operatorId`/MFA from body |
| `membership.permissions` | IAM/PIP bound to actor + tenant | Never rely on client role strings |
| `queue, message` | Queue catalog + DLQ ledger/broker adapter | Broker metadata must match tenant/queue |
| `approval` | Workflow/PAP with status/TTL/ticket | Never accept client-declared `approved=true` |
| `originalJob` | Authoritative job DB/outbox | Job ID is not a capability; job alone is insufficient |
| `requester, requesterMembership, report` | Current identity/membership/resource DBs | Never rely on user role snapshots in old payloads |
| `context.action/nowMs` | Server handler and clock | Never take `action` or `createdAt` from payload |

If a DLQ holds historical data with no remaining job record, never infer a trusted `requesterId` from raw JSON and replay. **Quarantine/investigate** or route through a separate reprocessing workflow with verified authority sources.

## 14. PDP: common checks before every DLQ action

```ts
function authorizeDlqAction(f: DlqFacts): Decision {
  const { actor, session, membership: m, tenant, queue,
    message: msg, approval: ap, originalJob: job,
    requester, requesterMembership: rm, report,
    context: c } = f;

  if (!c || !validTime(c.nowMs) ||
      !validId(c.verifiedActorId) || !validId(c.tenantId) ||
      !validId(c.queueId) || !validId(c.messageId) ||
      ![
        "dlq:metadata:read", "dlq:payload:read",
        "dlq:replay", "dlq:delete",
      ].includes(c.action)) {
    return decide("DENY", "INVALID_CONTEXT_OR_ACTION");
  }
  if (!actor || actor.active !== true ||
      actor.id !== c.verifiedActorId ||
      !session || session.active !== true ||
      session.subjectId !== actor.id ||
      !validTime(session.expiresAtMs) ||
      session.expiresAtMs <= c.nowMs) {
    return decide("DENY", "OPERATOR_SESSION_INVALID");
  }
  if (!tenant || tenant.id !== c.tenantId ||
      tenant.status !== "active" ||
      !m || m.active !== true ||
      m.subjectId !== actor.id ||
      m.tenantId !== tenant.id ||
      !validTime(m.expiresAtMs) ||
      m.expiresAtMs <= c.nowMs ||
      !validTime(m.version) ||
      !hasPermission(m, c.action)) {
    return decide("DENY", "OPERATOR_NOT_ALLOWED_IN_TENANT");
  }
  if (!queue || queue.id !== c.queueId ||
      queue.tenantId !== tenant.id ||
      queue.name !== "reports-export-dlq" ||
      queue.status !== "active" ||
      !msg || msg.id !== c.messageId ||
      msg.queueId !== queue.id ||
      msg.tenantId !== tenant.id ||
      msg.provenanceVerified !== true ||
      !validTime(msg.deadAtMs) ||
      !validTime(msg.retentionUntilMs) ||
      !validTime(msg.version) ||
      !validTime(msg.attemptCount) ||
      !validTime(msg.redriveCount) ||
      msg.deadAtMs > c.nowMs ||
      msg.retentionUntilMs <= c.nowMs ||
      msg.status === "deleted") {
    return decide("DENY", "QUEUE_OR_MESSAGE_NOT_IN_SCOPE");
  }

  // Metadata does not allow viewing payloads or replaying messages.
  if (c.action === "dlq:metadata:read") {
    return decide("PERMIT", "METADATA_PROJECTION_ONLY");
  }

  // Sensitive operations require approval bound to actor/tenant/message/action.
  if (!ap || ap.status !== "approved" ||
      ap.ticketStatus !== "open" ||
      ap.operatorId !== actor.id ||
      ap.approverId === actor.id ||
      !validId(ap.approverId) ||
      ap.tenantId !== tenant.id ||
      ap.queueId !== queue.id ||
      ap.messageId !== msg.id ||
      ap.action !== c.action ||
      !validTime(ap.version) ||
      !validTime(ap.notBeforeMs) ||
      !validTime(ap.expiresAtMs) ||
      ap.notBeforeMs > c.nowMs ||
      ap.expiresAtMs <= c.nowMs ||
      ap.expiresAtMs <= ap.notBeforeMs ||
      !recentVerifiedMfa(session.mfaVerifiedAtMs, c.nowMs)) {
    return decide("DENY", "JIT_APPROVAL_OR_MFA_REQUIRED");
  }

  if (c.action === "dlq:payload:read") {
    // Only elevated metadata and redacted field projections.
    // Restricted payloads require a different specialized policy/permission.
    if (msg.classification !== "internal") {
      return decide("DENY", "RESTRICTED_PAYLOAD");
    }
    return decide("PERMIT", "SANITIZED_PAYLOAD_ONLY");
  }
  if (c.action === "dlq:delete") {
    if (msg.legalHold ||
        (msg.status !== "dead" && msg.status !== "quarantined")) {
      return decide("DENY", "DELETE_BLOCKED_BY_STATE_OR_HOLD");
    }
    return decide("PERMIT", "MAY_DELETE_MESSAGE");
  }

  // Remaining action here is dlq:replay.
  if (msg.status !== "dead" ||
      msg.failureCategory !== "DEPENDENCY_TIMEOUT" ||
      msg.legalHold ||
      msg.redriveCount >= MAX_REDRIVES_PER_MESSAGE) {
    return decide("DENY", "MESSAGE_NOT_REPLAYABLE");
  }
  if (!job || job.id !== msg.jobId ||
      job.tenantId !== msg.tenantId ||
      job.resourceType !== "report" ||
      job.action !== "report:export" ||
      job.status !== "failed" ||
      !validTime(job.expiresAtMs) ||
      job.expiresAtMs <= c.nowMs ||
      !validTime(job.version)) {
    return decide("DENY", "TRUSTED_JOB_NOT_ELIGIBLE");
  }
  if (!requester || requester.active !== true ||
      requester.id !== job.requesterId ||
      !rm || rm.active !== true ||
      rm.subjectId !== requester.id ||
      rm.tenantId !== tenant.id ||
      rm.role !== "editor" ||
      !validTime(rm.expiresAtMs) ||
      rm.expiresAtMs <= c.nowMs ||
      !report || report.id !== job.resourceId ||
      report.tenantId !== tenant.id ||
      report.ownerId !== requester.id ||
      report.status !== "active" ||
      report.exportAllowed !== true ||
      !validTime(report.version)) {
    return decide("DENY", "ORIGINAL_REQUESTER_AUTHORITY_LOST");
  }
  return decide("PERMIT", "REPLAY_INTENT_MAY_BE_CREATED");
}
```

### 14.1. Explaining the PDP logic

Order matters:

1. **Valid caller and action**: Mai's session is active; server selects the action.
2. **Matching tenant/queue/message**: Mai has permission for North; M17 belongs to an allowed queue; provenance verified.
3. **Metadata vs sensitive operations**: only metadata reads skip JIT; payload/replay/delete require approval and MFA bound to exact message/action.
4. **Payload read**: limited to `internal`, granting only a **sanitized projection**, never raw bytes.
5. **Delete**: forbids deleting messages under legal hold or currently replaying.
6. **Replay**: permits only retriable dependency failures below the redrive ceiling, with uncancelled/uncompleted/unexpired jobs and active requester export permissions on that report.

**This is one concrete policy**; not every product must ban replaying `INVALID_SCHEMA`. If replaying after a schema migration is desired, build a **new repair workflow** with reviewed transforms, versioning, tests, and task permissions. Never let clients force `failureCategory="DEPENDENCY_TIMEOUT"` in the body to slip past policy.

**Subtle gap:** This decision allows **creating a replay intent**, not guaranteeing the worker may export R17 when it runs. Lan's rights, R17's state, job TTL, and policies can change while queued. Workers must re-verify or rely on an equivalently designed authority.

### 14.2. Conditions to expand for production

The code does not check every real-world constraint: operator account risk/device posture, approver SoD, raw payload classification, separating `report:export` from roles, policy version shifts, event/source signatures, tenant migrations, data residency, quotas, legal holds, and service-level authorization. Whenever your domain enforces such conditions, **load facts + check + test**—never treat omitted fields as default allow.

## 15. API contracts: separating read, replay, delete, and purge

A DLQ management API might expose:

| Illustrative endpoint | Method | Handler action | Meaning |
| --- | --- | --- | --- |
| `/tenants/{t}/dlqs/{q}/messages` | GET | `dlq:queue:list` | Filtered metadata list |
| `/tenants/{t}/dlqs/{q}/messages/{id}` | GET | `dlq:metadata:read` | Metadata for one message |
| `.../messages/{id}/payload-preview` | GET | `dlq:payload:read` | Redacted projection |
| `.../messages/{id}/replays` | POST | `dlq:replay` | Create replay intent with JIT |
| `.../messages/{id}` | DELETE | `dlq:delete` | Controlled single-message deletion |
| `/tenants/{t}/dlqs/{q}/purge-requests` | POST | `dlq:purge` | Special queue/batch workflow |
| `/tenants/{t}/dlqs/{q}/config` | PATCH | `dlq:config:update` | Broker admin permission distinct from DLQ read |

**Never use a generic endpoint** `POST /dlq/action` with `{"functionName":"purgeAll"}` dispatching on client-supplied strings. Explicit route–action mappings reduce **Broken Function Level Authorization (BFLA)**.

For **list**, apply tenant/queue filters in the query **before** pagination and counting; never list the entire DLQ and filter rows in the frontend. For **payload-preview**, apply server-side projections/field policies; never return raw payloads when a client passes `?includeAll=true`. For **purge**, never reuse a single-message PDP to authorize wiping a whole queue.

## 16. PEP for reading metadata and payload previews

In the example, clients go through a **DLQ management service**; operators **never receive direct broker credentials** with `ReceiveMessage/DeleteMessage` to inspect or delete arbitrarily.

```ts
// PSEUDOCODE: HTTP/session, PIP, and DB functions are abstractions.
async function getDlqMessageMetadataHandler(request) {
  const operatorSession = await requireVerifiedOperatorSession(request);
  if (!operatorSession) return http(401);

  const path = parseDlqMessagePathStrict(request.params);
  if (!path.ok) return http(422);
  const { tenantId, queueId, messageId } = path.value;

  let facts: DlqFacts;
  try {
    facts = await loadTrustedDlqFacts({
      verifiedActorId: operatorSession.subjectId,
      actorSessionId: operatorSession.sessionId,
      tenantId, queueId, messageId,
      approvalId: null,
      action: "dlq:metadata:read",
      nowMs: trustedServerNowMs(),
    });
  } catch {
    return http(503);
  }
  // Lookup must scope by tenant + queue + message; never leak
  // existence of M77 in tenant South if actor belongs only to North.
  if (!facts.message) return http(404);

  let decision: Decision;
  try {
    decision = authorizeDlqAction(facts);
  } catch {
    return http(503); // PDP exception: must not read message.
  }
  auditDlqDecisionSafely({
    actorId: operatorSession.subjectId,
    tenantId, queueId, messageId, decision,
  });
  if (decision.effect !== "PERMIT") return http(403);

  // Helper must re-verify tenant/message scope and field projection.
  // Never return raw broker messages, raw stacktraces, or payloads.
  try {
    const safeMetadata = await readAuthorizedDlqMetadata({
      tenantId, queueId, messageId,
      actorId: operatorSession.subjectId,
      expectedMessageVersion: facts.message!.version,
      allowedFields: [
        "messageId", "jobId", "failureCategory",
        "deadAt", "attemptCount", "status",
      ],
    });
    return http(200, safeMetadata);
  } catch (error) {
    return safeDlqReadError(error);
  }
}
```

**Points to verify:** `loadTrustedDlqFacts` is not an API where clients can pass `actorId=admin`. It takes the actor from the verified session; queue/message must be looked up under tenant/queue IDs verified with the PIP. `messageId` is not a capability.

### Payload preview is a separate endpoint

```ts
async function previewDlqPayloadHandler(request) {
  const operatorSession = await requireVerifiedOperatorSession(request);
  if (!operatorSession) return http(401);
  const path = parseDlqMessagePathStrict(request.params);
  const body = parsePreviewTicketStrict(request.query);
  if (!path.ok || !body.ok) return http(422);
  const { tenantId, queueId, messageId } = path.value;

  let facts: DlqFacts;
  try {
    facts = await loadTrustedDlqFacts({
      verifiedActorId: operatorSession.subjectId,
      actorSessionId: operatorSession.sessionId,
      tenantId, queueId, messageId,
      approvalId: body.value.approvalId,
      action: "dlq:payload:read",
      nowMs: trustedServerNowMs(),
    });
  } catch {
    return http(503);
  }
  if (!facts.message) return http(404);
  let decision: Decision;
  try {
    decision = authorizeDlqAction(facts);
  } catch {
    return http(503);
  }
  if (decision.effect !== "PERMIT") return http(403);

  try {
    // Read from trusted encrypted store post-JIT, bounding payload bytes.
    // Redaction must run per server policy before serialize/log/export.
    const preview = await readAuthorizedSanitizedDlqPreview({
      actorId: operatorSession.subjectId,
      tenantId, queueId, messageId,
      approvalId: facts.approval!.id,
      expectedApprovalVersion: facts.approval!.version,
      expectedMessageVersion: facts.message!.version,
      fieldAllowlist: [
        "reportId", "requestedFormat", "failureCategory",
      ],
      maxResponseBytes: 4096,
      reauthorizeAtRead: true,
    });
    auditSensitiveDlqReadSafely({
      actorId: operatorSession.subjectId,
      messageId, tenantId, approvalId: facts.approval!.id,
    });
    return http(200, preview);
  } catch (error) {
    return safeDlqReadError(error);
  }
}
```

The payload-preview PDP call has a **fail-closed boundary** (exceptions → return no data), just like the metadata handler. The PEP code above is pseudocode focusing on flow; systems need centralized error middleware so exceptions/payloads do not leak. Auditing sensitive reads may also be a **mandatory precondition before releasing results** under data-security policy; never call `audit...Safely` and assume auditing always succeeds if audit infrastructure fails.

**Never place approval tokens or raw messages in URLs** because URLs/query strings often end up in logs. This example uses `approvalId` as a selector; a secure implementation passes selectors over authenticated channels, enforces audit/log minimization, and has the server **look up the record** rather than treating an ID as a permission-granting secret.

## 17. Replay PEP: accepting a command does not mean the task ran

An endpoint for replay:

```http
POST /tenants/North/dlqs/reports-export-dlq/messages/M17/replays
Authorization: Bearer <verified-operator-token>
Content-Type: application/json
Idempotency-Key: rep-M17-001

{"approvalId":"ap-17","reasonCode":"DEPENDENCY_RECOVERED"}
```

**Strict body:** accept only truly required fields. Reject `actorId`, `tenantId`, `newOwnerId`, `jobId`, `action`, `workerPermissions`, `destinationQueue`, `payload`, or `force=true` so clients cannot turn replays into privileged operations.

```ts
// PSEUDOCODE: helpers require transactions, CAS, and an Idempotency DB.
async function replayDlqMessageHandler(request) {
  const operatorSession = await requireVerifiedOperatorSession(request);
  if (!operatorSession) return http(401);
  const path = parseDlqMessagePathStrict(request.params);
  const body = parseReplayRequestStrict(request.body);
  const idem = parseScopedIdempotencyKey(request.headers);
  if (!path.ok || !body.ok || !idem.ok) return http(422);

  const { tenantId, queueId, messageId } = path.value;
  const action: DlqAction = "dlq:replay"; // Server-defined.
  let facts: DlqFacts;
  try {
    facts = await loadTrustedDlqFacts({
      verifiedActorId: operatorSession.subjectId,
      actorSessionId: operatorSession.sessionId,
      tenantId, queueId, messageId,
      approvalId: body.value.approvalId,
      action, nowMs: trustedServerNowMs(),
    });
  } catch {
    return http(503);
  }
  if (!facts.message) return http(404);

  let decision: Decision;
  try {
    decision = authorizeDlqAction(facts);
  } catch {
    return http(503);
  }
  if (decision.effect !== "PERMIT") {
    auditDlqDecisionSafely({
      actorId: operatorSession.subjectId,
      tenantId, queueId, messageId, decision,
    });
    return http(403);
  }

  try {
    const replayIntent = await createReplayIntentTransactionally({
      verifiedOperatorId: operatorSession.subjectId,
      tenantId, queueId, messageId,
      approvalId: facts.approval!.id,
      expectedApprovalVersion: facts.approval!.version,
      expectedMessageVersion: facts.message!.version,
      expectedJobVersion: facts.originalJob!.version,
      expectedReportVersion: facts.report!.version,
      originalJobId: facts.originalJob!.id,
      action, reasonCode: body.value.reasonCode,
      idempotencyKey: idem.value,
      policyVersion: decision.policyVersion,
      // Helper rechecks role/approval/source job/tenant/report/time
      // at commit, CAS message dead -> replay_pending and
      // redriveCount++, saving intent + audit + outbox in one transaction.
    });
    // 202 only after transaction commit; worker may still DENY.
    return http(202, {
      replayId: replayIntent.id,
      status: "ACCEPTED_FOR_PROCESSING",
    });
  } catch (error) {
    auditDlqReplayFailureSafely({
      actorId: operatorSession.subjectId, messageId, error,
    });
    return safeDlqReplayError(error); // 403/409/503 depending on cause.
  }
}
```

### Transaction invariants

- **Message is in `dead` state with matching version**; two operators clicking replay simultaneously cannot create two independent intents for one attempt.
- **Approval remains active and properly scoped** at commit; actor/role/tenant/owner/job have not changed outside policy.
- **Idempotency key** binds actor, tenant, queue, message, action, and body fingerprint. Same key + same request returns the recorded result; same key + different body rejects with conflict.
- **Never publish directly to broker before commit.** Write replay intent, audit, and outbox in the same transaction to avoid “queue emitted while DB rolled back.”
- **Broker redrive may deliver duplicates** after retries/crashes. Consumers need idempotency/dedup and business transaction guards rather than assuming exactly-once.
- **Never extend the original job's TTL** or reset `redriveCount` to 0 after each failure.

A helper named `Transactionally` **does not make external IAM/IdP authority sources atomic with the database**. Use revocation/epoch protocols, snapshot versions, or revalidation suited to commit boundaries and business sensitivity.

## 18. Outbox relay, queue messages, and worker authorization

Messages pushed from the outbox to the queue should be minimal:

```json
{
  "schemaVersion": 1,
  "replayId": "rp-17"
}
```

**Never** place raw failed payloads, old tokens, self-declared roles, `isAdmin=true`, or client-selected `tenantId` in messages for workers to trust. `replayId` is only for fetching a trusted record, not a capability.

```ts
// PSEUDOCODE: queue handler with trusted workload authentication.
async function handleReplayMessage(delivery) {
  const workload = await verifyConsumerWorkloadIdentity(delivery);
  if (!workload ||
      !workload.permissions.includes("report-export-worker:execute")) {
    return rejectUntrustedDeliverySafely(delivery);
  }
  const input = parseReplayEnvelopeStrict(delivery.body);
  if (!input.ok) return quarantineInvalidEnvelopeSafely(delivery);

  let claim;
  try {
    // Claim CAS/lease/fencing; verifies replay intent and originating
    // job tenant/action/resource, plus operator approval state if required.
    claim = await claimAndLoadAuthorizedReplay({
      replayId: input.value.replayId,
      verifiedWorkloadId: workload.id,
      nowMs: trustedServerNowMs(),
    });
  } catch (error) {
    return retryOrAlertInfrastructureFailure(delivery, error);
  }
  if (claim.kind === "already-completed") {
    return ackDuplicateDeliverySafely(delivery);
  }
  if (claim.kind !== "claimed") {
    return rejectReplayAndAckSafely(delivery, claim.reason);
  }

  try {
    // Use job/tenant/report from trusted DB, not from queue body.
    const permission = await reauthorizeOriginalReportExport({
      requesterId: claim.job.requesterId,
      tenantId: claim.job.tenantId,
      resourceId: claim.job.resourceId,
      action: "report:export",
      originalJobId: claim.job.id,
      replayId: claim.replay.id,
      policyVersion: claim.replay.policyVersion,
      nowMs: trustedServerNowMs(),
      // Recheck requester/account/role/owner/ACL, job TTL/cancel,
      // field and destination policy, and approval/grant if needed.
    });
    if (permission.effect !== "PERMIT") {
      await markReplayDeniedWithAudit(claim, permission.reason);
      return ackRejectedReplaySafely(delivery);
    }

    // Generate artifact using idempotency/fencing. Before publishing,
    // recheck rights if policy forbids releasing after revocation.
    await exportReportWithFencingAndAuthorizationGuard({
      job: claim.job,
      replay: claim.replay,
      workerId: workload.id,
      leaseToken: claim.leaseToken,
      outputFields: ["id", "title", "summary"],
    });
    await markReplayCompletedAndAudit(claim);
    return ackSuccessfulReplaySafely(delivery);
  } catch (error) {
    return safelyRetryOrDeadLetterAgain(claim, delivery, error);
  }
}
```

**Workload identity is necessary, not sufficient.** A worker holding `report-export-worker:execute` may run only jobs with matching origin/tenant/action and active authorization. For jobs pre-approved under valid **long-lived delegated authority**, policy may evaluate that dedicated grant instead of requiring an open web session; the key is **never fabricating new permissions with service accounts** and honoring the real authority's TTL/revocation.

### Delivery after broker redrive and deleting sources

Brokers may move a message from a DLQ back to the main queue, or applications may emit a new message and delete the old one. **There is no native shared ACID transaction across DBs and most brokers.** If a relay publishes and crashes before updating checkpoints/ACKs, messages can redeliver. Design:

- **Durable replay intent + outbox** with explicit state/attempt/version.
- **Idempotency keys** or semantic dedup on job/action/resource/replay intent to protect side effects.
- **Leases/fencing tokens** when workers compete, preventing stale workers from writing after lease expiration.
- **ACK/source deletion** only per broker contract once the appropriate step is durable; if an ACK is lost, duplicates must remain safe.
- **Reconciliation** across DLQ ledger, outbox, broker, and artifact/DB outcomes to detect stuck `replay_pending`, duplicate sends, or dropped notifications.

Never claim “exactly once execution” merely because a queue offers a dedup option or unique messageId; **business effects** also depend on DB transactions and external side effects such as emails or payments.

## 19. Deleting a message, quarantining, and purging an entire DLQ

### Deleting one message is an impactful operation

Deleting M17 can destroy replay opportunities, alter incident evidence, and hinder reconciliation. It must be a separate `dlq:delete` action with a reason, approval, retention/legal-hold checks, and outcome logging.

```ts
// PSEUDOCODE: PEP independent of read/replay permissions.
async function deleteDeadLetterHandler(request) {
  const operatorSession = await requireVerifiedOperatorSession(request);
  if (!operatorSession) return http(401);
  const path = parseDlqMessagePathStrict(request.params);
  const body = parseDeleteRequestStrict(request.body);
  if (!path.ok || !body.ok) return http(422);
  const { tenantId, queueId, messageId } = path.value;

  let facts: DlqFacts;
  try {
    facts = await loadTrustedDlqFacts({
      verifiedActorId: operatorSession.subjectId,
      actorSessionId: operatorSession.sessionId,
      tenantId, queueId, messageId,
      approvalId: body.value.approvalId,
      action: "dlq:delete",
      nowMs: trustedServerNowMs(),
    });
  } catch {
    return http(503);
  }
  if (!facts.message) return http(404);
  let authz: Decision;
  try {
    authz = authorizeDlqAction(facts);
  } catch {
    return http(503);
  }
  if (authz.effect !== "PERMIT") return http(403);

  try {
    const deletion = await deleteDlqMessageWithRecheck({
      verifiedActorId: operatorSession.subjectId,
      tenantId, queueId, messageId,
      action: "dlq:delete",
      approvalId: facts.approval!.id,
      expectedMessageVersion: facts.message!.version,
      expectedApprovalVersion: facts.approval!.version,
      reasonCode: body.value.reasonCode,
      // Transaction: CAS state, legal hold/retention check,
      // tombstone + audit/outbox; physical broker deletion
      // via controlled adapter with reconciliation.
    });
    // If broker deletion runs asynchronously, do not return 204
    // as though the physical message were guaranteed gone.
    return http(202, {
      deletionId: deletion.id,
      status: "ACCEPTED_FOR_PROCESSING",
    });
  } catch (error) {
    return safeDeleteError(error);
  }
}
```

**Quarantine differs from delete.** Quarantine typically holds messages for investigation, blocks automatic replays, and restricts who reads contents. Delete/purge may still have to keep **tombstones and audits** even after payloads are erased under retention/erasure policies. Never use `delete` to evade incident investigations or legal holds.

In the example, `202 Accepted` confirms the deletion request was durably recorded in an audited/outbox workflow—**it does not prove the broker physically deleted it yet**. Return `204 No Content` only once deletion completion is confirmed per contract, avoiding false success while relays/brokers are still executing.

### Purge must never rely on single-message delete permission

Purge is a **separate function** scoped to an entire queue/batch. A safe workflow may include:

1. Operator creates a `purge request` for a **logical tenant+queue**, with reason/ticket and **dry-run count**; never accept wildcard tenants.
2. Server generates a **manifest of message IDs/versions** in scope at a snapshot, hashes/signs the manifest, and calculates impact. Block if any legal holds, active quarantined incidents, or out-of-tenant data are present.
3. Two authorized individuals **distinct from the requester** approve under SoD/two-person rules; approvals carry short TTLs and message/byte caps.
4. Execution worker verifies approvals are still active, manifest is untampered, tenant/queue/status/version still match, applies dry-run/thresholds, and checks each message.
5. Batch deletion with checkpoints/retries, auditing each deletion or an individually traceable batch record; alert on discrepancies.
6. Reconcile broker and ledger afterward; never report `purge completed` on partial deletions.

If a **physical DLQ is shared across tenants**, broker `PurgeQueue` wipes **every message** and breaks tenant isolation. **Never use raw broker purge** for a North-only request: use a scoped adapter deleting exact messages or strong per-tenant queue isolation. A role holding broker purge permissions must never automatically become API permission `dlq:purge`.

## 20. Broker IAM and application authorization are two separate layers

| Component | Broker permissions it should have | Business permissions it should have |
| --- | --- | --- |
| Main worker | Consume/ACK assigned queue, dead-letter per policy | Execute only permitted jobs/actions for right tenant/resource |
| DLQ ingestion/relay | Write/read/ACK specific DLQ under service identity | Never expose raw payloads to user APIs |
| Management API | Potentially **zero** direct broker access if using ledger/proxy | PEP for metadata/payload/replay/delete per operator |
| Replay relay | Publish to allowlisted destination queues | Driven solely by **durable authorized replay intents** |
| Security/ops admin | Least-privilege config changes if needed | JIT approvals; never inherit payload reads or cross-tenant deletes |
| Human investigator | Ideally **zero raw broker credentials** | Access solely via management API with field/tenant controls |

**Never grant `Consume + Delete + Purge + Configure` to the entire ops team** just to see why retries failed. In some brokers, `Receive` APIs lock or move messages (visibility timeout); “viewing” via direct receive causes side effects. Use read-only ledgers/preview adapters or controlled broker tools rather than treating every broker receive as read-only.

### Cross-service and confused deputy

If the Management API holds powerful broker credentials, attackers can abuse it as a **confused deputy**:

```text
Mai only has metadata:read in North
  -> calls POST /dlq/replay on M77@South
  -> backend uses broker admin credential to redrive M77
  -> South export executes without authorization
```

The PEP must check **Mai, action, North/South, M77, job, and resource**; broker adapters execute only authorized commands. **mTLS/workload identity** between API and broker authenticates the technical component, not that Mai is permitted to replay South's message.

## 21. Concurrency, atomicity, TOCTOU, and distributed systems

Suppose the PDP returns `PERMIT` at T1, then state changes afterward:

```mermaid
sequenceDiagram
    actor M as Mai / Operator
    participant API as DLQ PEP
    participant PDP as PDP
    participant DB as DLQ + Job DB
    participant IAM as IAM / Approval
    participant Q as Broker
    M->>API: Replay M17 at T1
    API->>PDP: Check Mai, approval, Lan, R17
    PDP-->>API: PERMIT snapshot
    IAM->>DB: Revoke Lan editor or approval
    API->>DB: Recheck/CAS M17, job/version, grant
    alt Source rights still valid
        DB-->>API: Commit replay intent + outbox
        DB->>Q: Relay intent
    else Revocation effective
        DB-->>API: Conflict/DENY/rollback
        API-->>M: No unauthorized replay
    end
```

**TOCTOU** is the gap between **time of check** and **time of use**. Mitigate risk with:

- **Optimistic versions/CAS** on messages, jobs, approvals, and reports; reject changed snapshots.
- **Row locks or transaction isolation** for data in the same DB; if IAM/PIP sits outside the DB, enforce authz epochs, online checks, or another consistency contract.
- **Idempotency** for replay requests, outbox relays, consumer side effects, and retries.
- **Fencing/leases** to stop stale workers from writing after tasks are re-claimed.
- **Redrive limits + state machines:** `dead → replay_pending → processing → completed` or `dead/quarantined`; never loop infinitely.
- **Reconciliation** across non-atomic states spanning storage and brokers.

Never claim a `SELECT...FOR UPDATE` inside one DB locks approvals in an external IAM service, or that an intent-creation `PERMIT` guarantees permissions at consumer execution.

### Illustrative SQL with transaction and CAS

```sql
BEGIN;

-- Every lookup scoped by tenant + logical queue + message.
SELECT id, tenant_id, queue_id, job_id, status,
       version, redrive_count, legal_hold
FROM dlq_messages
WHERE id = :message_id
  AND tenant_id = :authorized_tenant_id
  AND queue_id = :queue_id
FOR UPDATE;

-- Assumes service revalidated authority, approval, source job,
-- resource, actor/tenant, and time at commit point.
UPDATE dlq_messages
SET status = 'replay_pending',
    version = version + 1,
    redrive_count = redrive_count + 1
WHERE id = :message_id
  AND tenant_id = :authorized_tenant_id
  AND queue_id = :queue_id
  AND status = 'dead'
  AND legal_hold = FALSE
  AND version = :expected_version
  AND redrive_count < :max_redrives
RETURNING id, version;

-- ONLY INSERT intent + audit/outbox if UPDATE returns exactly 1 row.
INSERT INTO replay_intents (
  id, tenant_id, queue_id, message_id,
  original_job_id, operator_id, policy_version,
  status, idempotency_fingerprint
) VALUES (
  :replay_id, :authorized_tenant_id, :queue_id, :message_id,
  :trusted_job_id, :verified_operator_id, :policy_version,
  'pending', :scoped_request_fingerprint
);

INSERT INTO security_audit_outbox (
  event_id, tenant_id, event_type, related_id, payload
) VALUES (
  :event_id, :authorized_tenant_id,
  'dlq.replay.accepted', :replay_id, :safe_audit_payload
);

COMMIT;
```

This SQL is an **illustrative skeleton**; it does not run standalone and omits handling `UPDATE 1 row` checks, unique idempotency constraints, or revalidating Lan's IAM permissions at commit. In real code, if `UPDATE` affects 0 rows, **ROLLBACK**—never insert accepted intents or audits. Physical broker state does not sync automatically with the ledger table; adapters/reconciliation are required. Never let clients edit `expected_version` to bypass checks.

## 22. Retention, sensitive data, encryption, and data residency

**A DLQ is not permanent archive storage.** Aged failed messages can hold stale data whose access rights have expired. Define retention policies across brokers, message ledgers, payload archives, audits, and CSV exports; their TTLs may differ.

- **Encryption at rest/in transit:** TLS and key management per tenant/classification; never grant `decrypt` to every DLQ operator.
- **Field minimization:** store resource references from jobs whenever possible; avoid stuffing full report contents, auth tokens, or customer secrets into messages.
- **Payload previews:** redact PII, tokens, signed URLs, and sensitive content per schema; inspect nested JSON and compressed/encoded blobs.
- **Legal hold:** never delete/purge messages under active investigation/freeze without dedicated legal workflows.
- **Erasure and retention:** purge payloads upon expiry per policy; keep minimal tombstones/audits if permitted, never keeping secrets “for debugging.”
- **Data residency:** never redrive North messages to queues/staging/storage in another region or tenant unless allowed by policy.
- **Quarantine:** isolate messages with unknown schemas, bad signatures, or suspected malware/poison inputs under tight access controls.
- **Backups/search/logs:** payload data can appear in parser errors, dead-letter reasons, traces, SIEMs, object storage, and dumps; protect all equally.

**Audits and retention do not override privacy.** Audit events need actor/action/tenant/message/reason, yet rarely **need raw payloads**. Audit viewers also require dedicated permissions; a cross-tenant dashboard can leak error counts and types even when the DLQ API is locked down.

## 23. Auditing: tracking who viewed, replayed, deleted, and executed

| Event | Recommended fields | Must not confuse |
| --- | --- | --- |
| `dlq.metadata.viewed` | operator, tenant, queue, message, decision/outcome | Metadata read ≠ payload read |
| `dlq.payload.previewed` | operator, approval, field projection, ticket, purpose | Never log raw payload |
| `dlq.replay.denied` | actor, action, message/job ID, reason, policyVersion | Deny ≠ sent to queue |
| `dlq.replay.accepted` | actor, approval, replayId, originalRequester, message, TTL | Accepted ≠ worker completed |
| `dlq.replay.executed` | replayId, originalRequester, worker principal, action, resource, outcome | Worker ≠ operator; preserve provenance |
| `dlq.message.quarantined` | actor, message, reason, state before/after | Never treat quarantine as delete |
| `dlq.message.deleted` | actor, approval, reason, message version, tombstone | Never treat click delete as broker delete succeeded |
| `dlq.queue.purge.approved/executed` | requestor, approvers, manifest hash, scope, counts, outcomes | Batch execution can be partial |
| `dlq.config.changed` | admin actor, old/new config, approvers, policyVersion | Config permission differs from read |

```json
{
  "eventType": "dlq.replay.accepted",
  "operatorId": "user:mai",
  "tenantId": "North",
  "queueId": "reports-export-dlq",
  "messageId": "M17",
  "originalJobId": "J17",
  "originalRequesterId": "user:lan",
  "resourceId": "R17",
  "originalAction": "report:export",
  "replayId": "rp-17",
  "approvalId": "ap-17",
  "decision": "PERMIT",
  "policyVersion": "dlq-access-v1",
  "executionOutcome": "accepted-for-processing",
  "requestId": "req-17"
}
```

**Minimal and immutable auditing:** log the real actor, target resource, tenant, action, outcome, policy version, correlation ID, and approval source. Restrict modifying/deleting audits, control read access to history, protect integrity, and handle audit write failures commensurate with severity. **Never log raw Bearer tokens, payloads, customer secrets, or signed download URLs.**

**When an HTTP response drops after commit**, idempotency/reconciliation returns the `replay accepted` state from the durable record rather than writing duplicate “accepted” events. Worker failures and retried deliveries must log separate outcomes so `PERMIT` is never conflated with business results.

## 24. Error classification and fail-closed behavior

| Scenario | Safe handling |
| --- | --- |
| Invalid operator session | `401`, do not read or mutate DLQ |
| Wrong-tenant queue/message or missing ID | `404`/deny, prevent enumeration |
| Actor lacks action permission | `403`, never grant through another function |
| Missing JIT approval, stale MFA, closed ticket | `403`, no payload read/replay/delete |
| Approval revoked or TTL expired | `DENY`, never use stale snapshot |
| Raw payload has unknown schema/malicious input | Quarantine, no automatic replay |
| Job cancelled/completed/expired | Do not replay; investigate workflow |
| Original requester lost role/owner/export right | `DENY` replay or require new authorized workflow |
| Message version changed mid-transaction | Conflict/rollback, never create two replay intents |
| PIP/PDP/DB/broker adapter unable to verify | `503`/safe error, **never fail open** |
| Delete/purge blocked by legal hold | `DENY`, audit and escalate separately |
| Broker publish succeeded, ACK/checkpoint failed | Dedupe/reconcile, never assume “exactly once” |

For unknown errors, never return raw stacktraces or payloads in responses. **Broker errors are never an excuse to bypass authorization.** A request returning `403` after redriving/deleting a message on the broker remains a critical incident.

## 25. Anti-patterns in dead-letter access

| Anti-pattern | Risk | Correct control |
| --- | --- | --- |
| Operator gets `dlq:*` just to view failures | Can read data, replay, delete/purge anything | Separate metadata/payload/replay/delete/purge/config |
| DLQ UI merely hides Replay button by role | API can still be called directly | Server-side PEP on routes and broker adapters |
| `messageId` alone grants access | BOLA/IDOR, cross-tenant probing | Tenant+queue+message lookup and permissions |
| Relying on `body.tenantId` for scope | Spoofing tenant in payloads/headers | Cross-check trusted ledger/job/resource |
| Using `body.userId` as requester | Identity spoofing, confused deputy | Requester from trusted job DB |
| Metadata read returns `body`/headers | PII/secret exposure | Server projections and data classification |
| `includePayload=true` dumps full JSON | Field-level bypass | Dedicated payload action + JIT + redaction |
| Searching/counting entire DLQ before UI filter | Leaks rows/counts/tenants | Filter tenant/queue before DB queries |
| Ticket ID alone suffices for approval | Approval spoofing/reuse | Load approval record bound to actor/action/message/TTL |
| Operator self-approves replay/delete | Bypasses SoD | Independent approver and dedicated approval permission |
| Replay after Lan loses ownership of R17 | Executes unauthorized export | Revalidate business authority at intent and execute |
| Replaying message after job cancelled | Nullifies cancellation | Check job status/expiry at worker |
| Retrying poison `INVALID_SCHEMA` forever | DLQ loop, DoS | Quarantine, separate schema-repair workflow |
| Letting client pick `destinationQueue` | Cross-tenant routing/exfiltration | Server-managed destination allowlist |
| Pushing raw payload on bus to redrive | Leaks/poison input | Replay ID, trusted job, validate schemas/fields |
| `worker:admin` skips requester ACLs | Confused deputy | Workload permission AND original job/actor scope |
| Deleting message immediately on replay API | Message lost if publish fails | Durable intent/outbox/reconciliation |
| Broker `PurgeQueue` on shared physical DLQ | Wipes other tenants | Tenant-manifest purge or isolated queues |
| Confusing `ReceiveMessage` with immutable peek | Visibility/ACK alters state | Controlled read-only ledger/adapter |
| ACK replay before DB commit | False success and lost audit | ACK after durable intent; separate worker outcome |
| Lacking idempotency on replay | Double exports/side effects | Scoped keys, CAS, dedup/fencing |
| Treating broker event as authoritative identity | Spoofed messages from untrusted publishers | Verify producer + trusted job reference |
| Caching payloads by message ID alone | Cross-tenant/actor leaks | Partition caches by tenant/permission/projection/version |
| Debug logs print full payloads/tokens | Credential leaks | Redacted structured audits, avoid raw bodies |
| Deleting audits via purge permissions | Destroys forensic trails | Append-only audits / independent retention permissions |
| Recording “replay succeeded” from `PERMIT` | Ignores worker failures | Separate decision, acceptance, and execution outcomes |

## 26. Dead-letter access testing matrix

**Fixture:** M17 belongs to logical queue `reports-export-dlq` in tenant North, source/job J17 initiated by Lan for `report:export` on R17@North. Lan is active, role editor North, owner R17, R17 active/`exportAllowed=true`. Job J17 is `failed` but unexpired. Message M17 is `dead`, failure `DEPENDENCY_TIMEOUT`, classification `internal`, provenance verified, no legal hold, `redriveCount=0`, within retention. Mai is active, membership `operator@North` with `dlq:metadata:read`. Replay cases assume Mai is additionally granted `dlq:replay`, approval `ap-17` with an open ticket for exact actor/North/queue/M17/action, independent approver, MFA 2 minutes ago. M77 belongs to South, original requester Hoa, report R77. All dependencies are healthy unless stated otherwise.

| Case | Input or scenario | Security expectation |
| --- | --- | --- |
| 1 | Mai views metadata of M17@North | `PERMIT` with minimal metadata projection |
| 2 | Mai views M17 payload using only metadata permission | `DENY`, never returns raw body |
| 3 | Mai appends `includePayload=true` to metadata API | Does not bypass payload permission |
| 4 | Mai accesses M77@South using known message ID | `DENY`/`404`, no message leaked |
| 5 | Mai changes URL tenant North to South | Cannot use North role to read South |
| 6 | Mai sends `tenantId=South` in body on North path | Schema/mismatch rejected |
| 7 | M17's queue ID swapped to another queue | `DENY`, message queue binding mismatch |
| 8 | Identical message IDs across two tenants | Lookup scopes cleanly to tenant/queue without mixing |
| 9 | Mai's role revoked or account locked | `DENY` all operations |
| 10 | Operator session expired | `401`/`DENY`, rejects stale tokens |
| 11 | Tenant North suspended | `DENY` per policy |
| 12 | Mai holds payload permission only, tries replay | `DENY`, read does not substitute for replay |
| 13 | Mai has `dlq:replay` without approval | `DENY` |
| 14 | Approval self-approved by Mai | `DENY` per SoD |
| 15 | Approval for Mai, but for message M77 | `DENY`, approval cannot transfer scope |
| 16 | Approval for `payload:read` used for replay | `DENY`, action mismatch |
| 17 | Approval for M17, but for another queue | `DENY` |
| 18 | Approval `notBefore` in the future | `DENY` when used early |
| 19 | Request exactly at `approval.expiresAt` | `DENY`, validity interval is `[start, end)` |
| 20 | Approval revoked or ticket closed | `DENY` |
| 21 | Mai's MFA is 20 minutes old, policy max 5 minutes | `DENY` replay/payload/delete |
| 22 | Body self-declares `mfaVerified=true` | Never accepted as valid MFA |
| 23 | Mai has `payload:read` + valid approval for M17 | Reads sanitized projection only, never raw payload |
| 24 | Payload classification changed to `restricted` | `DENY` per demo preview policy |
| 25 | Payload holds Bearer token in nested JSON | Token absent from preview/logs/exports |
| 26 | Raw error stacktrace contains connection string | Metadata returns sanitized failure category only |
| 27 | Mai invokes bulk payload export using preview rights | `DENY` since `payload:export` is separate |
| 28 | Searching `email` on South DLQ from North | Leaks zero rows/counts/filter metadata |
| 29 | Mai requests replay of M17, rights/approval/job valid | May `PERMIT` **creating replay intent**, never reports worker completed |
| 30 | Client sends `action=dlq:metadata:read` to POST replay | Route still requires `dlq:replay` |
| 31 | Client sends `force=true` to bypass ACLs or TTL | Forbidden field rejected, no replay |
| 32 | Client sends `destinationQueue=South` | Rejected; server owns destination allowlist |
| 33 | Job J17 cancelled before Mai replays | `DENY`, never resurrects cancelled job |
| 34 | Job J17 completed while M17 remains in DLQ | `DENY`, never exports again |
| 35 | Job J17 expired | `DENY` per original job TTL |
| 36 | Lan disabled after original enqueue | `DENY` replay without separate authority |
| 37 | Lan loses `editor@North` | `DENY` replay per demo policy |
| 38 | R17 owner changed from Lan to someone else | `DENY` replay |
| 39 | R17 archived or `exportAllowed=false` | `DENY` replay |
| 40 | Message header claims `requesterId=admin`, J17 records Lan | Ignores header, verifies trusted job binding |
| 41 | Message payload claims `tenantId=South`, trusted job is North | Rejects/quarantines mismatch, never reroutes |
| 42 | Job DB gone, raw payload alone claims “Lan approved” | Does not auto-replay; quarantine/separate authority workflow |
| 43 | `INVALID_SCHEMA` message has body `failureCategory` changed to timeout | Never bypasses server-side classification |
| 44 | Message reached `redriveCount` limit | `DENY`, prevents loops |
| 45 | M17 under legal hold | No replay/delete per demo policy |
| 46 | M17 is `replay_pending`, Mai clicks replay again | Does not create second intent |
| 47 | Two operators concurrently replay same old version of M17 | CAS allows at most one valid transition |
| 48 | Client re-sends same idempotency key + same request | Returns prior intent, no double side effect |
| 49 | Same idempotency key with changed approval/message/body | Rejects conflict, never reuses permission |
| 50 | DB intent commits, HTTP response lost | Idempotent retry creates no extra replay |
| 51 | Outbox insert fails after CAS update | Rolls back message status, intent, and audit |
| 52 | Broker publish succeeds, relay crashes before ACK | Worker dedupes/reconciles, no duplicate export |
| 53 | Worker receives 2 deliveries for same `replayId` | Idempotency/lease/fencing prevents duplicate effects |
| 54 | Worker holds strong service rights, requester revoked | Does not export illegally at execution |
| 55 | Worker receives envelope `jobId=J99, isAdmin=true` | Schema rejected; loads job via trusted `replayId` |
| 56 | Replay accepted, then R17 loses access before worker runs | Worker denies/re-evaluates, outcome never marked completed |
| 57 | Replay worker hits dependency error again | Bounded retry or returns to DLQ/quarantine, separate audit |
| 58 | Mai uses `dlq:metadata:read` to DELETE M17 | `DENY`, delete permission is separate |
| 59 | Valid delete M17, yet `legalHold` turned on before commit | Recheck/rollback, does not delete |
| 60 | Mai calls purge on physical DLQ shared by North + South | Cannot delete South using North rights |
| 61 | Purge request lacks two-person approval/manifest | `DENY`, no bulk deletion |
| 62 | Purge manifest contents altered after approval | Rejected via version/hash mismatch |
| 63 | Purge deletes 70/100 messages then broker fails | Reports partial outcome, never claims purge completed |
| 64 | Operator has broad broker purge credential without API right | Broker IAM never replaces authz; restrict credentials |
| 65 | Client knows `messageId` and calls raw broker Receive/Delete | Broker IAM blocks humans from bypassing PEP |
| 66 | Audit logs `PERMIT replay` as `export succeeded` before worker runs | Fails test; decision/accepted/executed stay distinct |
| 67 | Audit/logs expose raw token, private email, or payload | Fails test; redaction and field access required |
| 68 | PIP/PDP/approval store timeout | No `PERMIT`, no broker message emitted |
| 69 | Revocation occurs between PDP and transaction commit | Guard/epoch revalidation per consistency contract |
| 70 | Worker sends output artifact to wrong tenant/region | Blocked by output/storage policy, service account cannot bypass |

### Testing at which layers?

1. **PDP unit:** actor/session/membership/tenant/queue/message/provenance/approval/MFA, every action, null/unknown/error facts.
2. **API integration:** URL/path/body spoofing tenant, queue, message, requester, action, `includePayload`, `force`, `destinationQueue`; check projections and HTTP.
3. **Broker adapter/IAM:** verify per-service credentials, zero direct raw broker access for operators, queue destination allowlists, source ACK semantics.
4. **Transactional DB:** CAS `dead→replay_pending`, expected versions, approval revocation at commit, atomic intent/outbox/audit, replay/delete concurrency.
5. **Consumer integration:** trusted `replayId`, workload identity, execution-time requester permissions, idempotency, and fencing on double delivery.
6. **Purge/delete:** legal holds, manifests/SoD, multi-tenant shared queues, partial broker failures, tombstones, and reconciliation.
7. **Privacy/audit:** raw payload/log leaks, field-level metadata, payload previews, aggregate/search/export, and audit history ACLs.
8. **Fault injection:** AS/PIP timeouts, broker publish failures, worker crashes, lost ACKs, outbox retries, retention expiry, poison schemas.

**Pass criteria must inspect consequences**, not just `403` status codes: for denied tests, there must be zero replay intents, broker publishes, export artifacts, deleted messages, raw payloads in responses/logs, or fake “success” audits.

## 27. Unit tests, property-based tests, and authorization invariants

### 27.1. Oracles independent of implementation

Derive expected outcomes **from business policy**, avoiding copying PDP `if` branches into test expectations. An illustrative test suite:

```ts
// PSEUDOCODE test: helpers belong to test framework, not standalone.
const cases = [
  { actor: "mai", tenant: "North", message: "M17",
    action: "dlq:metadata:read", approval: null,
    expected: "PERMIT" },
  { actor: "mai", tenant: "South", message: "M77",
    action: "dlq:metadata:read", approval: null,
    expected: "DENY" },
  { actor: "mai", tenant: "North", message: "M17",
    action: "dlq:payload:read", approval: null,
    expected: "DENY" },
  { actor: "mai", tenant: "North", message: "M17",
    action: "dlq:replay", approval: "ap-17",
    expected: "PERMIT" },
  { actor: "mai", tenant: "North", message: "M17",
    action: "dlq:delete", approval: "ap-17",
    expected: "DENY" }, // Approval binds only to replay.
] as const;

for (const t of cases) {
  const facts = createTrustedDlqFixture({
    actorId: t.actor,
    tenantId: t.tenant,
    messageId: t.message,
    action: t.action,
    approvalId: t.approval,
  });
  const decision = authorizeDlqAction(facts);
  assertEqual(decision.effect, t.expected);
}
```

**Fixture note:** Mai defaults to metadata permission only; in the replay case, the test fixture grants **`dlq:replay`**, approval, MFA, and a valid job. Otherwise `DENY` would happen without testing the intended replay logic. Unit tests do not replace integration tests against real brokers/DBs in test environments.

### 27.2. Strong properties

- **Tenant containment:** Swapping any `tenantId` among operator/queue/message/job/report to another tenant must produce **zero PERMITs**.
- **Action separation:** `PERMIT metadata:read` never implies `PERMIT payload:read`, `replay`, `delete`, or `purge`.
- **Approval specificity:** A valid approval for M17/replay never grants M77/replay or M17/delete.
- **Time validity:** `now == expiresAt` must `DENY`; stale MFA and revoked approvals likewise.
- **No privilege amplification:** Revoking requester role/ownership makes replay disallowed under the sample policy.
- **Poison-message containment:** `INVALID_SCHEMA` or unverified provenance cannot be replayed even by broadly privileged operators.
- **No replay-on-deny:** Zero replay intents, outboxes, or broker publishes when PDP/transaction guards deny.
- **No double effects:** Two valid deliveries for the same `replayId` create at most one business effect per idempotent contract.
- **No read escalation:** Metadata list/count/search and payload previews never return fields outside projections, even when new schema fields appear.
- **Purge isolation:** A North approval never deletes any South message, even on a shared physical DLQ.
- **Fail closed:** Missing required facts, exceptions, or state/version mismatches never yield `PERMIT`.
- **Audit truthfulness:** Acceptance logs only accepted; completion logs only when the worker committed the outcome.

Property-based tests should randomize permutations of tenants, resources/actions, approvals, timestamps, revoked memberships, idempotency keys, and duplicate broker deliveries. Metamorphic tests can start from a `PERMIT` case, mutate **exactly one constraint** (such as queue ID), and assert it flips to `DENY`.

### 27.3. Barrier-based concurrency testing

```text
T0: M17=dead, version 7, replayCount 0
T1: Operators Mai and Nam both load M17 v7
T2: Mai PDP PERMIT; Nam PDP PERMIT
T3: Mai CAS M17 v7 -> replay_pending v8, persists intent rp-17
T4: Nam CAS M17 v7 -> 0 rows, conflict
T5: Outbox relay may publish rp-17 twice after crash
T6: Worker claims rp-17 once via fencing/idempotency
T7: Business artifact/output is not duplicated
```

Both requests getting `PERMIT` at T2 **is not a PDP bug**, since both saw a valid snapshot. The bug occurs if the **PEP/DB** allows both to commit conflicting transitions or workers execute side effects twice. Tests must verify CAS/uniqueness/leases/ACKs, not just PDP outputs.

## 28. Case study

A reporting system has DLQ M17/J17 in North and M77 in South. M17 is a dependency-timeout failure for an R17 export job created by Lan. Mai is a North operator with metadata read access; she can request JIT approval to replay or view payload previews. R17 belongs to Lan, and export rights must be checked at replay and worker execution. Workers have their own identities and brokers can redeliver messages.

Answer the following:

1. Mai views M17 metadata without JIT approval. Is this allowed?
2. Mai appends `?includePayload=true` to the metadata API and sees a raw payload containing customer emails. What bug is this?
3. Mai knows South's ID M77 and sends `GET /tenants/North/.../messages/M77`. What must the PEP do?
4. Mai holds approval `ap-17` for `dlq:payload:read` on M17. She uses that approval to click Replay.
5. Mai is granted `dlq:replay`, valid approval for M17, and fresh MFA. However, Lan is no longer R17's owner.
6. M17 is replayed, yet the worker picks up the job after J17 has expired.
7. Two operators replay M17 concurrently, and broker redrive publishes twice after a timeout.
8. An admin wants to purge the entire physical DLQ containing both North and South to “clean up North's queue.”
9. M17 is under legal hold; an operator has `dlq:delete` and a valid approval.
10. A worker reads `{"userId":"admin","action":"report:export"}` from the raw payload and uses DB credentials to export R77.
11. Mai calls the delete API; HTTP returns `403`, yet the broker still deleted the message.
12. Ops wants to log raw message bodies whenever the parser errors to ease debugging. State the risk and alternative.
13. An audit event logs `dlq.replay.executed` right as the API returns 202, before any worker result exists.
14. A replay is accepted, yet the source broker never receives ACK due to a relay crash. What must be guaranteed?

**Reference answers:**

| Question | Conclusion | Explanation |
| --- | --- | --- |
| 1 | May `PERMIT` metadata | Provided operator/session/tenant/queue/message scopes are valid |
| 2 | Field-level/BFLA bypass | Lower-privileged metadata right must never expose raw payloads |
| 3 | `DENY`/`404` | Scope lookup by tenant+queue+message; never disclose South |
| 4 | `DENY` | Approval binds action; payload read is not replay |
| 5 | `DENY` replay | Control-plane grant does not replace source business authority |
| 6 | Worker must deny/re-evaluate | Accepted intent never extends original job TTL |
| 7 | CAS/unique intent, idempotent consumer, fencing, reconciliation | Prevents double business effects |
| 8 | No raw purge of shared DLQ | Use tenant-scoped manifest + multi-approval/workflow |
| 9 | `DENY` delete | Legal hold takes precedence unless dedicated legal workflow |
| 10 | Forbidden | Requester/action/resource come from trusted job; worker rights do not replace user rights |
| 11 | Critical vulnerability | Unauthorized side effect despite HTTP deny |
| 12 | Never log raw bodies | Use `reasonCode`, `schemaVersion`, `messageId`, and redacted diagnostics |
| 13 | False audit | `accepted` differs from `executed`; log worker outcome only on real commit |
| 14 | Dedupe by intent, checkpoints, ACK, reconciliation | Broker at-least-once does not guarantee exactly-once |

### Extended design exercise

Design a DLQ for an email-notification system serving **tenants North and South**, whose payloads contain emails and template parameters. Separate `notifications:send:retry`, `dlq:metadata:read`, `dlq:payload:read`, `dlq:replay`, and `dlq:purge`; govern recipient **consent/opt-out**, event TTLs, quotas, GDPR/retention, email idempotency, suppression lists, and per-recipient audits. Explain why checking operator roles alone is insufficient to replay old emails after a recipient has opted out.

## 29. Pre-deployment checklist for DLQ management

- [ ] Treat DLQs as **stores of failed messages**, not permission vaults for original actions.
- [ ] Give every operator, broker, workload, and requester **distinct identities and permissions**.
- [ ] Define separate actions for **queue list, metadata, payload, export, replay, delete, purge, and config**.
- [ ] Handlers map routes→actions server-side; never trust client-declared `functionName`/`action`.
- [ ] Scope every lookup/list/count/search by **tenant + queue + message** and matching ACLs.
- [ ] Rely on trusted job/envelope provenance; never trust `userId/tenantId/role` in raw payloads.
- [ ] Enforce **field-level projections/redaction** on metadata and payload previews; never echo raw headers/tokens.
- [ ] Require JIT/approval/MFA/purpose per policy for sensitive payload views; approvals bind scope/action/time.
- [ ] Replay checks **operator permission AND original business authorization** or an explicitly approved independent workflow authority.
- [ ] Revalidate job TTL/cancellation, report owner/ACLs, tenant/classification, and requester status at execution.
- [ ] Worker workload permissions never amplify requester rights; broker destinations are allowlisted.
- [ ] Poison/invalid schemas or untrusted provenance go to quarantine/separate repair workflows.
- [ ] Replay requests enforce CAS/versions, approval rechecks, scoped idempotency, and redrive ceilings.
- [ ] Persist replay intents, audits, and outboxes in the same transaction per consistency contract.
- [ ] Broker ACK/delete/redrive retries never create duplicate business side effects.
- [ ] Workers use leases/fencing/idempotent writes and recheck permissions prior to committing/publishing artifacts.
- [ ] Delete/purge enforce dedicated permissions, approvals, and legal-hold safeguards.
- [ ] Never purge a shared multi-tenant physical queue on a single-tenant request.
- [ ] Broker IAM obeys least privilege; operators hold no raw queue credentials bypassing the management API.
- [ ] Govern retention, encryption, key access, data residency, and log/backup redaction.
- [ ] Audit actor, original requester, workload, queue/message, policy, approval, decision, and outcome separately.
- [ ] Monitoring/reconciliation detect stuck pending intents, lost ACKs, partial purges, DLQ loops, and stale grants.
- [ ] Test BOLA, BFLA, cross-tenant, payload leaks, revocations, TOCTOU, duplicates, purges, and dependency fail-closed behavior.
- [ ] Negative tests inspect **DB + broker + outbox + payloads/files + audits**, not just HTTP codes.

## Key takeaways

**Dead-letter access is a sensitive authorization problem spanning both data visibility and task re-execution rights.** An operator permitted to view errors **is not automatically permitted to read payloads, replay, delete, or purge**. Every action must bind **subject – action – tenant – queue – message – context** using server-side PEP/PDP/PIP, RBAC/ABAC, and object/field permissions, plus JIT/approval/MFA where needed. **Replays require two layers of verification**: the operator's operational rights **and the original task's current business permissions**, while keeping actor/requester/workload distinct and never turning broker/service admins into a **confused deputy**. Transactions, outboxes, CAS, idempotency, and worker revalidation defend against revocations, retries, duplicate deliveries, lost ACKs, and races; purges/deletes need dedicated retention/legal-hold and cross-tenant safeguards. A system is safe only when **zero unauthorized data, events, or side effects** occur, even when brokers, IAM, or auditing fail.
