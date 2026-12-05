# Never Send Sensitive Data in Messages When Scaling Spring Batch

## Learning Objectives

After this lesson, you will be able to:

- Identify where sensitive data can surface in **message bodies, headers, metadata, logs, retry queues, DLQs, and traces** of a distributed Spring Batch system.
- Explain why **data minimization** favors sending **work references** rather than full records containing personal info, tokens, or secrets.
- Distinguish security impacts between **remote partitioning**, **remote chunking**, and local partitioning; know when architecture must shift to reduce data crossing the broker.
- Design a concise message contract holding work identity, version, and correlation without turning opaque IDs into "data access passwords."
- Enforce authentication, authorization, TLS, encryption at rest, secret protection, and version/snapshot checks at the exact manager–worker boundary.
- Design retries, idempotency, DLQs, retention, auditing, and logging so data never leaks when jobs fail or restart.
- Weigh trade-offs among security, throughput, network, DB connections, and recoverability for large Spring Batch workloads.
- Build a security test suite and incident runbook when a message is found to contain sensitive data.

## 1. Context: A Message Gets Copied More Times Than You Think

In the **SPRING_BATCH_SCALING_OPERATIONS** module, teams scale Spring Batch from one JVM to multiple workers across hosts. A common approach uses middleware like RabbitMQ or Kafka to dispatch work to workers.

Suppose the manager processes orders and sends a message:

~~~json
{
  "jobExecutionId": 1204,
  "chunkId": "chunk-0042",
  "customerName": "Example Customer",
  "phone": "0900000000",
  "email": "example.invalid@example.com",
  "paymentToken": "demo-token-not-real",
  "shippingAddress": "Example Address",
  "amountMinor": 250000
}
~~~

Those values are **synthetic dummy data**, yet the structure illustrates a design flaw: personal info and a payment token are packed into a work-dispatch message. Even if developers only wanted "workers to run faster," that message passes through many systems:

~~~mermaid
flowchart LR
    M["Manager / source"] --> P["Publisher & serializer"]
    P --> Q["Broker request queue / log"]
    Q --> W["Worker JVM"]
    W --> R["Reply message"]
    Q -. "Retry / redelivery" .-> RT["Retry queue / topic"]
    Q -. "Failure" .-> DLQ["DLQ & replay tooling"]
    P -. "Debug / tracing" .-> LG["Logs / APM / metrics"]
    W -. "Exception / tracing" .-> LG
    RT -.-> BK["Backup / retention"]
    DLQ -.-> BK
    Q -.-> BK
~~~

It only takes one component enabling body debug logging or a DLQ retaining failed requests too long for sensitive data to sit in places never hardened for customer records.

**Core principle:** *Never send sensitive data across middleware when the work can be described by an identifier/manifest and workers fetch data from an authorized source.* When an architecture genuinely must transport sensitive data, enforce risk reviews, field minimization, encryption/authorization, and proper retention/deletion—never claim "TLS is enough."

## 2. What Data Counts as Sensitive?

Depending on the domain, sensitive data spans both technical secrets and user data:

| Category | Examples | Risk If Placed in Broker |
| --- | --- | --- |
| **Secrets/credentials** | DB passwords, API keys, OAuth access/refresh tokens, private keys, bearer tokens | Account/system compromise; critical severity |
| **Personally identifiable info** | Full names, emails, phones, addresses, national ID numbers | Identity exposure, data protection violations |
| **Financial data** | Account numbers, payment tokens, detailed transaction records | Fraud, transaction leakage, compliance risk |
| **Health or domain-sensitive data** | Lab results, care records | High-impact personal harm on leakage |
| **Sensitive internal data** | Pricing formulas, strategic datasets, sensitive partition keys | Trade secret leakage |
| **Linkable identifiers** | Customer IDs, tenant IDs, order IDs, object keys containing customer names | Can still link back to individuals or leak system structure |
| **Operational metadata** | Hostnames, stack traces, DB URLs, file paths, trace attributes | Exposes infrastructure layout or data inside exceptions |

Data labeled **pseudonymized** or replaced with an ID is not automatically anonymous. A `customerId` can be reversed to a customer in another system; an `orderId` can reveal business relationships when joined with logs.

Above all, keep **credentials** out of messages in any form. "Encrypting the password and sending it to the worker" is usually the wrong pattern: workers should obtain access through their own **workload identity and secret manager**, not per-request credentials.

### Context-Dependent Sensitivity

A string like `orders/2026-11-25/shard-0002` may be less sensitive than a raw customer list, yet still reveals run dates and data layout. A reference embedding a tenant name or email in a path becomes identifying info. When assessing messages, evaluate **linkability, who has read access, and retention duration**, not merely whether a field is named `password`.

## 3. Data Flow and Threat Model

Before choosing JSON/Avro/Protobuf or enabling TLS, map **everywhere data travels and rests**:

| Boundary | Who Can Observe Data? | Controls Required |
| --- | --- | --- |
| Manager heap → serializer | App code, debug agents, heap dumps | Data minimization, restrict dumps, never log payloads |
| Publisher → broker | Network path, broker endpoints | TLS, certificate verification, authentication |
| Broker queue/log/disk | Broker admins, storage/backup operators, service principals | ACLs, encryption at rest, retention, audits |
| Broker → worker | Consumers per subscription/queue binding | Consumer ACLs, mTLS/SASL as appropriate, topic/queue isolation |
| Worker deserialize → DB/API | Worker process and dependencies | Principal/tenant authZ, input validation, least privilege |
| Retry/DLQ/replay | Operators and diagnostic tools | Masking, access controls, short retention, controlled replay |
| Logs, metrics, traces, alerts | Observability stack and notification targets | Keep raw payloads, secrets, and PII out of labels/spans |
| Backups/snapshots/exports | Backup operators, object storage, test environments | Encryption, access controls, retention limits, deletion |

A **realistic threat model** must consider misconfigured consumer subscriptions, compromised service accounts, overly broad broker admin permissions, failed messages pasted into support tickets, DLQs copied to staging, long-lived backups, replayed stale requests, and object storage paths no longer pointing to the original snapshot.

### One Mandatory Design Question

If **broker operations staff** can inspect payloads directly, do they need to see customer names, payment tokens, or sensitive records to do their job?

- If **no**, keep those fields out of the broker altogether.
- If **unavoidable**, enforce technical controls blocking unauthorized inspection, defining who holds decryption keys and when decryption occurs.
- If they only need to know **which partition ran**, a `workRef` or `stepExecutionId` suffices for orchestration and drastically shrinks exposure.

## 4. Data Minimization: Send "Work to Do," Not Source Data

Instead of shipping full orders, the manager sends a **reference** so workers fetch data from an authorized source:

~~~json
{
  "messageType": "partition-work-request",
  "schemaVersion": 1,
  "workRef": "39166b71-09d9-4eb9-9b68-1df0d0f40566",
  "operationKey": "snapshot-20261125:partition-0042",
  "stepExecutionId": 5678
}
~~~

This is an **illustrative application-defined contract**, **not the default wire format** of `StepExecutionRequest` in Spring Batch Integration.

A minimal message may include:

- **`messageType`**: lets handlers route the work type.
- **`schemaVersion`**: governs decoders and rolling upgrades.
- **`workRef`**: opaque ID pointing to an assignment/manifest in durable storage.
- **`operationKey`**: logical key for dedup/correlation of **the same work**, never used as an access password.
- **`stepExecutionId`**: technical identifier when required by the protocol.

It carries **no** customer names, addresses, payment tokens, connection strings, DB passwords, PDFs, or large binary blobs.

### Is a "Reference" Automatically Safe?

**Not automatically.** If any worker possessing `workRef` can read every record, the reference becomes a **bearer capability** exposing the system to IDOR / broken object-level authorization.

A sound design requires:

1. Unpredictable opaque IDs **to reduce info leakage**, while **never treating randomness as authorization**.
2. Workers authenticated via **a service identity independent of the message**.
3. The data source verifying authorization to read `workRef` against principal, tenant/scope, and assignment state.
4. `workRef` belonging to a pinned snapshot/manifest still valid for restarts per policy.
5. Returning only records the worker is authorized for—never letting a `customerId`/`path` inside a message widen access.
6. Access audit logs detailed enough for investigations without logging sensitive contents.

An **opaque ID grants zero implicit authority** when the server always checks authorization. If the system uses signed URLs or capability tokens, that token is a **credential** requiring short TTL, tight scoping, and dedicated handling—never call it "safe because it's just a URL."

## 5. Remote Partitioning vs. Remote Chunking: Payload Security Differences

| Spring Batch Model | Who Reads Items from Source? | Typical Message | Ability to Keep PII Out of Broker |
| --- | --- | --- | --- |
| Local partitioning | Worker threads in same JVM | No broker needed for assignments | Avoids broker transit for assignments |
| **Remote partitioning** | Worker JVM per partition | `StepExecution` ID or assignment range/ref | **Usually easier**: sends metadata, worker reads from source |
| **Remote chunking** | Manager reads, sends item chunks | Payloads carry items and replies | Harder when items hold PII; requires redesign or payload protection |
| Custom reference-based protocol | Worker resolves object/manifest by ID | Tiny work reference | Shrinks payload exposure, yet requires self-managed auth/restarts |

### Remote Partitioning: Advantage When Keeping Sensitive Payloads Off the Broker

~~~mermaid
flowchart LR
    P["Manager / Partitioner"] --> Q["Broker: stepExecutionId / workRef"]
    Q --> W1["Worker A"]
    Q --> W2["Worker B"]
    W1 --> A["Manifest / source API with authZ"]
    W2 --> A
    A --> DB["Sensitive data source"]
    W1 --> O["Target DB"]
    W2 --> O
~~~

The manager assigns data slices and workers **read the source themselves**. Dispatch messages can contain only sanitized IDs/bounds; sensitive data never crosses the request broker. Still, enforce which worker may read which slice via `StepExecutionContext` and source permissions; if every worker shares one broad service credential reading all tenants, **the security boundary stays wide open**.

### Remote Chunking: Items Actually Traverse Middleware

~~~mermaid
flowchart LR
    M["Manager: ItemReader → Chunk"] --> B["Broker request: item chunk"]
    B --> W["Worker: process/write"]
    W --> R["Reply channel"]
    R --> M
~~~

If the manager's `ItemReader` returns a `CustomerRecord` containing names, ID numbers, emails, or tokens and dispatches the whole object, **sensitive payloads have crossed the broker**. You cannot "fix" that merely by omitting fields on the reply.

Options:

1. **Minimize at the source:** if workers only need `orderId`, strip unused fields before serialization. Test minimization explicitly rather than passing raw entities and hoping converters filter them.
2. **Redesign around references:** if workers can query the source by ID, consider **remote partitioning** or a reference-based protocol; redesign reader ownership, checkpoints, and transactions accordingly.
3. **Controlled sensitive payloads when unavoidable:** restrict fields, enforce TLS, ACLs, encryption at rest, and when needed **application-level payload encryption**, governing retention, logs, and DLQs.
4. **Consider local processing:** if policy forbids data leaving a secure enclave, local partitioning or multi-threaded steps may beat scaling across a broker.

Remote chunking can deliver high throughput for CPU/IO-heavy worker logic, yet switching models solely to "keep PII out of messages" requires evaluating source splitting and multi-worker query overhead.

## 6. Designing an Authorized Reference Architecture

A reference architecture:

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Middleware
    participant W as Worker
    participant A as Manifest API / DB
    participant D as Business DB
    M->>A: Create assignment in immutable snapshot
    A-->>M: workRef (opaque UUID)
    M->>Q: Publish workRef + operationKey (no PII)
    Q->>W: Deliver workRef
    W->>A: Resolve(workRef, worker principal)
    A->>A: Check authZ/scope/version/expiry
    A-->>W: Valid source locator and metadata
    W->>D: Read source, process/write in transaction
    W-->>M: Result ID / status without sensitive data
~~~

**Four protection boundaries:**

- **Manager → broker:** payloads hold only minimal metadata safe for the consumer audience.
- **Broker → worker:** workers receive identifiers only, zero secrets from requests.
- **Worker → source:** source checks worker authorization against `workRef` and tenant/assignment, not merely key existence.
- **Worker → destination:** writes run inside transactions with business-key idempotency and scoped permissions, never granting global cross-tenant write access.

### Example PostgreSQL Manifest Schema

~~~sql
CREATE TABLE batch_work_manifest (
    work_ref UUID PRIMARY KEY,
    snapshot_id VARCHAR(100) NOT NULL,
    source_resource VARCHAR(400) NOT NULL,
    tenant_id VARCHAR(100) NOT NULL,
    allowed_principal VARCHAR(200) NOT NULL,
    source_version VARCHAR(100) NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    status VARCHAR(30) NOT NULL
);

CREATE INDEX idx_work_manifest_principal
    ON batch_work_manifest(allowed_principal, snapshot_id, status);
~~~

This table models an **assignment contract**, not replacing `JobRepository` metadata. `source_resource` may be a sensitive location, so **keep it inside the protected DB** rather than copying it into messages or logs. `source_version`/checksums guarantee contents stay immutable across restarts.

A scoped resolution query:

~~~sql
SELECT snapshot_id, source_resource, source_version, tenant_id
FROM batch_work_manifest
WHERE work_ref = :workRef
  AND allowed_principal = :authenticatedPrincipal
  AND status IN ('ASSIGNED', 'RUNNING')
  AND expires_at > CURRENT_TIMESTAMP;
~~~

`:authenticatedPrincipal` must come from **the worker's authenticated identity**, never from a `workerName` field inside the message. In complex multi-tenant/RBAC environments, ACL tables, row-level security, or a policy service must reflect true permissions.

**Limits of expiry:** an assignment whose TTL expires while a job needs restarting may fail recovery. Pair TTLs with snapshot retention, audited assignment renewal, and `JobInstance` lifecycle rules rather than setting infinite TTLs "just in case batch runs long."

## 7. Java 17: Minimal Message DTO Validated Before Publishing

The example below uses Java 17 for validation, containing no names, addresses, or tokens. This message is an **application-defined contract**, not native Spring Batch Integration JSON.

~~~java
import java.util.Objects;
import java.util.UUID;

public record SafeWorkRequest(
        String messageType,
        int schemaVersion,
        UUID workRef,
        UUID operationId,
        long stepExecutionId) {

    public SafeWorkRequest {
        if (!"partition-work-request".equals(messageType)) {
            throw new IllegalArgumentException("Unexpected message type");
        }
        if (schemaVersion != 1) {
            throw new IllegalArgumentException("Unsupported schema version");
        }
        Objects.requireNonNull(workRef, "workRef");
        Objects.requireNonNull(operationId, "operationId");
        if (stepExecutionId <= 0) {
            throw new IllegalArgumentException(
                    "Invalid stepExecutionId");
        }
    }

    public static SafeWorkRequest create(
            UUID persistedWorkRef,
            UUID persistedOperationId,
            long stepExecutionId) {
        return new SafeWorkRequest(
                "partition-work-request",
                1,
                persistedWorkRef,
                persistedOperationId,
                stepExecutionId);
    }
}
~~~

`workRef` is created and persisted when the **assignment** is finalized—never regenerated arbitrarily on broker redeliveries. `operationId` represents a **persisted logical operation**, not a fresh UUID on every retry. `stepExecutionId` ties into Batch metadata when needed by the framework/protocol.

Example serializing the message with Jackson without adding business payloads:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Objects;
import java.util.UUID;

public final class SafeWorkMessageCodec {
    private static final ObjectMapper JSON = new ObjectMapper();

    public static byte[] encode(SafeWorkRequest request) throws Exception {
        Objects.requireNonNull(request, "request");
        byte[] bytes = JSON.writeValueAsBytes(request);

        // Illustrative cap; measure and tune for your actual middleware.
        if (bytes.length > 4096) {
            throw new IllegalArgumentException(
                    "Unexpectedly large work message");
        }
        return bytes;
    }

    public static SafeWorkRequest decode(byte[] bytes) throws Exception {
        if (bytes == null || bytes.length == 0
                || bytes.length > 4096) {
            throw new IllegalArgumentException(
                    "Invalid work message size");
        }
        return JSON.readValue(bytes, SafeWorkRequest.class);
    }
}
~~~

The second snippet uses `SafeWorkRequest` from the first. In real systems, consumers must still authenticate the message source and check **authorization** of `workRef` during resolution; DTO validation cannot replace those. When wiring producers/consumers via Spring Integration, ensure converters match the version/codec and route malformed messages without endless retries.

**Important:** even `System.out.println(request)` prints every field of a record. Even though this illustrative request holds no PII, enforce allowlisted logging rather than assuming future DTO `toString()` outputs stay safe.

### Things That Must Never Enter a DTO

~~~java
// Illustrative anti-pattern; never use in an application.
record UnsafeWorkRequest(
        UUID workRef,
        String dbPassword,
        String customerEmail,
        String paymentToken,
        byte[] fullDocumentBytes) {}
~~~

Never ship `dbPassword` or `paymentToken` inside messages even when lightly obscured with Base64. **Base64 is encoding, not encryption.**

## 8. Workers Must Authenticate and Authorize Data Reads

A worker must never assume every `workRef` from an "internal" queue is authorized. Queues/topics can suffer mis-publishes, over-privileged accounts, or old messages replayed into the wrong environment.

Worker design should separate three steps:

1. **Authenticate**: establish process identity via workload identity, mTLS, or trusted service principal.
2. **Authorize**: confirm the principal may process `workRef`, its tenant/snapshot, and the target resource.
3. **Execute**: resolve the source, verify version/checksum, open a transaction, and run business logic.

An application contract sketch:

~~~java
import java.util.UUID;

record WorkAssignment(
        String snapshotId,
        String sourceResource,
        String sourceVersion) {}

interface AssignmentResolver {
    WorkAssignment resolveAuthorized(
            UUID workRef,
            String authenticatedPrincipal);
}

final class WorkerDispatcher {
    private final AssignmentResolver resolver;

    WorkerDispatcher(AssignmentResolver resolver) {
        this.resolver = resolver;
    }

    WorkAssignment prepare(
            SafeWorkRequest request,
            String authenticatedPrincipal) {
        if (authenticatedPrincipal == null
                || authenticatedPrincipal.isBlank()) {
            throw new SecurityException("Worker is not authenticated");
        }

        return resolver.resolveAuthorized(
                request.workRef(), authenticatedPrincipal);
    }
}
~~~

`authenticatedPrincipal` must come from the security/runtime layer, **never directly from the JSON payload**. `AssignmentResolver` implementations must enforce DB/ACL/RLS checks like the query in Section 6.

If `sourceResource` is an object key or URL, the resolver must also verify allowed buckets/hosts/prefixes and object versions to stop path traversal and SSRF. Grant workers read permissions scoped strictly to their slice; **unpredictable identifiers never replace authorization checks**.

## 9. When Using Spring Batch `StepExecutionContext`

In remote partitioning, the manager can put input keys/ranges in `StepExecutionContext` for `@StepScope` binding on workers. This aids restarts, yet context entries must be classified carefully:

| Safe to Put in Context | Avoid or Scrutinize |
| --- | --- |
| `workRef`, PII-free logical `inputKey`, vetted ID ranges | `accessToken`, `dbPassword`, broad signed URLs |
| `snapshotId`/`manifestVersion` | Customer names, emails, addresses |
| Small `ItemStream` checkpoints | Lists of millions of records or document blobs |
| File indices/offsets or versions | `Connection` objects, HTTP clients, Spring beans |
| Well-defined correlation IDs | Raw exception stacks carrying sensitive SQL parameters |

Example worker reading `workRef` from context:

~~~java
@Bean
@StepScope
MyPartitionReader partitionReader(
        @Value("#{stepExecutionContext['workRef']}") String ref,
        AssignmentResolver resolver,
        WorkerIdentity identity) {

    if (ref == null || ref.isBlank()) {
        throw new IllegalArgumentException("Missing workRef");
    }

    UUID workRef = UUID.fromString(ref);
    WorkAssignment assignment =
            resolver.resolveAuthorized(
                    workRef, identity.authenticatedPrincipal());

    // MyPartitionReader is an illustrative application component.
    return new MyPartitionReader(assignment);
}
~~~

This is a **conceptual wiring snippet** assuming application-defined `MyPartitionReader`/`WorkerIdentity`, not built-in Spring Batch classes. Real reader beans must implement `ItemReader`/`ItemStream` properly for checkpointing. Add project-appropriate Spring/UUID imports.

**Note:** `ExecutionContext` is serialized and durably persisted in `JobRepository`, so putting secrets there under the excuse "it doesn't cross the broker" is still unsafe. Metadata DBs, backups, `JobExplorer`, and ops tools must also be protected.

## 10. TLS, Encryption at Rest, and Payload Encryption: Three Different Layers

| Control | What It Protects | What It Does Not Solve |
| --- | --- | --- |
| **TLS** between client and broker | Eavesdropping/tampering in transit on protected links | Broker still sees plaintext once received |
| **Encryption at rest** on broker/storage/backups | Data sitting on disks and storage media | Authorized broker accounts reading messages still see plaintext |
| **Application-level authenticated encryption** | Payload encrypted before publish, decrypted only by authorized key-holding workers | Does not stop authorized workers from logging plaintext; does not fix ACLs or idempotency |
| **Tokenization/reference-only** | Keeps real values out of messages | Tokens/IDs can still link or turn into bearer capabilities without authZ |
| **Broker ACLs/authorization** | Who may publish/subscribe/replay on queues/topics | Does not scrub data already leaked to logs/backups |
| **Data retention/deletion** | Limits how long messages persist | Does not protect messages while still accessible |

When sensitive payloads **cannot be eliminated**, consider application-layer encryption using a trusted library's AEAD algorithm (such as AES-GCM) with **never-reused nonces per key**, KMS/vault key management, and versioned key rotation. Never invent custom cryptography or treat Base64/XOR as "security."

An envelope encryption flow typically includes:

~~~text
Producer:
  - Fetch data key from KMS/secret infrastructure per policy
  - AEAD-encrypt minimized payload with appropriate context/AAD
  - Publish ciphertext + key identifier + non-sensitive metadata

Broker:
  - Stores/transports ciphertext only
  - Still requires TLS, ACLs, retention, and metadata protection

Worker:
  - Authenticate service identity
  - Verify permission to fetch/decrypt key
  - Verify AEAD tag; reject tampered payloads
  - Decrypt inside minimal processing scope; never log plaintext
~~~

Key retention policies must cover **retries, DLQ replays, and restarts**. Deleting keys too early renders historical messages undecryptable; keeping keys forever raises exposure risk. Balance data protection and deletion against business windows and compliance rules.

Encrypting payloads does not exempt brokers, consumers, or `JobRepository` from access controls. Headers, timing, message sizes, partition names, and correlations can still leak sensitive metadata.

## 11. Secrets Must Come from Runtime Identity, Never Messages

Common mistake:

~~~json
{
  "workRef": "39166b71-09d9-4eb9-9b68-1df0d0f40566",
  "databaseUsername": "batch_worker",
  "databasePassword": "demo-password-not-real",
  "apiToken": "demo-token-not-real"
}
~~~

Even with dummy strings, this design creates two new leak surfaces: **broker storage** and **every consumer authorized on the queue**. Every retry/replay also carries those credentials, making revocation painful.

Proper approach:

- **Worker service accounts / workload identities** receive environment-scoped permissions.
- **Secret managers / KMS** or protected runtime configs supply required credentials.
- **RBAC/ACLs** restrict which workers may call APIs, read buckets, query manifests, or write target tables.
- **Rotating credentials** never require resending messages; workers pick up fresh secrets via runtime mechanisms.
- **Short-lived credentials** stay inside proper auth boundaries; never copy them into brokers, `ExecutionContext`, or logs.

In Kubernetes, placing a secret or service account into a pod does not make it secure automatically. Govern API permissions, mounts, env exposure, audits, and workload scopes. Avoid sharing one cluster-wide admin service account across all workers if unnecessary.

## 12. Headers, Correlation, Logs, and Traces Can Leak Too

Sometimes teams strip PII from JSON bodies yet place `customerEmail` into the `correlationId` header or log it inside exceptions:

~~~text
# Don't:
correlationId = customer-12345@example.com
metric label  = orderId:987654321
log message   = "Failed order " + entireOrder.toString()

# Do:
correlationId = opaque operation UUID
metric label  = messageType + schemaVersion + errorCategory
log fields    = event, operationId, partitionName, status, duration
~~~

Especially avoid putting high-cardinality `customerId`, `orderId`, emails, or `workRef` into **per-item time-series metric labels**. That both leaks data and explodes metric cardinality.

### Allowlisted Logging Without Calling `toString()` on Payloads

~~~java
import java.util.logging.Logger;

public final class SafeWorkLog {
    private static final Logger LOG =
            Logger.getLogger(SafeWorkLog.class.getName());

    public static void accepted(SafeWorkRequest work) {
        // Log only vetted fields; never log raw body or toString().
        LOG.info(() -> String.format(
                "event=work_accepted type=%s schema=%d step=%d",
                work.messageType(),
                work.schemaVersion(),
                work.stepExecutionId()));
    }
}
~~~

Even `stepExecutionId` may correlate to sensitive jobs in some organizations. Restrict log access and define explicit allowlists. In high-sensitivity environments, log only an opaque request correlation or controlled hashed reference.

### Exceptions and APM

- Never log raw JSON payloads inside `JsonProcessingException` if the exception embeds input snippets.
- Never log SQL statements with full bind values when binds hold PII.
- Disable or cap APM "capture HTTP request body" / "capture messaging payload" along sensitive data paths.
- In distributed tracing, propagate only needed trace context; keep PII fields out of span attributes and baggage.
- In alerts/tickets/emails, include error codes and links to access-controlled tools instead of attaching raw DLQ payloads.

## 13. Retry Queues and Dead Letter Queues Are Major Leak Surfaces

A failed message does not vanish when a worker throws an exception. Depending on middleware and policy, it may:

1. Be requeued/redelivered multiple times.
2. Be copied to a delayed retry queue/topic.
3. Move to a **Dead Letter Queue/Topic (DLQ)**.
4. Be exported for debugging or replay.
5. Sit on disk/backups far longer than the job's lifetime.

If the original message held PII, **every one of those copies can retain PII**.

| Step | Safeguard |
| --- | --- |
| Publish request | Keep sensitive payloads out whenever possible; allowlist fields |
| Retry | Preserve `workRef` and operation key; cap attempts and delays |
| DLQ | Dedicated ACLs, never expose raw on dashboards/tickets, bounded retention |
| Replay | Authorized operators only, audited, never mint arbitrary new operation keys |
| Debug | Use synthetic/redacted fixtures; never copy production payloads |
| Backup | Encryption, least privilege, retention limits, deletion workflow |
| Cleanup | Cover original queues/logs, retries, DLQs, backups, and downstream exports |

**Never blindly purge a DLQ to "clean up PII" if messages represent unprocessed work**: you risk losing business data. Determine which messages committed, which need replay, whether payloads can be swapped for references, or what special handling applies, then follow audited runbooks.

### Observing Backlogs Safely

Metrics should focus on:

- `request_ready_messages`, `request_inflight_messages`.
- `retry_attempts_total`, `dlq_messages`.
- `oldest_message_age_seconds`.
- `unique_business_items_committed_per_second`.
- `worker_db_connection_pending`, `broker_storage_usage`.

Names are **suggestions**, not guaranteed out-of-the-box exports from Spring Batch, RabbitMQ, Kafka, or Micrometer. Dashboards do not need customer profiles to measure throughput or spot bottlenecks.

## 14. Retention, Right to Know, and Data Lifecycle

No single retention threshold fits every enterprise. Still, a distributed batch system needs concrete answers to:

- How long are requests/replies kept in the broker? How long in retry/DLQ?
- Does Kafka retention keep old records after consumers commit offsets?
- Where are backups/snapshots stored, for how long, and who can restore them?
- When a customer requests data correction or erasure, what policy governs stale messages and pipeline copies?
- If a worker resolves a reference to a deleted or revoked object, how should it fail per policy?
- Can jobs restart days later; how long must snapshots/manifests remain intact?
- Should retention be shortened for sensitive sources, or should reference-only designs minimize copies?

Data **no longer in the ready queue** can still persist in Kafka retained logs, reply queues, DLQs, or backups. Advancing a consumer offset or "consumer commit" does not immediately erase physical bytes.

With a reference-only pattern, revoking read access at the source shrinks exposure even if IDs linger in the broker, though IDs still need governance and can leak business relationships. Deleting/revoking sources before a job finishes breaks restarts; align business lifecycles and retention clearly.

## 15. Retry, Idempotency, and Correctness When Workers Lose Connection

Data protection cannot be separated from correctness: when a worker commits data yet loses its reply, the manager may resend the same `workRef`/partition.

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant W as Worker A
    participant D as Business DB
    participant W2 as Worker B
    M->>Q: workRef K / operationId O
    Q->>W: Deliver K
    W->>D: Commit business effects of K
    Note over W,M: Worker dies / reply or ACK lost
    Q->>W2: Redeliver same K, O
    W2->>D: Attempt to write records
    D-->>W2: Unique key / UPSERT / ledger stops duplicates
    W2-->>M: Status of K / O
~~~

If each retry generated a new reference/`operationId`, technical deduplication keys would break down. Therefore:

- `workRef` and `operationId` must be persisted and reused for the same logical work.
- Writers use stable **business keys**; a `stepExecutionId` can change across restarts/reprocesses and is insufficient as the sole business key.
- Never run `UPDATE total = total + :amount` without a ledger/dedup guard when replays can occur.
- On timeout, confirm the old worker stopped or enforce ownership/fencing if two workers risk writing concurrently.
- A `"SUCCESS"` reply never replaces reconciling actual business output.
- Never strip `snapshotId`/correlation needed for dedup/restarts just to scrub PII from the broker; substitute non-sensitive logical IDs backed by persisted mappings.

PostgreSQL example:

~~~sql
CREATE TABLE processed_order (
    snapshot_id VARCHAR(100) NOT NULL,
    order_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    result_code VARCHAR(30) NOT NULL,
    PRIMARY KEY (snapshot_id, order_id)
);
~~~

~~~sql
INSERT INTO processed_order(
    snapshot_id, order_id, source_version, result_code
)
VALUES (:snapshotId, :orderId, :sourceVersion, :resultCode)
ON CONFLICT (snapshot_id, order_id) DO UPDATE
SET source_version = EXCLUDED.source_version,
    result_code = EXCLUDED.result_code
WHERE processed_order.source_version < EXCLUDED.source_version;
~~~

This illustrates idempotent **versioned final row state**; triggers, outboxes, payment APIs, or emails still need separate side-effect guards. Sensitive data should be queried from the protected source and only persisted in fields the business strictly requires.

## 16. Sizing: How Much Does Shrinking Payloads Help and What Are the Trade-offs?

Suppose a manager publishes **150 chunk requests/s**, averaging **256 KiB** each when carrying raw records. Sending only `workRef`/IDs in a reference-based design might average around **512 bytes** (illustrative numbers).

~~~text
Raw payload rate       = 150 × 256 KiB/s = 38,400 KiB/s
                       ≈ 37.5 MiB/s

Reference payload rate = 150 × 512 B/s
                       = 76,800 B/s ≈ 75 KiB/s

During a 10-minute backlog of 30,000 messages:
Raw request payload    ≈ 30,000 × 256 KiB ≈ 7.32 GiB
Reference payload      ≈ 30,000 × 512 B ≈ 14.65 MiB
~~~

These are **payload estimates** excluding broker metadata, replication, retry copies, compression, retention, and indexes. Payload savings can be dramatic, yet **are not free**:

- Workers must call the source/manifest to fetch data.
- If every `workRef` triggers many tiny queries, the source DB/API can overload.
- Object storage/network traffic between workers and sources can spike.
- Workers may need fresh connections or batched fetches.
- Snapshots/versions must be pinned so every worker and restart sees identical data.
- Extra authorization checks and auditing are needed at the source.

Hence, never look solely at broker message size and declare the system faster. Measure **useful business item throughput**, end-to-end latency, broker usage, source I/O, pending DB pool waits, and restart behavior.

### When to Keep Remote Chunking?

When only the manager has a reader and multiple workers cannot reach the source directly, remote chunking can remain sensible. When items must be shipped, strip fields with dedicated DTOs, enforce data minimization, and apply appropriate encryption/operational policies—**never drop needed business fields** and produce wrong outcomes.

When the source splits cleanly by range, file, or tenant and workers can reach it, **remote partitioning** is usually the natural way to keep broker messages down to IDs/assignments.

## 17. Mandatory Security Testing Before Production

Simply "not sending passwords" is not enough. Prove controls through testing:

| Test | Scenario | Expected Result |
| --- | --- | --- |
| **Payload allowlist** | Serialize sample request from PII-rich source | Broker request contains zero PII/secret fields |
| **Header audit** | Populate trace/correlation | No emails, ID numbers, or tokens |
| **DLQ/retry** | Deliberately inject poison message | Copies contain no forbidden data; ACLs/retention match policy |
| **Logging** | Deserialization failure, DB timeout, worker crash | No raw payloads, SQL binds, or credentials dumped |
| **Worker authZ** | Worker for tenant A submits tenant B's `workRef` | Rejected even with a valid UUID |
| **IDOR** | Try valid yet unauthorized `workRef` | Never leaks source locators or data |
| **TLS/authN** | Untrusted client cert or bad identity | Connection/access denied |
| **At-rest/backup** | Inspect broker storage and backup policies | Encryption, ACLs, and retention enforced |
| **Secrets** | Rotate credentials while backlog exists | Workers fetch fresh secrets via runtime; messages carry zero secrets |
| **Reference expiry** | Restart after long wait | Policy-driven renewal or clear recovery error |
| **Idempotency** | Commit DB then drop reply | Replay produces zero duplicate effects |
| **Source drift** | Object at key changes with different version | Worker detects mismatch instead of silently processing new data |
| **Scaling** | Scale 1 → 2 → 4 → 8 workers | Stays within DB/source quotas without widening permissions |
| **Observability** | Dashboards, error trackers, traces, tickets | Zero secrets/PII in labels/baggage/bodies |
| **Disaster recovery** | Restore broker/repository backups | Access controls remain intact; zero copies leak to test envs |

### Automated Test to Block Forbidden Payload Fields

JUnit 5 example serializing `SafeWorkRequest`. The test checks an illustrative field list; real projects should enforce a **schema allowlist** rather than simple string checks:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class SafeWorkRequestTest {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void payloadUsesOnlyApprovedFields() throws Exception {
        SafeWorkRequest request = SafeWorkRequest.create(
                UUID.fromString("39166b71-09d9-4eb9-9b68-1df0d0f40566"),
                UUID.fromString("fc71ef82-ad2e-497f-968a-52ff0e43a6d1"),
                5678);

        JsonNode root = mapper.readTree(
                mapper.writeValueAsBytes(request));

        Set<String> approved = Set.of(
                "messageType", "schemaVersion",
                "workRef", "operationId", "stepExecutionId");

        root.fieldNames().forEachRemaining(
                name -> assertTrue(approved.contains(name)));

        assertEquals(approved.size(), root.size());
        assertFalse(root.has("customerEmail"));
        assertFalse(root.has("dbPassword"));
        assertFalse(root.has("paymentToken"));
    }
}
~~~

This test verifies **the shape of the illustrative DTO**, not that every field value is non-sensitive. Real systems also need schema reviews, redaction, dependency scanning, real-broker end-to-end tests, and checks across all request/reply/DLQ converters.

### Business and Performance Validation After Architecture Changes

1. Run a single-worker baseline with a pinned snapshot, recording `JobExecution` duration, throughput, and checksums.
2. Run the new `workRef` design, confirming every partition reads the right source under authorization.
3. Inject faults between DB commit and broker reply; restart with identifying `JobParameters` and verify idempotent writers.
4. Confirm new workers still resolve manifests/versions after crashes and rolling deploys.
5. Increase concurrency and measure DB pools, source I/O, broker backlogs, and CPU to locate new bottlenecks.
6. Reconcile output by business key/version rather than trusting `COMPLETED` status alone.

## 18. Runbook When Messages Are Found Containing Sensitive Data

If a production topic/queue or DLQ is discovered holding passwords, tokens, or unapproved PII, execute a clear incident response:

1. **Assess scope and impact:** which fields, how many messages, which environments, queues/topics, versions, and time window.
2. **Stop new copies cleanly:** disable unsafe publish paths or switch to minimal payloads without dropping uncommitted work.
3. **Protect evidence and access:** restrict operator/consumer access, audit reads, and never paste raw payloads into insecure chats or tickets.
4. **If credentials leaked:** revoke/rotate via secret management and check access logs—never stop at deleting messages.
5. **Trace all copies:** primary queues/logs, in-flight, retries, DLQs, broker backups, object exports, observability tools, and staging environments.
6. **Choose safe remediation:** retention adjustments, purge/revocation, migration to `workRef`, or re-encryption per secure workflow.
7. **Preserve job correctness:** for each message, determine whether it committed, needs replay, and whether operation keys/checkpoints remain valid.
8. **Check legacy workers:** prevent two workers from concurrently processing the same `workRef` while changing routes/consumers.
9. **Business reconciliation:** unique keys, versions, side effects, missing/duplicate results.
10. **Prevent recurrence:** contract allowlists, serializer tests, log sanitization, DLQ ACLs/retention, and code reviews when adding DTO fields.

Never promise "purging the queue erased every copy": broker disks/retention, backups, and logs may still retain data. Incident notifications and legal obligations depend on organizational policies and applicable laws; this lesson does not substitute for formal compliance counsel.

## 19. Scenario Exercise

A Spring Batch remote chunking system imports **4 million transactions in 2 hours**. The manager emits 100 chunks/s, each holding 250 items. Each item contains `customerEmail`, `shippingAddress`, `bankAccount`, `amountMinor`, and `orderId`. RabbitMQ has a retry queue and DLQ; workers share a single DB service account authorized to read all tenants.

The team proposes three options:

- **A:** Keep the message unchanged and enable TLS between manager and broker.
- **B:** Remove email from logs, while still sending full items to the broker/DLQ.
- **C:** If the source can be split, switch to remote partitioning so the manager sends `workRef` and workers read the snapshot via scoped identity. Where remote chunking remains required, send minimal fields only and protect payloads and all queues per policy.

**Questions:**

1. Why does option A fail the principle of not sending sensitive data in messages?
2. Which risk does B mitigate, and which risks remain?
3. How does C reduce broker payloads, and what new bottlenecks can it introduce?
4. Is an unpredictable UUID `workRef` enough to authorize a worker to read any data?
5. If the DLQ retains copies for 30 days, can you claim a request vanished once the consumer ACKs it?
6. When a worker commits yet loses its reply, how must `workRef` replays be protected?
7. If an average serialized chunk is 128 KiB, how many MiB of payload do 10,000 backlogged messages occupy?
8. If sending only 512 B per reference, roughly how many MiB of payload do 10,000 messages occupy?
9. What tests prove `bankAccount` never appears in **bodies, headers, DLQs, or logs**?

### Suggested Answers

- **(1)** TLS only protects **in transit**; the broker still receives/stores plaintext, visible to admins, consumers, and DLQs.
- **(2)** B reduces log exposure, yet broker storage, retries/DLQs, backups, headers, and consumer permissions remain unprotected.
- **(3)** C shrinks broker payloads, yet increases worker source/manifest lookups, authZ checks, DB/API I/O, and snapshot management overhead.
- **(4)** No. A reference is merely an identifier; workers must authenticate and pass authorization checks for the resource/snapshot/tenant.
- **(5)** No. An ACK does not mean DLQs, Kafka retention, disk backups, or traces were purged.
- **(6)** Use stable operation IDs/business keys, idempotent writers, fencing/old-worker checks, and data reconciliation.
- **(7)** `10,000 × 128 KiB = 1,280,000 KiB = 1,250 MiB` of payload, excluding overhead.
- **(8)** `10,000 × 512 B = 5,120,000 B ≈ 4.88 MiB` of payload, excluding overhead.
- **(9)** Combine schema allowlist tests with real-broker/retry/DLQ integration tests, inspecting traces and logs with synthetic sensitive markers; verify access controls and retention too.

## Pre-Release Checklist

- [ ] Request/reply message bodies carry only approved fields; zero unnecessary tokens, passwords, or PII.
- [ ] Headers, correlations, trace baggage, and metric labels face the same strict scrutiny as bodies.
- [ ] Remote partitioning or reference-only designs evaluated whenever remote chunking would ship sensitive items.
- [ ] `workRef`/`inputKey` backs an immutable snapshot/manifest and embeds no sensitive tokens or secrets in URLs.
- [ ] Workers authorize from **authenticated principals**, never trusting self-declared tenants/roles in payloads.
- [ ] Brokers enforce TLS, authentication, topic/queue ACLs, encryption at rest, and appropriate backup policies.
- [ ] When sensitive payloads are unavoidable, risk assessments, encryption, and retention policies are in place.
- [ ] Workers pull credentials from runtime identity/secret managers, never from messages or `ExecutionContext`.
- [ ] Retries, DLQs, replays, and backups have explicit permissions, retention limits, audits, and incident procedures.
- [ ] Writers deduplicate replays by business key; lost ACKs/replies cause zero duplicate effects.
- [ ] Secret/PII leakage tests cover payloads, headers, DLQs, logs, traces, exports, and test environments.
- [ ] End-to-end job throughput, broker backlogs, source I/O, JDBC connections, and data correctness measured after architecture changes.

## References

- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): distinguishing multi-threaded steps, remote partitioning, and remote chunking.
- [Spring Batch Reference – Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): message channels, request/reply between manager and workers.
- [Spring Batch Reference – JobRepository and ExecutionContext](https://docs.spring.io/spring-batch/reference/domain.html): state/checkpoints, job/step lifecycles.
- [Spring Integration Reference](https://docs.spring.io/spring-integration/reference/): message conversion, headers, and middleware adapters.
- [RabbitMQ – Access Control](https://www.rabbitmq.com/docs/access-control): authentication/authorization and user permissions.
- [RabbitMQ – TLS Support](https://www.rabbitmq.com/docs/ssl): TLS between clients and broker.
- [Apache Kafka – Security](https://kafka.apache.org/documentation/#security): authentication, authorization, and encryption in transit.
- [OWASP Cheat Sheet – Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): keeping secrets out of source code and messages.
- [OWASP Cheat Sheet – Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): avoiding logging secrets and sensitive data.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): object-level authorization flaws and securing data-lookup APIs.

## Key Takeaway

**Keeping sensitive data out of messages is an architectural and data-lifecycle decision, not merely flipping on TLS or scrubbing a couple of log fields.** Whenever possible, managers send only a **work reference** pointing to a durable snapshot/manifest; workers authenticate, pass authorization, and fetch data from a protected source. Remote partitioning typically keeps item data off the broker, whereas remote chunking demands strict payload auditing or switching models. When sensitive payloads cannot be avoided, apply data minimization, encryption, ACLs, retention limits, secret management, and protection across every retry/DLQ/log copy. Above all, a reference is not authorization, TLS does not shield plaintext from authorized broker access, and security never replaces idempotent retry/restart mechanics. Scale up workers only after **security, correctness, and resource limits** have all been proven.
