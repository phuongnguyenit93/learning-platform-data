# Separating Controller, Service, Repository, and DTO Mapper Layers

When developing Java applications with **Spring Data Cassandra**, calling `repository.save(entity)` directly from a REST Controller may look concise. However, this approach quickly becomes problematic when the system must authenticate tenants, compute partition keys, validate input data, choose consistency levels, handle retries, or evolve the API contract without breaking the Cassandra schema.

A well-defined separation of responsibilities is **Controller → Service → Repository**, with a **DTO Mapper layer** sitting at the boundary between HTTP and the application model. The Controller handles the web protocol; the Service holds business rules and orchestration; the Repository accesses data by keys and queries; the Mapper transforms data structures across layers. Specifically for Cassandra, this boundary must protect decisions around **partition keys, clustering keys, denormalization, consistency, and paging** rather than hiding them behind generic CRUD methods.

This lesson belongs to the **Application Design** chapter of the **SPRING_DATA_CASSANDRA** module. We will build an API to store and read **tenant events by day**, using entity mapping, `CassandraRepository`, DTOs, Service, Controller, and extension components such as `CassandraTemplate`/`CqlSession` when needed. Examples target Spring Boot 3.x, Java 17+, and Spring Data Cassandra 4.x; verify dependency versions and add imports/boilerplate appropriate for a real project.

## 1. Four Responsibilities That Should Not Be Mixed

| Component | Should Be Responsible For | Should Not Be Responsible For |
| --- | --- | --- |
| **Controller** | HTTP routes, request/response, bean validation, extracting authenticated identity, HTTP status codes | Building CQL, guessing partition keys, saving entities directly, or handling database retries |
| **Service** | Business rules, determining UTC buckets, orchestration, idempotency control, state transitions, and error policies | Accessing `HttpServletRequest` directly unless necessary; depending on JSON details |
| **Repository / data access** | Valid CQL aligned with partition keys, entity mapping, preparing queries, and passing read/write options to the driver | Deciding which tenant a user can access or returning HTTP status codes |
| **DTO Mapper** | Converting request DTOs to commands, application results to response DTOs, formatting/versioning public APIs | Calling repositories, checking permissions, triggering side effects, or generating arbitrary random IDs |

A write flow can be illustrated as:

~~~text
HTTP POST + JWT
       |
       v
EventController -----> EventDtoMapper.toCommand(request)
       |                       |
       |                 CreateEventCommand
       v                       |
EventService <------------------+
       |
       +-- validate business rules
       +-- compute event_day in UTC
       +-- build complete EventKey
       v
EventRepository.save(EventEntity)
       |
       v
Cassandra replicas
       |
       v
EventService -> EventView -> DTO Mapper -> HTTP response
~~~

**Dependency rule:** the web layer depends on the service/mapper; the service depends on the repository and application model; the repository depends on Cassandra mapping. The data layer knows nothing about HTTP responses, cookies, or status codes.

## 2. Start from Use Cases and Access Patterns, Not from the Controller

For example, the API needs two behaviors:

1. **Write an event** for the authenticated tenant; the client provides `eventId`, `occurredAt`, `eventType`, and `payload`.
2. **List recent events** for the tenant on a given day, up to 50 rows in the basic example.

Illustrative contract:

~~~http
POST /api/v1/events
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "eventId": "550e8400-e29b-41d4-a716-446655440000",
  "occurredAt": "2026-11-25T08:15:00Z",
  "eventType": "ORDER_PAID",
  "payload": "{\"orderRef\":\"O-1001\"}"
}
~~~

And a GET request:

~~~http
GET /api/v1/events?day=2026-11-25
Authorization: Bearer <access-token>
~~~

**Do not put `tenantId` in the request body and trust it implicitly.** The tenant is derived from the authenticated/authorized identity (or explicitly checked for permission if the API allows multi-tenant access). The Service is responsible for preventing users from reading or writing data outside their granted tenant scope.

Keeping `eventId` stable across client retries of the same command helps prevent duplicate rows caused by generating new IDs. However, **sharing the same primary key does not automatically prove a request is completely idempotent**: a different payload with the same ID can upsert and overwrite old data, and side effects outside Cassandra still require separate protection.

## 3. Cassandra Tables Must Match the Two Use Cases Exactly

Partition by **tenant and UTC day**, with clustering in descending event timestamp order:

~~~sql
CREATE KEYSPACE IF NOT EXISTS activity_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE IF NOT EXISTS activity_ks.events_by_tenant_day (
    tenant_id   uuid,
    event_day   date,
    occurred_at timestamp,
    event_id    uuid,
    event_type  text,
    payload     text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (
    occurred_at DESC, event_id DESC
);
~~~

Explanation:

- **Partition key** is `(tenant_id, event_day)`: both values must be bound when reading a day's history.
- **Clustering columns** are `(occurred_at, event_id)`: uniquely identify rows and ordering within the partition; `event_id` disambiguates events with identical timestamps.
- `event_type` and `payload` are regular columns. For lists with many rows, consider selecting a small projection instead of reading long payloads.
- RF=3 and datacenter name `dc1` are illustrative only; production must design replication according to the real topology.

The GET above hits only a single partition:

~~~sql
SELECT tenant_id, event_day, occurred_at, event_id,
       event_type, payload
FROM activity_ks.events_by_tenant_day
WHERE tenant_id = ?
  AND event_day = ?
LIMIT 50;
~~~

If in the future you need to find events **by type across the entire tenant**, querying `WHERE event_type = ?` does not automatically become efficient. You must consider a **separate read table** designed for that query, an appropriate index, or a dedicated search system. **The Service should not hide a cluster-wide scan behind a method named `findAllByType()`.**

Choosing day as a bucket is also not automatically suitable for every tenant: measure row/byte counts, peak throughput, tombstones, and hot partitions; if a single day grows too large, shard by hour/bucket at the cost of querying multiple buckets.

## 4. Clean Package Structure with Clear Boundaries

An illustrative module structure:

~~~text
com.example.activity
├── api
│   ├── EventController.java
│   ├── EventDtoMapper.java
│   ├── CreateEventRequest.java
│   ├── EventResponse.java
│   └── ApiExceptionHandler.java
├── application
│   ├── EventService.java
│   ├── CreateEventCommand.java
│   └── EventView.java
├── persistence
│   ├── EventEntity.java
│   ├── EventKey.java
│   └── EventRepository.java
└── security
    └── AppPrincipal.java
~~~

This is a **suggested layout**, not a requirement to create these files as part of reading this guide. You can further split into `port`/`adapter` in large projects, though there is no need to over-engineer excessive interfaces for a simple API.

**Boundaries matter more than package names:** request DTOs do not pass through repositories, persistence entities do not appear in public JSON APIs, and controllers do not call `CqlSession` directly.

## 5. HTTP DTOs: Independent of @Table and Primary Keys

The request DTO represents the contract sent by the client, with validation at the boundary:

~~~java
package com.example.activity.api;

import java.time.Instant;
import java.util.UUID;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record CreateEventRequest(
    @NotNull UUID eventId,
    @NotNull Instant occurredAt,
    @NotBlank String eventType,
    @Size(max = 8192) String payload
) {}
~~~

Response DTO:

~~~java
package com.example.activity.api;

import java.time.Instant;
import java.util.UUID;

public record EventResponse(
    UUID eventId,
    Instant occurredAt,
    String eventType,
    String payload
) {}
~~~

These records have **no `@Table`, `@PrimaryKeyColumn`, or `@Column`**. Renaming a JSON field, hiding an internal column, or changing the API version will not force changes to the Cassandra schema.

`@NotNull` and `@NotBlank` validations catch input shape errors. **They do not check all business rules**, such as whether the event timestamp is within an allowed range, whether the event type is valid, payload limits after encoding, or whether the tenant has write permission. Those rules belong to the service and authorization mechanism.

For real JSON payloads, you can choose `JsonNode` or a dedicated DTO instead of a nested JSON string. This lesson uses `String` to keep the CQL `text` mapping example simple.

## 6. Commands and Results in the Application Layer

Avoid letting `EventService` accept `HttpServletRequest` directly or depend on Spring MVC classes. Use plain Java command/value objects:

~~~java
package com.example.activity.application;

import java.time.Instant;
import java.util.UUID;

public record CreateEventCommand(
    UUID eventId,
    Instant occurredAt,
    String eventType,
    String payload
) {}

public record EventView(
    UUID eventId,
    Instant occurredAt,
    String eventType,
    String payload
) {}
~~~

To compile, place **each public record in its own Java file**. `CreateEventCommand` is the data received by the Controller and translated into a business request; `EventView` is the result model returned by the service. They need neither Cassandra nor HTTP annotations.

Why create these additional types instead of passing request DTOs straight into the service?

- The Service can be called from **HTTP, a queue consumer, CLI, or scheduled job** without depending on a JSON contract.
- Changes in API v2 do not force changes to business method signatures.
- Security/tenant/timezone rules are enforced consistently in the service.
- Service tests do not have to construct `MockHttpServletRequest` or mock HTTP.

For small applications, you can reduce abstraction layers when there is genuinely no reuse requirement; however, always keep **Cassandra entities separate from public DTOs**.

## 7. DTO Mapper Does Not Perform Business Logic

`EventDtoMapper` only translates structures between the two boundaries:

~~~java
package com.example.activity.api;

import com.example.activity.application.CreateEventCommand;
import com.example.activity.application.EventView;
import org.springframework.stereotype.Component;

@Component
public class EventDtoMapper {

    public CreateEventCommand toCommand(CreateEventRequest request) {
        return new CreateEventCommand(
            request.eventId(),
            request.occurredAt(),
            request.eventType(),
            request.payload()
        );
    }

    public EventResponse toResponse(EventView view) {
        return new EventResponse(
            view.eventId(),
            view.occurredAt(),
            view.eventType(),
            view.payload()
        );
    }
}
~~~

Strengths of the mapper:

1. **Pure transformation**; does not query Cassandra, generate random request IDs, or check authorization.
2. Easy to unit test with dummy data.
3. Allows response v2 to rename/select fields without touching the entity.
4. When mapping logic becomes complex, you can use MapStruct with explicit configuration, while avoiding hiding business logic inside hard-to-follow expressions.

Avoid patterns like `BeanUtils.copyProperties(request, entity)` to copy blindly: property names are not expressive enough for partition keys, UTC rules, writable fields, and internal security values.

## 8. Cassandra Entity and Composite Key

In the data layer, separate `EventKey` from `EventEntity` to reflect the CQL primary key:

~~~java
package com.example.activity.persistence;

import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class EventKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private UUID eventId;

    // No-arg constructor, full constructor,
    // getters/setters, and equals/hashCode.
}
~~~

And the entity:

~~~java
package com.example.activity.persistence;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_tenant_day")
public class EventEntity {
    @PrimaryKey
    private EventKey key;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    // No-arg constructor, constructor,
    // getters/setters per Spring Data mapping.
}
~~~

**You must implement the commented constructors/accessors** to compile the example. Signatures in the service section assume:

~~~java
new EventKey(tenantId, day, occurredAt, eventId);
new EventEntity(key, eventType, payload);

entity.getKey().getEventId();
entity.getKey().getOccurredAt();
entity.getEventType();
entity.getPayload();
~~~

For `EventKey`, implement `equals/hashCode` based on **all key components** and keep Cassandra ordering/types consistent. Do not guess with `@Id` from JPA and omit the composite partition key.

**Cassandra-specific note:** `event_day` is computed from `occurred_at` in UTC in the service layer, not arbitrarily taken from the client; `tenant_id` comes from authenticated permissions, not copied from the body.

## 9. Repository: Methods Reflect Cassandra Read Paths

The Repository focuses on CQL queries and entity mapping:

~~~java
package com.example.activity.persistence;

import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface EventRepository
        extends CassandraRepository<EventEntity, EventKey> {

    @Query("""
        SELECT tenant_id, event_day, occurred_at, event_id,
               event_type, payload
        FROM events_by_tenant_day
        WHERE tenant_id = ?0 AND event_day = ?1
        LIMIT 50
        """)
    List<EventEntity> findRecentByTenantAndDay(
        UUID tenantId, LocalDate day
    );
}
~~~

`CassandraRepository<EventEntity, EventKey>` provides basic operations such as `save` and `findById`. The `@Query` expresses the exact **read condition using the full partition key** and row limit. To use an unprefixed table name without a keyspace, the application must be configured with `activity_ks` as the default keyspace.

Why shouldn't the Repository contain `findAnyEventByType(...)` using `ALLOW FILTERING`? Because the repository is not a way to bypass data model constraints. If use cases change, you must **design a read table/index** for the new pattern.

**Note on `LIMIT 50`:** this example only serves a small list page, not full API pagination. Cassandra does not have traditional SQL offsets; when subsequent pages are needed, use appropriate driver paging state/cursors and bound partition sizes.

## 10. Service: Compute Buckets, Apply Rules, and Orchestrate

The Service receives plain Java commands, determines the partition key itself, calls the repository, and returns HTTP-independent results:

~~~java
package com.example.activity.application;

import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Service;
import com.example.activity.persistence.EventEntity;
import com.example.activity.persistence.EventKey;
import com.example.activity.persistence.EventRepository;

@Service
public class EventService {
    private final EventRepository repository;

    public EventService(EventRepository repository) {
        this.repository = repository;
    }

    public EventView create(UUID tenantId, CreateEventCommand command) {
        if (tenantId == null) {
            throw new IllegalArgumentException("Tenant is required");
        }
        if (command.occurredAt() == null || command.eventId() == null) {
            throw new IllegalArgumentException("Missing event key");
        }

        LocalDate day = command.occurredAt()
            .atZone(ZoneOffset.UTC)
            .toLocalDate();

        EventKey key = new EventKey(
            tenantId, day, command.occurredAt(), command.eventId()
        );
        EventEntity entity = new EventEntity(
            key, command.eventType(), command.payload()
        );

        EventEntity saved = repository.save(entity);
        return toView(saved);
    }

    public List<EventView> findRecent(
            UUID tenantId, LocalDate day) {
        if (tenantId == null || day == null) {
            throw new IllegalArgumentException("Missing tenant or day");
        }
        return repository.findRecentByTenantAndDay(tenantId, day)
            .stream()
            .map(this::toView)
            .toList();
    }

    private EventView toView(EventEntity entity) {
        EventKey key = entity.getKey();
        return new EventView(
            key.getEventId(), key.getOccurredAt(),
            entity.getEventType(), entity.getPayload()
        );
    }
}
~~~

This snippet intentionally illustrates **basic business logic and orchestration**; in a real project you need to add validation for event types, payload length/sensitivity, time skew, retention, idempotency, and per-tenant limits. You can extract `toView` into an `EventPersistenceMapper` when data mapping becomes complex; do not let the controller manipulate `EventEntity` directly.

**Do not equate a service method containing two repository calls with a SQL transaction.** Cassandra does not automatically provide multi-table transaction isolation or rollback just because a method has `@Service` or `@Transactional`. If a workflow must update multiple denormalized tables, you must design retries, idempotency, and reconciliation.

## 11. Controller: HTTP Protocol and Boundary Delegation Only

Controller example with Spring MVC:

~~~java
package com.example.activity.api;

import java.time.LocalDate;
import java.util.List;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;
import jakarta.validation.Valid;

import com.example.activity.application.EventService;
import com.example.activity.security.AppPrincipal;

@RestController
@RequestMapping("/api/v1/events")
public class EventController {
    private final EventService service;
    private final EventDtoMapper mapper;

    public EventController(EventService service, EventDtoMapper mapper) {
        this.service = service;
        this.mapper = mapper;
    }

    @PostMapping
    public ResponseEntity<EventResponse> create(
            @AuthenticationPrincipal AppPrincipal principal,
            @Valid @RequestBody CreateEventRequest request) {
        var result = service.create(
            principal.tenantId(),
            mapper.toCommand(request)
        );
        return ResponseEntity.status(HttpStatus.CREATED)
            .body(mapper.toResponse(result));
    }

    @GetMapping
    public List<EventResponse> findRecent(
            @AuthenticationPrincipal AppPrincipal principal,
            @RequestParam
            @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
            LocalDate day) {
        return service.findRecent(principal.tenantId(), day)
            .stream()
            .map(mapper::toResponse)
            .toList();
    }
}
~~~

`AppPrincipal` is an **application-defined principal type** holding the authenticated `tenantId()` and is only present when Spring Security is properly configured; it is **not generated automatically by Spring**. In production, endpoints must be protected with appropriate authentication/authorization (e.g., JWT Resource Server), rejecting unauthenticated requests and verifying tenant permissions before calling the service. Never extract a tenant from an unverified JWT string or a client-supplied header.

The Controller does not know that the Cassandra table is bucketed by day or that the list is queried via `@Query`. It receives DTOs, calls the Service, and converts `EventView` into a response; therefore changing HTTP routes does not require modifying entities or repositories.

## 12. Tracing the Full Flow from HTTP to Cassandra

When a client calls `POST /api/v1/events`, the following steps occur:

~~~text
1. Spring Security
   - Verify access token/credentials
   - Build principal with allowed tenant

2. Spring MVC / Controller
   - Deserialize JSON -> CreateEventRequest
   - Run bean validation
   - Extract tenantId from principal
   - Mapper -> CreateEventCommand

3. EventService
   - Validate business rules
   - Compute eventDay = occurredAt in UTC
   - Build EventKey(tenantId, eventDay, occurredAt, eventId)
   - Pass entity to Repository

4. EventRepository / Java Driver
   - Mapped write -> INSERT/UPDATE matching Cassandra schema
   - Route based on partition key
   - Execute with configured consistency level and timeout

5. Result
   - Service -> EventView
   - Mapper -> EventResponse
   - Controller -> HTTP 201 and JSON
~~~

**A boundary to protect:** when the Service computes `eventDay`, use the **exact same UTC rule** across every write and read path. If an async consumer computes the day using the JVM timezone while the REST Service uses UTC, data will land in different partitions, and raising the consistency level cannot fix that bug.

For GET, the Service receives `tenantId` and `day`, the Repository binds the **exact partition key** and returns entities; the Service builds `EventView` and the Mapper turns it into a response. Never let the Controller fill in `WHERE tenant_id = ...` or attach `ALLOW FILTERING`.

## 13. Three Validation Layers: Syntax, Business Rules, and Authorization

Do not dump all validation into one place.

| Check | Example | Appropriate Layer |
| --- | --- | --- |
| **Request shape** | `eventId` required, `occurredAt` well-formed, `eventType` non-empty | DTO + Bean Validation/Controller |
| **Business rules** | Event time not too far in the future; event type in supported set; backfill day limits | Service |
| **Authorization** | Principal can read/write tenant A data, but not tenant B | Security layer and application policy checks |
| **CQL validity** | Bind full partition key, matching `timestamp`/`uuid` types | Repository/data access |
| **Operational constraints** | Max page size, payload size, rate limit, request deadline | Controller/service/gateway per responsibility |

A common mistake is checking tenant permissions **only in the Controller** and then letting a queue consumer invoke the service with an arbitrary tenant. If multiple entry points share a business use case, the Service should receive a **trusted actor/authorization context** or a permission policy abstraction so security logic is not duplicated inconsistently.

Do not let clients write an entire entity as JSON simply because the entity shares field names with the request. That easily leads to **mass assignment**: users supplying `tenantId`, `eventDay`, or internal metadata to write into unauthorized partitions.

### Protecting Against Client-Side Tampering

A client might change `eventId` across retries or alter `occurredAt` to create a different row. For endpoints requiring strict idempotency, use a normalized `Idempotency-Key`/request ID mapped to a stable command, and verify the same key is not reused with a different payload. Every request must still enforce authorization and size checks.

## 14. Handle Errors at the Controller Boundary Without Leaking CQL

Never return raw Java Driver messages or stack traces in REST responses. A mapping pattern:

| Scenario | Typically Appropriate HTTP Status | Notes |
| --- | --- | --- |
| Wrong JSON type, missing field, validation failure | `400 Bad Request` | Indicate invalid field without echoing sensitive data |
| Unauthenticated | `401 Unauthorized` | Handled by security filter before Controller |
| Authenticated but lacking tenant access | `403 Forbidden` or `404` per policy | Do not leak resource existence |
| Entity not found by full key | `404 Not Found` | Only query with a valid key |
| Idempotency key/payload conflict or LWT not applied | `409 Conflict` | Return business error code; do not guess prior write outcome |
| Cassandra unavailable, insufficient replicas | `503 Service Unavailable` | Circuit breaker/rate limit/controlled retry |
| Cassandra communication timeout | `503` or `504` per contract | **Write may have succeeded**; requires idempotency/reconciliation |

With Spring MVC, `@RestControllerAdvice` can convert Service exceptions into a consistent error body. Example handling an **application-defined** business exception:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(InvalidEventException.class)
    public ResponseEntity<ProblemDetail> invalidEvent(
            InvalidEventException exception) {
        ProblemDetail detail = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST,
            exception.getMessage()
        );
        detail.setTitle("Invalid event");
        return ResponseEntity.badRequest().body(detail);
    }
}
~~~

This snippet requires imports from `org.springframework.http` and `org.springframework.web.bind.annotation`; `InvalidEventException` must be defined by the application. For infrastructure errors, avoid exposing `exception.getMessage()` from the driver directly to clients because it may contain internal details; log with a request/correlation ID and return a safe message.

**Beware of write timeouts:** an HTTP 503/504 does not guarantee Cassandra did not apply the mutation. Attach a stable request ID and provide a status lookup path or reconciliation mechanism when business effects matter.

## 15. DTO Mapper vs. CassandraCustomConversions

Two kinds of "mapping" are easily confused:

| Mapper | What It Converts | Example |
| --- | --- | --- |
| **EventDtoMapper** | Public HTTP DTO ↔ application command/view | `CreateEventRequest → CreateEventCommand` |
| **Persistence mapper** (application optional) | Application model ↔ persistence entity | `EventView ← EventEntity` |
| **Spring Data custom conversions** | Java property ↔ CQL type/value | Enum, value object, or Cassandra-friendly representation |
| **Jackson** | JSON ↔ Java DTO | ISO-8601 string ↔ `Instant` in HTTP |

The API mapper is **not** the place to coerce a `String` into a `LocalDate` for Cassandra or execute `USING TIMESTAMP`. Those belong to converters/data-access, with explicit schema and versioning rules.

If you need to expand the pipeline:

~~~text
HTTP JSON
  -> Jackson
  -> CreateEventRequest
  -> EventDtoMapper
  -> CreateEventCommand
  -> EventService
  -> EventPersistenceMapper (optional)
  -> EventEntity
  -> Spring Data Cassandra Mapping / Conversions
  -> CQL bind values
~~~

Do not change a key field's converter while ignoring existing data: if writer and reader map differently, the same tenant/event may produce different CQL values or queries will fail to locate the right row.

## 16. When Repository Is Not Enough: CassandraTemplate and CqlSession

`CassandraRepository` works well for basic CRUD and clearly expressible key queries. Avoid forcing every requirement into long, hard-to-verify derived query method names.

| Need | Typically Suitable Access Approach |
| --- | --- |
| Save/read entity by primary key | `CassandraRepository` |
| Explicit SELECT by tenant/day | Repository `@Query` |
| Build CQL conditions from multiple valid options with entity mapping | `CassandraTemplate` |
| Select only a subset of columns and map small results | Projection, `CassandraTemplate`, or `CqlTemplate` |
| Control driver paging state, CL, timeouts, prepared/bound statements | `CqlSession`/Java Driver or appropriate Spring Data APIs |
| Write multiple related mutations | `CassandraTemplate.batchOps()`, within Cassandra batch limits |

An additional data-access layer example can choose `CassandraTemplate` for a key lookup:

~~~java
@Repository
public class EventLookup {
    private final CassandraTemplate template;

    public EventLookup(CassandraTemplate template) {
        this.template = template;
    }

    public EventEntity findExact(EventKey key) {
        return template.selectOneById(key, EventEntity.class);
    }
}
~~~

This is a synchronous API example; import `CassandraTemplate` and `@Repository` matching your Spring Data/Spring Framework versions. The lookup method may return `null` when not found; the Service must translate that into `EventNotFound` or a meaningful domain result.

**Do not put `CassandraTemplate` and `CqlSession` into the Controller.** When a Repository needs lower-level capabilities, create a dedicated **data-access adapter** to run the query while keeping the Service as the orchestration layer.

## 17. Cursor Pagination: HTTP Boundary and Driver State

The `findRecentByTenantAndDay` example returns at most 50 rows. If the UI needs thousands of events, do not bump `LIMIT` to hundreds of thousands or fake SQL offsets.

A practical API:

~~~http
GET /api/v1/events?day=2026-11-25&limit=25
GET /api/v1/events?cursor=<opaque-cursor>
~~~

Responsibilities should be split as follows:

- **Controller:** validate `limit`, accept an opaque string cursor, return `nextCursor`.
- **Service:** keep filter/tenant/sort contracts invariant across pages; orchestrate multiple buckets if needed.
- **Data access:** build the bound statement and apply Java Driver paging state for the **exact same CQL and parameters**.
- **Cursor encoder/decoder:** HMAC-sign or authenticated-encrypt, binding tenant/subject, query ID, filter fingerprint, page size, and expiry.
- **Security:** re-verify tenant permissions on **every request**; do not treat the cursor signature as sufficient authorization.

Driver paging state is not an arbitrary page number and **is not a transactional snapshot**. If data is written, deleted, or expires via TTL between requests, pages may shift. For APIs requiring an immutable export at a point in time, design a separate snapshot/export flow.

### Multiple Days Mean Multiple Partitions

In the example table, querying three days requires reading these partitions:

~~~text
(tenant A, 2026-11-23)
(tenant A, 2026-11-24)
(tenant A, 2026-11-25)
~~~

Do not take the paging state from day 25 and bind day 24. The Service must manage the **current bucket** and per-partition read state in an application-level cursor, along with fan-out/latency limits.

If an API searches across multiple tenants or wide time ranges, the Controller must not pass an "unlimited" parameter down to the Repository; the Service must enforce bounds and query contracts matching the data model.

## 18. Which Policy Owns Consistency, Timeouts, and Retries?

RF is declared on the keyspace; CL can be configured on the Java Driver/execution profile or per statement. Example with RF=3 in dc1:

~~~text
Write LOCAL_QUORUM: requires 2/3 local replicas to respond.
Read  LOCAL_ONE:    requires 1 local replica to respond.
Read  LOCAL_QUORUM: requires 2/3 local replicas to respond.
~~~

An illustrative Spring Boot configuration:

~~~yaml
spring:
  cassandra:
    contact-points: cassandra-dc1.internal
    port: 9042
    local-datacenter: dc1
    keyspace-name: activity_ks
    schema-action: none
~~~

`schema-action: none` prevents the application from altering the schema on startup; keyspaces/tables must be managed beforehand. Endpoints and DC here are example values only; production requires TLS, authentication, and proper cluster configuration.

When a workflow needs a custom CL, it can be configured at the data-access layer:

~~~java
BoundStatement statement = preparedSelect
    .bind(tenantId, day)
    .setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM)
    .setPageSize(25);

AsyncResultSet page = session.executeAsync(statement)
    .toCompletableFuture()
    .join(); // Illustrative only; do not block on event loops.
~~~

The snippet above illustrates driver 4.x and requires importing/configuring `CqlSession`, `PreparedStatement`, `BoundStatement`, and `AsyncResultSet`. **Do not call `join()` on reactive threads or request threads if the goal is non-blocking**; production code can return `CompletionStage` and continue asynchronously or choose the appropriate synchronous API.

**Do not configure independent retries at all three layers** (gateway → Service → driver), as an operation can be executed many times over. The Service decides when a command is safe to retry semantically; data access applies corresponding timeouts/idempotency metadata; the overall system coordinates backoff, deadlines, and reconciliation.

## 19. Upsert Does Not Mean Unique Creation

The Service example uses `repository.save(entity)`. In Cassandra, writes generally have **upsert semantics**: if the primary key already exists, cells can be overwritten depending on write timestamps.

This directly impacts API semantics:

~~~text
Request A: eventId=E1, occurredAt=T1, payload="A"
Request B: eventId=E1, occurredAt=T1, payload="B"

Same tenant and event_day => same full primary key.
Cannot treat both as two distinct events;
cell values may be resolved by write timestamp.
~~~

Therefore **HTTP 201** in the illustrative example means "the server accepted and stored per the command," but **does not guarantee the record did not previously exist**. If the API promises "create once only," a conditional statement is required:

~~~sql
INSERT INTO activity_ks.events_by_tenant_day (
    tenant_id, event_day, occurred_at, event_id,
    event_type, payload
) VALUES (?, ?, ?, ?, ?, ?)
IF NOT EXISTS;
~~~

`IF NOT EXISTS` uses LWT with its own overhead; the `[applied]` column in the result must be inspected. If a previous request succeeded but the response was lost, a retry may receive `applied=false`. The Service must inspect **eventId/request ID and payload fingerprint** to distinguish a valid retry from a true conflict.

Do not assume `save()`, `@Transactional`, or an ordinary batch is enough to achieve an exactly-once effect across multiple tables and external systems.

## 20. When One Operation Writes Multiple Read Tables (Denormalization)

Because Cassandra is typically designed **one table per query**, the same event may be written to:

~~~text
events_by_tenant_day
  -> history by tenant/day

events_by_type_day
  -> history by event_type/day

events_by_order
  -> find all events for an order
~~~

Multiple read tables can make APIs faster, but change how the Service is structured:

1. The Service establishes a **stable command ID**, partition keys, and data to write for each access pattern.
2. Repositories/data-access adapters handle the CQL for each table, **never returning HTTP statuses**.
3. If grouping related mutations is needed, evaluate `CassandraTemplate.batchOps()` or CQL batches in the right scope; **logged batches do not provide SQL-style isolation across multiple partitions**.
4. Timeouts can leave outcomes uncertain; **idempotency, metrics, and reconciliation** are required.
5. Read models must define acceptable staleness/synchronization lag, especially when data is updated or deleted.

Avoid thinking "a service method has three `save()` calls so all three are guaranteed to commit together." Spring does not turn Cassandra operations into multi-table ACID transactions just because the code sits inside one method.

## 21. Synchronous vs. Reactive: Choose One Model Across All Layers

The example so far uses **Spring MVC + synchronous CassandraRepository/CassandraTemplate**. For high throughput and backpressure needs, you can choose **Spring WebFlux + ReactiveCassandraRepository/ReactiveCassandraTemplate**.

| Layer | Synchronous | Reactive |
| --- | --- | --- |
| Controller | Returns `ResponseEntity<T>`/`List<T>` | Returns `Mono<T>`/`Flux<T>` |
| Service | Calls repository and returns values directly | Composes operators on Publishers |
| Repository | `CassandraRepository` | `ReactiveCassandraRepository` |
| Template | `CassandraTemplate` | `ReactiveCassandraTemplate` |
| Schema/CL/TTL rules | Follows Cassandra CQL | **Same rules** |

Do not place a blocking repository inside a WebFlux event loop and expect the API to become non-blocking. Likewise, do not call `block()` inside a reactive service or fire `subscribe()` to "trigger a write" and return HTTP 201 before completion.

**The layered architecture remains the same** when switching to reactive; only value types and the execution model change. Always test cancellation, backpressure, timeouts, retries, and security context propagation across the reactive chain.

## 22. Testing Each Layer Without Booting an Entire Cluster

A practical benefit of layering is easy testing of **isolated logic and boundaries**:

| Test Level | Target | What to Verify |
| --- | --- | --- |
| Mapper unit test | `EventDtoMapper` | Field mapping, null contract, does not invent tenant/ID |
| Service unit test | `EventService` with mocked repository | UTC bucket calculation, full primary key creation, repository called with exact data |
| Controller web test | MVC + security test principal | HTTP validation, tenant auth, error codes, JSON responses |
| Repository integration test | Real Cassandra in test environment | Valid CQL, composite key mapping, clustering order |
| End-to-end | HTTP + Spring + Cassandra | Retry/CL/timeout, partition bucket, response, metrics |

Example service test with JUnit 5 and Mockito:

~~~java
@ExtendWith(MockitoExtension.class)
class EventServiceTest {

    @Mock
    EventRepository repository;

    @InjectMocks
    EventService service;

    @Test
    void createUsesUtcDayAndAuthenticatedTenant() {
        UUID tenant = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();
        Instant occurredAt = Instant.parse("2026-11-25T00:15:00Z");

        when(repository.save(any(EventEntity.class)))
            .thenAnswer(call -> call.getArgument(0));

        service.create(
            tenant,
            new CreateEventCommand(
                eventId, occurredAt, "ORDER_PAID", "ok"
            )
        );

        ArgumentCaptor<EventEntity> captor =
            ArgumentCaptor.forClass(EventEntity.class);
        verify(repository).save(captor.capture());

        EventKey key = captor.getValue().getKey();
        assertEquals(tenant, key.getTenantId());
        assertEquals(LocalDate.of(2026, 11, 25), key.getEventDay());
        assertEquals(eventId, key.getEventId());
    }
}
~~~

Required imports: `org.junit.jupiter.api.Test`, `org.junit.jupiter.api.extension.ExtendWith`, `org.mockito.*`, `org.mockito.junit.jupiter.MockitoExtension`, `java.time.*`, `java.util.UUID`, plus application classes; use static imports for `when`, `any`, `verify`, and `assertEquals`. This snippet is a condensed test example, **not executed in STEP 4**.

A unit test **is not enough** to prove Cassandra understands the mapping, CQL `WHERE` clauses, or secondary indexes. Integration tests against a version-matched test cluster/fixture are required to verify real mapping by reading back with the full key and testing day-partition edge cases.

### Important Edge-Case Tests

- Events at **23:59:59 UTC** and **00:00:01 UTC** are written to two different day partitions.
- Two tenants using the same `eventId` must not read each other's data.
- Missing `occurredAt` or `eventId` is rejected before writing.
- Requests with payloads exceeding the limit are rejected with HTTP 400.
- Same request ID with a different payload is handled according to conflict policy rather than silently overwriting.
- Queries by tenant/day do not use `ALLOW FILTERING` or scan the entire cluster.
- Write timeouts are not assumed to be rollbacks; inspection and retry paths exist.
- Cursor APIs cannot be used to switch tenants/filters or reuse paging state across mismatched queries.

## 23. Where Do Observability and Operations Belong?

| Signal | Layer to Implement | Avoid |
| --- | --- | --- |
| Correlation/request ID | Gateway/Controller, propagate to service | Logging raw access tokens |
| Business command ID and outcome | Service | Logging sensitive payloads |
| Query latency, timeouts, unavailable | Data access/driver metrics | Logging stack traces without metrics |
| Retry count and reconciliation | Service/worker | Unbounded blind retries |
| HTTP 4xx/5xx and latency | Controller/MVC observability | Collapsing everything into HTTP 500 |
| Partition size, tombstones, compaction | Cassandra operations | Relying on `LIMIT` as the only fix for large partitions |

Metric labels should have **low cardinality**; do not use `tenantId`, `eventId`, or payloads as labels on every request. When debugging a specific request, rely on protected trace/correlation IDs subject to retention policies.

Layering helps answer: did the error come from **input**, **business rules**, **mapping**, **CQL**, **replicas/CL**, or **external systems**? If everything lives inside the Controller, isolating and measuring each cause becomes very difficult.

## 24. Anti-Patterns and Improvements

| Anti-Pattern | Why It Is Problematic | How to Fix |
| --- | --- | --- |
| Controller calls `CassandraRepository.save()` directly | HTTP knows entity, keys, and business rules | Controller calls Service; Service orchestrates |
| Returning `EventEntity` directly as JSON | Leaks storage fields, couples schema and API | Use `EventResponse` and DTO Mapper |
| Accepting `tenant_id` from body without permission checks | Risk of cross-tenant reads/writes | Derive tenant from trusted principal/authorization context |
| Mapper calls DB to fetch tenant or generate business IDs | Side effects and hidden logic in mapping | Pure mapping; decisions in Service |
| Service constructs `HttpStatus` and `ResponseEntity` | Domain logic coupled to Spring MVC | Return command results; Controller chooses HTTP status |
| Repository has `findAllByEventType()` missing keys | Cassandra query incompatible with schema | Design query-driven read tables |
| Loading millions of entities and slicing the list in memory | High heap/network usage; ignores paging state | CQL paging/cursors and bounded queries |
| Wrapping multiple saves in `@Transactional` assuming rollback | Cassandra is not a SQL transaction engine | Idempotency, LWT/batches where appropriate, reconciliation |
| Calling `save(entity)` to update one column | Can overwrite values from stale snapshots | Partial updates via CQL/Template |
| Retrying every timeout blindly | Earlier write may already be applied | Stable command IDs, idempotency-aware retries |
| Injecting `CqlSession` into Controller | Mixes business, HTTP, and CQL | Separate data-access adapter |
| Putting blocking calls on the WebFlux event loop | Blocks processing threads | Use consistent reactive access end-to-end |
| Same Java converter but writer/reader store differently | Cannot find right partition, data corruption | Test real mapping and unify CQL representation |

## 25. Spring Data Cassandra Application Design Checklist

- [ ] Schema is designed from **API query patterns**, not derived from Java entities like relational tables.
- [ ] Controller handles only HTTP, basic validation, security context, and DTO mapping.
- [ ] Service owns business rules, tenant scope, partition buckets, idempotency, and timeout/retry policies.
- [ ] Repository/data access owns CQL, binding full partition/clustering keys, entity mapping, and execution options.
- [ ] Public API uses dedicated DTOs; `@Table` entities are never serialized directly.
- [ ] Mapper performs pure conversions without calling the database or triggering side effects.
- [ ] A fixed UTC/timezone rule is enforced when computing `event_day`.
- [ ] Tenant authorization exists across all entry points, not just one Controller.
- [ ] Read paths supply the full partition key; full scans are never hidden behind repository method names.
- [ ] Data needing multiple access patterns is intentionally denormalized with a sync/reconciliation plan.
- [ ] Pagination uses appropriate cursors/paging state, with tokens protected when exposed publicly.
- [ ] CL, timeouts, retries, and idempotency align with RF and workflows; timeouts are never equated with rollbacks.
- [ ] Tests cover Mapper/Service/Controller plus integration tests against Cassandra.
- [ ] Logs/metrics provide visibility into CQL/replica errors without exposing sensitive data.
- [ ] When reactive is required, the entire Controller–Service–Repository stack follows the same non-blocking model.

## 26. Practice Exercises

**Exercise 1 — Assign Responsibilities to Layers.** Given these operations: parsing a date from a query string, checking whether a tenant has write permission, computing `event_day`, running `SELECT ... WHERE tenant_id=?`, converting an entity to JSON, and checking whether a payload exceeds 8 KiB. Assign them to Controller/Service/Repository/Mapper and explain why.

**Hint:** parsing/bean validation in HTTP; permissions and buckets in policy/service; CQL in data access; entity → response DTO in mapper. Payload size can have preliminary checks at the API layer and business limits in the service.

**Exercise 2 — Write a UTC Boundary Test.** Create two commands with timestamps `2026-11-25T23:59:59Z` and `2026-11-26T00:00:01Z`; use Mockito to capture `EventEntity` and assert that they belong to two different `event_day` partitions while preserving the same tenant.

**Exercise 3 — New API by Event Type.** Product requests `GET /events?type=ORDER_PAID&day=...` across multiple tenants. Explain why simply adding a derived repository method is insufficient; sketch the partition key/read table `events_by_type_day`, authorization, and data synchronization mechanism.

**Exercise 4 — Event Write Retries.** A client resends the same `eventId` with a different payload. Design an idempotency key policy, conflict detection mechanism, and HTTP 409 mapping. Contrast standard upserts with `INSERT ... IF NOT EXISTS` and checking `[applied]`.

**Exercise 5 — Multi-Day Cursor.** An API displays 7 days of history. Identify which layer manages the day list and fan-out limits, which layer manages raw paging state, and which layer signs the client token. Explain why a single paging state cannot be reused across multiple partitions with different day binds.

## 27. Self-Check

**Question 1.** Should the Controller send `EventEntity` directly over JSON?

**Answer:** No. Entities depend on the Cassandra schema and may contain internal metadata; return `EventResponse` through a mapper to protect the public contract.

**Question 2.** Who computes `event_day` from `occurredAt` and why?

**Answer:** The Service using a consistent timezone rule (such as UTC), because partitioning is a business/data-model decision. Mappers and Controllers should not introduce divergent bucket calculations.

**Question 3.** Who decides the actual tenant ID written to the partition?

**Answer:** An authenticated and authorized security/application context, which the Service then consumes. Never trust a client-supplied tenant ID.

**Question 4.** Can `@Transactional` turn two `repository.save()` calls on two Cassandra tables into a SQL transaction with full rollback?

**Answer:** No. You must understand CQL semantics, partitioning, batches/LWT where appropriate, and retry/reconciliation mechanisms.

**Question 5.** Should `EventDtoMapper` call `repository.findById()` to enrich data?

**Answer:** No. Mappers should stay pure conversions; the Service/data access layer performs queries and determines what data is returned.

**Question 6.** Why can `GET /events?day=...` read efficiently with the example schema while `GET /events?type=...` is not inherently efficient?

**Answer:** The table uses partition key `(tenant_id, event_day)`; querying by type lacks a matching access path. A dedicated table/index/query design is required.

**Question 7.** Does calling `repository.save()` twice with the same primary key guarantee a single immutable event?

**Answer:** No. Cassandra writes typically upsert and can overwrite cells by timestamp; create-only/idempotency semantics require conditional writes and conflict handling.

**Question 8.** When a write times out, can the Controller be certain Cassandra did not persist the write?

**Answer:** No. The outcome is uncertain; you need stable request IDs, retry policies, and verification/reconciliation paths.

**Question 9.** If an application migrates from MVC to WebFlux, should it keep a blocking repository and call `block()`/`subscribe()` in handlers?

**Answer:** No. Adopt a reactive model across all layers and let the Publisher complete within the request lifecycle without blocking the event loop or returning success before the mutation finishes.

**Question 10.** What must be verified beyond Service unit tests?

**Answer:** Integration tests against real Cassandra to verify composite key mapping, valid CQL, clustering order, paging/consistency, and read/write behavior under replicas/timeouts.

---

**Key Takeaway:** Good application design with **Spring Data Cassandra** starts with **query-driven tables and proper partition keys**, then separates **Controller (HTTP/security boundary)**, **Service (business logic/orchestration)**, **Repository/data access (CQL/mapping/driver)**, and **DTO Mapper (pure data transformation)**. Never expose Cassandra entities as public JSON, never hide cluster scans behind repository method names, never confuse `save()` or `@Transactional` with SQL transactions, and treat **consistency, paging, retries, idempotency, and tenant authorization** as cross-layer design concerns.
