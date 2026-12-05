# Limiting Personal Data in Results, Events, and Logs with Spring Data Cassandra

An application using **Spring Data Cassandra** may store full names, emails, phone numbers, or booking details to serve business workflows. A security problem arises when the application reads the right row from Apache Cassandra yet subsequently puts **too much information** into API responses, event messages, logs, traces, or operational metrics. TLS connections, Cassandra authentication, and syntactically valid repository queries do not automatically prevent this class of exposure.

In the **Security** chapter, this lesson focuses on the principle of **sending personal data only where genuinely needed**, from query-driven table and partition-key design through outputting data via REST, events, and observability tools. Examples use entity mapping, repositories, `CassandraTemplate`, and CQL in the `SPRING_DATA_CASSANDRA` module, while accounting for paging, read-optimized replicated tables, TTLs, and consistency in a distributed data model.

## 1. Goals and Boundaries to Protect

After this lesson, you should know how to:

1. Identify what qualifies as personal data, including **indirect identifiers** and data linkable to individuals across other systems.
2. Select only the right columns, partitions, and authorized objects before constructing response DTOs.
3. Design events with a **minimal data contract**, avoiding spreading sensitive payloads across many consumers, topics, and dead-letter queues (DLQs).
4. Emit logs, metrics, and traces sufficient to diagnose Cassandra failures while limiting sensitive values, excessive cardinality, and prolonged retention.
5. Test data **actually leaving the application**, rather than checking only entity annotations.

### 1.1. Personal Data Is More Than Names or Emails

| Data Category | Example in a Booking App | Risk When Exposed |
| --- | --- | --- |
| Direct identifiers | Full name, email, phone number, address | Identifies or contacts an individual directly |
| Linkable identifiers | `customer_id`, `user_id`, booking code, `tenant_id` | Combined with other data, can infer users or behaviors |
| Context-sensitive content | Special notes, arrival/departure schedule, location, support request details | Reveals schedules, personal needs, or private information |
| Credentials and secrets | Access token, session token, API key, password | Can be abused for unauthorized access; never put raw values in normal logs/events |
| Linkable operational data | IP, user-agent, request ID, trace ID when tied to an account | Enables correlating multiple actions and potential re-identification |

A randomly generated `UUID` is typically less sensitive than an email, yet **does not automatically become anonymous data**: if a system can resolve the UUID back to a customer, it remains a linkable identifier. Replacing emails with plain hashes does not guarantee anonymity either, especially when the value space is small enough to guess.

### 1.2. Viewing the Data Flow

```mermaid
flowchart TD
    A[Authenticated user] --> B[Service checks tenant and permissions]
    B --> C[Cassandra: read only needed columns]
    C --> D[Map to allowed DTO]
    D --> E[API response]
    D --> F[Minimal event]
    B --> G[Structured log / trace / metric]
    C --> H[Denormalized read tables and backups]
    F --> I[Broker / consumer / DLQ]
```

Control points are not limited to the final JSON payload. Data can leak via exception messages, CQL statements with bound values, framework/driver debug logs, event metadata, outbox rows, trace attributes, or metric labels.

## 2. Designing Access Controls from Partition Keys and Queries

Cassandra is optimized for **known queries**. One table typically serves a specific set of read paths, so personal data is easily duplicated across multiple tables to satisfy search needs. Without clear boundaries from the start, the same information can appear in multiple places with different access policies and retention lifetimes.

Suppose the source table for a booking service is:

```sql
CREATE TABLE bookings_by_id (
    tenant_id uuid,
    booking_id uuid,
    owner_id uuid,
    status text,
    starts_at timestamp,
    customer_name text,
    customer_email text,
    customer_phone text,
    private_note text,
    PRIMARY KEY ((tenant_id, booking_id))
);
```

`(tenant_id, booking_id)` is a **composite partition key**. To read a booking, the service needs both key components. `owner_id` supports access checks; `customer_*` and `private_note` have no reason to appear in a simple status response.

Security rules must be defined explicitly:

- **Determine tenant from authenticated identity** (signature- and permission-verified token/session), never blindly trusting a caller-supplied `tenantId` in URL/body.
- Use the **full partition key** and enforce object-level permissions on the booking when different users inside the same tenant have distinct permissions.
- Distinguish "allowed to view booking" from "allowed to view customer contact details"; those two permissions may differ.
- Never use `ALLOW FILTERING` to query one tenant's data and filter permissions only after scanning an overly broad range.
- When adding `bookings_by_owner`, `bookings_by_day`, or `customers_by_email` tables, treat every table as a **data copy requiring control** over permissions, TTL, deletion, and backups.

**Note:** Cassandra authorization by role/keyspace/table does not automatically provide per-tenant or per-row permissions. Tenant isolation and object authorization logic usually belong in the application layer or an explicitly designed isolation architecture. Minimal database permissions are an additional defense layer, not a replacement for service-layer authorization checks.

## 3. Limiting Data in API Responses

### 3.1. Never Return Cassandra Entities Directly

Suppose an entity carries `customerEmail`, `customerPhone`, and `privateNote`. Returning it directly risks accidental leaks whenever someone adds a field to the entity:

```java
// Anti-pattern to avoid in user-facing endpoints:
@GetMapping("/bookings/{id}")
public BookingEntity getBooking(@PathVariable UUID id) {
    return repository.findById(...).orElseThrow();
}
```

Entities are **storage** models, not approved public data contracts. `@JsonIgnore` or `@JsonView` can act as secondary safeguards, but are easily overlooked in serializers, new DTOs, or other event flows. Prefer DTOs with **explicitly allowed** fields:

```java
public record BookingSummary(
    UUID bookingId,
    String status,
    Instant startsAt
) {}
```

Valid response for a status screen:

```json
{
  "bookingId": "927d92b8-43d9-448d-bab5-dc9bba6dd1b9",
  "status": "CONFIRMED",
  "startsAt": "2026-11-25T07:00:00Z"
}
```

This example contains no email, phone number, or notes. Even so, `bookingId` remains a linkable identifier and must be restricted to authorized viewers. If a workflow needs to display the customer's name, create a **separate DTO for that specific role/endpoint**, rather than adding it broadly to every response.

### 3.2. Reading Only Required Columns with CQL

You do not need to run `SELECT *` and filter fields later in JSON serialization. CQL supports selecting only the columns required for authorization and the response:

```sql
SELECT booking_id, owner_id, status, starts_at
FROM bookings_by_id
WHERE tenant_id = ? AND booking_id = ?;
```

Here the service needs `owner_id` to **check permissions**, without returning it in the DTO. Using Java Driver 4 alongside Spring Data Cassandra:

```java
public BookingSummary getSummary(UUID bookingId, AuthenticatedActor actor) {
    SimpleStatement query = SimpleStatement.newInstance(
        "SELECT booking_id, owner_id, status, starts_at " +
        "FROM bookings_by_id WHERE tenant_id = ? AND booking_id = ?",
        actor.tenantId(), bookingId
    );

    Row row = cqlSession.execute(query).one();
    if (row == null) {
        throw new BookingNotFoundException(bookingId);
    }

    UUID ownerId = row.getUuid("owner_id");
    if (!actor.canViewAllBookings()
            && !actor.userId().equals(ownerId)) {
        throw new AccessDeniedException("Booking access denied");
    }

    return new BookingSummary(
        row.getUuid("booking_id"),
        row.getString("status"),
        row.getInstant("starts_at")
    );
}
```

`AuthenticatedActor`, `BookingNotFoundException`, and `canViewAllBookings()` are illustrative domain types that must be defined in the application. To avoid disclosing object existence, some products intentionally return `404` instead of `403` when a user lacks permission; this choice must remain consistent with API policy. Never include `ownerId`, query details, or customer information in error messages sent to clients.

When using **Spring Data Cassandra repositories** or `CassandraTemplate`, still map to DTOs and enforce authorization in the service. To reduce the actual columns fetched from Cassandra, choose projection/column-selection approaches compatible with your Spring Data version; never assume changing a repository method's return type automatically causes the driver to fetch only the DTO's columns.

### 3.3. Safe Inputs and Unintended Data Exposure

Bind values to placeholders like `?` or `PreparedStatement` instead of concatenating user strings into CQL. Parameter binding reduces injection risk and establishes a clear data-type contract. However, **parameter binding does not automatically make data safe to log**: emails or tokens can still leak if you log `statement.get...`, `row.toString()`, or enable sensitive driver logging.

Examples to avoid:

```java
log.debug("Request: {}", request);           // May contain personal data
log.debug("Cassandra row: {}", row);        // May contain sensitive columns
return ResponseEntity.ok(bookingEntity);    // May serialize every field
```

Better practice: log action type, status, error code, and controlled correlation IDs; DTOs include only fields defined in the contract.

## 4. Pagination and Search Must Also Hold Boundaries

When querying lists, access conditions must hold **before fetching a page of data**. In Cassandra, designing a `bookings_by_owner` table keyed by owner (and a bucket if needed to bound partitions) can fit better than reading a whole tenant list and filtering in memory. That table should hold only the columns needed for list display.

| Design | Risk | Mitigation |
| --- | --- | --- |
| Query all tenant bookings then filter by user | Can read excessive data, risk cache/log exposure, and break paging | Design table by owner or access scope; enforce permissions at query time |
| List view includes email/address for "convenience" | Everyone viewing the list sees unnecessary fields | Return only status, timestamp, and required display codes |
| Treating continuation tokens as access grants | Shared tokens can be replayed in a different context | Re-verify auth/tenant/permissions on **every** page request; bind token to query/user as needed |
| Returning exact totals or overly detailed search hits | Can infer existence or activity of others | Scope search fields and displayed details by role |

Cassandra paging state is neither an authentication mechanism nor an immutable snapshot across reads. When data changes during pagination, the API must define result expectations and continue verifying permissions on every page. If issuing public continuation tokens, protect integrity and prevent tokens from leaking deployment/query-key details or being reused across tenants.

## 5. Designing Events with Minimal Data Contracts

### 5.1. What Fact Happened in an Event?

A `BookingConfirmed` event should represent a **business fact**: the booking was confirmed. Many consumers only need the ID to proceed—they do not need full names, emails, phone numbers, or private notes.

```json
{
  "eventId": "4cd55dfb-2b08-4931-a94a-9b982ad491ca",
  "eventType": "BOOKING_CONFIRMED",
  "schemaVersion": 1,
  "tenantId": "dd12abed-12ab-4dae-8fb1-b53f95728943",
  "bookingId": "927d92b8-43d9-448d-bab5-dc9bba6dd1b9",
  "occurredAt": "2026-11-25T07:05:00Z"
}
```

This is an example of a minimal event. `tenantId` and `bookingId` are linkable identifiers, not anonymous values; topic read permissions, retention, and consumer controls are still required. If a consumer genuinely needs an email to send a notification, it can call an authorized data service to retrieve only the value needed for that task, using service-to-service authentication and its own handling policies. Broadcasting **email to every consumer from the start** typically widens exposure far beyond what is needed.

Example Java record serving as an event contract:

```java
public record BookingConfirmedEvent(
    UUID eventId,
    String eventType,
    int schemaVersion,
    UUID tenantId,
    UUID bookingId,
    Instant occurredAt
) {}
```

Avoid publishing a `BookingEntity` object directly as the payload. Adding `customerPhone` to the entity later for a new query could silently inflate every published message. An **intentionally field-selected** DTO/event schema makes changes easy to review before release.

### 5.2. Event Producer, Broker, and Consumer Boundaries

Every event may be persisted in multiple places:

```text
Event-emitting service
  -> outbox / CDC / queue producer
  -> broker topic and replicas
  -> primary consumer
  -> retry topic / dead-letter queue
  -> dashboards, logs, and archives
```

If a payload contains an email, it can remain in topics, DLQs, archives, and logs across multiple teams long after the producer deletes the source record. Control:

1. **Schema:** an approved field list; schema changes undergo privacy and compatibility reviews.
2. **Read permissions:** roles/service accounts may subscribe only to topics they genuinely need.
3. **Retention:** retention limits on data, replicas, and DLQs; failed messages must not linger indefinitely due to missing cleanup.
4. **Retries:** consumers must not log raw message bodies on parse or deserialization failures.
5. **Traceability:** use event IDs/correlation IDs; never use emails as log lookup keys or metric labels.
6. **Data deletion:** define each downstream consumer's responsibility for replicated data.

### 5.3. Outbox and CDC in the Cassandra Model

In systems subject to network failures, publishing a message right after `repository.save()` can fail even after the Cassandra mutation succeeds. Using an outbox, CDC, or reconciliation workflow reduces missed events, provided you understand the distributed trade-offs:

- Cassandra does not provide **general atomic transactions** spanning a source table, an outbox table in another partition, and a message broker.
- LWT with `IF` only resolves conditional updates within its supported scope; it does not cover publishing to a broker.
- CDC and consumers typically operate under **at-least-once** delivery; duplicates, out-of-order events, or replays can occur.
- Never put an entire PII-heavy entity into the outbox "for easy recovery." Outboxes should keep minimal event contracts with dedicated retention bounds.
- `eventId` helps deduplicate, but does not replace business checks if an event arrives after a booking was canceled or expired.

A small event does not guarantee consistency by itself: consumers must still check source state or enforce idempotency rules when outcomes affect permissions, payments, or reservations.

## 6. Protecting Logs, Exceptions, and Observability Data

### 6.1. Allowlist-Based Logging

Instead of calling `toString()` on requests/entities/result sets, log only useful operational attributes. Example:

```java
log.info("booking_confirm outcome={} requestId={} durationMs={}",
         outcomeCode, validatedRequestId, elapsedMillis);
```

`outcomeCode` is a bounded enum/error code; `validatedRequestId` is a generated or format-checked identifier, never raw untrusted header text; `elapsedMillis` is a measurement. When investigating a specific booking, use access-controlled logs or an authorized ID lookup tool in operations rather than dumping customer details into every log line.

Patterns to avoid:

```java
log.info("Booking created: {}", bookingEntity);
log.warn("Request rejected: {}", requestBody);
log.error("Cassandra failed for email={}", customerEmail, ex);
log.debug("CQL={} params={}", cql, bindValues);
```

These logs push PII into many systems: container stdout, log collectors, search indexes, dashboards, and backups. Data once written to logs is usually much harder to purge than rows in the original Cassandra table.

**Structured logging** does not automatically equal security. JSON logs can contain the exact same sensitive fields if the schema is poorly chosen. Policies should rely on an **allowlist** of log fields rather than relying solely on regex scrubbing after logs are emitted.

### 6.2. Beware of Driver and Framework Logs

The Java Driver, Spring Web, validation, serialization, SQL/CQL tracing, and middleware can log data that business code never explicitly prints. Review configurations for your library versions:

- Do not enable DEBUG/TRACE logging for repositories, the driver, or HTTP requests/responses in production without inspecting actual output.
- Never log **bound CQL values**, full rows, or execution contexts containing tokens/emails during error handling.
- Check whether APM agents automatically capture request bodies, query strings, headers, user attributes, or stack locals.
- Strip `Authorization`, cookies, session tokens, credentials, and sensitive form fields from logs, access logs, and traces.
- When tracing slow queries, prefer operation name, table, CL, latency, and **normalized queries** without input values.

Binding a parameter via `?` is safer than concatenating user strings into CQL, yet it remains sensitive data in memory and instrumentation tools. During incident debugging, never turn on full-payload logging unless strict access controls, expiration, scope limits, and purge procedures are in place.

### 6.3. Exception Mapping and Client Error Messages

Exceptions can expose table names, queries, input values, mapping errors, or SDK strings. APIs should return stable error codes and safe messages:

```json
{
  "code": "BOOKING_UNAVAILABLE",
  "message": "Unable to load booking information at this time",
  "requestId": "req-7f91c2"
}
```

The error-handling layer keeps technical details in an **authorized** observability system, while even technical logs must limit what they record. Do not conflate `404` with Cassandra timeouts: "record not found" differs from "unable to confirm whether the record exists." Never return raw `ex.getMessage()` or stack traces to clients.

With Spring Boot, configure default error responses not to leak internal details (verify keys for your version):

```yaml
server:
  error:
    include-message: never
    include-binding-errors: never
    include-stacktrace: never
```

This configuration **does not replace** `@ControllerAdvice` design, exception response DTOs, or tests; custom handlers can still return sensitive data if they use the wrong message or object.

## 7. Metrics, Traces, and Audits: What Information Is Needed for Operations?

### 7.1. Metrics Must Use Bounded Labels

Examples of suitable labels for Micrometer/Prometheus:

| Metric | Suitable Bounded Labels | Labels to Avoid |
| --- | --- | --- |
| `booking_read_total` | `result=success/forbidden/not_found/error`, `route` | `customerEmail`, `bookingId`, `userId` |
| `cassandra_request_seconds` | `operation`, `consistency`, `errorClass` | CQL with bound values, full partition key |
| `booking_event_publish_total` | `eventType`, `status` | Full payload, customer name |
| `booking_authz_denied_total` | `action`, `reasonCode` | Denied user's name/address/email |

Labels containing per-request or per-user IDs cause **high cardinality**, inflating costs and creating sensitive linkable data inside metrics backends. When tracing a specific request, use access- and retention-controlled traces/logs rather than metric labels.

### 7.2. Traces and Correlation IDs Also Need Data Policies

Traces should describe spans like `booking.load`, `cassandra.select`, and `booking.authorize` along with duration, status, and error class. Never add span attributes like `customer.email`, `private_note`, tokens, or raw bodies. Random trace IDs help correlate execution flows, yet still require controlling where they are propagated, who can read them, and retention.

On pagination paths, metrics for page size, fetch count, timeouts, and consistency levels are far more useful than logging individual rows. When Cassandra hits tombstones, hot partitions, or LWT conflicts, aggregate counts and latencies suffice for initial triage; details for a single partition belong in an access-restricted diagnostic workflow.

### 7.3. Audit Logs Differ from Application Debug Logs

Audits answer **who performed what action, when, within what scope, and with what outcome**. An audit event may include a linkable `actorId` and `resourceId`, so audit logs themselves are sensitive data requiring protection. Audits do not need full old/new email values or copies of request bodies.

```json
{
  "auditType": "BOOKING_CONTACT_VIEWED",
  "actorRef": "pseudonymous-actor-reference",
  "resourceRef": "pseudonymous-booking-reference",
  "outcome": "ALLOWED",
  "occurredAt": "2026-11-25T08:00:00Z"
}
```

If using stable pseudonyms to correlate audits, still manage the mapping keys, restrict who can reverse-resolve them, enforce TTL/retention, and support privacy request workflows. **Pseudonymization is not anonymization**; data can still be linked back to individuals.

## 8. Minimizing Data Across Copies and Storage Lifecycles

### 8.1. Cassandra Replicates Data by Query and Replica

The same email might live in `customers_by_id`, `customers_by_email`, `bookings_by_owner`, and events/outboxes. Each table is also replicated by Cassandra according to RF, potentially across multiple datacenters. Protecting personal data therefore requires an inventory:

| Location | Question to Answer |
| --- | --- |
| Source table | Which columns are genuinely needed for storage and business logic? |
| Denormalized read tables | Are email/phone duplicated merely to save a single lookup? |
| Replicas / multi-DC | Which DCs hold the data, and who has operational and read access? |
| Snapshots / backups | How long are copies kept, and can restores resurrect deleted data? |
| Outbox, broker, DLQ | Which sensitive fields appear in payloads/metadata, and what is their retention? |
| Logs / metrics / traces | Are requests, rows, bound values, or linkable IDs logged? |
| Caches, indexes, exports | Who can access them, and is there a deletion/revocation path? |

Query-driven design is not a reason to automatically copy every field. If a screen only needs `status` and `starts_at`, the table backing that screen can store only those columns and the required query keys.

### 8.2. TTL Is Not Instant Secret Deletion

Cassandra supports TTLs on written cells. Once a TTL expires, data is no longer returned by normal reads, yet tombstones, compaction, and physical storage follow separate lifecycles. `DELETE` likewise does not instantaneously erase all replicas, snapshots, backups, or published events.

Therefore, when deleting or time-bounding PII retention:

1. Identify exact tables and columns, including read tables and related copies.
2. Coordinate deletion/revocation across all data consumers; acknowledge and bound propagation lag per business requirements.
3. Set retention on logs, traces, audits, brokers, DLQs, snapshots, and backups; never promise instant erasure where underlying systems do not support it.
4. Reconcile failed/timed-out mutations, since data may remain in one table while removed from another.
5. Account for deleted data resurrection if an old node rejoins after prolonged downtime; repairs and `gc_grace_seconds` must follow appropriate Cassandra operational guidance.

Never describe `status=DELETED` as "personal data deleted"; soft deletes only alter business status. A valid retention policy defines API hiding, live data purging, and handling of replicas/backups per applicable requirements.

### 8.3. Hashing, Masking, and Encryption Serve Different Purposes

- **Masking:** displays only part of an email/phone number when the role allows; masked values can still carry linkable information. Mask by context rather than exposing full values across all endpoints.
- **Plain hashing:** suits certain integrity checks, yet unsalted/unkeyed email hashes are vulnerable to dictionary attacks; never assume anonymity.
- **HMAC with a secret key:** produces lookup identifiers much harder to guess than plain hashes; requires key protection, rotation strategies, and collision handling by design.
- **Encryption at rest and TLS:** protects data on disk or in transit; **does not stop** an authorized service from writing raw PII into JSON/logs/events.

Never treat column names like `encrypted_email` or `masked_phone` as proof of security without key-management policies, decryption permissions, query patterns, and output testing.

## 9. Consistency and Security in Distributed Systems

### 9.1. Permissions Change While Data Exists in Multiple Places

A customer revokes booking-sharing access. A read table or cache in another service that has not received the update may still hold the stale record. Even if a request uses `LOCAL_QUORUM`, Cassandra does not create atomic transactions across partitions/read tables serving different queries.

For sensitive actions such as viewing contact details, downloading documents, or exporting data, services should check the **authoritative active permissions** at the point of use. When stronger guarantees are needed, design matching consistency levels and permission-update protocols; never treat a filtered list table as sufficient authorization.

### 9.2. LWT and Optimistic Locking Protect State, Not Who Can View

LWT `IF status = ...` or entity `@Version` detects concurrent state transitions. They **do not automatically** verify the actor, tenant, or which fields enter an event. Permission checks must precede the action and be re-evaluated if permissions might change between read and write.

If an important write times out, avoid logging the entire entity for "reconciliation." Use `commandId`, status code, version, and an authorized source-read workflow. Log only the fields needed to distinguish **applied**, **confirmed conflict**, and **unknown outcome**.

### 9.3. Never Rely on Consistency Levels Instead of Tenant Isolation

CL `ONE`, `LOCAL_QUORUM`, or `ALL` specifies how many replicas must respond, not which columns a user may see. A `SELECT *` query with stronger CL can still return unauthorized data if the service serializes the wrong entity. Output security requires **access permissions + column selection + DTOs + output contracts**; CL is a parameter supporting data freshness within that design.

## 10. Step-by-Step Implementation Workflow

Suppose the requirement is: "The booking list API shows only status and timestamps; confirmation events announce only the booking ID; logs are sufficient to investigate Cassandra errors." Implementation workflow:

| Step | Action | Proof of Completion |
| --- | --- | --- |
| 1. Map data | List all PII columns and egress points outside Cassandra | Data-flow diagram and owner for every output |
| 2. Lock down permissions | Define tenant/owner/role and viewing purpose per field group | Tests for authorized, unauthorized, and cross-tenant cases |
| 3. Design queries | Choose partition keys and only needed columns, avoiding excess PII in tables | Per-use-case CQL/projections |
| 4. Define API DTOs | Use an allowlist of published fields | Schema review and safe JSON snapshots |
| 5. Define events | Keep only event type, event ID, resource ID, and necessary timestamp | Schema check confirming no email/phone/private note |
| 6. Limit observability | Structure logs/metrics/traces, collector redaction, and driver config | Canary log/trace tests, runtime config review |
| 7. Control retention | Define TTL/lifecycle for source tables, read tables, brokers, logs, and backups | Retention table and purge/reconciliation procedures |
| 8. Regression testing | Run end-to-end tests for permissions, schemas, errors, and events | CI blocks unapproved new fields |

An **allowlist-by-contract** strategy makes changes far easier to review than a blacklist. When a new field is added to `BookingEntity`, summary APIs and events stay unchanged unless an intentional DTO/event schema change is made.

## 11. Testing Data That Actually Leaves the Application

### 11.1. Testing Serialization with Canary Data

Seed test data with easily recognizable strings in sensitive fields, such as `private-test-value-UNIQUE`. Then check whether **field names** or **values** appear in APIs/events/logs. JUnit example with Jackson for the defined DTO:

```java
@Test
void bookingSummaryDoesNotExposeContactFields() throws Exception {
    BookingSummary dto = new BookingSummary(
        UUID.randomUUID(), "CONFIRMED", Instant.parse("2026-11-25T07:00:00Z")
    );

    String json = new ObjectMapper()
        .registerModule(new JavaTimeModule())
        .writeValueAsString(dto);

    JsonNode root = new ObjectMapper().readTree(json);
    assertTrue(root.has("bookingId"));
    assertTrue(root.has("status"));
    assertFalse(root.has("customerEmail"));
    assertFalse(root.has("customerPhone"));
    assertFalse(root.has("privateNote"));
}
```

This is a **DTO unit test**: it does not prove the endpoint authenticates callers or that middleware does not inject extra fields. In integration tests, call the real controller with authorized and unauthorized identities, inspect returned JSON, and check schemas of logs/events emitted during that operation. Configure `ObjectMapper` identically to the application to avoid format or module mismatches.

### 11.2. Testing Tenant and Owner Authorization

Minimum scenarios:

1. Tenant A, true owner, summary permission: endpoint returns only the public fields.
2. Tenant A, different user without broad permissions: returns no booking data.
3. Tenant B attempts the same `bookingId`: cannot read via another tenant's key or tenant A's list table.
4. Actor allowed to view summary but not contact details: detail/contact endpoint denies or restricts fields.
5. Access recently revoked: sensitive read paths verify active permissions rather than relying solely on stale caches/lists.
6. Pagination and replay of another actor's continuation token: fails tenant/role checks.

With multi-node Cassandra, add consistency tests under concurrent permission and data updates; single-node tests only prove behavior in that environment. Use fresh identifiers per case and avoid order-dependent tests.

### 11.3. Testing Events, Retry Topics, and DLQs

Test serializing `BookingConfirmedEvent`, then simulate consumer parse errors and retries. Inspect not only the initial message, but also:

- Records sitting on the broker and DLQ.
- Producer, middleware, and consumer logs on deserialization failure.
- Replayed events when reprocessing `commandId` or timeouts.
- Fields accidentally added by a new schema when an entity expands.
- Retention limits on events and error copies; cleanup criteria after expiry.

An event test checking only "no `customerEmail` in JSON" may miss data stuffed into `metadata`, `raw`, `description`, or a nested object. Combine schema allowlists with canary strings and compare against the approved contract.

### 11.4. Testing Logs, Traces, and Infrastructure Errors

Exercise **authentication failures**, **CQL errors**, **read timeouts**, **LWT conflicts**, and **serialization failures**. Capture logs/traces with a test appender/exporter and scan captured output for canary strings. Verify:

- Zero occurrences of email, phone, token, `private_note`, or raw body.
- Error responses omit CQL, internal table names, credentials, and stack traces.
- Metric labels omit `userId`, `bookingId`, email, and unique request IDs.
- Diagnostic fields such as `operation`, `errorClass`, `requestId`, and latency remain available.
- Whenever driver logging versions or DEBUG/TRACE levels change, re-run security tests before enabling in production.

Canary-string scanning is only one verification layer: if sensitive data is encoded or transformed, the raw string might vanish yet remain identifiable. Combine data tests with **schema and egress-point reviews**.

## 12. Common Design Mistakes

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Returning `@Table` entities straight from controllers | Adding columns to the entity can auto-expose them in JSON | DTOs containing only approved fields; test serializers/APIs |
| Running `SELECT *` in every endpoint | Reads unneeded PII, increasing log/cache exposure | Select columns matching the use case and permissions |
| Trusting only client-supplied `tenantId` | Allows crossing tenant boundaries | Derive tenant from authenticated identity; enforce object authorization |
| Relying on Cassandra roles to protect rows | Cassandra roles do not enforce app-level per-tenant rows | Use service authorization and appropriate isolation schemas |
| Publishing whole entities as events | Duplicates data into brokers, DLQs, and consumers | Minimal event schemas, review every change |
| Logging requests/entities/`Row` with `toString()` | Leaks PII into centralized logs and backups | Structured logs with allowlisted fields |
| Putting emails/user IDs into Prometheus labels | Exposes identifiers and explodes cardinality | Bounded labels; access-controlled traces/logs |
| Assuming hashed emails are anonymous | Vulnerable to dictionary lookup and cross-table linking | Use HMAC/access-limited architectures; still treat as linkable data |
| Treating TLS/encryption at rest as sufficient | Authorized services can still leak PII into JSON/logs/events | Permissions, column selection, DTOs, and output testing |
| Treating TTL/soft deletes as instant global erasure | Replicas, snapshots, brokers, and logs have separate lifecycles | Inventory retention and purge/reconciliation workflows |
| Using LWT/`@Version` instead of authorization | CAS resolves version races, not actor authorization | Separate authorization, domain rules, and concurrency control |

## 13. Practical Exercise

**Context:** a rental platform uses Spring Data Cassandra to manage bookings. The source table stores `customer_name`, `customer_email`, `customer_phone`, `private_note`, `status`, and booking timestamps. There are three data egress paths:

1. `GET /bookings/{id}` API for renters: may show only ID, status, and timestamps.
2. `BOOKING_CONFIRMED` event for a notification service: the producer must not broadcast the entire entity.
3. Operations dashboard: needs Cassandra timeout rates, access-denied rates, and event-publish latency, without PII in metric labels.

Design a solution covering: query-driven tables/partition keys, a service checking permissions from verified identity, a `BookingSummary` DTO, a `BookingConfirmedEvent` schema, allowed log/metric fields, and retention for read tables, brokers, and DLQs. Write at least five test cases demonstrating **zero PII in outputs**, even when CQL or event consumers throw errors.

After finishing, ask yourself: if tomorrow someone adds `customer_date_of_birth` to the entity, will the summary API, event, or logs automatically emit that field? If yes, the design's data boundaries are not tight enough.

## 14. Pre-Production Checklist

- Identify all direct/indirect PII fields and every place data is replicated.
- Each endpoint has its own DTO contract and returns only columns/fields required by role.
- Tenant and object authorization are enforced in the service layer, never trusting arbitrary client parameters.
- Cassandra tables are designed around queries and permissions; pagination cannot bypass authorization.
- Event schemas are allowlist-reviewed; never serialize entities or request bodies directly.
- Brokers, consumers, retry topics, DLQs, and outboxes have explicit read permissions and retention.
- Logs, traces, and metrics contain no tokens, bound values, bodies, `Row`s, or unnecessary sensitive identifiers.
- Error responses use stable codes without exposing stack traces, table names/CQL, or user data.
- TTLs/soft deletes, snapshots, backups, and denormalized tables are covered by a verified data lifecycle.
- API, event, log, and infrastructure-error paths are tested with canaries; re-reviewed whenever dependencies, schemas, or log levels change.

**Conclusion:** protecting personal data in Spring Data Cassandra does not stop at encrypting transport or restricting database access. It requires **designing tables properly around queries, verifying per-object permissions, selecting only needed columns and DTOs, keeping events small, bounding logs/traces/metrics, and managing copies across the data lifecycle**. When these boundaries are tested directly, the application serves business workflows while shrinking exposure surfaces in a distributed Cassandra environment.
