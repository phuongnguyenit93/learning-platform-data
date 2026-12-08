# Validate Schema Before Enqueueing

Asynchronous APIs typically receive a request, place work into a queue or broker, and return `202 Accepted` so the client can track the result later. Because processing happens at a different time and may be executed by a different worker, a malformed message can sit in the queue, be retried repeatedly, cause continuous worker failures, or become a poison message. If the message contains an invalid tenant, actor, operation type, or data, the error can even lead to cross-tenant access or erroneous business execution.

Therefore, producers must **validate the schema before enqueueing**. The API must check the request against the published contract, enforce size and complexity limits, authenticate identity and verify permissions, then construct a well-structured internal message and validate that message before writing it to the queue. Consumers must still re-validate the schema and policy on the receiving side to guard against spoofed messages, version mismatches, compromised producers, or corrupted storage data.

Pre-enqueue validation allows the API to reject errors synchronously, avoids putting unprocessable data into the queue, and draws a clear boundary between invalid requests and errors arising during background processing.

## 1. Why Validate Before Enqueueing?

Suppose an API receives a request to generate a report:

```http
POST /api/v1/report-jobs HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 8a2d...

{
  "reportType": "monthly-sales",
  "from": "2026-10-01",
  "to": "2026-10-31",
  "format": "CSV"
}
```

The API validates the request, creates a job, enqueues a message, and returns:

```http
HTTP/1.1 202 Accepted
Location: /api/v1/report-jobs/job-123
Content-Type: application/json

{
  "jobId": "job-123",
  "status": "QUEUED"
}
```

If the API only parses JSON superficially and enqueues every payload, the worker might receive `from` as an object instead of a date, an unsupported `format`, or an arbitrary `reportType`. Workers could crash, retry the same message repeatedly, and clog the queue.

Common consequences:

- **Poison message:** a message that consistently fails when processed by consumers, gets retried, and consumes resources.
- **Queue pollution:** schema-invalid data accumulates, increasing backlog and operational costs.
- **Security flaws:** payloads containing client-declared tenant/owner/role values, non-allowlisted event types, or disallowed sensitive fields.
- **Unclear responsibility:** the API returned `202`, yet the message was unprocessable from the start.
- **Difficult retries and investigation:** the same failure replays repeatedly while logs fail to show that the producer accepted invalid input.

Pre-enqueue validation does not guarantee the task will succeed. It guarantees the data passed all checks that can be performed at request reception time and conforms to the generated message contract.

## 2. Distinguishing Request Validation, Message Schema Validation, and Business Validation

Three validation layers serve different purposes:

| Layer | What Does It Check? | Timing |
|---|---|---|
| Request validation | Does the HTTP body match the endpoint's expected types, fields, formats, limits, and input rules? | Before creating the job/message |
| Message schema validation | Does the serialized internal message/envelope conform to the contract understood by consumers? | Before enqueueing or publishing |
| Business validation | Is the action valid given the current data state and business rules? | Partially before enqueueing; state-dependent rules must be re-checked when the consumer processes it |

For instance, a request may be schema-valid because `accountId` is a UUID and `amount` is a positive number. However, the account might be locked or the balance might have changed before the worker executes. Schema validation cannot be treated as proof that a transaction is permitted.

A typical workflow includes:

1. Authenticate the caller and determine tenant/actor from trusted sources.
2. Check endpoint permission and object-level permission.
3. Validate syntax, schema, format, size, and complexity of the request.
4. Check business conditions that can be safely confirmed at reception time.
5. Construct the message/envelope from verified data rather than forwarding arbitrary payloads.
6. Validate the message against a schema version supported by consumers.
7. Durably persist the job and message/outbox before returning `202`.
8. Consumer verifies the message, required permissions/context, and business state prior to side effects.

## 3. A Schema Is a Data Contract, Not an Authorization Policy

A schema describes data shape: which fields are required, data types, length limits, enums, nested structures, and versioning. A schema cannot by itself prove that the caller is authorized to use that data.

For example, a schema may permit `tenantId` as a UUID string, but that does not mean a client is allowed to pick an arbitrary tenant. The tenant must come from the authenticated principal or a membership-checked selector. Likewise, a schema may allow `priority` to be `NORMAL` or `HIGH`, but permission to create high-priority jobs must be enforced by a separate policy check.

Do not place access control solely inside validation annotations or JSON Schema. Authorization must be performed server-side based on principal, action, resource, and context. Never use schemas to allow clients to choose arbitrary Java classes, queue names, topic names, or internal event types.

## 4. What Needs to Be Validated Before Enqueueing?

An input validation suite may include:

| Category | Example Checks |
|---|---|
| Syntax | Valid JSON, supported encoding, no ambiguous structures |
| Required fields | All mandatory fields present, not missing or null contrary to contract |
| Type | Strings, integers, decimals, booleans, arrays, and objects have exact types |
| Format | UUIDs, emails, dates, timestamps, enums, and identifiers match published formats |
| Range | Positive numbers, start date before end date, page/batch within bounds |
| Length | Limits on string length, property count, item count, and nested object depth |
| Unknown fields | Reject or handle under explicit rules, avoiding silently accepting dangerous fields |
| Cross-field rules | Field A required when Field B has a value; date ranges do not overlap |
| Tenant/object | Object IDs belong to the tenant and scope allowed for the caller |
| Resource cost | Limits on record count, size, estimated duration, and generated task count |
| Message contract | Event type, schema version, envelope, and metadata are allowlisted |

Not every check belongs inside a single JSON Schema. Use schemas for structure and validators/service policies for cross-field relationships, authorization, or business rules.

## 5. JSON Schema Example for an Asynchronous Request

A schema can specify required fields, data types, enums, limits, and disallow unexpected fields:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.com/report-job-request/1.0.0",
  "type": "object",
  "additionalProperties": false,
  "required": ["reportType", "from", "to", "format"],
  "properties": {
    "reportType": {
      "type": "string",
      "enum": ["monthly-sales", "inventory-summary"]
    },
    "from": { "type": "string", "format": "date" },
    "to": { "type": "string", "format": "date" },
    "format": { "type": "string", "enum": ["CSV", "PDF"] },
    "filters": {
      "type": "object",
      "maxProperties": 10,
      "additionalProperties": false,
      "properties": {
        "region": { "type": "string", "maxLength": 40 },
        "categoryIds": {
          "type": "array",
          "maxItems": 100,
          "items": { "type": "string", "format": "uuid" }
        }
      }
    }
  }
}
```

The schema above is an example for the request and excludes server-managed fields such as `tenantId`, `ownerId`, `status`, `queueName`, or `priority`. `additionalProperties: false` helps reject fields outside the contract; when evolution is needed, version the schema and add fields in a controlled manner.

Note: some validators only enforce `format` if format assertion is enabled. Configure the library to verify `date`, `uuid`, and other used formats; do not assume declaring `format` alone causes every validator to reject invalid values.

## 6. Disallow Client-Supplied Internal Control Fields

Clients should only send data needed for the business operation. The following fields should normally be generated or determined by the server:

- `tenantId`, `ownerId`, `createdBy`, `actorId`.
- `status`, `attempt`, `retryCount`, `processedAt`.
- `queue`, `topic`, `routingKey`, `consumerGroup`.
- Internal `eventType` or command class unless strictly allowlisted.
- `priority`, `delay`, `timeout`, or privileged resource budgets.
- `approvedBy`, `isAdmin`, `trusted`, `signatureVerified`.

If the API must let clients choose an option such as priority level, represent it using a public enum and verify permissions/plan eligibility for that option. Never map a client field directly onto internal message attributes.

Unsafe example:

```java
// Avoid: accepting an entire object containing internal metadata.
@PostMapping("/jobs")
public ResponseEntity<?> enqueue(@RequestBody InternalJobMessage message) {
    queuePublisher.publish(message.getQueueName(), message);
    return ResponseEntity.accepted().build();
}
```

The API should not let clients decide the queue, event type, tenant, actor, or status. Accept a public request DTO, verify the caller, and then have the server construct the internal command/envelope from configuration.

## 7. Check Size and Complexity Before Deep Parsing

Schema validation usually runs after the HTTP body has been read and parsed. Therefore, limits must be enforced before and during parsing:

- Maximum request body size per endpoint; `Content-Length` can be checked early, while still counting actual bytes read.
- Limits on array elements, total nodes/tokens, and property counts.
- Limits on nesting depth to prevent parser or recursive code stack exhaustion.
- Limits on string length, numeric token length, and maximum number of validation errors returned.
- Parse/validation timeouts and concurrent request limits.
- Limits on total batch cost; do not cap only the top-level item count.

Do not wait until the schema validator finishes to discover that a payload is too large. For streaming/chunked bodies, count bytes while reading. When a limit is exceeded, stop reading and return an appropriate error; do not buffer the entire body into the heap.

## 8. Do Not Dynamically Fetch Schemas from Untrusted Data

A dangerous flaw is allowing a request to specify a schema URL that the server fetches to validate against. For example, `schemaUrl` could point to internal addresses, metadata endpoints, or malicious hosts, turning validation into SSRF.

Instead:

- Select schemas from a managed registry/configuration based on an allowlisted operation type.
- Do not let clients pass arbitrary `$ref` URLs, schema URLs, or class names.
- Pin/allowlist schema IDs and versions; cache verified schemas.
- If schemas use `$ref`, resolve only to a trusted registry or local bundle; disable remote resolution outside the allowlist.
- Verify signatures or integrity metadata if schema artifacts are distributed across systems.
- Control schema publish permissions and review changes before deploying to production.

The schema registry is a source of contracts, not a public endpoint for the validator to fetch arbitrary payload-supplied URLs from.

## 9. Schema Versioning and Producer/Consumer Compatibility

Producers and consumers may be deployed at different times. If a producer starts sending new fields before consumers are upgraded, messages may become unprocessable. Conversely, a new consumer may receive older messages from an existing backlog or replay.

Each message should explicitly identify its contract version, for example:

```json
{
  "messageId": "01JQ7N8W6M5Y4K3P2R1S0T9U8V",
  "type": "report.generate",
  "schemaVersion": "1.0.0",
  "occurredAt": "2026-11-18T10:30:00Z",
  "tenantId": "tenant-123",
  "data": {
    "reportType": "monthly-sales",
    "from": "2026-10-01",
    "to": "2026-10-31",
    "format": "CSV"
  }
}
```

This envelope is generated server-side after authenticating and mapping the request. `tenantId`, `messageId`, `occurredAt`, `type`, and `schemaVersion` should not be accepted verbatim from the client.

### Common Compatibility Considerations

| Schema Change | Possible Impact |
|---|---|
| Adding an optional field with a default / consumers ignoring unknown fields | Generally easier to keep compatible, depending on format and consumer policy |
| Adding a required field | Older consumers or older producers may fail to satisfy it |
| Removing a field | Older consumers may still depend on that field |
| Changing a field type | May break compatibility between producer and consumer |
| Changing an enum or field semantics | Older consumers may not understand or may misprocess it |
| Renaming a field | Usually a breaking change without aliases/migration |

Define the appropriate compatibility mode for the format/registry, such as backward, forward, or full compatibility. These terms carry different semantics depending on the registry and serializer; verify the exact behavior of the tools in use. Never assume every additive field change is safe.

### Rollout Strategy

1. Register and review the new schema.
2. Verify consumers can read both new messages and older messages still in the queue.
3. Deploy compatible consumers first if the change requires it.
4. Deploy producers emitting the new version.
5. Monitor deserialization/validation errors and queue backlog.
6. Retire the old schema only after queue retention, replay windows, and old producers have drained.

## 10. JSON Schema, Avro, and Protobuf

Different message formats describe contracts differently:

| Format | Characteristics | Validation Considerations |
|---|---|---|
| JSON + JSON Schema | Human-readable, flexible, well-suited for HTTP APIs and JSON messages | Configure draft version, format assertions, `$ref`, unknown fields, and parser limits |
| Avro | Explicit schema, binary encoding, commonly used with a schema registry | Check schema ID/version, compatibility, and writer/reader schema resolution |
| Protocol Buffers | Typed messages, binary, field numbers, and wire format | Enforce required business fields at the application layer; proto3 scalar defaults may not distinguish absent from default without explicit presence |

Successful serialization does not mean the data is valid for business execution. A Protobuf parser may parse a message where `account_id` is empty or the amount is invalid. An Avro reader may resolve the schema while the actor/tenant remains unauthorized. Every format still requires application-level business validation and authorization.

Do not reuse an internal message schema directly as the public request contract if it includes internal fields or producer-managed metadata. Separating the external request schema from the internal message schema limits what clients can control.

## 11. Validate Before Enqueueing and Re-Validate at the Consumer

The producer/API is the first line of validation; the consumer is an independent validation boundary prior to performing side effects.

Consumers must verify:

- Does the message envelope have a valid structure and a supported schema version?
- Is `type` in the consumer's allowlist?
- Is the producer/service identity authorized to publish this message type according to broker ACLs or trusted signatures/context?
- Do tenant, actor, and delegation metadata come from trusted sources?
- Is the payload within size, depth, and item count limits?
- Has the message been replayed, duplicated (`messageId`), or expired?
- Does the current business state allow execution?

Do not skip consumer validation simply because the producer already validated. Messages may arrive from older producers, different topics, replay tools, migration jobs, dead-letter replays, or compromised broker accounts.

If a consumer receives a schema-invalid message, do not retry indefinitely. Classify permanent vs. transient errors; schema errors that cannot be fixed by retrying should generally be quarantined or sent to a DLQ according to policy.

## 12. Safe Enqueue Flow

A typical flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Async API
    participant V as Validator/Policy
    participant D as Database + Outbox
    participant R as Relay/Publisher
    participant Q as Message Broker
    participant W as Worker

    C->>A: POST command + access token
    A->>V: Authenticate, authorize, validate request
    V-->>A: Validated command + trusted context
    A->>D: Store job and outbox message in transaction
    D-->>A: Commit durable
    A-->>C: 202 Accepted + job URL
    R->>D: Read pending outbox row
    R->>Q: Publish versioned message
    Q-->>R: Broker acknowledgement
    W->>Q: Consume message
    W->>W: Validate schema, identity and current business state
```

Do not return `202 Accepted` merely because the application instantiated an object in RAM or called `send()` without knowing whether the message was durably persisted. Clearly define the acceptance boundary: either the database/outbox transaction has committed or the broker has confirmed a durable publish matching the system's published guarantee.

## 13. Spring Boot Example with Request DTO and Bean Validation

Create a dedicated DTO for public requests:

```java
public record CreateReportJobRequest(
    @NotBlank
    @Size(max = 40)
    @Pattern(regexp = "monthly-sales|inventory-summary")
    String reportType,

    @NotNull
    LocalDate from,

    @NotNull
    LocalDate to,

    @NotNull
    ReportFormat format
) {}

public enum ReportFormat {
    CSV, PDF
}
```

Controller:

```java
@PostMapping("/api/v1/report-jobs")
public ResponseEntity<CreateJobResponse> create(
        @Valid @RequestBody CreateReportJobRequest request,
        @AuthenticationPrincipal Jwt jwt,
        @RequestHeader("Idempotency-Key") String idempotencyKey) {

    UUID userId = UUID.fromString(jwt.getSubject());
    CreateJobResponse job = reportJobService.create(
        userId, request, idempotencyKey);

    return ResponseEntity.accepted()
        .location(URI.create("/api/v1/report-jobs/" + job.jobId()))
        .body(job);
}
```

The service must validate cross-field rules and permissions:

```java
@Transactional
public CreateJobResponse create(
        UUID userId,
        CreateReportJobRequest request,
        String idempotencyKey) {

    if (request.from().isAfter(request.to())) {
        throw new RequestValidationException("INVALID_DATE_RANGE");
    }

    if (ChronoUnit.DAYS.between(request.from(), request.to()) > 366) {
        throw new RequestValidationException("DATE_RANGE_TOO_LARGE");
    }

    TenantContext tenant = tenantResolver.requireCurrentTenant(userId);
    authorization.require(userId, tenant.id(), "report:create");
    reportPolicy.requireAllowedFormat(userId, tenant, request.format());

    return jobCommandService.createAndRecordOutbox(
        userId, tenant, request, idempotencyKey);
}
```

This is illustrative code; appropriate dependencies/imports and validation exception handling matching the API error contract are required. `TenantContext` must be resolved from verified memberships/claims rather than taken directly from the request body. The date limits are only business examples. If permissions or account state can change before the worker runs, the consumer must re-check the required conditions.

## 14. Validate the Internal Message After Mapping

Do not serialize the request DTO directly as the message if the message has a different contract. Map it to an internal command/envelope:

```java
public record ReportJobMessage(
    UUID messageId,
    String type,
    String schemaVersion,
    Instant occurredAt,
    UUID tenantId,
    UUID requestedBy,
    String reportType,
    LocalDate from,
    LocalDate to,
    ReportFormat format
) {}
```

Factory creating server-side metadata:

```java
ReportJobMessage message = new ReportJobMessage(
    UUID.randomUUID(),
    "report.generate",
    "1.0.0",
    clock.instant(),
    tenant.id(),
    principal.userId(),
    request.reportType(),
    request.from(),
    request.to(),
    request.format()
);

messageSchemaValidator.validate("report.generate", "1.0.0", message);
```

The schema validator must validate against the configured schema version and message type. Do not allow clients to dictate `type`, `schemaVersion`, `tenantId`, `requestedBy`, or `messageId`. If the original actor and service caller need to be stored, use explicitly defined fields populated from the verified security context.

## 15. Persisting Jobs and Messages with Transactional Outbox

A common bug is saving a job to the database and publishing a message separately, or publishing the message before saving the job. If one step succeeds and the other fails, the system may end up with an unprocessed job or a message pointing to a non-existent job.

Transactional Outbox closes this gap by writing the business record and outbox row within the same database transaction:

```sql
CREATE TABLE async_jobs (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    requested_by UUID NOT NULL,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE outbox_messages (
    id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    message_type VARCHAR(120) NOT NULL,
    schema_version VARCHAR(40) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ,
    publish_attempts INTEGER NOT NULL DEFAULT 0
);
```

Inside a single transaction:

1. Check the idempotency key and request fingerprint.
2. Create the job in `QUEUED` or `PENDING_PUBLISH` state.
3. Construct the validated message and serialize it into the outbox.
4. Commit the transaction.
5. The relay reads the outbox, publishes to the broker, and marks the row published after receiving acknowledgement.

The relay may publish duplicates if it crashes after broker acknowledgement but before updating `published_at`. Consumers therefore need idempotency/deduplication by `messageId`; an outbox alone does not automatically provide end-to-end exactly-once guarantees.

`202 Accepted` may be returned after the outbox transaction commits if the API contract defines durable acceptance at that point. The response should inform the client that the job is pending publish/queue if needed, without claiming the worker has started processing.

## 16. Idempotency and Validation on Request Retries

Clients may retry `POST` requests after timeouts and accidentally create duplicate jobs. An idempotency key identifies the same logical operation:

- The key must have length and character restrictions.
- Key scope should be bound to the principal/tenant and endpoint.
- The server stores a request fingerprint to detect reuse of the same key with a different payload.
- Same key and same fingerprint return the already-created result/job.
- Same key with a different payload must be rejected, typically with `409 Conflict`.
- The idempotency record and job/outbox row must be created atomically inside the transaction.

Never treat an idempotency key as proof of authentication. Attackers can generate arbitrary new keys; permissions and quotas must still be checked on every request.

## 17. Consumers Must Re-Validate and Re-Check Business State

Pre-enqueue schema validation does not replace processing-time checks. Between enqueueing and consuming, data or permissions may change:

- The user is locked or tenant membership is revoked.
- The account is closed, balance changes, or quota is exhausted.
- The order was cancelled or already processed by another worker.
- The schema version is deprecated or the message was replayed from an older source.
- Producer credentials were revoked or an unauthorized producer wrote to the topic.

Consumers must verify the schema/envelope, producer identity per the trust model, message type, tenant context, and business preconditions at execution time. For financial operations or permission changes, do not rely solely on decisions made at enqueue time if policy requires re-evaluation.

For user delegation, store the actor/requester using a verifiable mechanism and retain only necessary claims. If tokens expire before workers run, do not store raw access tokens for reuse; store secure identity/delegation references or apply policies governing acceptance-time vs. execution-time checks.

## 18. Poison Messages, Retries, and Dead-Letter Queues

Schema-invalid messages are typically permanent errors: retrying the same payload will not make it valid. Consumers should classify errors:

| Error Category | Example | Typical Appropriate Behavior |
|---|---|---|
| Permanent schema error | Missing required field, unsupported version, wrong data type | Do not retry indefinitely; quarantine/DLQ and alert |
| Permanent authorization/policy error | Invalid tenant, unauthorized producer, revoked command | Reject processing, audit; DLQ or terminal state per policy |
| Transient dependency error | Database temporarily unavailable, network timeout | Retry with backoff and attempt limit |
| Business conflict | Order already completed or state no longer eligible | Mark terminal/conflict or trigger compensation flow |
| Unknown processing error | Bug or unclassified exception | Limited retries; move to DLQ after threshold and alert |

The DLQ is an isolation area for investigating and handling messages that cannot be consumed normally. The DLQ is not a place to bypass validation. When replaying, re-verify schema, origin, tenant, permissions, and business state; never replay raw payloads directly into production without controls.

Bound retry counts, backoff, message age, and DLQ retention. Never allow a poison message to enter a tight retry loop that exhausts CPU, network, or broker capacity.

## 19. Error Responses When Pre-Enqueue Validation Fails

If a request fails schema or business input validation, the API should reject it synchronously and create no job or message. Status codes depend on the contract:

| Scenario | Common HTTP Status | Example Code |
|---|---|---|
| Malformed JSON or unparseable body | `400 Bad Request` | `MALFORMED_REQUEST` |
| Missing field, wrong type/format per contract | `400` or `422` | `SCHEMA_VALIDATION_FAILED` |
| Payload exceeds size limit | `413 Content Too Large` | `REQUEST_BODY_TOO_LARGE` |
| Caller lacks permission to create job type | `403 Forbidden` | `ACCESS_DENIED` |
| Object outside tenant/scope | `403` or `404` per policy | `RESOURCE_NOT_ACCESSIBLE` |
| Idempotency key reused with different payload | `409 Conflict` | `IDEMPOTENCY_KEY_CONFLICT` |
| Rate limit/quota exhausted | `429 Too Many Requests` | `QUOTA_EXCEEDED` |
| Queue/outbox dependency cannot durably accept | `503 Service Unavailable` | `ENQUEUE_UNAVAILABLE` |

Validation errors should include field paths and machine-readable error codes without echoing back passwords, tokens, secrets, or entire rejected values. Do not return `202` and only discover request schema errors later in a worker when those errors could be detected before enqueueing.

## 20. Observability and Auditing for Validation/Enqueue

Monitor:

- Number of rejected requests by schema version, endpoint, and error code.
- Rate of valid requests successfully enqueued.
- Validation latency, outbox write duration, and broker acknowledgement latency.
- Number of unsupported schema version messages, deserialization failures, and poison messages.
- Queue depth, oldest message age, retry count, and DLQ rate.
- Schema versions across producers/consumers and remaining old messages in queues.
- Idempotency replay and conflict rates.
- Producer/service identity, tenant, and job type as controlled metadata.

Audits should correlate request ID, job ID, message ID, schema version, actor, and validation outcome. Do not record raw access tokens, API keys, cookies, or sensitive payloads. If payloads must be stored for replay, apply encryption, strict read access controls, retention limits, and proper deletion workflows.

## 21. Testing Pre-Enqueue Schema Validation

Tests should verify both validation outcomes and the presence or absence of enqueue side effects:

| Test Category | Test Cases |
|---|---|
| Required/type | Missing fields, null, wrong types, invalid enums, invalid formats |
| Boundary | Strings/arrays/bodies right at the limit and one unit over |
| Nested payload | Depth, node count, batch size, and error count exceeding limits |
| Unknown fields | Internal fields like `tenantId`, `queueName`, `status`, `retryCount` rejected or ignored per contract |
| Cross-field | Start date after end date, missing dependent fields |
| Authorization | User lacking scope or membership attempts to create a job |
| Tenant tampering | Payload/header attempts to select a tenant outside principal permissions |
| Event type | Client attempts to send non-allowlisted type/topic/queue |
| Schema version | Producer sends unregistered version or consumer does not support it |
| Registry safety | Non-allowlisted `$ref`, spoofed schema URL, or unavailable registry |
| Enqueue boundary | Validation failure creates no job, outbox row, or broker message |
| Durable acceptance | `202` returned only after the published commit/ack point |
| Idempotency | Same key/payload creates no duplicate job; same key/different payload triggers conflict |
| Outbox | Crash before/after publish ack loses no jobs; consumer handles duplicates safely |
| Consumer | Messages with invalid schema/producer/tenant produce no side effects |
| DLQ/replay | Permanent errors do not retry indefinitely; replay re-validates |

Integration tests should use a real broker/test container or fake broker capable of simulating acknowledgements, timeouts, and duplicates. With a schema registry, test compatibility prior to deploying new producers or consumers.

## 22. Pre-Enqueue Schema Validation Checklist

- [ ] Authentication and authorization are performed independently of schema validation.
- [ ] Tenant, actor, and service context are taken from verified sources, never trusting client-declared fields.
- [ ] Request DTOs are separated from internal messages/envelopes.
- [ ] Schemas define required fields, types, formats, enums, ranges, and unknown-field policies.
- [ ] Limits are enforced on body bytes, nesting depth, node count, array size, string length, and validation time.
- [ ] Cross-field and business checks run at appropriate stages; mutable state is re-checked by consumers.
- [ ] Clients cannot arbitrarily choose event types, topics, queues, routing keys, or schema URLs.
- [ ] Schemas are fetched from a trusted registry/configuration; `$ref` does not resolve arbitrarily over the network.
- [ ] Message envelopes contain server-generated message ID, type, schema version, timestamp, and tenant/actor context.
- [ ] Producers validate the mapped message prior to enqueueing/publishing.
- [ ] Consumers continue validating schema, producer, authorization context, and business state.
- [ ] Schema evolution includes a compatibility policy and a rollout plan for older messages in queues.
- [ ] Jobs and outbox rows are persisted atomically; `202` is returned only after the defined durable acceptance point.
- [ ] Idempotency, retries, duplicate delivery, and consumer deduplication are explicitly designed.
- [ ] Permanent schema errors do not retry indefinitely; DLQ/replay are controlled.
- [ ] Tests verify that validation failures create no jobs, messages, or side effects.
- [ ] Logs, metrics, and audits track schema versions/jobs/messages without storing secrets.

## Conclusion

Validating schemas before enqueueing allows an API to reject invalid requests while a synchronous error can still be returned, keeps poison messages out of queues, and protects workers from oversized payloads or dangerous metadata. Separate request schemas from internal message schemas, authenticate callers and tenants independently, validate structure and complexity, construct server-controlled envelopes, manage versions, and persist jobs and messages durably. Consumers must still verify schemas, producer origins, and business state before executing side effects because messages can be replayed, originate from older versions, or become stale after enqueueing. When producers, brokers, and consumers adhere to versioned and tested contracts, asynchronous processing becomes safer and easier to operate.
