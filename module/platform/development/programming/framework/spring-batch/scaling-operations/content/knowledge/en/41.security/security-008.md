# Do Not Send PII in Chunk Messages

> **Chapter:** Security  
> **Module:** `SPRING_BATCH_SCALING_OPERATIONS` — operating and scaling Spring Batch with multi-threaded steps, parallel steps, partitioning, and distributed models while guaranteeing data correctness, retry/restart, thread safety, and performance.

## Learning Objectives

After this lesson, you will be able to:

1. Identify Personally Identifiable Information (PII) across **requests, replies, errors, logs, and dead-letter queues** in Spring Batch remote chunking.
2. Explain why transport encryption does not replace the requirement for **minimizing data sent through the broker**.
3. Design an `ItemReader` that emits only **work references** and lets workers fetch needed attributes from an authorized data source.
4. Protect authentication/authorization boundaries when workers retrieve data, while handling idempotency, retries, restarts, and snapshot consistency.
5. Build tests that detect PII leaking into payloads, traces, error messages, or operational storage, even under high load.

## 1. Why Is PII in Chunk Messages a Risk?

**PII (Personally Identifiable Information)** is information that can be used to identify an individual directly or indirectly, on its own or combined with other data. Examples include full name with address, email, phone number, national ID number, date of birth, health records, personal location, and account identifiers tied to a specific person. Legal definitions of personal data vary by applicable regulation; for engineering design, treat values **re-linkable to an individual** as data requiring protection.

With **remote chunking**, the manager typically reads a batch of `Item`s and places them into request messages for workers to process and write. If an `Item` is a customer object containing email, ID numbers, or financial details, all those fields travel through the broker even if the worker only needs a couple of attributes.

For example, a seemingly convenient item:

```java
public record CustomerItem(
        String customerId,
        String fullName,
        String email,
        String phone,
        String nationalId,
        BigDecimal debtAmount
) {}
```

When `CustomerItem` is serialized into a chunk request, **every field supported by the serializer** can travel inside the message. Places that may retain copies include:

| Location | What Can Happen | Consequence |
|---|---|---|
| Broker, queue, or topic | Messages persisted, replicated, or copied | PII access scope becomes wider than the source database |
| Slow consumer, retry, or redelivery | Payloads survive longer than expected | Lengthens data exposure window |
| Dead-letter queue (DLQ) | Failed requests sit in queues for investigation | Operators may read PII beyond job needs |
| Manager/worker/integration logs | Printing payloads, exceptions, or headers | PII spreads into log aggregation |
| Distributed tracing/APM | Capturing message bodies or baggage | PII enters observability tools accessible to many users |
| Broker backups and snapshots | Payloads stored in backups | Hard to purge completely upon retention expiry |
| Debug tools or dashboards | Inspecting message contents during incidents | Expands the set of people able to access the data |

**Design principle:** if the broker only needs to know *what work to perform*, never ship the entire *personal profile*. Placing the broker on an internal network does not eliminate the risks above.

### Distinguishing Direct PII, References, and Access Secrets

| Data Category | Examples | How to Handle |
|---|---|---|
| Direct PII | Email, phone number, national ID, address | **Keep out of chunk payloads** whenever workers can fetch safely as needed |
| Sensitive attributes | Income, balance, health information | Retrieve strictly within authorized processing scope |
| Linkable identifiers | Customer ID, order ID, UUID mapped to a person | Still requires protection; prefer unpredictable, short-lived, scope-limited tokens |
| Operational metadata | Job/step execution ID, operation type, schema version | Check linkability before emitting to logs/metrics |
| Credentials | Access tokens, API keys, passwords, secrets | **Never send in messages**; workers obtain identity via workload identity/secret store |

A random UUID contains no name, yet if the system maintains a UUID → customer lookup table, it is **pseudonymous data**, not strictly anonymous data. Avoid claiming "no personal data remains" merely because an email was swapped for an ID.

## 2. Data Boundaries of Remote Chunking

Basic diagram:

```mermaid
flowchart LR
    DB[(Data source)] --> Reader[Manager\nItemReader]
    Reader --> Chunk[Chunk request\nvia broker]
    Chunk --> WP[Worker\nItemProcessor]
    WP --> WW[Worker\nItemWriter]
    WW --> OUT[(Business output)]
    WW -. Chunk response .-> MR[Manager]
    MR --> JR[(JobRepository)]
```

In Spring Batch remote chunking, **the manager reads items**, builds chunks, and sends them to workers; **workers process and write**, then return replies per the messaging integration config. Consequently, if the manager reads a full `CustomerItem`, privacy is already compromised **at chunk creation time**, before a worker ever has a chance to strip unneeded fields.

Some implementations use Spring Batch's `ChunkRequest<T>` / `ChunkResponse` and Spring Integration adapters. Do not assume the framework automatically strips sensitive fields, redacts exceptions, or enforces data authorization policies. You must control **item type `T`**, serializers, headers, reply channels, and error channels.

### Common High-Risk Flow

```mermaid
sequenceDiagram
    participant M as Manager
    participant B as Broker
    participant W as Worker
    participant D as Business DB
    M->>B: ChunkRequest containing raw PII
    B->>W: Delivers full chunk with PII
    W->>D: Processes and writes result
    W-->>B: ChunkResponse / exception
    B-->>M: Reply
    Note over B,W: Retries, DLQs, or logging may retain PII
```

Even when the system uses TLS and encryption at rest, anyone permitted to inspect messages, backups, logs, or DLQs can still access PII. **Encryption is an extra layer of defense; data minimization is an architectural decision.**

## 3. Target Design: Send Work References, Fetch PII on Workers

Instead of passing `CustomerItem`, the manager sends only a **work reference**. Workers hold the service identity and required permissions to fetch **only permitted fields** from a protected data source, process them in memory, and write only minimal output.

```mermaid
flowchart LR
    IDX[(Work index\nwithout profiles)] --> MG[Manager\nReader&lt;WorkRef&gt;]
    MG --> Q[(Broker\nwork refs)]
    Q --> W[Worker\nProcessor]
    W -->|mTLS + workload identity\nscoped lookup| PD[(Protected data service)]
    PD -->|Only required fields| W
    W -->|Result without raw PII| BD[(Business DB)]
    W -. Status / counts .-> MQ[(Reply channel)]
    MQ -.-> MG
```

**Data flow:**

1. Manager reads a random `workId` along with `scopeId` and `sourceVersion` stored in a work index. The manager **never needs to read PII profiles**.
2. Manager sends the list of references in chunk requests—no emails, names, addresses, or sensitive attributes.
3. Worker authenticates to the protected data service via **workload identity**, never receiving credentials inside messages.
4. The data service verifies whether the worker is authorized for that `scopeId`, `workId`, and data version, returning strictly the fields business logic needs.
5. Worker processes in memory, avoiding logging raw objects; writer saves results under a stable idempotency key.
6. Replies carry only statuses and required counts/metadata, never attaching source profiles or stack traces holding sensitive values.

### Before and After

**Illustrative payloads**; this is not the fixed wire format of Spring Batch's `ChunkRequest`.

**Should NOT send:**

```json
{
  "jobExecutionId": 841,
  "items": [
    {
      "customerId": "C1234",
      "fullName": "Nguyen Van A",
      "email": "person@example.test",
      "phone": "+84xxxxxxxxx",
      "nationalId": "xxxx-xxxx-xxxx",
      "debtAmount": 4200000
    }
  ]
}
```

**Should aim for:**

```json
{
  "protocolVersion": 1,
  "jobExecutionId": 841,
  "stepExecutionId": 1942,
  "correlationId": "6f13ea8d-8321-42b1-8b86-f279a1e6c7cb",
  "items": [
    {
      "workId": "d8424d62-5123-42ea-92dc-36f6b9f5ac0d",
      "scopeId": "ce362127-332b-4fdc-a561-8172bce8d2ef",
      "sourceVersion": 7
    }
  ]
}
```

`workId` should be randomly generated, unpredictable, and never directly encode names, ID numbers, or phone numbers. Nevertheless, **references remain linkable to individuals**, so queues, messages, and lookup endpoints still require appropriate protection. `scopeId` bounds the batch of work eligible for lookup; it **does not replace authentication and authorization** at the data service.

## 4. Java Code Example Following Spring Batch Structure

### 4.1. Minimal Item Contract

Workers receive only references:

```java
import java.io.Serializable;
import java.util.UUID;

public record WorkRef(
        UUID workId,
        UUID scopeId,
        long sourceVersion
) implements Serializable {}

public record EligibilityDecision(
        UUID workId,
        UUID scopeId,
        long sourceVersion,
        boolean eligible
) {}
```

`WorkRef` is the logical item type emitted by the manager reader and supported by the remote chunking serializer. A full implementation still requires configuring the reader, manager step, request/reply channels, worker step, and serializer matching your Spring Batch/Spring Integration version.

### 4.2. Manager Queries Only the Reference Index

A query such as:

```sql
SELECT work_id, scope_id, source_version
FROM batch_work_index
WHERE batch_scope = :current_scope
  AND state = 'READY'
ORDER BY work_id;
```

The manager's DB account needs only read access to the work index; it needs zero permissions on tables holding emails, ID numbers, or detailed profiles. In multi-tenant environments, enforce tenant/scope filters at both the query layer and data-access layer.

`batch_work_index` is an application-designed example table, **not a default Spring Batch table**. Index rows may still constitute indirect personal data and must also undergo lifecycle management.

### 4.3. Worker Fetches Under Authorization, Processes PII in Memory

```java
import org.springframework.batch.item.ItemProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SecureWorkerConfig {
    @Bean
    ItemProcessor<WorkRef, EligibilityDecision> eligibilityProcessor(
            ProtectedProfileClient profiles,
            EligibilityPolicy policy
    ) {
        return ref -> {
            // Client uses workload identity / mTLS configured separately.
            // Server must authorize workId within scopeId; never trust IDs from messages blindly.
            ProfileProjection profile = profiles.fetchAllowedFields(
                    ref.scopeId(),
                    ref.workId(),
                    ref.sourceVersion()
            );

            // Forward only the needed business decision to the writer.
            // Never log the profile or entire object.
            boolean allowed = policy.isEligible(profile);
            return new EligibilityDecision(
                    ref.workId(),
                    ref.scopeId(),
                    ref.sourceVersion(),
                    allowed
            );
        };
    }
}
```

`ProtectedProfileClient`, `ProfileProjection`, and `EligibilityPolicy` are illustrative abstractions to implement in your project. `ProfileProjection` should carry strictly the fields used by `isEligible`; avoid endpoints like `GET /customers/{id}` returning the full profile when the worker needs only two attributes.

**Never place `ProfileProjection` into `ExecutionContext`, JobParameters, task logs, or chunk replies.** It should live in worker memory for the shortest processing window possible. On errors, use safe error codes and correlation IDs—never append `profile.toString()` to exceptions.

### 4.4. Idempotent Writer

A worker may reprocess a reference when the broker redelivers after a timeout or crash. The writer must define a **business key stable across retries**, such as `scope_id + work_id + policy_version`, and persist results under a unique constraint.

```sql
CREATE TABLE eligibility_result (
    scope_id UUID NOT NULL,
    work_id UUID NOT NULL,
    policy_version INTEGER NOT NULL,
    source_version BIGINT NOT NULL,
    eligible BOOLEAN NOT NULL,
    PRIMARY KEY (scope_id, work_id, policy_version)
);

INSERT INTO eligibility_result (
    scope_id, work_id, policy_version, source_version, eligible
) VALUES (
    :scope_id, :work_id, :policy_version, :source_version, :eligible
)
ON CONFLICT (scope_id, work_id, policy_version)
DO NOTHING;
```

This is **illustrative SQL for PostgreSQL**. `DO NOTHING` fits only when re-running the same operation yields an identical outcome; if `source_version` or the result differs, the application must **detect the conflict and investigate**, never silently accept inconsistent data. Business DB transactions, broker acknowledgments, and `JobRepository` updates may have separate boundaries.

## 5. Lookup Authorization, Least Privilege, and Reference Abuse Prevention

Replacing `CustomerItem` with `WorkRef` reduces data on the broker but introduces a lookup API. If that API lets any worker swap `workId` to fetch any profile, the design remains insecure.

Each lookup should check simultaneously:

1. **Service identity authentication:** e.g., workload identity issuing short-lived tokens or mTLS; workers acquire credentials from a protected environment.
2. **Role and scope authorization:** workers for batch A may read only `workId`s belonging to `scopeId` A, authorized tenants, and the exact required field set.
3. **Job-state authorization:** tie lookups to valid active job batches rather than allowing arbitrary ad-hoc lookups outside batch windows.
4. **Projection restrictions:** endpoints return only needed fields; avoid returning full objects and reduce accidental logging risks.
5. **Rate limiting and auditing:** enforce rate limits/bulk access policies; audit lookup events, principal, purpose, outcome, and protected IDs without recording raw PII in audit logs.
6. **Version/snapshot checks:** verify `sourceVersion` to avoid processing data that changed between manager dispatch and worker fetch.

### Never Carry Access Privileges Inside Payloads

Never embed JWT bearer tokens, API keys, database passwords, or long-lived signed URLs inside chunk messages. Brokers can retain messages for retries, DLQs, or backups; credentials could outlive expectations or get replayed. If an application is forced to use one-time access tokens, bind them to tenant/work item, audience, short TTL, anti-replay, and strict storage policies; still prefer workers authenticating via workload identity.

### Snapshot Consistency and Erasure Rights

Example: the manager dispatches `sourceVersion=7`, and while waiting for the worker, the customer updates data to version 8. The system must explicitly define behavior:

- **Snapshot semantics:** worker reads version 7 data from a versioned/snapshot-capable source.
- **Latest semantics:** worker reads the latest version and records results tied to that version, if business rules allow.
- **Fail and retry:** if the version is no longer valid, fail with a safe error code instead of silently grabbing a newer version and bypassing checkpoints.

When erasure or processing-restriction requests arrive, enforce those policies at the protected data service; stale references sitting in a queue must never bypass revoked privacy permissions.

## 6. Requests, Responses, and Error Paths Must All Be PII-Free

Checking only the happy path is insufficient. PII can leak through **exceptions** thrown by DB drivers, HTTP clients, mappers, business validators, or serializers:

```text
BAD:  Failed processing CustomerItem(email=..., phone=..., nationalId=...)
GOOD: BATCH_ITEM_REJECTED correlationId=... reasonCode=POLICY_INPUT_INVALID
```

Design checks across all paths:

| Component | Required Action |
|---|---|
| Request body | Serialize only allowlisted fields in `WorkRef` |
| Request headers | Never use email/customer name as `correlationId`, routing key, partition key, or trace baggage |
| Reply body | Return only codes, statuses, or counts truly needed; never echo PII-bearing items |
| Exceptions | Map failures to safe codes; never expose DB/HTTP messages carrying PII values |
| Error channel | Verify whether original payloads ride inside `ErrorMessage`/exception chains |
| DLQ/quarantine | Never assume the system strips original payloads automatically; enforce ACLs, retention, redaction/quarantine policies |
| Logs & tracing | Disable full message logging; never put `workId`/customer ID in high-cardinality metric labels |
| JobRepository | Keep raw PII out of `JobParameters`, `ExecutionContext`, `ExitStatus`, and error messages |

**Note:** framework errors may wrap the original request inside a failure object even when normal replies carry only statuses. Inspect serializers, error handlers, retry advice, and broker DLQ routing for your specific stack. Simply overriding an item's `toString()` method **does not stop** serializers from emitting PII fields.

### Recommended Log Pattern

```java
// Log counts, error types, and safe correlation metadata.
log.warn(
    "remote_chunk_failed release={} jobExecutionId={} chunkId={} reasonCode={}",
    release,
    jobExecutionId,
    chunkId,
    "PROFILE_LOOKUP_TIMEOUT"
);

// Avoid:
// log.error("Failed customer {}", customerProfile, exception);
// log.debug("requestPayload={}", entireChunkRequest);
```

Even a `correlationId` or `workId` may still be linkable to an individual in internal systems, so restrict log read access and retention. For aggregated metrics, prefer labels like job type, step, release, and error code over per-item IDs.

## 7. Retries, Restarts, and At-Least-Once Semantics

Brokers and frameworks can replay work in many scenarios; never assume a work reference is processed physically once. What must be guaranteed is **correct business outcomes** across duplicates, crashes, and restarts.

```mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant W as Worker
    participant S as Protected data service
    participant D as Result DB
    M->>Q: Chunk containing only WorkRef
    Q->>W: Dispatch chunk
    W->>S: Lookup by scope, version, identity
    S-->>W: Required fields over TLS
    W->>D: Idempotent write in transaction
    D-->>W: Commit
    Note over W,Q: Worker crashes before ack / reply
    Q->>W: Redelivery of same WorkRef
    W->>S: Lookup again and verify version
    W->>D: Upsert / dedup with same operation key
    W-->>M: Reply safe status and count
```

### Scenarios and Recovery Policies

| Event | Risk | Mitigation |
|---|---|---|
| Worker dies before commit | Chunk has no result yet | Retry/restart from valid state |
| Worker commits DB then dies before reply/ack | Message redelivered, duplicate write risk | Idempotent writer and reconciliation |
| Lookup timeout or 503 | Transient failure | Bounded retry with backoff, avoid overloading PII service |
| Invalid or out-of-scope WorkRef | Unauthorized data access | Reject, audit without PII, never retry infinitely |
| Data version mismatch | Outcome could depend on a different snapshot | Stop/control retries per snapshot rules |
| Data erased/restricted | Cannot or must not process | Explicit business error code; never resurrect from stale queue |
| Chunk response lost | Manager misses final status | Correlate, safe retry, verify metadata and results |
| Restart from old `ExecutionContext` | Schema/checkpoint changed | Keep reference contracts and version compatibility policies |

**Checkpoints must never store PII.** In Spring Batch, `ExecutionContext` entries are persisted into metadata tables for restarts. Readers should store cursors/indices or appropriate reference keys; avoid storing raw `CustomerItem`, `ProfileProjection`, or JSON profiles.

**Idempotency note:** deduplication keys must remain stable across restarts of the same logical job. Using `jobExecutionId` alone as part of the uniqueness key causes restarts to mint a new execution ID and bypass duplicate detection. Choose business operation keys or a business-stable `JobInstance`/scope.

## 8. Performance Trade-Offs of Reference-Only Messages

Keeping PII off the broker can introduce additional worker lookups. With millions of items and many workers, this design must be measured and tuned as part of **Spring Batch Scaling Operations**, not evaluated solely for security.

### Resource Impact

Suppose 12 workers each process 4 chunks concurrently. If each chunk triggers one DB lookup query, that yields up to **48 parallel lookups** before counting other traffic. If every item triggers its own request, request rates scale as `chunkSize × chunksInFlight`, risking overloading the data service.

Controls:

- **Bulk lookup per `WorkRef` batch** when authorization policies permit, avoiding N+1 API calls while still validating scope per item.
- Bound thread pools, concurrency, and connection pools to measured throughput—never add workers blindly just because queue lag is high.
- Use narrow projections and composite indices on `(work_id, scope_id, source_version)` to minimize query and network overhead.
- Configure timeouts, rate limits, circuit breakers, and exponential backoff; prevent retry storms against the PII source.
- Tune chunk size based on processing latency, memory, and restart granularity. Overly large chunks stretch transactions and make redeliveries expensive.
- Cache internally only with clear justification, short TTLs, and memory-dump protections; **never cache PII in the broker, logs, or JobRepository**.

### Metrics to Track

| Metric | Purpose |
|---|---|
| `chunk_requests_total`, `chunk_replies_total` | Detect requests missing replies |
| `work_refs_per_chunk` | Evaluate chunk sizing |
| `profile_lookup_latency` and error rate | Measure bottlenecks at the protected data service |
| `worker_inflight`, `broker_unacked`, `dlq_count` | Spot backlogs and redeliveries |
| `batch_retry_total`, `batch_skip_total` | Monitor abnormal retries/skips |
| `privacy_payload_rejection_total` | Count messages blocked by schema gates for forbidden fields |
| `data_reconciliation_mismatch` | Detect missing or duplicate results |

Never put `workId`, email, phone number, or customer ID into metric labels. Use histograms/summaries and counters keyed by job type, release, step, and error code; store correlation IDs strictly in access-controlled traces/logs when truly needed.

## 9. Defense in Depth for Messaging Systems

**"Do not send raw PII"** is the data goal. You still need to protect reference messages and lookup systems:

1. **Transport:** TLS for both broker and data service; consider mTLS to authenticate workload identities across components.
2. **Broker authorization:** separate ACLs for producers, consumers, reply queues, DLQs, and admins; workers consume only assigned routes.
3. **Storage:** encrypt data at rest, backups, and restrict dump access; enforce retention policies on queues, DLQs, and retry topics.
4. **Serialization:** field allowlists, type-safe DTOs, schema versioning; never use serializers that reflectively dump whole ORM entities into messages.
5. **Secrets:** workload identity, secret managers, or secure provisioning; rotation; never attach bearer tokens inside requests.
6. **Application:** narrow projections, server-side authorization, idempotent writers, redaction, and exception mapping.
7. **Operations:** RBAC on dashboards/logs/APM, alerts when forbidden fields appear in payloads, incident response and data erasure procedures.

If personal data retention/erasure compliance applies, account for **the data service, result DB, `JobRepository`, audits, backups, and logs**. Removing PII from chunk bodies reduces one storage surface; it does not automatically satisfy all data governance obligations.

## 10. Mandatory Pre-Deployment Testing

Every test layer should cover both the **happy path** and **failure paths**, because sensitive data often leaks only inside error messages.

### 10.1. Contract Test: Allow References Only

For the illustrative JSON, a test suite can validate a schema permitting strictly `workId`, `scopeId`, and `sourceVersion` per item while rejecting extra fields:

```json
{
  "type": "object",
  "required": ["workId", "scopeId", "sourceVersion"],
  "additionalProperties": false,
  "properties": {
    "workId": { "type": "string", "format": "uuid" },
    "scopeId": { "type": "string", "format": "uuid" },
    "sourceVersion": { "type": "integer", "minimum": 0 }
  }
}
```

The schema above applies only to the **sample item DTO**, not the entire framework-serialized `ChunkRequest`. When using Java serialization or another serializer, tests must deserialize actual broker messages and confirm no profile entities or unwanted references exist.

### 10.2. Deliberate Sentinel Data Checks

Seed test records containing easily recognizable sentinel strings (e.g., `TEST_PERSON_PRIVATE_9e42`) in every sensitive field. Have the manager emit chunks, let workers succeed, and then deliberately inject timeouts, serialization errors, database errors, retries, and DLQ routing. Inspect:

- Actual request bytes and headers crossing the broker.
- Chunk replies, error channels, DLQs, and retry topics.
- Manager/worker logs, traces, APM events, audits, and Batch metadata.
- Confirm the sentinel string never appears outside the authorized data source.

Raw string scanning alone can miss base64-encoded, transformed, or split data; combine **schema allowlists, object-graph checks, and decoded payload inspections**. Never use real PII in test fixtures or upload PII-bearing dumps to CI systems lacking authorization.

### 10.3. Authorization and Recovery Test Matrix

| Test Case | Expected Result |
|---|---|
| Worker requests `workId` from another scope | Rejected; audit records safe error code |
| Message tampers with `scopeId` or `sourceVersion` | Blocked from fetching out-of-scope profiles or wrong snapshots |
| Worker dies after DB commit, before ack | Redelivery produces zero duplicate business results |
| Protected data service returns 503 | Retries with backoff; leaks no sensitive response bodies |
| Error handling when source input triggers failure with PII | Errors/replies/logs/DLQs contain only safe error codes and minimal metadata |
| Restart job from checkpoint | Does not require restoring `ProfileProjection` from `ExecutionContext` |
| Scale workers from 2 to 16 | Does not exhaust DB pools or trip rate limits uncontrollably |
| Access revoked on source record | Worker cannot process unauthorized record even if `WorkRef` remains queued |

## 11. Real-World Scenario: Evaluating Application Eligibility

A system evaluates **5 million profiles** nightly. Previously, the manager read `CustomerProfile` containing email, phone number, date of birth, and income data, sending full objects over the broker to 16 workers. Whenever a worker failed, the entire original request landed in the DLQ and debug logs. In reality, the calculation needed only three business attributes from the source.

### Redesigned Architecture

**Manager:** reads 5 million `WorkRef` items from an index table by page/chunk; the broker carries only references, scope, and version. `ItemReader` has zero access to the full profile table.

**Worker:** receives chunks, authenticates to the protected data service, batch-fetches strictly the three authorized attributes for in-scope `WorkRef`s, computes decisions, and writes only decision/result codes. Keeps PII in memory only during processing, never attaching it to replies or exceptions.

**Business DB:** uses a unique constraint on the operation key so retries/redeliveries produce no extra results. JobRepository stores pointer-style checkpoints and execution status, never source profiles.

**Operations:** monitors lookup latency, broker unacked counts, retry counts, mismatched outputs, and schema-gate rejections. DLQs hold references and redacted error codes; DLQ access has separate ACLs and proper retention.

### When Source Data Cannot Be Re-Fetched Live

If the protected source cannot serve reference lookups while workers run, **design a controlled intermediate store**, such as an encrypted staging store with job/scope-bound ACLs, strict TTLs, and minimized fields. Workers read from the staging store via workload identity; messages still carry only references. Never fall back to shoving sensitive data into JSON messages to "simplify" things just because staging isn't ready yet.

## 12. Code Review and Operations Checklist

- [ ] Manager `ItemReader` returns strictly minimal DTOs, never serializing PII-bearing entities.
- [ ] Inspected requests **and replies**, headers, error channels, retries, and DLQs.
- [ ] `WorkRef` uses unpredictable identifiers limiting linkability, recognizing references still need protection.
- [ ] Zero emails/phone numbers/names in routing keys, logs, trace baggage, or metric labels.
- [ ] Workers authenticate via workload identity; every lookup authorizes scope, tenant, and allowed fields.
- [ ] Zero credentials or long-lived tokens embedded in messages.
- [ ] Source version/snapshot policy defined for concurrent source updates.
- [ ] Writers are idempotent with reconciliation after retries/redeliveries.
- [ ] `JobParameters`, `ExecutionContext`, and `ExitStatus` contain zero raw PII.
- [ ] Brokers, DLQs, logs, and backups enforce ACLs, encryption, retention, and incident response.
- [ ] Measured impact on the protected data service, DB pools, chunk throughput, and retry storms.
- [ ] Sentinel checks and schema allowlists pass across both happy and failure paths.

## 13. Self-Check Questions

**Question 1.** Does using TLS and broker encryption alone satisfy "do not send PII in chunk messages"?

*Hint:* No. PII still sits inside payloads once legitimately decrypted, and can enter DLQs, logs, backups, and monitoring tools. Message design must minimize data upfront.

**Question 2.** Does replacing emails with sequential `customerId` values make messages truly anonymous?

*Hint:* No. Sequential IDs are easily enumerated; even random UUIDs remain linkable data when a mapping table exists. Reference access and lifecycles still require controls.

**Question 3.** A worker receives `WorkRef`, yet the data service lets any worker fetch any profile by ID. What is missing?

*Hint:* Principal authentication, scope/tenant/purpose authorization, field-level projection, rate limiting, and auditing. A work reference must never serve as proof of authorization.

**Question 4.** A chunk succeeds and commits to the DB, then the worker disconnects before acking. What property must the output guarantee?

*Hint:* Reprocessing the same work must create no duplicate side effects; use stable business keys, idempotent writers, and reconciliation checks.

**Question 5.** Why shouldn't customer profile JSON be placed in `ExecutionContext` for restart convenience?

*Hint:* `ExecutionContext` is persisted to JobRepository; PII will linger in metadata and backups. Store cursors/versions or protected references and restore data per policy.

## Conclusion

In Spring Batch remote chunking, whatever the manager's `ItemReader` emits becomes the candidate payload sent through the broker. Therefore, **keeping PII out of chunk messages** must be solved directly in item design: the manager emits `WorkRef`, workers use authorized identities to fetch minimal projections from a protected source, process in memory, and write idempotent results. You must then verify the entire request, response, retry, exception, DLQ, and metadata pipeline. This approach shrinks data exposure across scaled-out workers while preserving Spring Batch's observability, restartability, and error handling.
