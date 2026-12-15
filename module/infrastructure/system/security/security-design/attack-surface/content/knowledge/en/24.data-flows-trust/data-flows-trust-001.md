# Data entry point

## Learning Objectives

After this lesson, you will be able to:

- Explain what a data entry point is and distinguish data entry points from application access points or data exit points.
- Inventory data sources, protocols, interfaces, parsers, adapters, and data-receiving components.
- Identify trust boundaries, data provenance, producer identity, and the trust level of each input.
- Model data flows from entry points through validation, processing, storage, and downstream consumers.
- Design validation based on schema, type, range, business rules, and context.
- Distinguish between validation, canonicalization, encoding, sanitization, and output encoding.
- Control injection, parser abuse, deserialization, SSRF, path traversal, and resource exhaustion at the appropriate entry points.
- Apply authentication, authorization, tenant isolation, and provenance for APIs, files, messages, events, streams, and imports.
- Enforce limits on input size, rate, nesting depth, processing time, and resource consumption.
- Test data entry points across trust boundaries and monitor changes in data sources.

## 1. What Is a Data Entry Point?

A **data entry point** is a location or interface where data from a source outside a trust boundary enters a system or a processing component. Entry points can include HTTP APIs, forms, file uploads, message queues, event streams, webhooks, database imports, command-line interfaces, sockets, RPCs, device gateways, or partner data feeds.

An entry point does not have to be exposed on the public Internet. Data from an internal service, batch job, admin console, or vendor system can still be untrusted from the perspective of the receiving consumer. A system may authenticate a producer, yet the payload may still violate the schema, contain logic errors, carry malicious data, or exceed resource limits.

A data entry point is the starting point of a data flow. To evaluate its security, you need to know where the data originates, who controls it, which parser processes it, where it is authenticated and validated, and which components receive it next and with what privileges.

### 1.1. Entry Point vs. Endpoint

An endpoint usually describes an addressable interface that can be invoked. A data entry point emphasizes where data enters and the trust boundary it crosses. A single endpoint can accept multiple types of input across bodies, headers, query parameters, cookies, multipart uploads, and metadata. Conversely, a file import may flow through object storage and a worker without an HTTP endpoint directly processing its contents.

### 1.2. Why Entry Points Must Be Inventoried

Without an inventory, organizations easily overlook inputs coming from webhooks, queues, file imports, partner integrations, scheduled jobs, or administrative paths. Rarely used or non-public entry points may still handle critical data. An inventory helps identify where validation, authentication, authorization, resource limits, logging, and testing are required.

### 1.3. Data Entry Points in the Attack Surface

Any data crossing a trust boundary can carry invalid assumptions, malformed content, or malicious intent. Entry points give attackers opportunities to influence parsers, business logic, storage, downstream services, or resource consumption. Therefore, entry points must be analyzed alongside data flows and trust boundaries rather than as a flat list of URLs.

## 2. Classification of Data Entry Points

Different categories of entry points have distinct characteristics and risks.

| Category | Examples | Common Risks |
|---|---|---|
| Web/API | HTTP body, query, header, cookie | Injection, auth bypass, resource exhaustion |
| Browser form | Form, rich text, search, filter | CSRF, validation bypass, stored XSS |
| File ingress | Upload, import, archive, document | Parser exploit, path traversal, archive bomb |
| Messaging | Queue, topic, dead-letter redrive | Spoofed producer, poison message, replay |
| Event/webhook | Partner callback, cloud event | Signature bypass, replay, forged event |
| Stream | Kafka, telemetry, log stream | Schema drift, unbounded payload, offset abuse |
| RPC/service | gRPC, internal API, socket | Confused deputy, trust assumption |
| Data import | ETL, CSV, database dump | Tenant mix-up, unsafe transformation |
| Device/edge | Sensor, gateway, firmware interface | Fake device, malformed telemetry |
| CLI/admin | Command, job parameter, operator input | Privilege misuse, command injection |
| Third-party feed | Vendor data, threat feed, external API | Source compromise, stale or malformed data |

### 2.1. Public, Partner, Internal, and Privileged Inputs

- Public input comes from any user or external system over a public-facing interface.
- Partner input comes from another organization, often backed by a contract or credentials, but its payload still requires verification.
- Internal input comes from workloads within the same organization; its trust depends on identity, isolation, and compromise risk.
- Privileged input comes from operators or the control plane; this data can directly affect permissions, configuration, and system state.

Do not assign trust based solely on network location. A compromised internal workload can send malicious payloads just like an external source.

### 2.2. Synchronous vs. Asynchronous

Synchronous inputs are typically processed within a request-response cycle. Asynchronous inputs are persisted to a queue, stream, or job store and processed later. For asynchronous flows, preserve provenance, schema version, tenant context, and correlation IDs so workers can verify them at execution time.

## 3. Inventorying and Documenting Entry Points

An inventory must cover both the interface and the data path behind it.

### 3.1. Minimum Information Fields

For each entry point, record:

- Name, owner, and business purpose.
- Protocol, endpoint, method, or event type.
- Producer/source system and associated identity.
- Public, partner, internal, or privileged exposure.
- Data classification and tenant scope.
- Format, schema, content type, and version.
- Parser, decoder, deserializer, or adapter.
- Authentication, signature, and authorization.
- Validation, canonicalization, and resource limits.
- Downstream consumers, storage, and external destinations.
- Logging, monitoring, retention, and incident owner.
- Last review date and related changes.

### 3.2. Discovering Non-Obvious Entry Points

Beyond routes declared in an API specification, inventory:

- Auto-generated framework routes and resolvers.
- Webhooks and callback URLs.
- Queue consumers and subscriptions.
- Object storage notifications.
- Scheduled imports and batch triggers.
- Admin/debug endpoints.
- File watchers and shared folders.
- Database staging tables and replication feeds.
- Plugins, extensions, and custom protocols.
- Agents, sidecars, and device gateways.

### 3.3. Runtime Discovery

Reconcile the source-code inventory with runtime configurations, API gateways, broker subscriptions, load balancers, and deployment manifests. Endpoints may be enabled via feature flags or environment configurations. Never treat the absence of a match in source search as proof that a route does not exist.

### 3.4. Ownership and Lifecycle

Each entry point needs an owner responsible for updating records when adding producers, changing schemas, opening network access, or switching consumers. Decommissioned entry points must be disabled and verified to have no remaining subscriptions, credentials, or alternate routes.

## 4. Trust Boundaries and Data Provenance

A trust boundary is the boundary where assumptions about data identity, control, or integrity change.

### 4.1. Identifying the Source and Producer

For each input, determine:

- Who creates the data?
- Who can modify or replay it?
- How is the producer authenticated?
- Is there a signature, MAC, or mTLS?
- Which metadata is generated by the broker/gateway, and which is self-asserted by the producer?
- Which proxies, transformations, or integrations does the data pass through?
- Can it be altered between the source and the consumer?

### 4.2. Provenance

Provenance is the information that enables tracing the origin and transformation history of data. Depending on the flow, record producer identity, source resource, event ID, timestamp, signature reference, schema version, transformation version, and correlation ID.

Do not treat self-asserted `source` or `tenant` fields inside the payload as trustworthy provenance. Bind provenance to an identity or context established by a trusted component.

### 4.3. Trust Does Not Automatically Propagate Downstream

Data authenticated at a gateway does not mean every field in the payload is valid. Data read from an internal database may also have an untrusted origin because it was originally supplied by a user. When data is stored, forwarded, or reprocessed, retain its provenance and do not skip validation simply because it already passed through another service.

### 4.4. Trust Boundary Map

~~~text
External producer
      |
      v
Gateway / Broker / Upload service
      |
      v
Ingress validation + identity check
      |
      v
Internal processing service
      |
      v
Database / Object storage
      |
      v
Downstream consumer / Partner
~~~

Each arrow should specify the protocol, principal, data classification, integrity controls, and verification checkpoints.

## 5. Data Flows and Taint Tracking

A data flow describes how data travels from a source through processing steps to a sink. Taint tracking is a technique for following data from untrusted sources to ensure it is safely validated or handled before reaching sensitive operations.

### 5.1. Source, Transform, and Sink

- **Source:** API request, file, message, event, device, or vendor feed.
- **Transform:** decode, parse, normalize, validate, map, enrich, filter, or serialize.
- **Sink:** database query, file path, shell, template, network request, log, message publish, or response.

### 5.2. Example Data Flow

~~~text
HTTP request
    |
    v
JSON parser
    |
    v
Schema validation
    |
    v
Business authorization
    |
    v
Domain service
    |
    +----> Parameterized database query
    |
    +----> Outbound message
    |
    +----> Audit event
~~~

Even if an input passes schema validation, if it is later concatenated into an unsafe SQL query, shell command, or URL, the flow can still be vulnerable. Controls must follow the data all the way to the sink rather than stopping at ingress.

### 5.3. Taint Propagation

When data is concatenated, decoded, mapped, or stored into another field, its untrusted origin can still remain relevant. Do not mark data as trusted simply because it passed through a generic sanitization function. Each sink requires controls suited to its specific context.

### 5.4. Data Lineage

For critical flows, record the origin, transformations, timestamps, consumers, and destinations. Lineage supports investigating corrupted data, detecting compromised sources, and identifying affected copies.

## 6. Authentication, Integrity, and Authorization at Entry Points

Data validation does not replace verifying who sent the data and whether they are authorized to send it.

### 6.1. Producer Authentication

- User-facing APIs authenticate the user or client.
- Webhooks verify signatures or secrets according to the protocol.
- Service-to-service calls use workload identity or mTLS.
- Message brokers authenticate the producer principal and enforce ACLs.
- Device ingress verifies device identity, certificates, or credentials.
- File imports verify the uploader and permissions on the import job.

### 6.2. Integrity and Replay Protection

For signed webhooks or events, verify the signature over the canonical payload as defined by the protocol. Use timestamps, nonces, or event IDs to limit replay where supported. Protect signing secrets and rotate them regularly. Do not invent ad-hoc signing schemes when standard or platform-provided mechanisms exist.

### 6.3. Authorization

Verify that the caller has permission to submit that data type and act on the corresponding resource and tenant. A client allowed to call an API is not necessarily allowed to import data for every tenant or emit administrative events.

### 6.4. Re-Validation at the Consumer

A gateway or producer may perform initial checks, but consumers still need to verify the relevant contract and context. Messages may be published by another service, redriven, or modified within a pipeline. Do not rely on a single layer.

## 7. Schema Validation and Contracts

Schemas define the accepted data structure. Clear contracts help producers and consumers agree on types, fields, versions, and semantics.

### 7.1. Structural Validation

- Required/optional fields.
- Data types and formats.
- Enums and allowed values.
- String lengths and numeric ranges.
- Array/object sizes and nesting depth.
- Date/time formats, timezones, and precision.
- Encoding and character sets.
- Unknown field policy.

### 7.2. Strict vs. Tolerant Parsing

Strict validation reduces the chance of unexpected fields being processed silently. However, integrated systems may require tolerant parsing for extensible fields. Clearly define which fields may be extended, which must be rejected, and how unsupported versions are handled.

### 7.3. Schema Registry

For events and messages, a schema registry helps manage versions and compatibility. Check backward/forward/full compatibility based on your deployment model. Do not only verify that a payload parses; also verify that business semantics do not change unexpectedly.

### 7.4. Contract Testing

Producers and consumers should maintain contract tests covering fields, versions, required semantics, and error behavior. When a schema changes, identify all affected consumers before rollout.

## 8. Canonicalization, Encoding, and Validation Order

Many vulnerabilities arise when different components interpret the same input differently.

### 8.1. Distinguishing Concepts

- **Validation:** determining whether data meets structural and business requirements.
- **Canonicalization:** converting data into a standard representation for consistent comparison or processing.
- **Encoding:** representing data safely within a specific context or protocol.
- **Sanitization:** stripping or transforming content according to a specific policy; not a universal solution for every sink.
- **Output encoding:** encoding data when outputting into HTML, JavaScript, URLs, SQL, or other contexts according to the target rules.

### 8.2. Processing Order

A typical flow includes receiving bytes, enforcing size limits, verifying transport/authentication, decoding using a defined charset, parsing by format, canonicalizing, validating schemas/business rules, authorizing the resource, and processing. The exact order depends on the protocol; never canonicalize in a way that alters signed content before verifying a signature.

### 8.3. Double Decoding

Avoid decoding the same data multiple times across gateways, frameworks, and handlers. Double decoding can cause a filter to inspect one value while a downstream component interprets another. Standardize where decoding happens and operate on the canonical representation.

### 8.4. Unicode and Normalization

For identifiers, usernames, filenames, and keys, specify normalization rules, case sensitivity, and allowed characters. Prevent visually identical strings from being treated differently—or vice versa. Do not blindly apply normalization to binary data or content where exact byte sequences matter.

## 9. Business-Context Input Validation

A valid schema is not enough to ensure data is meaningful and permitted by business rules.

### 9.1. Syntactic Validation

Verify format, type, range, encoding, length, and structure—for example, whether an email matches expected syntax, a timestamp parses, or a quantity falls within bounds.

### 9.2. Semantic Validation

Verify relationships and meaning: the end date is not before the start date, the currency is supported, the state transition is valid, the account is active, or the resource belongs to the right tenant.

### 9.3. Server-Side Validation

Do not rely on browser or client-side validation, because requests can be crafted directly. The server must enforce rules before mutating state or calling downstream services.

### 9.4. Allowlists vs. Denylists

Prefer allowlists for enums, file types, operations, fields, and identifiers whenever the valid domain can be defined. Denylists can help as an additional layer, but they struggle to cover all encoding or payload variations.

### 9.5. Sink-Specific Validation

Data used in SQL requires parameterized queries; data rendered in HTML requires output encoding; data used as file paths requires path containment; data used as URLs requires scheme/host and network destination controls. A string valid in one domain is not automatically safe in every context.

## 10. Size and Resource Consumption Limits

Syntactically valid input can still exhaust CPU, memory, disk, connections, or workers.

### 10.1. Input Limits

- Request body and header sizes.
- File size, file count, and total upload size.
- Array length, object depth, and field count.
- Message size and batch size.
- Parse time and execution timeouts.
- Number of requests, events, or records per unit of time.
- Connection count and concurrent jobs.
- Total decompressed size and temporary storage.

### 10.2. Compression and Archives

Limit both compressed size and decompressed size. Check entry count, nested archives, compression ratios, paths, and total extracted size. Never trust size metadata declared by the client.

### 10.3. Pagination and Streaming

For APIs returning or ingesting large datasets, use pagination, streaming, and backpressure. Limit page size and cursor lifetime. Streaming does not eliminate the need for limits; still control total duration, bytes, and record counts.

### 10.4. Resource Budgets by Principal

Rate limits and quotas should account for principal, tenant, endpoint, and operation. Even a legitimate client can accidentally or intentionally generate load that exceeds capacity.

## 11. API and Browser Data Entry Points

APIs often receive data across multiple parts of a request.

### 11.1. Input Sources in HTTP

- Path parameters.
- Query parameters.
- Headers.
- Cookies.
- Request body.
- Multipart fields and uploaded files.
- Content type, transfer metadata, and protocol framing.

Each part requires its own contract and limits. Do not assume only the body carries input.

### 11.2. Parsers and Content Types

Accept only supported content types. Do not let parsers arbitrarily guess formats when a request could be interpreted in multiple ways. Verify the actual content type, encoding, and body size before parsing.

### 11.3. Duplicate Parameters and Ambiguity

A request may contain duplicate parameters or the same value across query, header, and body. Define explicit precedence or reject ambiguous cases. The gateway and backend must interpret requests identically.

### 11.4. Browser Input

Forms, rich text, search boxes, and filters are all untrusted sources. CSRF protections defend session-cookie-based requests; authorization must still be checked server-side. When rendering content back, apply output encoding appropriate to the HTML context.

## 12. File Upload and Document Ingress

File uploads bring an externally controlled byte stream into parsers, storage, or workers.

### 12.1. File Checks

- Enforce size and count limits.
- Verify file signatures/magic bytes alongside MIME type and extension.
- Do not trust client-supplied filenames or content types.
- Limit entry counts and decompressed size.
- Validate paths inside archives.
- Scan for malware where appropriate.
- Parse inside isolated workers.
- Disallow execution of macros, scripts, or active content outside policy.

### 12.2. Filenames and Storage Paths

Generate storage keys server-side. Strip path separators, control characters, and disallowed characters per policy. Ensure the resolved path stays within the target directory. Never concatenate client filenames directly into filesystem paths.

### 12.3. Quarantine and Promotion

Newly uploaded files can be placed in a private/quarantine area. Promote them to consumer-accessible storage only after validation, scanning, and authorization succeed. Record the file ID, hash, uploader, and inspection status.

### 12.4. Parser Isolation

Document, image, archive, and media parsers can contain vulnerabilities. Run parsers with least privilege, ephemeral temporary filesystems, restricted network egress, memory/CPU limits, and timeouts. Do not allow parsers to access secrets or unnecessary control planes.

## 13. Message, Event, and Webhook Ingress

Message brokers and webhooks often create a false sense of trust because producers may be internal systems or integrated partners.

### 13.1. Message Contracts

Verify event type, schema version, producer identity, tenant context, and message ID. Limit payload size, nesting depth, and delivery attempts. Do not deserialize arbitrary types.

### 13.2. Webhook Verification

Verify signatures according to the provider's instructions using the raw body or the protocol-defined canonical representation. Use constant-time comparison when verifying shared-secret signatures. Check timestamps/event IDs to limit replay and persist idempotent processing state.

### 13.3. Replay and Duplicates

Messages can be redelivered due to retries, timeouts, or redrives. Use event IDs/idempotency keys and durable processing state. Do not assume exactly-once delivery covers side effects in databases or external APIs.

### 13.4. Consumer Validation

Consumers must re-verify schemas and resource permissions. Do not trust tenant, role, or source metadata solely because it appears inside a message. If a message is replayed after a long delay, verify whether the event is still valid against current state.

## 14. Import, ETL, and Data Migration Ingress

Data imports often involve large volumes and multi-step transformations.

### 14.1. Import Boundaries

Identify the requester, source file/database, target, tenant, mapping, and transformations. Approvals should be tied to a specific dataset, target, and validity window.

### 14.2. Staging

Use a separate staging area to parse, validate, deduplicate, and reconcile data before writing to primary storage. Restrict read access to staging because it may hold complete, unfiltered data.

### 14.3. Transformation

Verify type conversions, timezones, encodings, precision, null handling, defaults, and mappings. Do not execute expressions or scripts provided by the file submitter without sandboxing and explicit policy.

### 14.4. Atomicity and Partial Failures

Define transaction boundaries, checkpoints, and resume behavior. For large imports, track per-record/batch outcomes and enforce idempotency. Do not report overall success if only a subset of records was written.

### 14.5. Data Reconciliation

Compare counts, keys, aggregates, and business invariants before and after import. Do not log full sensitive rows as evidence; use checksums, counts, and controlled samples.

## 15. Injection and Parser Attacks at Entry Points

Many vulnerabilities begin when input is passed to a parser or interpreter in an unsafe context.

### 15.1. SQL and NoSQL Injection

Use parameterized queries for values. Dynamic identifiers such as table names, column names, or sort keys require allowlists. For NoSQL, validate operators and query structure; do not allow users to supply objects that become unintended query operators outside the contract.

### 15.2. Command Injection

Never concatenate input into shell commands. Prefer APIs or fixed executables with argument arrays and allowlists. If an operation requires command execution, use server-side templates, a dedicated identity, and sandboxing.

### 15.3. Path Traversal

Canonicalize paths, confine them within a root directory, and use server-generated storage keys. Check for symlinks and race conditions if the filesystem can be modified concurrently.

### 15.4. SSRF

If input contains a URL or host to fetch, control the scheme, hostname, port, redirects, and DNS resolution. Block loopback, link-local, metadata endpoints, and private ranges not permitted by architecture. Enforce egress policies at the network layer; URL regexes alone are insufficient.

### 15.5. Unsafe Deserialization

Avoid deserializing arbitrary objects/types from untrusted input. Prefer simple data formats, explicit schemas, and type allowlists. Keep parsers/libraries updated and limit object graph size, depth, reference counts, and processing time.

### 15.6. Parser Differentials

Two components may parse the same input differently. For example, a gateway, WAF, and backend may handle duplicate headers, `Content-Length`, `Transfer-Encoding`, or URL normalization inconsistently. Normalize protocols at a trusted point and test behavior end-to-end from proxy to application.

## 16. Data Classification and Minimization

Entry points need to know what data is permitted and how sensitive it is.

### 16.1. Classification

Determine whether inputs contain public, internal, confidential, regulated, personal data, credentials, or security telemetry. Classification drives encryption, retention, masking, access control, and logging.

### 16.2. Data Minimization

Accept only fields needed for the business purpose. Avoid collecting credentials, full identity documents, or unnecessary personal data. Do not require clients to re-submit data that can already be retrieved from a trusted, authorized source.

### 16.3. Secrets and Tokens

Never accept secrets via URL/query strings. Avoid writing tokens or passwords into logs, traces, and errors. Use a secret manager and rotation mechanisms. When an endpoint must accept credentials, restrict scope, lifetime, and read access.

### 16.4. Retention

Set retention policies for raw uploads, staging records, failed messages, rejected inputs, and parser outputs. Rejected data can still contain PII or malicious payloads; do not retain it indefinitely just for debugging.

## 17. Error Handling and Rejected Input

Systems must reject invalid inputs safely and operationally cleanly.

### 17.1. Error Responses

- Return stable error codes and clear enough messages for legitimate clients.
- Never return stack traces, internal file paths, secrets, or raw parser details.
- Do not disclose resources the caller is not authorized to know about.
- Provide a correlation ID for support lookup.
- Limit error response sizes.

### 17.2. Handling Rejected Inputs

Categorize errors across schema, authentication, authorization, policy, parser, quota, and dependency failures. For messages, route to retries or a DLQ based on error category. Never retry permanent errors or malicious payloads indefinitely.

### 17.3. Evidence and Quarantine

Retain hashes, sources, event IDs, timestamps, and failure categories. If payloads must be kept for investigation, store them in a quarantine zone with restricted access, encryption, and retention limits. Never render untrusted payloads in dashboards without escaping.

### 17.4. Fail-Closed vs. Availability

If validation policies or authorization dependencies are unavailable, do not automatically accept sensitive data. Where business requirements allow, queue into a pending/quarantine state, but enforce resource limits and avoid executing actions before checks complete.

## 18. Monitoring, Audit, and Data Lineage

### 18.1. Events to Log

- Entry point ID, protocol, and source system.
- Verified producer principal.
- Event/request/file ID and correlation ID.
- Schema/version and validation outcome.
- Data classification and verified tenant context.
- Parser/transform version.
- Byte count, record count, and processing duration.
- Rejection category, retries, and quarantine status.
- Downstream destination and job/consumer identity.

Avoid logging raw payloads, credentials, or full personal data unless strictly required.

### 18.2. Signals Requiring Alerts

- Sudden spikes in input size or request rate.
- High volume of schema-invalid payloads from a single producer.
- Signature failures or replay events.
- Parser timeouts, crashes, or memory spikes.
- Multiple archive files with abnormal compression ratios.
- Inputs targeting out-of-scope tenants or resources.
- Unknown event types or new schema versions.
- Unusual changes in webhooks or producer identities.
- Rising queue backlogs and rejected messages.
- Data flows to uninventoried destinations.

### 18.3. Correlation and Lineage

Link request/event/file IDs across validation, jobs, storage writes, and downstream actions. This enables tracing from source to sink without storing full sensitive content.

### 18.4. Auditing Access to Raw Inputs

Operator viewing or exporting of raw payloads is itself a sensitive action. Log actor, purpose, scope, timestamp, and destination, and redact according to data classification.

## 19. Scoped Testing of Data Entry Points

Testing must define the interfaces, sources, protocols, consumers, environments, tenants, and load limits. Use test payloads; do not submit real third-party data, generate destructive load, or exploit systems outside approved scope.

| Category | Scenario to Verify | Expected Outcome |
|---|---|---|
| Inventory | New route, webhook, or queue consumer | Has owner, schema, and trust classification |
| Authentication | Request without valid identity | Rejected |
| Integrity | Invalid webhook signature or stale timestamp | Rejected/quarantined |
| Replay | Previously processed event ID resent | No duplicate side effects |
| Schema | Missing field, wrong type, or unsupported version | Rejected per contract |
| Canonicalization | Duplicate parameters / differing encodings | No parser differential |
| Size | Body/file/message exceeding limit | Rejected before heavy resource usage |
| Depth | Excessively deep JSON/XML/archive nesting | Parser stops safely |
| File | MIME/extension mismatching magic bytes | Quarantined or rejected |
| Archive | Path traversal or high decompression ratio | No writes outside allowed directory |
| Injection | Input reaching SQL/NoSQL/shell/template | Sink uses context-safe mechanism |
| SSRF | URL pointing to disallowed destination | Blocked by egress policy |
| Deserialization | Unsupported type or object graph | Rejected |
| Tenant | Tenant ID in payload differs from identity scope | No cross-tenant access |
| Message | Producer lacking publish ACL | Rejected by broker |
| Consumer | Stale payload redriven | Schema and business state re-verified |
| Import | Partial failure or retry | Checkpointing and reconciliation work |
| Logging | Payload containing dummy token/PII | Redacted in logs |
| Availability | Request/event burst within test limits | Rate limits/backpressure engage |
| Lineage | Trace from source to sink | Sufficient correlation and provenance |
| Error | Parser/validator error | No stack traces or secrets leaked |

### 19.1. Post-Change Testing

Re-evaluate whenever:

- Adding an API, webhook, queue, file import, or device interface.
- Adding a producer, partner, or consumer.
- Changing a protocol, gateway, proxy, or parser.
- Changing a schema, encoding, serialization, or canonicalization.
- Changing validation rules, authorization, or tenant models.
- Changing file storage, staging, ETL, or transformations.
- Changing size, rate, time, or resource limits.
- Changing retry, DLQ, replay, or idempotency behavior.
- Changing data classification, retention, or logging.
- Changing downstream destinations or network egress policies.

Every finding must be tied to the entry point, source principal, data type, trust boundary, consumer/sink, policy, evidence, and retest result.

## 20. Example: Partner File Import

A partner sends a CSV file containing order data through an upload endpoint. The file is saved to object storage, after which a worker reads it and updates the order system.

### 20.1. Risky Design

- The endpoint only checks whether the user is logged in.
- The tenant ID is taken directly from the CSV.
- The partner's filename is concatenated into the storage path.
- The file is parsed directly inside the web process.
- There is no limit on row count or file size.
- The worker trusts metadata declared by the file.
- CSV fields are concatenated into dynamic SQL queries.
- Logs record entire rows on errors.
- Retries can create duplicate orders.

These issues can lead to cross-tenant imports, path traversal, parser exhaustion, injection, data leaks, and duplicate side effects.

### 20.2. Safer Design

1. Authenticate partner identity using appropriate credentials or workload identity.
2. Verify which tenants the partner is authorized to import for.
3. Enforce request size, file size, and content contracts.
4. Generate a server-side file ID and storage key; never use the filename as a path.
5. Store the file in a private/quarantine zone.
6. Have an isolated worker validate encoding, CSV schema, row count, and field ranges.
7. Derive the tenant from the verified partner mapping; do not trust the tenant inside the file.
8. Use parameterized queries and business validation.
9. Record per-row status and idempotency keys.
10. Reconcile counts, errors, and results before marking completion.
11. Log source, file hash, partner, tenant, job ID, and outcome; never log raw rows.
12. Delete temporary files per retention policy and store necessary evidence.

### 20.3. Reference Data Flow

~~~text
Partner system
      |
      v
Authenticated upload endpoint
      |
      v
Partner-to-tenant authorization
      |
      v
Size + format checks
      |
      v
Private quarantine storage
      |
      v
Isolated parser / schema validation
      |
      v
Business validation + tenant mapping
      |
      v
Parameterized data write
      |
      v
Reconciliation + audit + report
~~~

### 20.4. Layered Controls

| Layer | Controls |
|---|---|
| Source | Partner identity, signature, and ownership |
| Ingress | TLS, authentication, authorization, and size limits |
| Storage | Private quarantine, server-generated key, encryption |
| Parser | Isolation, timeout, depth, and file validation |
| Business | Tenant mapping, schema, and state validation |
| Sink | Parameterized queries, idempotency, and transactions |
| Operations | Audit, lineage, reconciliation, and retention |

## 21. Common Mistakes

- **Inventorying only public HTTP routes:** misses queues, webhooks, imports, schedulers, and device ingress.
- **Trusting internal data:** internal producers can still be compromised or send malformed payloads.
- **Treating authentication as validation:** verifying the sender does not prove the content is valid.
- **Treating valid schemas as valid data:** business rules and resource ownership still must be checked.
- **Validating at the gateway and skipping the consumer:** messages can be replayed or arrive via alternate paths.
- **Double decoding:** creates discrepancies between filters and parsers.
- **Using one sanitizer for all sinks:** SQL, HTML, shell, path, and URL sinks each require dedicated controls.
- **Trusting client-supplied filenames or MIME types:** metadata does not prove a file's type or path is safe.
- **Limiting only compressed size:** decompressed payloads can consume massive resources.
- **Deserializing arbitrary types:** opens paths to parser abuse or unsafe deserialization.
- **Trusting tenant IDs inside payloads:** can lead to cross-tenant access.
- **Not preserving provenance:** makes it difficult to determine origin and blast radius when data is corrupted.
- **Logging raw inputs:** creates copies of PII, credentials, or malicious payloads.
- **Retrying all errors:** permanent errors can trigger retry storms.
- **Not checking sinks:** validated input can still cause injection when used in the wrong context.
- **Not tracking runtime routes:** endpoints enabled by configuration can be missed in source inventories.

## 22. Data Entry Point Review Checklist

- [ ] All API, form, file, message, event, webhook, stream, RPC, CLI, device, and import ingress points are inventoried.
- [ ] Each entry point has an owner, purpose, protocol, source, and consumer.
- [ ] Trust boundaries and data classifications are clearly documented.
- [ ] Producer identity and provenance are verified; self-asserted metadata is not treated as a trust anchor.
- [ ] Authentication, signatures, ACLs, and replay protection match the ingress type.
- [ ] Authorization checks action, resource, tenant, and environment.
- [ ] Schema/type/range/format and business rules are validated server-side.
- [ ] Canonicalization and decoding follow an explicit order; no double decoding occurs.
- [ ] Parsers accept only supported formats and enforce a version policy.
- [ ] Body, header, file, message, nesting depth, record count, and processing time limits are enforced.
- [ ] Compression/archives enforce limits on decompressed size, entry count, and paths.
- [ ] File uploads use server-generated storage keys, quarantine, and parser isolation.
- [ ] Messages/events include event IDs, schema versions, idempotency, and consumer validation.
- [ ] Inputs are never concatenated directly into SQL, NoSQL, shell commands, templates, paths, or URLs.
- [ ] SSRF and network egress are controlled when the system fetches URLs.
- [ ] Deserialization uses type/schema allowlists and object graph limits.
- [ ] Tenant context is derived from a trusted server-side source.
- [ ] Raw inputs and rejected payloads have retention, encryption, and access policies.
- [ ] Logs and traces redact secrets and sensitive data.
- [ ] Data flows have correlation, lineage, and destination inventories.
- [ ] Alerts exist for size/rate spikes, signature failures, parser errors, and unknown producers.
- [ ] Consumers reprocess inputs with appropriate validation and authorization.
- [ ] Runbooks exist for quarantining, revoking producer credentials, preserving evidence, and safe replay.
- [ ] Testing is performed within approved scope and after changes.

## Conclusion

A data entry point is where data crosses a trust boundary and begins influencing internal system processing. Protecting entry points requires a complete inventory of sources and protocols, producer verification, provenance preservation, schema and business-rule validation, consistent canonicalization, and resource limits. Controls must follow the data to the sink: queries, file paths, shells, templates, network requests, storage, or downstream messages all require context-appropriate safeguards. Asynchronous files, messages, webhooks, and imports also require quarantine, replay protection, idempotency, and re-verification at the consumer. When every input is linked to its source, tenant, parser, consumer, and inspection result, organizations can detect uncontrolled data paths and reduce the risk of malicious data spreading deep into the system.
