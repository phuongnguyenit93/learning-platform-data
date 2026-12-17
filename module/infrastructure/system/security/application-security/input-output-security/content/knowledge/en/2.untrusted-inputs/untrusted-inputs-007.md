# Internal data still needs validation when trust boundaries change

In the `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY` module, untrusted data controls must follow the entire data lifecycle, from ingestion into the application through storage, forwarding, processing, and output. Data residing in a database, cache, message queue, or sent by an internal service does not automatically become trustworthy data. Whenever data crosses a new trust boundary, the application must re-evaluate its provenance, integrity, structure, usage permissions, and consumption context.

This topic focuses on a common design flaw: the system trusts data simply because it is already inside the infrastructure. For example, a worker reads a message from a queue and performs a privileged operation; a service takes `tenantId` from a legacy record; an API trusts an `isAdmin` field sent by another service; or a file already stored in storage is processed as if it were safe. Such flows can lead to privilege escalation, cross-tenant access, injection, malicious file processing, and data leakage.

## 1. A trust boundary is a boundary of trust and authority

A trust boundary is a point where data, identity, or execution privilege crosses from one control domain to another. This boundary can lie between the Internet and a gateway, between two services, between a request and a worker, between an application and a database, or between a low-privilege process and a higher-privilege process.

Boundaries should not be defined solely by network location. Two services in the same VPC can still have different owners, access permissions, deployment lifecycles, and trust levels. An internal worker might process user-uploaded files; a reporting service might consume tenant-created records; an administrative job might run on messages triggered by a public-facing system.

A boundary can shift along multiple dimensions:

| Dimension of change | Example | Security question |
|---|---|---|
| Source and creator | User → API → another service | Who actually controls the original value? |
| Execution privilege | Web request → worker with write privileges | What can input data cause a privileged process to do? |
| Tenant or resource scope | Tenant A request → shared queue → worker | From which identity was the tenant determined, and is it re-verified? |
| Parser / interpreter | JSON → object → SQL, HTML, shell, or file parser | Can data be interpreted as syntax or commands? |
| Time and version | Legacy record → new service after migration | Are schema, business rules, and permissions still valid? |
| Storage infrastructure | Upload → object storage → processing pipeline | Does the file remain untrusted content after storage? |
| Organizational boundary | Internal service → vendor or partner | Does the receiving system share the same policies and trust level? |

Therefore, the critical question is not only "Where did the data come from?" but also "Who can modify it, who is consuming it, with what privileges, and what happens if that value is attacker-controlled?".

## 2. Why internal data can still be untrusted

There are several reasons data inside a system still needs checking at the point of consumption.

**Data retains its untrusted origin.** A user-submitted string does not lose that provenance when stored in a database or cache. If service A writes comment content and service B renders that content as HTML, service B must still handle the comment for the HTML context. Succeeding in writing to a database proves only that the save operation happened, not that the content is safe to display.

**Source services can have bugs or be compromised.** An internal service may have bugs, misconfigurations, vulnerable libraries, or leaked credentials. Service-to-service authentication establishes which caller is connecting, but does not prove every field the caller sends is valid or that the caller has permissions on every resource.

**Data can be stale or no longer comply with policy.** Records created under an older schema might lack fields, contain deprecated enums, or violate current business rules. A previously valid permission might have been revoked. A message can sit in a queue longer than the lifetime of the original session or request.

**Storage and transport introduce their own risks.** Caches can be written under wrong keys or poisoned; queues can receive duplicate messages; file storage can hold unscanned uploads; exported/imported data can be tampered with; logs can contain forged strings. These systems store or transport data—they are not safety certifiers.

**The consumption context can be riskier than the initial context.** A value used only for plain-text display in service A might be passed by service B into a SQL query, file path, or HTML template. Control strength must match the current sink, not how the data was previously used.

## 3. Tracking provenance and data flows

To protect boundaries, map data by origin, path, actors permitted to modify it, and consumption sinks. A data-flow inventory or data-flow diagram can be used for critical fields.

```mermaid
flowchart LR
    U[User or partner] --> A[Ingesting API]
    A --> V[Validate schema and permissions]
    V --> DB[(Database)]
    V --> Q[Message queue]
    Q --> W[Privileged worker]
    DB --> R[Reading service]
    W --> S[Storage or other service]
    R --> H[HTML or API response]
    S --> P[File processing pipeline]
```

At each arrow, identify at least:

- **Provenance:** was the data created by a user, partner, service, worker, or legacy system; can it be traced back to the originating request or event?
- **Integrity:** who is permitted to write or modify it; is the data protected in transit/at rest; can unauthorized modification be detected?
- **Identity:** how is the caller authenticated; does that identity represent a service, a user, or a tenant?
- **Authority:** is the caller authorized to perform the specific action on the specific resource; must permissions be re-checked at the point of execution?
- **Schema and version:** format, version, size limits, and handling of deprecated fields.
- **Sink:** whether data enters HTML, URLs, SQL, file paths, commands, logs, parsers, or another API.

Provenance metadata is useful for auditing and policy decisions, but must never be used as sole proof to skip validation. A self-declared `trusted: true` field in a message does not make the message trustworthy. If it is necessary to distinguish data that has passed an inspection workflow, that status must be created and protected by an authoritative component, bound to a policy version, and still verified at appropriate boundaries.

## 4. Validating at the consumer against current schemas and business rules

Producers should validate data as close to the source as possible to give fast feedback and reduce system load. Consumers must also check necessary conditions before using data, because a consumer may be called from multiple sources, receive stale data, or run with higher privileges than the producer.

Consumer checks typically cover these groups:

1. **Structural:** parse with an appropriate parser; verify types, required fields, enums, depth, element counts, and size limits. Reject malformed or ambiguous payloads.
2. **Semantic:** check cross-field relationships, units, value domains, and business invariants. For example, non-negative amounts, valid state transitions, unexpired deadlines.
3. **Identity and authorization:** identify the user or service initiating the action; verify authorization on the exact target object, tenant, and operation at execution time.
4. **Freshness and state:** verify schema version, record state, expiration, nonce/idempotency key, or resource version when required by the workflow.
5. **Sink safety:** use prepared statements, safe file APIs, serializers, template auto-escaping, or output encoding suited to the sink.

Validation does not mean rejecting every extra field in every protocol. For versioned messages, define a clear policy: reject unknown fields if they could alter security meaning; or ignore unrelated extension fields if schemas and consumers are designed for compatibility. Avoid automatically binding full JSON into privileged objects because unexpected fields can overwrite internal properties (mass assignment).

For example: an API creates a refund request and sends a message to a worker. The API may validate the initial request, yet the worker still needs to verify the message schema, request ID, current order state, principal's permissions, and amount limits before calling the payment system. If the message contains `approved: true`, the worker should not treat that field as an authorization decision unless it was produced by an authoritative workflow, protected, and verified by design.

## 5. Service identity does not replace authorization

In distributed systems, mTLS, service tokens, or message signatures can authenticate the sender and protect message integrity. Those mechanisms answer "Who sent it?" or "Was the message altered in transit?". They do not inherently answer "Is the sender allowed to do this on this resource?" or "Are the values inside the payload valid?".

Distinguish three layers:

| Layer | Purpose | Example controls |
|---|---|---|
| Authentication | Identify the caller or principal | mTLS, service tokens, signature verification |
| Authorization | Decide what the caller may do on which object | RBAC/ABAC, tenant and object-level permission checks at the executing service |
| Data validation | Determine whether the payload has an acceptable structure and semantics | Schemas, allowlists, limits, business rules, state checks |

Never take `userId`, `tenantId`, `role`, `isAdmin`, or `ownerId` from a payload as proof of identity and permissions. These fields may be needed for routing or reference, yet must be checked against authenticated identities and authoritative permission data. If a service acts on behalf of a user, pass user identity through an explicitly designed mechanism that preserves the relationship between user, calling service, and action.

### Example: preventing cross-tenant access through a queue

Suppose a message looks like:

```json
{
  "eventId": "evt-82",
  "tenantId": "tenant-a",
  "actorId": "user-19",
  "documentId": "doc-552",
  "action": "export"
}
```

The worker must not simply query the document by `documentId` and export the data. It must verify the message arrived from an authorized producer, the schema and action are valid, the actor/tenant is bound to the originating event, the document belongs to that tenant, the actor still holds export permission, and the document state permits export. If the design uses a service account to execute, the service account's privileges must be scoped by function and data must still be bound to the original tenant/actor.

## 6. Internal boundaries requiring control

### Message queues, event buses, and workers

Queues introduce a time gap between event creation and execution. During that interval, permissions can change, records can be deleted, schemas can be upgraded, and messages can be redelivered.

- Authenticate producers per topic/queue and restrict which event types each producer may send.
- Use versioned schemas; limit size, depth, and field counts; parse with safe libraries.
- Re-check state and authorization in the consumer right before performing impactful actions.
- Design idempotency so duplicate messages do not trigger repeated fund transfers, emails, resource creation, or state mutations.
- Maintain retry policies, dead-letter queues, and poison-message monitoring; never retry infinitely or write full sensitive payloads into error logs.
- If using timestamps, nonces, or signatures, check expiration and replay per protocol; signatures verify origin/integrity and do not replace validation and authorization.

Do not put secrets or unnecessary personal data into messages. Queues often retain messages for some duration and multiple components may read them; limit access permissions, retention, and payload scope.

### Databases and historical data

Databases guarantee certain storage and transactional properties, but do not ensure data is suitable for every future use. Data may have been written by older application versions, imported externally, edited manually, or modified through a buggy write path.

- Enforce type constraints, `NOT NULL`, `CHECK`, foreign keys, and unique constraints to protect invariants at the storage layer where appropriate.
- Re-validate legacy data during migrations; never assume all existing records conform to a new schema.
- Use parameterized queries; never concatenate database contents into dynamic SQL, HTML, shells, or paths.
- When data affects authorization, check current permission state from an authoritative source; do not rely on stale replicas if replication lag could preserve revoked permissions.
- For concurrent updates, use transactions, optimistic locking, or version checks to avoid decisions based on changed state.

### Caches and search indexes

Caches can store stale data, wrong tenant scopes, or wrong permissions due to keys designed with missing components. A cache hit does not prove the current caller has permission to view the data.

- Include tenant, identity, or permission scope in cache keys whenever content depends on those factors.
- Do not cache authorization results longer than acceptable; define invalidation mechanisms when permissions are revoked.
- Check authorization in the service before returning sensitive data, even when data comes from a cache or search index.
- Allow only authoritative components to write to caches; validate and bound cached data.
- Do not store personalized responses in shared caches without an appropriate partitioning policy.

### Service-to-service calls and webhooks

Internal services can call an API with payloads assembled from multiple data sources. Consumers must verify token/audience/scope, schemas, limits, and resource permissions. Do not trust headers supplied by the original client if they were merely forwarded by a proxy without clear trust rules.

For webhooks, verify signatures against the exact raw body per vendor specification, check timestamps/replay when supported, enforce size limits, and parse payloads after authentication. Afterward, still validate schema, business state, and authorization. Do not use URLs, event names, or status fields in the body as sole proof that an action was approved.

### Files in object storage and processing pipelines

An uploaded and successfully saved file remains an untrusted file. When internal workers generate thumbnails, extract archives, parse content, or convert formats, files can exploit parsers or exhaust resources.

- Store files in isolated areas; track owner, tenant, business type, scan status, and processing version using server-managed metadata.
- Never trust client-sent object keys, filenames, MIME types, or `scanned` statuses. Bind metadata to the object and verify the source updating the status.
- Verify the actual format with appropriate parsers; limit size, duration, page count, frame count, decompression ratio, and archive depth.
- Run parsers in isolated environments with least privilege and resource limits; keep file-processing libraries updated.
- Validate archive paths upon extraction; prevent path traversal and symbolic links escaping the target directory.
- Before releasing files, check access permissions and use proper headers/`Content-Type`; do not treat a file residing in an internal bucket as justification for making it public.

### Logs, reports, and export/import data

Logs, dashboards, reports, and exported files frequently move across many systems and users. Log data should never become a source of truth for authorization decisions. User-controlled content can cause log injection or dangerous formulas when CSVs are opened in spreadsheets.

- Escape control characters per log format; use structured logs and strip secrets.
- Limit exported fields, enforce per-record authorization, and mask sensitive data.
- When producing CSVs for spreadsheets, handle formulas beginning with characters that spreadsheet applications may interpret; choose export approaches suited to consumers.
- When re-importing exported data, parse and validate it like new data; do not trust it merely because the file was generated by the system itself.
- Control access permissions, retention periods, and report sharing.

## 7. Data valid at one boundary may be unsafe at the next

Validation depends on purpose. A value may be valid as text yet invalid as a SQL table name; a syntactically valid URL may point to a disallowed internal host; a file with a valid extension may contain malicious content; an HTML fragment sanitized under a display policy may be unsafe when embedded in an attribute or JavaScript.

Therefore, avoid creating a generic "safe" label that lets every consumer skip controls. Instead, record the exact verified condition and the context in which that condition holds. For example:

- `schemaValidated` means only that the payload conforms to a specific schema/version.
- `ownerAuthorized` means only that a principal was permitted to perform an action on a resource at the time of checking.
- `htmlSanitized` means only that content was processed under a defined HTML allowlist.
- `malwareScanned` means only that the file passed a scanning engine/policy at a specific time; it does not prove every parser or every usage is safe.

Even these statuses require a trusted creator, binding to the exact object/version, and expiration or re-verification policies. When data enters a new sink, measures suited to that sink must still be applied: output encoding, prepared statements, safe path APIs, or separate process arguments.

## 8. Avoiding time-of-check to time-of-use (TOCTOU) bugs

Another bug occurs when an application checks data at one point in time but uses it later, while the data or permissions may have changed. This is the time-of-check to time-of-use (TOCTOU) class of bugs.

For example: a service checks that a user is allowed to download a document, then enqueues a message; by the time the worker runs, the permission has been revoked. If policy requires permission to remain valid at download time, the worker must re-verify. Similarly, an application checks a path and then opens the file later; a symbolic link could be swapped between the two operations.

Mitigations:

- Place checks and state-changing operations in the same transaction whenever possible.
- Use versions, locks, or atomic conditional updates to confirm the record remains in the checked state.
- For asynchronous operations, clearly specify whether permissions are locked at request creation time or must still be valid at execution time; enforce that exact policy.
- Open files using safe handles, restrict to root directories, and avoid checking a path string then reopening via a path that could change.
- For irreversible actions, use idempotency keys and persist execution state to prevent duplicate execution.

## 9. End-to-end example: handling a report-generation event

Suppose an application receives a report-generation request, saves metadata in a database, and sends an event to a worker for processing.

**At the API:** authenticate the user, parse the request, validate the schema, restrict report types and filter parameters; determine the tenant from the authenticated identity. Verify the user is authorized to request that report type.

**When creating the event:** generate a unique event ID, schema version, actor/tenant references per internal contract, and include only fields the worker needs. The producer authenticates with the queue using a service identity authorized to publish to that exact topic.

**At the worker:** verify the message arrived from the expected channel, parse schema/version, and reject malformed or unsupported events. Re-read the request state and authoritative data; check authorization per chosen policy, tenant ownership, and report status. Do not trust `tenantId`, `actorId`, or `approved` merely because they appear in the payload.

**When querying data:** use prepared statements or safe query builders; limit row counts, execution time, and resources. All dynamic filters must be mapped from an allowlist. Verify permissions on records within the tenant scope.

**When generating the file:** write to a private area using a server-generated name; do not use message-supplied paths. Apply least privilege and resource limits. If the report contains user content, encode data for the target file format.

**When downloading the report:** the API re-checks identity, access permissions, tenant, file state, and share expiration. Serve the file only after verifying authorization; use appropriate headers and never let object storage publicly expose private files.

This flow shows each service can verify part of the picture, yet the final decision must happen where sufficient information and authority exist to perform the action. Validation at the API cannot replace checks at the worker or the download endpoint.

## 10. Trust boundary review checklist

When designing or reviewing an internal data flow, answer each in order:

- **Origin:** Who originally controls the data? Is there user or partner input hidden inside the record/message?
- **Path:** Which services, queues, caches, databases, file storage, or vendors does the data traverse?
- **Trust transitions:** Where does data cross into another privilege domain, tenant, parser, or more privileged process?
- **Identity:** How is the caller authenticated? Is the original user identity preserved properly when acting on behalf of a user?
- **Authorization:** Does the consumer re-check permissions on the specific resource and action? At what point are permissions evaluated?
- **Schema:** Are there versioning, size/depth limits, unknown-field rules, and legacy-data handling?
- **Integrity and replay:** Is verification needed for signatures, timestamps, nonces, idempotency, or versions?
- **Sinks:** Which HTML, URL, SQL, shell, file path, log, serializer, or parser consumes the data?
- **Errors and operations:** Are failed messages retried or sent to a dead-letter queue? Do logs leak payloads/secrets? Are sensitive actions audited?
- **Testing:** Have you tested spoofed messages, stale messages, duplicate messages, wrong tenants, revoked permissions, legacy schemas, mis-scoped caches, and malicious files?

Check both happy paths and failure paths: retries, timeouts, failovers, migrations, imports, replays, and administrative operations. Many trust boundary bugs surface only when systems run asynchronously or when legacy data passes through new code.

## 11. Design principles to uphold

Each consumer is responsible for verifying that data qualifies for the action the consumer is about to perform. Producers validate early to catch errors and standardize contracts; consumers re-validate because they know the sink, permissions, and current state. Service identity authenticates the sender, authorization determines resource permissions, and validation ensures payload structure and business semantics. These three layers complement one another.

Never elevate data trust merely because data has traversed an internal network, been saved in a database, sat in a cache, or carries a valid signature. Track provenance, partition tenants, validate schemas/versions, limit privileges, handle replays, and use safe APIs at every sink. Whenever a trust boundary changes, re-evaluate data for the new context before using it. That is how consistent input/output controls are maintained across application services and processes.
