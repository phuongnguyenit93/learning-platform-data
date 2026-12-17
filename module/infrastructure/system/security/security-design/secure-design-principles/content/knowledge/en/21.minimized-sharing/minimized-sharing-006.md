# Avoiding Copying Sensitive Data

## Learning Objectives

After this lesson, you will be able to:

1. Explain the **minimized sharing** principle: grant other principals access only to the exact data, for the exact purpose, and for the exact duration needed; minimize unnecessary copies.
2. Identify **copies of sensitive data** across API responses, DTOs, queues, caches, search indexes, audits/logs, traces, temp files, analytics, object storage, backups, and third-party systems.
3. Design exchanges using **projections, resource references, data-owner-controlled APIs, and narrow grants**, rather than copying entire entities or raw payloads across boundaries.
4. Distinguish **masking, redaction, pseudonymization, tokenization, encryption, hashing, and aggregation**, understanding the distinct risks each addresses.
5. Evaluate necessary costs of replication, backups, disaster recovery, and business retention rather than naively deleting every copy.
6. Design data lifecycles: classification, collection, use, release, storage, expiration, deletion, revocation, auditing, and incident response.
7. Test for cross-tenant leakage and excess data using **schema/contract tests, integration tests, real runtime permissions, and compromise drills**; write ADRs and pre-deployment checklists.

## 1. Opening Scenario: One Event, Six Copies

A SaaS platform managing customer records has three modules:

- **Documents** owns contracts, customer details, and document read rights.
- **Notifications** sends alerts when a document is signed.
- **Analytics** counts signed contracts per day.

To save API effort, Documents publishes the entire ORM entity onto the message broker:

```json
{
  "eventType": "contract.signed",
  "tenantId": "tenant-A",
  "contractId": "contract-91",
  "customerName": "Sample Customer",
  "customerEmail": "sample@example.invalid",
  "nationalIdentifier": "SENSITIVE_IDENTIFIER",
  "bankAccount": "SENSITIVE_ACCOUNT",
  "signedDocumentBody": "SENSITIVE_DOCUMENT_CONTENT",
  "storageAccessUrl": "SENSITIVE_BEARER_LINK",
  "signedAt": "2026-12-03T04:00:00Z"
}
```

The broker retains the event; Notifications moves failed payloads to a dead-letter queue (DLQ) on provider errors; Analytics stores raw JSON; tracing logs message bodies; an engineer downloads log files to investigate; a test environment copies production data to reproduce a bug.

A simple notification requirement generated multiple copies of fields that **Notifications and Analytics never genuinely needed**. When bank account details leak through the DLQ, dropping the field from future events is not enough: historical data may linger in broker retention, snapshots, analytics, backups, logs, and personal laptops.

**The secure design question** is not only "who can read the Documents table?" but also:

> **Where has sensitive data been replicated, who can read the copies, how long do they persist, and how do we verify revocation or deletion everywhere needed?**

Minimized sharing recommends **avoiding creating copies from the start** whenever the need can be met with less data or a controlled operation at the data-owning module.

## 2. Sensitive Copies and What "Avoid Copying" Means

**Copying data** means creating another representation or storage location containing enough information to read, reconstruct, search, infer, or reuse the original data. A copy need not be a byte-identical file.

| Form | Examples | What can be exposed |
| --- | --- | --- |
| **Verbatim copy** | Full JSON entity, PDF file, database dump | Entire sensitive content |
| **Selective copy** | DTO with email, name, phone number | The selected fields |
| **Derived copy** | Search index, thumbnail, OCR text, embedding | Retrievable or inferable content/metadata |
| **Operational record** | Request logs, trace spans, exceptions, DLQ | Payloads, URLs, IDs, or credentials in messages |
| **Temporary copy** | Export files, render folders, buffers, worker caches | Content lingering after job ends |
| **Recovery copy** | Snapshots, database replicas, cross-region backups | Data outliving primary records |
| **Third-party copy** | Email provider, CRM, analytics SaaS | Data leaving the original governance domain |
| **Privileged reference** | Signed URLs, bearer tokens, export grants | Holds no file bytes yet **unlocks fetching the file** |

**Not all copies are forbidden.** Replication supports availability, backups guard against data loss, and certain analytics require approved datasets. What must be justified are each copy's **necessity, scope, protections, lifecycle, and owner**.

### 2.1. Avoiding Copies Does Not Mean Cutting Every Byte at All Costs

Forwarding an entire contract from Documents to Notification Service just to fetch an email creates needless risk. Yet sending that same contract to an encrypted backup vault with separate access controls and tested restores may be an approved recovery requirement.

The goal is not an absolute "zero copies"; it is **every copy having a reason to exist and holding no broader access than needed**.

### 2.2. Logical Copies vs. Physical Replicas

A storage engine may replicate blocks or objects for durability. That can be a **physical replica under the same administrative access policy**, distinct from handing raw JSON to another service with an independent privilege set.

Even so, cross-region or cross-account replication still demands assessing **admin privileges, encryption keys, retention, deletion rules, and recovery**. Never ignore a copy merely because infrastructure created it automatically.

### 2.3. Derived Data Can Still Be Sensitive

An embedding does not store verbatim contract text yet can still reveal semantic traits or aid content reconstruction. A hash of an email or small-domain ID can be looked up or guessed. Replacing raw data with **hashes/embeddings/tokens** does not automatically make data public or anonymous.

## 3. Minimized Sharing in Secure Design

This principle complements other system security principles:

| Principle | Primary question | Relation to avoiding copies |
| --- | --- | --- |
| **Least privilege** | What may an actor/workload do? | Recipients hold no data access outside their task |
| **Least common mechanism** | Is there an overly broad shared mechanism or state? | Never pool all tenants' data into one broad-access store |
| **Encapsulation** | Can operations replace exposing internal state? | Data owner returns results/projections instead of emitting raw entities |
| **Complete mediation** | Is every data use checked at the access point? | References/job IDs still enforce AuthZ on dereference |
| **Compartmentalization** | What is impacted if one component is compromised? | Shrinks the dataset that component holds and can read |
| **Secure defaults** | Which fields are published by default? | Only allowlisted fields; never auto-serialize new fields |
| **Defense in depth** | When one layer fails, what still blocks leakage? | DTOs, IAM, tenant scope, encryption, audits, and lifecycles |
| **Fail securely** | When data owner/policy fails, is access opened temporarily? | Never fall back to raw/unauthenticated cached copies |

**Data minimization is an architectural decision**, not just renaming fields, tidying database schemas, or moving a file from machine A to machine B.

## 4. Drawing Data Flows to Spot Where Data Is Replicated

```mermaid
flowchart LR
    USER["User<br/>authenticated request"]
    DOC["Documents Service<br/>data owner + AuthZ"]
    DB[("Primary Database<br/>business records")]
    BUS["Event Broker<br/>minimal events"]
    NOTIFY["Notifications<br/>only delivery data"]
    ANALYTICS["Analytics<br/>purpose-bound dataset"]
    LOG[("Logs / Tracing<br/>minimal metadata")]
    BACKUP[("Backup / DR<br/>separate access and retention")]
    EXT["External Provider<br/>approved recipient"]

    USER -->|"Authorized request"| DOC
    DOC -->|"Scoped read/write"| DB
    DOC -->|"contract.signed: id + eventId"| BUS
    BUS -->|"Event without raw dossier"| NOTIFY
    BUS -->|"Event without excess PII"| ANALYTICS
    NOTIFY -->|"Get minimal details via grant"| DOC
    NOTIFY -->|"Required notification"| EXT
    DOC -. "Audit without payload" .-> LOG
    NOTIFY -. "Delivery outcome" .-> LOG
    DB -->|"Controlled backup"| BACKUP
```

In this diagram, **Documents remains the policy owner of the data**. Notifications may need the recipient's email, yet needs neither bank account numbers, contract text, nor unexpiring download links. Analytics may need only **daily counts of signed contracts**, not individual customer dossiers.

### 4.1. Listing Copies Along Each Edge

| Flow | Minimal information | Permission conditions | Expected lifetime |
| --- | --- | --- | --- |
| Browser → Documents | Resource ID + action + validated input | User, tenant, ACL, state | Request lifetime |
| Documents → Broker | Event ID, contract ID, event type/version | Producer ACL, data owner policy | Approved broker retention |
| Broker → Notifications | Event ID + job ID | Consumer identity, job grant | End of job and retry window |
| Notifications → Documents | Job ID and identity | Tenant/resource/purpose/expiry | Request lifetime |
| Notifications → Provider | Required recipient/template fields | Valid destination, business consent/policy | Per provider/contract policy |
| Documents → Analytics | Approved aggregates or projections | Dataset-specific role, purpose | Analytics retention |
| Documents → Audit | Actor, action, resource ID, decision/outcome | Audit write, separate retention | Audit policy |
| Primary DB → Backup | Copies required for recovery | Backup role, encryption, restore approval | Backup schedule/retention |

This is a **sample blueprint**, not a universal retention duration. Owners must set TTLs, privileges, and retention justifications based on real purposes, obligations, and data rules.

### 4.2. Draw Off-Happy-Path Flows Too

A diagram showing only API → database misses many copies created when:

- Validation errors cause a logger to print raw requests.
- The broker moves messages to a DLQ storing full payloads.
- A search index retains words deleted from the source.
- Export workers leave files in temp directories after crashing.
- Browsers or CDNs cache private responses.
- A BI engineer downloads CSVs to a laptop.
- CI uses production database dumps for integration tests.
- Backup snapshots and test restores are created without deletion schedules.

**Follow the data**, not merely module names.

## 5. Five Dimensions of Data Minimization

Evaluate any sharing flow across five dimensions:

1. **Fields / content:** Which exact attributes does the receiver need? Does it need full content or just status/counts?
2. **Record count:** Does it need all contracts, or only relevant document IDs / job IDs?
3. **Recipient count:** Which services, users, or providers genuinely need to receive it?
4. **Duration:** Is the copy still needed after the request, job, retry window, or session ends?
5. **Permissions and purpose:** Under which action, tenant, resource, and purpose may the recipient read, use, or forward it?

| Current design | Minimized sharing design | What still needs checking |
| --- | --- | --- |
| Emit full `CustomerEntity` | Return `CustomerSummary` by permission | Is the summary genuinely permitted for this recipient? |
| Send full PDF over queue | Send job ID, worker fetches via Data API | Job grant, broker ACL, file access |
| Copy production DB to test | Generate synthetic fixtures or processed datasets | Can the dataset still re-identify individuals? |
| All services share user cache | Separate caches by purpose/tenant with AuthZ checks | ACL changes and cache invalidation |
| Log request body | Log action type, outcome, correlation ID | Metadata can also be sensitive |
| Send whole contract to email provider | Send only recipient + template attributes | Provider retention, recipient policy |
| Send customer list to count volume | Aggregate at source, send counts where suitable | Very small groups can disclose info |

**Fewer fields, records, recipients, duration, and privileges generally shrink leakage surface**, yet remaining data still requires protection.

## 6. Data Classification: Knowing What to Restrict Copying

You cannot minimize effectively without knowing where sensitive data resides, including derived data.

### 6.1. Example Purpose-Based Classification

| Data | Why sensitive | Who might need it | What to avoid copying |
| --- | --- | --- | --- |
| Display name | May be personal data | UI/Notifications | Avoid broadcasting to all analytics topics |
| Email | Personally identifying / contactable | Email gateway for exact job | Never put in metric labels |
| National / tax ID | Contextually high-sensitivity identifier | Authorized verification workflows | Never dump into search or debug logs |
| Contract body | Trade secrets or personal data | Authorized Documents/Export | Never put raw into notification events |
| Bank account | Abuse and privacy risk | Authorized payment workflows | Never copy into marketing analytics |
| API token / private key | Grants action capability | Only the component that must use it | Never put in queues, logs, DTOs, or clients |
| Contract ID | Can link records | Broker/worker | Never treat public IDs as proof of authority |
| OCR text / embeddings | Contains or infers document content | Controlled search | Never treat as harmless merely because transformed |
| Export URL | Bearer capability to fetch files | Exact user/recipient | Never log or send to multiple recipients |

A non-secret field can still be **contextually sensitive**. Customer name combined with timestamp and contract value can disclose a transaction; some metadata must be governed just like primary content.

### 6.2. Derived Data Still Has Owners and Retention

Thumbnails, OCR text, index tokens, embeddings, ML features, granular aggregate tables, and audit records can preserve information inferred from primary records.

Never mark "source deleted" while readable or reconstructible copies remain in derived systems. Maintain **data lineage** connecting sources to derived destinations, with explicit retention/deletion policies per type.

## 7. Use-Case Contracts Instead of Serializing Whole Entities

### 7.1. Anti-Pattern: Emitting an Oversized Object

```ts
type ContractRow = {
  id: string;
  tenantId: string;
  status: "draft" | "signed";
  signedAt: Date | null;
  title: string;
  recipientEmail: string;
  privateBody: string;
  bankAccount: string;
  storageObjectKey: string;
  accessToken: string | null;
};

// UNSAFE: pushes all internal fields across the boundary.
async function publishContractSigned(contractId: string) {
  const row = await contractRepository.findById(contractId);
  await broker.publish("contract.signed", {
    eventType: "contract.signed",
    ...row
  });
}
```

Any new `secret` column added to the table later **automatically appears in the event** even though Notification Service never asked for it. Coupling internal schemas to external data contracts turns schema growth into a security flaw.

### 7.2. Projection / DTO Allowlists

```ts
type ContractSignedEventV1 = {
  eventType: "contract.signed.v1";
  eventId: string;
  contractId: string;
  occurredAt: string;
};

function toContractSignedEvent(
  row: ContractRow,
  eventId: string
): ContractSignedEventV1 {
  if (row.status !== "signed" || !row.signedAt) {
    throw new Error("Invalid contract state");
  }
  return {
    eventType: "contract.signed.v1",
    eventId,
    contractId: row.id,
    occurredAt: row.signedAt.toISOString()
  };
}

// Example event mapping only; excludes publish permission checks
// and transactional outbox for state + event.
```

**Deliberately avoid `...row`.** The event carries only what consumers need to look up the right workflow.

Note: IDs in events can still reveal resource existence. If tenant/routing IDs are required, add them under reviewed contracts; you do not have to hide every field at all costs, but you must know **who receives and uses it**.

### 7.3. Consumers Must Not Read Out-of-Scope Data Using IDs

A minimal event does nothing if Notifications holds a DB admin password and queries arbitrarily by `contractId`. When a consumer needs an email, it should call a Documents-owned API with **workload identity, action, job/tenant scope, and audit**.

```ts
type AuthorizedNotificationJob = {
  jobId: string;
  contractId: string;
  tenantId: string;
};

type NotificationDetails = {
  recipientEmail: string;
  templateId: "contract-signed";
  displayTitle: string;
};

async function getNotificationDetails(
  caller: VerifiedWorkloadIdentity,
  verifiedJob: AuthorizedNotificationJob
): Promise<NotificationDetails> {
  // Policy service proves the job is currently permitted for this caller.
  await notificationPolicy.requireActiveJob(caller, verifiedJob);

  const row = await documentRepository.findInTenant(
    verifiedJob.tenantId,
    verifiedJob.contractId
  );
  if (!row || row.status !== "signed") {
    throw new NotFoundOrForbiddenError();
  }
  return {
    recipientEmail: row.recipientEmail,
    templateId: "contract-signed",
    displayTitle: row.title
  };
}
```

This is **structural pseudocode**: in practice, the repository can return a narrow view containing only needed fields instead of the full `ContractRow`. More importantly, the TypeScript type `AuthorizedNotificationJob` **does not prove the job is authorized** if callers forge instances; verify origin and scope at an authoritative service.

### 7.4. Minimal Output Data Does Not Replace Authorization

A three-field DTO can still leak tenant B's email if the API trusts an unverified `tenantId` in the request. Minimized sharing must pair with:

- Principal/workload authentication.
- Checking action, tenant, resource, grant, state, and expiry.
- Scoped repositories and matching DB/IAM policies.
- Audits recording actor/job/executor and outcome where required.
- No bypasses via raw repositories, caches, or object storage.

## 8. Querying Minimal Data Directly at the Source

When an API needs only title and status, avoid loading binary blobs or sensitive columns only to discard them in the controller.

```sql
SELECT contract_id, title, status
FROM contracts
WHERE tenant_id = :verified_tenant_id
  AND contract_id = :requested_contract_id
LIMIT 1;
```

This query reduces data passing through the DB client, application memory, and accidental object loggers. It **does not verify user permissions on the contract by itself**; if ACLs share per user, enforce the resource policy via query predicates, views, or service-layer policies at the access point.

### 8.1. Projections Reduce Data in Memory, Not Just Bandwidth

A `GET /contracts/{id}/summary` endpoint should select only summary columns rather than running `SELECT *` and stripping sensitive fields afterward. This lowers:

- Risk of logging full rows during exceptions.
- Sensitive data residing in process heaps and snapshots.
- Serialization and network overhead.
- Risk of consumers spreading objects and emitting extra fields.
- Data reachable by a bug inside summary-handling logic.

### 8.2. Yet Projections Are Not Sandboxes

If a process holds a DB credential able to `SELECT` every table, an RCE can run arbitrary queries. To reduce blast radius against code execution, enforce restricted DB roles, Data APIs, RLS (where suitable), or data partitioning.

Verify every boundary **using real runtime privileges**, not just a TypeScript interface.

### 8.3. Aggregating Directly in the DB When Appropriate

When Analytics only needs signed contract counts per day, avoid streaming individual rows through pipelines:

```sql
SELECT CAST(signed_at AS DATE) AS signed_day,
       COUNT(*) AS signed_contracts
FROM contracts
WHERE tenant_id = :verified_tenant_id
  AND status = 'signed'
  AND signed_at >= :start_time
  AND signed_at < :end_time
GROUP BY CAST(signed_at AS DATE);
```

Evaluate small-group thresholds, differencing queries, and result combinations that can reveal personal facts. **Aggregation does not guarantee absolute anonymity**; a count of 1 in a rare bucket can still be sensitive.

## 9. Message Queues, Event Streams, and CDC: Copies Can Persist Long-Term

Asynchronous systems duplicate messages across multiple places: broker partitions, consumer offsets/retries, dead-letter queues, replay, snapshots, and downstream pipelines. Putting sensitive data into streams makes it hard to control or delete on time.

### 9.1. Notification Events vs. Data Replication Events

| Event type | Typical content | Trade-off |
| --- | --- | --- |
| **Notification event** | `eventId`, `contractId`, `signedAt` | Minimal data; consumer must call API when needed |
| **Projected domain event** | Fields needed by an approved consumer group | Avoids extra calls but puts more data through broker |
| **Full entity event** | Entire row/document on every change | Easily creates sensitive copies in every consumer |
| **Change Data Capture (CDC)** | Before/after rows or column changes from DB log | Useful for sync, yet permissions and retention widen significantly |
| **Governed replication stream** | Data scoped for recovery/sync | May require full fidelity; must be protected like source |

`Notification event` is not always superior to `projection`. In high-latency or offline-capable systems, a use-case-bounded projection may fit better. **What to avoid** is treating a full entity event as a "universal contract" just to convenience unspecified consumers.

### 9.2. Sending Only References Does Not Eliminate Risk

An event `{ contractId: "contract-91" }` holds no sensitive body. Yet if the consumer holds DB admin credentials and can read any `contractId`, data boundaries remain unenforced.

Better pattern:

1. Producer verifies state and publish rights.
2. Broker restricts publish/subscribe per topic, environment, and workload.
3. Consumer authenticates with its own identity and requests data from the **owner API** per purpose/tenant/job.
4. Owner API checks resource/action **at dereference time**, never trusting self-asserted IDs or headers from the consumer.
5. Consumer keeps transient data only as long as required.
6. Events and error payloads never copy excess info into DLQs/traces.

### 9.3. Designing Events by Version and Policy

```json
{
  "eventType": "contract.signed.v1",
  "eventId": "evt-2141",
  "contractId": "contract-91",
  "occurredAt": "2026-12-03T04:00:00Z"
}
```

At processing time, Notifications can call:

```text
POST /internal/notifications/resolve-job
Authenticated workload: notifications-prod
Body: { "eventId": "evt-2141", "jobId": "job-477" }

Response: { "recipientEmail": "...", "templateId": "...", "title": "..." }
```

This is an **illustrative interface** and does not specify full job verification. In a real system, the receiving service must load scope from a trusted source, verify `jobId`/`eventId`, lifetime, audience, and tenant. Passing only IDs does not stop a sender from tampering with IDs.

### 9.4. Retention, Replay, and DLQs

- Keep broker retention bounded to operational need; never keep indefinitely just for debugging.
- The DLQ is **another datastore** needing its own ACLs, encryption, TTL, and deletion workflow.
- Replaying PII-bearing events months later can create **new copies** in newly deployed consumers.
- Retries must not dump full requests/responses or secrets into stack traces.
- Consumers can use `eventId` and durable idempotency state to prevent duplicate side effects.
- If historical payloads must be retained for reconciliation, classify and govern that store according to sensitivity.

### 9.5. CDC Needs Table- and Column-Level Policies

A CDC connector running with broad read credentials can turn a schema migration into unintended data exfiltration. If using CDC:

1. Inventory allowed tables/columns, excluding unneeded fields where possible.
2. Bound consumers, topics, schema registries, and storage sinks.
3. Control **before-images**, tombstones, delete events, and log retention.
4. Monitor when tables add sensitive columns; route schema changes through security review.
5. Govern synced sink data and downstream copies, not only the source DB.

CDC fits certain architectures; minimized sharing requires **transparency of scope and lifecycle**, not banning CDC.

## 10. Caches, Search Indexes, CDNs, and Copies Made "For Speed"

Caches and indexes cut latency yet easily turn into access paths **decoupled from the authoritative permission system**.

### 10.1. Cache Keys Are Not AuthZ

```ts
// Risk: tenant/user A's response may be served to B.
const unsafeKey = "contract:" + contractId;

// Reduces tenant mix-ups only if data does not vary per user:
const tenantScopedKey =
  "tenant:" + verifiedPrincipal.tenantId +
  ":contract:" + contractId;
```

If two users in the same tenant hold different ACLs, adding only tenant to the key **is insufficient**. Strategies include:

- Cache raw data inside an access-controlled backend and **recheck AuthZ before returning**.
- Cache outputs by actor/policy version where needed, accepting memory trade-offs.
- Invalidate on ACL/membership changes; bound acceptable staleness.
- Never cache responses containing bearer URLs/credentials in shared caches.
- Set `Cache-Control` and CDN configs per data sensitivity and access rules; test actual caching behavior.

### 10.2. Search and Snippets Are Data-Emission Channels

A search index can store titles, snippets, emails, addresses, tags, and per-document metadata. If the main API blocks unauthorized reads yet the search endpoint returns previews from another tenant, **minimized sharing fails**.

Design requirements:

- Index only fields genuinely required for search.
- Apply security trimming by document/tenant/actor at query output or through supported secure index mechanisms.
- Never assume "non-body metadata" is public by default.
- Define deletion/reindexing policy when documents are deleted or permissions revoked.
- Review autocomplete, facets, total counts, spelling suggestions, and search query logs.

### 10.3. OCR, Thumbnails, and Embeddings Are Still Copies

OCR reconstructs text; thumbnails can hold identifying details; embeddings can preserve semantic features. Whenever sources are sensitive, classify and govern these artifacts accordingly.

Never conclude "it's just a vector" so it can go into a shared model or store. Assess inference risk, usage purpose, provider permissions, and retention.

### 10.4. CDNs and Signed URLs

A signed link valid for one hour is a **bearer capability** despite containing no file bytes. If leaked into uncontrolled emails/logs/chats, anyone with the link can download within TTL and scope.

When issuing links:

1. Authenticate user/job authorization to download **that exact object**.
2. Bound action and keep expiration short for the use case.
3. Never distribute links to out-of-scope people/consumers.
4. Inspect cache behavior, referrer leaks, redirects, and URL logging.
5. Where immediate revocation is required, use an authorizing download gateway or provider-supported invalidation.

**You cannot revoke files already downloaded** merely by expiring a signed URL. Avoiding copies must happen **before releasing files**.

## 11. Logging and Observability: Do Not Turn Monitoring into a Data Store

Logs, traces, and metrics are essential for diagnostics, yet often grant read access to **more people or external vendors** than the primary datastore.

### 11.1. Anti-Pattern

```ts
// AVOID: request/response may carry sensitive data.
logger.info("Incoming request", request);
logger.debug("Fetched contract", contractEntity);
logger.error("Notification failed", {
  job,
  providerResponse,
  rawPayload: originalMessage
});
```

Error paths frequently emit far more data than happy paths. An HTTP library may attach `Authorization` headers, request bodies, or tokenized URLs onto exception objects; logging raw objects leaks credentials even when application code never asked to log them.

### 11.2. Allowlist-Based Logged Events

```ts
type ContractAudit = {
  eventId: string;
  action: "contract.signed" | "contract.exported";
  actorId: string;
  tenantId: string;
  resourceId: string;
  decision: "ALLOW" | "DENY";
  outcome: "SUCCEEDED" | "FAILED";
  requestId: string;
};

function writeContractAudit(event: ContractAudit): void {
  securityAudit.record({
    eventId: event.eventId,
    action: event.action,
    actorId: event.actorId,
    tenantId: event.tenantId,
    resourceId: event.resourceId,
    decision: event.decision,
    outcome: event.outcome,
    requestId: event.requestId
  });
}
```

Even actor/resource IDs can be **sensitive metadata** in some domains. Audits need enough detail for investigations while governing read rights, retention, and destinations. Having an allowlist schema does not replace verifying actor IDs and decisions at authoritative components.

### 11.3. Separating Operational Logs from Business Data

| Stream | Should contain | Should avoid |
| --- | --- | --- |
| **Access logs** | Request ID, route template, status, latency | Full query strings with tokens, raw bodies |
| **Security audit** | Verified principal, action/resource, decision/outcome | Raw credentials, verbatim dossiers |
| **Traces** | Spans, service, duration, error category, correlation | Attaching full documents/PII as span attributes |
| **Metrics** | Counts/latencies with low-sensitivity labels | Emails, customer names, or secrets as labels |
| **Error reports** | Scrubbed stack traces, error type, module/version | Local variables holding credentials and request bodies |
| **DLQ monitoring** | Message counts, reason codes, event IDs | Exposing full payloads to all operators |

**Downstream redaction** is supplemental defense only: once secrets/PII reach an external log platform, masking values in the dashboard does not prove copies are gone.

### 11.4. Auditing APM / Telemetry SDKs

An SDK can auto-capture URLs, headers, cookies, exceptions, session recordings, or form inputs. Inspect configs and actual telemetry emitted **from processes and browsers**. Auto-capture features must be restricted to purpose and data permissions, never left wide open by default.

## 12. Workers, Temp Files, and Exports: Copies That Outlive Jobs

An export flow inherently creates an output document, yet that does not give the worker license to retain copies indefinitely or copy the entire datastore.

### 12.1. Scoped Data Export Flow

```mermaid
sequenceDiagram
    participant U as User
    participant D as Documents API
    participant J as Job Service
    participant W as Export Worker
    participant S as Scoped Data API
    participant O as Object Storage

    U->>D: Request export(documentId)
    D->>D: AuthN + AuthZ on document
    D->>J: Create job with tenant/resource/TTL
    J-->>W: Event with minimal jobId
    W->>J: Claim job with workload identity
    J-->>W: Narrow grant and output key
    W->>S: Read exact document per grant
    S-->>W: Minimal data for export
    W->>O: Write exact granted object/prefix
    W->>J: Complete or report idempotent error
    D-->>U: Expiring download link after permission check
```

The worker may need plaintext document bytes in memory to render. That is a transient business copy requiring **job isolation, resource quotas, filesystem controls, network egress limits, lifetime bounds, and cleanup**.

### 12.2. Commonly Forgotten Temp Locations

- `/tmp` or worker workspaces surviving past jobs after process crashes.
- Exported files left in object storage after users download them.
- Image/PDF parsers writing intermediate files, thumbnails, OCR text, or dumps.
- Retries producing duplicate objects when output keys are non-idempotent.
- CI jobs archiving exported files as test artifacts.
- Temp volume backup jobs capturing decrypted data.
- Core dumps, heap snapshots, or crash reports holding plaintext.

Never claim "calling filesystem delete" guarantees every byte on SSDs/snapshots is physically destroyed. Evaluate **storage lifecycle, encryption, access controls, and erasure/crypto-erasure policies where applicable**.

### 12.3. Per-Job Temp File Handling

Recommended practices:

1. Create dedicated server-named job workspaces, never derived directly from client input.
2. Mount paths with minimal permissions, preventing sidecars/other processes from reading.
3. Bound size, execution time, file counts, and allowable parser binaries.
4. Never mix shared DB/admin secrets or signing keys into workers handling untrusted input.
5. Write outputs using Job Service–assigned object IDs/prefixes; never trust self-asserted `outputPath`.
6. Clean up on completion/failure and run a **periodic janitor** for post-crash orphans.
7. Set storage retention/deletion rules for outputs and download rights per business policy.
8. Audit job/outcomes using minimal metadata; never push files into logs or DLQs.

### 12.4. Fail Securely When Export Services Fail

If Data API is unavailable, the worker must never fall back to a DB admin password to read data. If a policy/grant expires, never continue merely because a stale cache exists unless the architecture explicitly approves **long-running grant rules**.

Failed jobs may keep retry state without retaining indefinite plaintext. Separate **job metadata/retry state** from **sensitive payloads** so tracking creates no extra copies.

## 13. Third-Party Sharing: Data Leaving Your Governance Domain

Sending data to email providers, analytics SaaS, OCR services, AI inference, CRMs, or ticketing tools creates **new trust boundaries**. Data may live inside vendor logs, queues, backups, or support tools.

### 13.1. Send Only Needed Data to Each Service

Suppose an email provider needs only recipient and template parameters:

```json
{
  "template": "contract-signed",
  "recipient": "recipient@example.invalid",
  "variables": {
    "displayTitle": "Signed contract"
  }
}
```

Never send raw contract contents, bank identifiers, or raw access tokens just to render a notice. If users must read the document, send **a link to the AuthN/AuthZ-enforcing app** instead of attaching the contract; ensure links avoid uncontrolled bearer capabilities and fit user workflows.

### 13.2. Questions Before Adding a Provider

| Question | Why it matters |
| --- | --- |
| Which fields does the provider need and why? | Prevents excess data and secondary usage |
| Can raw documents be replaced with metadata/projections? | Shrinks leakage if provider is compromised |
| Which destination/region receives the data? | Clarifies storage location and processing paths |
| Who at the provider has access? | Evaluates admin and support boundaries |
| How long does the provider keep payloads, logs, and backups? | Guides retention and deletion planning |
| Are subprocessors/forwarding controlled? | Surfaces onward sharing |
| Are deletion APIs and proof of deletion supported? | Supports lifecycle and incident handling |
| Is data used to train/improve services? | Identifies out-of-scope secondary purposes |
| Are rate limits, retries, audits, and isolated recipient access enforced? | Prevents repeated copying or misdelivery |
| At contract termination, how are data export/deletion handled? | Avoids orphaned copies outside owner |

Legal/contractual obligations vary by organization, industry, and jurisdiction; this lesson focuses on **technical controls and design duties**, never substituting a "compliant provider" badge for verifying real permissions and data.

### 13.3. Never Allow Arbitrary Outbound Destinations

A `sendToUrl(url, fullDocument)` API letting consumers pick URLs enables exfiltration and SSRF. Egress gateways should verify:

- Destinations/hosts and redirects against allowlists/purpose, never trusting arbitrary URLs.
- Use-case payload schemas, stripping unneeded fields.
- Caller identity, tenant, resource, and actor/job grants.
- Quotas, retry budgets, audits, and error handling that avoids logging full bodies.

**HTTPS** protects data in transit to an endpoint, yet never proves that endpoint **is authorized to receive the data**.

## 14. Analytics, BI, and Machine Learning: Copies for New Purposes

Analytics may need historical data and statistical patterns, yet dumping an entire production database into a data lake typically widens access to many teams and tools outside the original transaction flow.

### 14.1. Pick the Smallest Data Granularity That Answers the Question

For example, "count contracts signed per day" has options:

1. Return an aggregated count from Documents Data API.
2. Maintain materialized daily/tenant aggregates if query speed matters.
3. Expose a narrow view with `tenantId, signedDate, status` and aggregate at the sink.
4. Copy full PII-laden contract entities into the warehouse.

Option 4 is usually unwarranted for a simple count. When a use case genuinely needs granular data, **record the purpose, authorized viewers, fields, retention, and query permissions**.

### 14.2. Pseudonymization and Re-Identification

Replacing emails with pseudonymous IDs reduces direct visibility in a dataset, yet data can still be linked or re-identified via mapping tables, public datasets, or rare attributes.

Example:

```text
Source:   customerEmail + contractValue + signedDate + region
Dataset:  customerToken + contractValue + signedDate + region
```

If `customerToken` stays stable across datasets, tables can be joined to build detailed profiles. Anyone accessing the mapping table **can still re-identify**. Separate permissions, purposes, TTLs, and assess inference.

### 14.3. Feature Stores, Embeddings, and Prompts/Context

ML/AI systems generate features, embeddings, cached prompts, logs, and evaluation samples. Inventory these artifacts like search indexes or analytics:

- Send only minimal data for approved tasks.
- Never put contracts/PII into debug prompts, training sets, or eval logs by default.
- Identify where providers/models/runtimes store inputs/outputs and their retention.
- Enforce permissions on feature stores, vector searches, and attachments.
- When source data is deleted, define impact and cleanup procedures for derived artifacts.

Never assume embeddings or model outputs **are inherently anonymous**, nor claim you can "unlearn" all influence of training data merely by deleting a source record.

### 14.4. Test Data Should Come from Separate Sources

Avoid full production dumps in dev/test without exceptional approval. Prefer:

- Synthetic fixtures generated from schemas without real customer data.
- Small processed datasets assessed for re-identification risk where realism is needed.
- Mock providers, contract tests, and deterministic test cases.
- Test environments with separate IAM, network, retention, and access controls.

"Replacing names and emails" while keeping national IDs, addresses, transactions, or contract text can remain sensitive. **De-identification must evaluate the whole dataset**, not just a couple of columns.

## 15. Backups, Replication, and Disaster Recovery: Copies That Must Be Protected

Minimized sharing **does not mean stopping backups** or discarding high availability. Properly managed copies support recovery from ransomware, user errors, or regional outages. The flaw lies in creating copies **without owners, retention, access controls, or deletion plans**.

### 15.1. Distinguishing Copy Types

| Type | Purpose | What must be controlled |
| --- | --- | --- |
| Read replica | Read performance / scalability | Roles, network, query scope, sync, tenant protection |
| Synchronous/asynchronous replica | Availability / fast failover | Replica credentials, storage regions, failover ops |
| Point-in-time backup | Data state recovery | Encryption, restore rights, retention, snapshot policies |
| Immutable/offline backup | Resist malicious deletion | Separate privileges, retention, restore tests, timely expiry |
| Test restore | Verify recovery | Sandbox environments and post-test cleanup |
| Data warehouse snapshot | Historical analysis | Different business purpose from backup; separate policy |
| Local engineer dump | Temporary debugging | Easily uncontrolled; not an official backup strategy |

A read replica where an analytics account holds `SELECT *` on every table **lacks narrow data boundaries** simply by being called a "replica." Conversely, an encrypted backup restorable only via controlled approval is a copy with **distinct purpose and privileges**.

### 15.2. Backup / DR Control Matrix

1. **Scope:** Which tenants, tables/columns/secrets are in the backup? Can ultra-sensitive data be separated?
2. **Encryption:** Data protected at rest/in transit per architecture; who controls keys and decryption/restore rights?
3. **Access separation:** App runtimes rarely need rights to list, download, or delete backups.
4. **Retention:** How long retained, under which policy, legal hold, or recovery window?
5. **Restore:** Who approves, into which environment are data restored, and are identity/network boundaries preserved?
6. **Audit:** Are creation, read, export, restore, retention edits, and deletions logged?
7. **Geography/provider:** Which region/account/provider hosts the copy, and who operates it?
8. **End of life:** When retention expires, is lifecycle deletion verified?

### 15.3. Primary DB Deletion Does Not Immediately Purge Backups

A record deleted at 10:00 may persist inside an earlier snapshot until that snapshot's retention expires. This is not necessarily a flaw if backup policy allows it and backup data **is not casually queried or reused**.

Designs should state honestly:

- Where near-real-time deletion works vs. where deletion occurs only on retention expiry.
- How deleted records are handled when **restoring** older backups: re-apply deletions/tombstones per policy before serving restored systems.
- Privilege separation so backups never act as a shadow profile-reading store bypassing app policy.
- Impacts of immutable backups / legal holds and applicable retention obligations.

Never promise "instant deletion across all copies" when platform capabilities and policies cannot deliver it.

### 15.4. Encryption Does Not Replace Data Minimization

Backup encryption blocks unauthorized storage reads, yet anyone holding restore/decrypt permissions still sees plaintext. If developers can download both backup files and keys, security cannot rely on "the backup is encrypted."

Encryption, access control, auditing, retention, and backup scoping **reinforce one another**.

## 16. Data Lifecycle: Collect → Use → Share → Expire → Delete

Minimized sharing requires a **lifecycle**; it cannot stop at DTO design.

```mermaid
flowchart TD
    IN["Collect & classify<br/>data owner + purpose"]
    STORE["Store in primary source<br/>tenant/resource policy"]
    USE["Authorized use<br/>AuthZ at access point"]
    DERIVE["Create derived copies<br/>approved + lineage"]
    RETAIN["Bounded retention<br/>state and TTL"]
    DELETE["Delete / expire / revoke<br/>per copy category"]
    VERIFY["Reconcile & audit<br/>verify linked systems"]

    IN --> STORE
    STORE --> USE
    USE --> DERIVE
    STORE --> RETAIN
    DERIVE --> RETAIN
    RETAIN --> DELETE
    DELETE --> VERIFY
```

### 16.1. Data Lineage: Knowing Where Copies Landed

One source record can fan out across:

```text
contract-91
  ├─ Contract Database (canonical source)
  ├─ Search Index (OCR + snippet)
  ├─ Notification Event / DLQ
  ├─ PDF Export Object
  ├─ Analytics Dataset
  ├─ Provider Notification Request
  ├─ Backup Snapshot
  └─ Observability / Debug Artifact
```

**Data lineage** need not track every copied byte individually. Yet the system needs enough metadata to know **copy categories, owners, sources, sinks, retention/deletion rules, access paths, and disposal evidence**.

Example governance map:

| Copy category | Owner | Access policy | Retention trigger | Action when source deleted |
| --- | --- | --- | --- | --- |
| Document record | Documents | Tenant/resource ACL | Business completion / data policy | Delete or retain per approved condition |
| Search index | Search owner | Security trimming | Document change/delete | Verified removal/reindex |
| Notification payload | Notifications | Job-scoped | Job complete + retry window | Expire/remove per policy |
| Export object | Export Service | Job/recipient-scoped | TTL or end of need | Object lifecycle/delete |
| Analytics projection | Analytics owner | Dataset-specific | Dataset retention | Purge/recompute as needed |
| Audit event | Security audit owner | Restricted audit role | Audit retention | Follow audit policy / hold rules |
| Backup | Platform/DR owner | Restore-only role | Backup schedule/retention | Never falsely promise instant deletion |
| Provider copy | Integration owner | Provider agreement/controls | Provider retention | Send deletion request & reconcile where supported |

### 16.2. Deletion Events Also Require Design

When documents are deleted or access changes, emit **minimal status events** to sinks requiring updates. Consumers must process tombstones/deletes idempotently.

```json
{
  "eventType": "contract.deleted.v1",
  "eventId": "evt-991",
  "contractId": "contract-91",
  "occurredAt": "2026-12-03T05:00:00Z"
}
```

The event carries no raw dossier. Still, it needs broker ACLs, trusted origins, and ordering/version contracts. A delete event arriving before create/update due to out-of-order processing can cause copies to reappear.

### 16.3. Preventing "Data Resurrection"

Ways deleted data reappears:

- A consumer reprocesses an old create/update message.
- A cache repopulates from a stale snapshot.
- A DB backup restore skips re-applying deletion records.
- An indexer resyncs from a data lake holding old copies.
- A job enqueued before deletion still exports files after document revocation.

Depending on architecture, use:

- Authoritative tombstones/versions or deletion registries.
- Event ordering / monotonic versions and idempotency logic.
- Resource state checks at data release time.
- Post-restore / post-replay reconciliation.
- Downstream deletion plans with **resurrection tests**.

Never assume adding timestamps to events guarantees global ordering across distributed systems. Establish explicit consistency mechanisms.

### 16.4. Deletion vs. Revocation

**Deletion** removes records or copies per policy. **Revocation** makes a credential/link/grant unacceptable to the system going forward.

Revoking a signed URL does not delete the PDF in storage; deleting storage objects does not recall emails already sent; revoking tokens does not wipe files downloaded to external devices. Combine these controls according to the actual data footprint.

## 17. Masking, Hashing, Tokenization, and Pseudonymization

Data transformation techniques are **supporting controls**, not proof that all copies are safe.

| Technique | Mechanism | Helps with | Key limitations |
| --- | --- | --- | --- |
| **Redaction** | Remove or replace sensitive fields in output | Reduces disclosed data | Other copies may still hold originals |
| **Masking** | Show partial values like last 4 characters | Reduces direct exposure in UI/logs | Insufficient if visible part still identifies |
| **Hashing** | One-way function under cryptographic assumptions | Matching without plaintext in some cases | Small/guessable domains vulnerable to brute force/lookup |
| **Salted password hash** | Password-hashing with salt and tuned work factor | Storing password verifiers instead of plaintext | Never use for encryption or recovering original values |
| **Pseudonymization** | Replace identifiers with pseudonyms | Reduces direct identity exposure | Re-identifiable via mapping/context |
| **Tokenization** | Replace values with tokens and secure mapping | Separates consumers from raw values | Token vault and detokenize rights are sensitive boundaries |
| **Encryption** | Encrypt data for key holders | Protects confidentiality at rest/in transit | Actors with decrypt access still see plaintext |
| **Aggregation** | Group counts/sums | Avoids sending record-level data | Small groups and combined queries can still leak |
| **Anonymization** | Processing so subjects are no longer identifiable under risk criteria | Can reduce personal-data exposure | Very hard to guarantee; requires thorough assessment |

### 17.1. Directly Hashing Emails Does Not Anonymize Them

Emails can be dictionary-hashed and matched against a dataset if using a fixed fast hash. Even salted hashes can permit linkage or inference depending on usage.

If the goal is counting users or deduplicating, pick a threat-model-appropriate design: source-side aggregation, access-controlled token mappings, scoped pseudonymous IDs, or other techniques. **Never declare data anonymous simply because strings look unreadable.**

### 17.2. Tokenization Must Enforce Detokenization Permissions

Suppose Payment Service stores a payment account and returns a reference token to other modules. If any service can successfully call `detokenize(token)`, the token becomes an open path to the raw data.

The token service must check:

- Caller/workload identity, tenant, purpose, and action.
- Which resource/record the token belongs to and whether it is valid.
- Who can create/detokenize, quotas, and audits.
- Token lifetime/revocation per business logic.
- Vault/mapping access and preventing plaintext logging.

Never use guessable tokens or raw database IDs as **proof of authorization**.

### 17.3. Encryption at Rest and Envelope Encryption

Storage encryption matters, yet cannot fix an API returning plaintext to the wrong user. A service authorized to decrypt every tenant still creates a large blast radius under RCE.

With envelope encryption, Data Encryption Keys may be decrypted inside authorized processes; that process still holds raw keys/plaintext and must be bounded. Good design combines key scopes, IAM, KMS policies, data APIs, and dataset retention.

### 17.4. Using Aggregates at Proper Granularity

`COUNT(*)` can suffice for summary dashboards. Yet if a group contains only one person, or repeated filtering can isolate one record, disclosure risk remains.

Controls include minimum group sizes, blocking overly granular queries, rate limiting, purpose checks, or privacy-enhancing techniques. Protection levels must be **evaluated against requirements and threat models**, never assuming every simple aggregate preserves privacy.

## 18. Permissions and Identity: Copying Less Does Not Mean Correct Authorization

A minimal DTO holding only an email is still a leak if **the recipient is not authorized to see that email**.

### 18.1. At Every Data Receipt and Usage Point

1. **Authenticate origin** and actor/workload identity.
2. **Authorize** by action, tenant, resource, state, and purpose.
3. **Minimize data** to fields/records needed for the use case.
4. **Verify destination** and recipient rights when releasing data.
5. **Bound duration** of access/copies and TTLs.
6. **Audit under control**, without logging raw data.
7. **Fail securely** if policies/destinations are unavailable.

### 18.2. Never Take Tenant from a Client-Asserted Field

`GET /contracts/contract-91?tenantId=tenant-B` may be syntactically valid yet unauthorized. Tenant scope must come from verified principals/grants and be enforced at the **data-access point**.

Similarly, a worker's identity token proves only who the worker is. That token does not prove the job-initiating user had rights to read the contract. Enforce job authorization and resource-level grants.

### 18.3. Shared Credentials Create Bypass Paths

Notifications might consume minimal events while still holding Documents' DB admin password. Under RCE, it can bypass public APIs and read everything. Minimized sharing must pair with:

- Dedicated service accounts and DB roles with least privilege.
- Task-specific IAM/KMS, broker ACLs, and network limits.
- Data APIs or storage-layer policies enforced independently.
- Separating control planes from runtimes so consumers cannot self-grant access.

**Code boundaries and runtime privilege boundaries are distinct.**

## 19. Failing Securely When Sources or Policies Are Unavailable

| Failure | Safe behavior | Leaky error path |
| --- | --- | --- |
| Documents API timeout | Bounded retry or error, preserve job metadata | Send whole document from backup/debug cache |
| AuthZ / Job Service unresponsive | Release no new data lacking proof | Worker trusts `tenantId` in message |
| Stale search index | Never return snippets beyond current permissions | Return global results because index lagged |
| Provider delivery failure | Retry with minimal/idempotent payload | Dump raw PII-laden request to logs/DLQ |
| Worker crash | Clean up/reclaim temp files and mark job clearly | Plaintext files sit indefinitely on shared volume |
| Backup restore | Re-apply policies/deletions and verify environment | Deleted records reappear in production |
| Data masking failure | Emit no sensitive output if masking is mandatory | Fall back to returning raw entity |
| Exposed secret/token | Revoke/rotate at verifier, investigate copies | Remove value only from UI |
| Storage lifecycle failure | Alert, restrict permissions, clean residue | Assume expired TTL guarantees physical deletion |
| Analytics pipeline error | Halt or quarantine dataset per policy | Copy full production snapshot to personal laptop to debug |

**Availability is no excuse to drop data limits.** Public operations independent of sensitive boundaries may continue, yet fallbacks must never open broader access than the normal path.

### 19.1. Copies May Have Different Consistency Than Sources

Revoking a permission in the primary DB may not update CDNs, search indexes, read replicas, or caches instantly. Designs must declare **acceptable lag** and recheck AuthZ at data-release points where required.

Never treat "previously permitted" as permanent authority. Certain use cases issue point-in-time snapshots under legal/business agreements; those require explicit **snapshot-issuance authority**, not implicit inheritance from transient read access.

## 20. Checklist for Every Copy Decision

Before a module, team, or provider creates a copy, answer:

| Check area | Question |
| --- | --- |
| **Purpose** | Which use case does the copy serve? Can the goal be met without copying? |
| **Fields/rows** | Can fields, row count, or precision be reduced, or can aggregates be used? |
| **Owner** | Who governs source data, and who owns the copy? |
| **Recipient** | Who is truly authorized to receive it? Is onward sharing allowed? |
| **Boundary** | Which processes, networks, tenants, providers, regions, and accounts does data cross? |
| **Storage** | Where are raw, derived, cached, retry, and backup copies kept? |
| **Access** | Are actual IAM/DB/Network/ACLs properly scoped? |
| **Protection** | Are encryption, isolation, key management, quotas, and audits appropriate? |
| **Retention** | When is it no longer needed? What are TTL and deletion triggers? |
| **Deletion** | Can deletion events, purges, reindexing, cleanup, and reconciliation run? |
| **Failure** | Do retries, crashes, outages, or restores create new copies or resurrect old ones? |
| **Evidence** | Do tests and telemetry prove the policy is enforced? |

Add a copy only with **concrete, verifiable justification**. Reasons like "for easy debugging," "might need it later," or "so consumers skip calling APIs" are insufficient for sensitive data.

## 21. Testing: Proving Data Is Not Spread Beyond Purpose

Reading diagrams and seeing "minimal events" does not prove no other copies exist. Test across **actual data paths**, including error paths, retries, permission changes, and restores.

### 21.1. Security Test Matrix

| Boundary / datastore | Scenario | Expected outcome |
| --- | --- | --- |
| **API DTO** | Add `bankAccount` field to source entity | HTTP response does not emit it automatically |
| **Broker schema** | Producer tries emitting `signedDocumentBody` | Contract/schema guard blocks or omits serialization |
| **Consumer job** | Notifications receives another tenant's event | Owner API denies reading data outside grant |
| **DB role** | Notifications uses workload identity to query raw Documents DB | DB/Data API denies per architectural boundary |
| **DLQ** | Provider errors, pushing message to DLQ | Contains no raw contracts/credentials or unapproved fields |
| **Tracing** | HTTP timeout after fetching document | Trace contains no raw sensitive bodies/PII |
| **Error logger** | HTTP client throws exception containing `Authorization` | Logs omit raw headers/tokens |
| **Search** | Unauthorized user searches `contract-91` | No snippets, titles, or metadata leaked beyond policy |
| **Cache** | User B accesses cache populated for user A | Never receives A's private data |
| **ACL change** | Owner revokes user A's access | Cache/CDN/search stops serving beyond policy window |
| **Worker output** | Export worker assigned job A tries writing object B | Storage policy denies |
| **Worker crash** | Job fails prior to cleanup | Temp files reclaimed by janitor within retention |
| **Object retention** | Export object exceeds TTL | Lifecycle deletes or alerts if deletion fails |
| **Signed URL** | Link expires or is revoked per design | No new downloads outside committed validity |
| **Analytics** | Dashboard needs only counts | Never outputs rows with emails, bank accounts, or bodies |
| **Small-group inference** | Filter narrows to one customer | Privacy/reporting policy applies appropriate protection |
| **Provider egress** | Notification sends template data | Provider request omits full contracts or secrets |
| **Test fixtures** | Builds/tests run on datasets | No production PII outside approved paths |
| **Replay** | Old create event replays after delete | Never resurrects copies against policy |
| **Backup restore** | Restore snapshot holding deleted records | Deletion/tombstone reconciliation runs before serving |
| **Access separation** | Runtime user attempts to read backup snapshot | Denied |
| **Rotation** | Old secret tried at provider post-revocation | Rejected by credential verifier |
| **Audit integrity** | Workload tries deleting its own action logs | Audit store permissions deny |
| **Positive path** | Valid user signs and triggers notification | Works cleanly with minimal projection |

### 21.2. Event Data Contract Test

```ts
// Pseudocode testing JSON schema/contract; adapt to test runner.
const event = toContractSignedEvent(sampleSignedContract, "evt-1");

expect(Object.keys(event).sort()).toEqual([
  "contractId",
  "eventId",
  "eventType",
  "occurredAt"
]);
expect(JSON.stringify(event)).not.toContain(
  sampleSignedContract.bankAccount
);
expect(JSON.stringify(event)).not.toContain(
  sampleSignedContract.privateBody
);
```

Allowlist checking by **exact allowed keys** matters more than only scanning for one sample secret; that sample string might vary while a new field still leaks. If schemas have flexible fields, explicitly review what passes through.

### 21.3. Realistic Egress Testing

In authorized test environments, replace real providers with a **mock receiver** recording received field names and payload sizes without retaining full PII. Verify:

- Email provider receives only approved fields.
- Egress endpoints cannot be swapped by consumers to arbitrary URLs.
- Retries never append raw exceptions or document content into payloads.
- Quotas apply and duplicates respect contract rules.

When tests require real sensitive data for exceptional reasons, never build a test store weaker than the source. Prefer synthetic data.

### 21.4. Deletion and Restore Tests

An essential test sequence:

1. Create a test contract and wait for index/analytics updates.
2. Create an export object with a short test TTL.
3. Trigger deletion or permission revocation at the source.
4. Verify search/cache/object access is blocked per defined policy.
5. Replay an old event and verify data does not resurrect.
6. Restore from a test snapshot, run reconciliation, and verify deleted state holds.
7. Inspect old job artifacts, DLQs, and audits per retention rules.

**Never run destructive deletion/restore drills on real production data outside governed procedures.** Execute in sandboxes or authorized test environments with permitted resources.

### 21.5. Mutation Tests and Effective Boundary Checks

Temporarily test within authorized bounds:

- Add `privateBody` to a DTO: schema tests must fail.
- Enable full request-body logging: log redaction tests must catch it.
- Drop the `tenant_id` predicate: cross-tenant tests must fail.
- Grant Notifications a broad DB role: IAM/database permission tests must flag it.
- Skip deletion tombstones on replay: data resurrection tests must fail.

A unit test checking `canRead()` returns `false` is useless if a worker can query a shared DB with an admin password without calling the helper. **Test where privileges are actually enforced.**

## 22. Measuring Minimized Sharing Effectiveness

Never measure quality solely by bytes saved or fields removed. Small-byte copies can be critical, such as an access token or signed URL.

### 22.1. Suggested Metrics

| Metric | Meaning and usage |
| --- | --- |
| Data sinks holding full entities | Shrinks places storing copies beyond use case |
| Event schemas holding unneeded PII | Catches schema drift and uncontrolled consumption |
| Services with read access to sensitive tables/backups | Measures actual reach |
| Datasets with approved owner and retention | Tracks lifecycle governance |
| Mean/max age of export files | Surfaces leftover files |
| Successful deletion/reindexing rate | Tracks downstream copy control after source updates |
| Permission revocation lag in cache/CDN/search | Verifies revocation commitments |
| Log/trace/DLQ violations | Detects leakage via observability and error paths |
| Test copies using production data | Assesses dev/test hygiene |
| Consumers using shared admin credentials | Measures blast radius if a component is compromised |
| Test-restored datasets pending cleanup | Prevents backup copies becoming shadow stores |
| Providers receiving excess raw data | Audits egress and purpose |

Never send sensitive data itself into metrics systems to track these numbers. A counter with customer IDs as labels turns monitoring into **another copy**.

### 22.2. Weighting by Sensitivity

For instance:

- 1,000 status events carrying `eventId` pose far less risk than one event carrying a private key.
- A full-DB backup with encryption and strict restore controls poses less risk than a small PII CSV dropped into a shared chat.
- A long-lived signed URL exposes file retrieval despite the URL itself being short.

**Prioritize by impact and accessibility**, not merely byte count or copy count.

## 23. Migration: Replacing Legacy Events and Copy Stores

In legacy systems, consumers may expect full entity events, raw DTO APIs, or full-DB analytics pipelines. Migrate in stages to avoid breaking business flows or losing recoverable data.

### 23.1. Recommended Process

1. **Inventory:** map sources, sinks, schemas, permissions, consumers, retention, owners, and backups.
2. **Classify:** identify sensitive fields, credentials, documents, metadata, and derived artifacts.
3. **Pick priority use cases:** e.g., contract notifications and dashboard counts—flows needing very little data.
4. **Design new contracts:** allowlisted v2 events, projection-based owner APIs, purpose-bound grants.
5. **Narrow privileges:** separate service identities, DB roles, broker ACLs, storage prefixes, and backup access.
6. **Migrate consumers:** use controlled dual-reads or shadow testing **without duplicating PII into even more places**.
7. **Stop new legacy copies:** retire legacy producers/schemas; remove `SELECT *` and raw entity serialization.
8. **Handle old copies:** follow retention/tombstone/deletion plans, purge DLQs/search/caches/exports, and reconcile providers where feasible.
9. **Revoke bypasses/credentials:** drop shared DB passwords, raw-secret endpoints, and excess object store rights.
10. **Verify:** negative tests, effective IAM permissions, telemetry, replay/restore tests, and audits.
11. **Operate:** alert on schema drift, retention failures, new data sinks, and unapproved policy edits.

### 23.2. Caution When Running Two Event Versions Simultaneously

Emitting full-entity `contract.signed.v1` alongside minimal `contract.signed.v2` leaves leakage open on v1. Assign an owner, consumer inventory, deadline, retention limit, and v1 retirement plan.

During migrations requiring backfills, generate **backfill projections** instead of copying entire sources where possible. When raw data is unavoidable, isolate permissions/storage, encryption, audits, retention, and cleanup explicitly.

### 23.3. Never Turn "Reduced Schemas" into Fail-Open

Legacy consumers may fail on new minimal events. Never fall back to querying full contracts or using DB admin credentials just to avoid updating the consumer. Build proper contracts/adapters, return clean errors, or defer processing safely until compatible.

## 24. Hands-On Exercise: Solving Data Copying in a Document Platform

### 24.1. Current State

```text
Client -> Document API -> Documents DB
               |
               +-> broker: event containing full ContractEntity
               |       |
               |       +-> Notifications -> Email Provider
               |       +-> Analytics -> Data Lake
               |       +-> DLQ (90-day retention)
               |
               +-> request/response logs -> APM provider
               +-> Export Worker -> temp PDF -> Object Storage
               +-> Search Index (full OCR text)
               +-> QA uses full production DB dumps

Deployment privileges:
  - Notifications and Analytics share DB_USER=app_shared
  - app_shared has SELECT on all tenants and UPDATE on documents
  - Export Worker can read all storage buckets and all secrets
  - Trace logging auto-captures full requests/responses
  - Backups are encrypted yet any CI deploy job has restore rights

Data changes:
  - Deleting documents in primary DB does not trigger deletes in index or analytics
  - Export files remain in bucket if jobs crash
  - File download signed URLs live for 7 days
  - Email provider has its own retry history with no owner tracking retention
```

### 24.2. Tasks

1. **Draw the data flow** and mark at least ten copy or derived locations, distinguishing sources, sinks, and backup/DR.
2. **Classify data:** PII, contract content, credentials, metadata, OCR, and bearer URLs; assess sensitivity per use case.
3. **Build a sharing matrix:** which fields/records each consumer needs, receiving permissions, retention, and owners.
4. **Design v2 events:** emit only trigger-necessary info without full entities; specify how consumers pull projections when needed.
5. **Bound the data-owner API:** enforce AuthN/AuthZ, tenant, resource, job grants, and DB roles at point of use.
6. **Design analytics data:** count signed contracts daily without copying unneeded PII; address small-group inference risks.
7. **Minimize telemetry:** specify allowed log/trace fields and test error paths.
8. **Create lifecycles:** temp/export cleanup, DLQ retention, search purge/reindex, and provider data; explain backup exceptions.
9. **Evaluate deletions:** when a contract is deleted, design tombstones/versions and replay/restore handling to prevent data resurrection.
10. **Write tests:** at least eight negative tests, three positive tests, and one compromised-worker scenario.
11. **Plan a phased migration** with non-widening fallbacks and legacy data handling.
12. **Write an ADR:** choosing between full events, projections, and owner APIs; trade-offs in latency, availability, consistency, and retention.

### 24.3. Reference Solution Guide

**Copies to inventory:** primary DB, broker retention, Notifications memory, DLQ, provider payloads, Analytics data lake, APM logs/traces, OCR search index, PDF temp folders, export objects, signed URLs, QA production dumps, backup snapshots, and restore environments.

**New design:** Documents owns data, policies, and projections. Events carry only consumer-needed contract IDs/event IDs, never full entities. Notifications calls the API with its own identity and job grants; Analytics receives aggregates or approved views. Search indexes store only needed fields with security trimming. Export Workers read through Data APIs, write to scoped objects/prefixes/TTLs, and clean up temp files post-job.

**Runtime privileges:** retire `app_shared` and broad DB/secret permissions; separate identities for Notifications, Analytics, Export Worker, Backup/DR, and CI build/deploy. Normal runtime workloads cannot restore snapshots or delete audits.

**Lifecycle:** assign retention and owners to broker/DLQ/analytics/exports/providers; deletion events carry versions/tombstones; sinks apply idempotent updates, reindexing, and replay/restore reconciliation. Backups stay protected under approved retention without falsely promising instant erasure while snapshots remain valid.

**Testing:** Events/HTTP/logs omit `privateBody`/`bankAccount`; Analytics cannot query unauthorized PII; Notifications cannot read Documents DB; tenant B users never hit A's cache/search; job crashes do not leave eternal temp files; replay never resurrects records; signed URLs respect TTL; restore tests re-apply deletions.

**Residual risks:** a worker handling a valid job can view that job's data if hit by RCE; backups and providers hold authorized copies requiring protection and incident response. Owner APIs become availability dependencies requiring timeouts, quotas, retries/idempotency, and **fail-closed data policies**.

## 25. Sample Architecture Decision Record

```text
ADR-089: Reducing Copies of Sensitive Data Across Modules

Context:
- Documents holds multi-tenant data, contracts, and sensitive metadata.
- Legacy events/DTOs/CDC and logging replicate full entities.
- Consumers hold broad DB credentials; source deletes do not reach sinks.
- Backup/DR must retain data under separate recovery policies.

Decision:
- Documents is the data/policy owner; all consumers authenticate and
  authorize by use case, tenant, resource, job, action, and expiry.
- Events emit only fields required under approved schemas/versions.
- Notifications fetches notification projections via owner API; never reads DB
  or receives raw contracts in events/queues/DLQs.
- Analytics prefers aggregates or narrow datasets with owners and retention;
  never copies full production entities merely for basic counts.
- API responses and logs/traces use allowlists; never spread raw ORM entities.
- Search/caches/indexes/embeddings are governed as derived copies,
  with permissions, TTLs, and source-driven updates/deletes.
- Workers hold narrow identities/grants; temp files enforce cleanup and output TTLs.
- Providers receive minimal data at approved destinations, with contractually
  controlled access and retention.
- Backups/DR remain for recovery, with IAM/encryption, retention,
  restore approvals, and post-restore reconciliation.
- Data deletion/tombstones, replay protection, and reconciliation are part
  of the cross-copy synchronization contract.
- CI checks schema drift, leakage tests, runtime IAM, and lifecycle policies.

Options Not Chosen:
- Emit full ContractEntity to every consumer to avoid API calls.
- Copy raw production databases to analytics or testing by default.
- Encrypt copies and grant decryption access to every service.
- Assume deleting a source row erases all indexes/backups/provider copies.

Trade-offs:
- Adds owner APIs/projections, dereference AuthZ, and latency.
- Consumers must handle timeouts, retries, schema versions, and consistency.
- Requires catalog/lineage, ownership, TTLs, deletion pipelines, and tests.
- Immutable backups and provider retention require honest documentation
  instead of promising instant deletion beyond technical capability.

Acceptance Tests:
- Events/HTTP/DLQs/traces emit no sensitive fields outside contracts.
- Consumers cannot read cross-tenant or bypass via DB admin.
- Search/caches/exports stop returning data after revocation per policy.
- Replays/deletes/restores never resurrect data against policy.
- Crashed export jobs get cleaned up; providers receive minimal payloads.
- Backup restores still work for recovery yet runtime cannot download backups.
- Positive notification, export, analytics, and restore flows preserved.

Residual Risks:
- Recovery copies and data sent to recipients/providers persist within
  approved lifetimes and rights, carrying compromise risk.
- Derived artifacts may enable inference/re-identification; require review.
- Data owner APIs/IdP/DR control planes are shared dependencies needing
  hardening and independent incident response.
```

## 26. Design and Operations Checklist

- [ ] Classified source data, sensitive fields, credentials, and derived data.
- [ ] Drawn data flow diagrams covering queues, DLQs, logs, traces, search, caches, exports, analytics, backups, and providers.
- [ ] Every copy has an owner, clear purpose, data scope, and approved recipients.
- [ ] Only needed fields/records are collected and returned; `SELECT *` and full entities avoided when unnecessary.
- [ ] DTOs, events, and outbound payloads use allowlists and reviewed schemas/versions.
- [ ] Sensitive fields added to entities do not automatically appear in public/external contracts.
- [ ] Event brokers/CDC emit only policy-approved tables/columns/records; consumer ACLs are narrow.
- [ ] Consumers use dedicated identities and authorized Data APIs rather than shared DB admin credentials.
- [ ] Queue messages and DLQs exclude raw secrets, PII, or document bodies beyond approved needs.
- [ ] Search/OCR/vector indexes enforce security trimming, data ownership, and deletion/reindexing workflows.
- [ ] Caches/CDNs partition appropriately by actor/tenant/resource; cache keys never replace AuthZ proof.
- [ ] Signed URLs are treated as bearer capabilities, bounded by object/action/TTL and kept out of excess logs.
- [ ] Logs/metrics/traces/error reporters omit raw payloads, tokens, or unneeded PII.
- [ ] Browser/client-side telemetry and SDKs do not capture out-of-purpose sensitive content.
- [ ] Export workers are isolated per job and hold no broad secret/DB/storage rights.
- [ ] Temp files, PDF exports, thumbnails, and output objects enforce lifecycle cleanup and clear retention.
- [ ] Analytics prefers aggregates/projections; test data prefers synthetic fixtures.
- [ ] Pseudonymization/hashing/tokenization/aggregation undergo re-identification assessments.
- [ ] Providers receive minimal data at approved destinations, with controlled retries and retention.
- [ ] Backups/replicas enforce encryption, IAM, restore approvals, retention, and owners independent of normal runtimes.
- [ ] Instant deletion in immutable backups is never promised when retention expiry is actually required.
- [ ] Data lineage tracks which sinks need deletion/expiration/reconciliation when sources change or delete.
- [ ] Tombstones/versions/idempotency prevent replays or restores from resurrecting data.
- [ ] Deletion and revocation are distinguished across storage, caches, signed links, and external copies where feasible.
- [ ] Policy or data-owner API failures never fall back to raw copies or full-privilege credentials.
- [ ] Data access, IAM/trust-policy modification, and audit read/delete privileges are separated.
- [ ] Negative/positive tests cover HTTP, DB, broker, storage, egress, search, cache, and logs.
- [ ] Real permissions tested using workload identities rather than mocking helpers.
- [ ] Crash/retry, revocation, replay, and restore tests match retention policies.
- [ ] CI/observability detect schema drift, new copy sinks, lifecycle failures, and unapproved privilege expansion.
- [ ] Decisions, trade-offs, exceptions, residual risks, and migration plans recorded in ADRs.

## 27. Self-Assessment Questions

1. Why can a full-entity event pose risk even when the broker is encrypted in transit and at rest?
2. How does a logical copy differ from a physical replica? Do they share identical access policies?
3. How does minimized sharing differ from least privilege and encapsulation?
4. What are the five dimensions of data minimization? Why is reducing field count alone insufficient?
5. Why can passing `contractId` instead of a full entity remain unsafe if the consumer holds shared DB admin credentials?
6. Why should DTOs/events use field allowlists instead of spreading ORM entities?
7. Why does selecting exact columns via SQL projection help even when the HTTP response already filters data?
8. Where else can a contract sent onto a queue be copied besides the primary consumer?
9. Why can fields like `eventId` or `contractId` still constitute sensitive metadata?
10. In search indexes, how can snippets, counts, OCR text, and embeddings leak data?
11. Is adding `tenantId` to a cache key enough for access control when users in the same tenant hold different ACLs?
12. Why is a signed URL a copy of **access authority** even though it carries no file bytes?
13. How can error logging and APM leak data outside successful requests?
14. What kinds of copies can an export worker leave behind after a job crashes?
15. When sending notification emails, why should the provider not receive full contract bodies?
16. If Analytics only needs counts, what options avoid copying record-level PII?
17. Does directly hashing emails guarantee complete anonymization? Why or why not?
18. What does tokenization solve, and how must detokenization rights be protected?
19. Why does encryption at rest not replace data minimization or AuthZ?
20. Does deleting a row in the primary DB mean it immediately vanishes from backups?
21. How can data resurrection happen after replay, cache refresh, or restore?
22. How do deletion and revocation differ when export objects and signed URLs exist?
23. Which tests prove logs/DLQs emit no PII when downstream providers fail?
24. If Notifications uses a minimal DTO yet has read access to Documents DB, what is the blast radius on RCE?
25. Which metrics measure minimized sharing effectiveness without introducing new sensitive data into metrics?
26. If legacy consumers require full entities to operate, what migration avoids privilege-widening fallbacks?
27. What conditions keep an approved recovery copy from becoming an uncontrolled shared datastore?
28. Once a partner or user downloads data, what limits your ability to "revoke" that distributed copy?

**Key takeaway:** **Avoiding copying sensitive data** does not aim to eliminate every replica, but to **create and share copies only with clear purpose, permissions, scope, and lifecycle**. Prefer projections, allowlisted DTOs, aggregates, owner APIs, and job grants over full entities; govern brokers, logs, caches, indexes, exports, analytics, providers, and backups as places where data genuinely resides. Encryption and masking are supporting layers, not replacements for authorization and retention. Combining least privilege, encapsulation, complete mediation, data lineage, verifiable deletion/revocation, and runtime negative testing makes it hard for a compromise in one module to expose data that module never needed to hold.
