# Building a WebFlux Flow to Read and Write Cassandra Events

In this practice, you will build a **Spring WebFlux** service that accepts events over HTTP, stores them in **Apache Cassandra** using **Spring Data Cassandra Reactive**, and then reads events by tenant/day and streams results back as **NDJSON**. The goal goes beyond merely calling `insert()` and `select()`: the application must query by **partition key**, bound read sizes, avoid blocking on Reactor threads, and understand failure modes of a distributed database.

This exercise belongs to the **Practice** chapter of the `SPRING_DATA_CASSANDRA` module. It combines entity mapping, `ReactiveCassandraOperations` (the reactive counterpart of `CassandraTemplate`), CQL queries, pagination/streaming, consistency, and performance control. At the end, we cover integration testing against real Cassandra.

## 1. Problem Statement and Completion Criteria

The sample application is a simple event store: when a device or service emits an event, an HTTP client writes it; a monitoring screen reads events for **one tenant on one UTC day**.

| API | Role | Contract |
| --- | --- | --- |
| `POST /api/tenants/{tenantId}/events` | Write an event | Accepts `eventId`, `occurredAt`, `type`, `payload`; returns `201 Created` with the written event |
| `GET /api/tenants/{tenantId}/events?day=YYYY-MM-DD&limit=50` | Read events of a day | Returns at most 100 rows ordered newest-first as `application/x-ndjson` |

Technical requirements:

1. Do not use JDBC/JPA or `Thread.sleep()`/`block()` inside controllers or services.
2. Cassandra requests must use the **partition key**; never add `ALLOW FILTERING`.
3. Each event has a client-supplied stable ID and timestamp; resending the same key tuple must not create a second row.
4. Read queries apply `limit` and target **a single day bucket**.
5. Include tests proving write and read over HTTP while verifying data from other tenants never leaks across.

**Sample limitation:** the API does not implement authentication yet. `tenantId` in the URL is only for the learning environment. In production, enforce tenant authorization from the authenticated principal **before** executing CQL.

### Architecture Overview

```mermaid
flowchart LR
    A[HTTP client] --> B[WebFlux Controller]
    B --> C[EventService]
    C --> D[ReactiveCassandraOperations]
    D --> E[Reactive Cassandra Driver]
    E --> F[(Cassandra)]
    F -. Rows per partition .-> E
    E -. Reactive stream .-> D
    D -. Flux EventRow .-> C
    C -. Flux EventResponse .-> B
    B -. NDJSON .-> A
```

For writes, the service returns `Mono<EventResponse>` because one request produces one result. For reads, the service returns `Flux<EventResponse>` because multiple rows may stream; WebFlux serializes each element as a JSON line. A reactive stream lets data process and flush incrementally on downstream demand, yet **does not automatically cap total rows** unless you apply `limit` or pagination bounds.

## 2. Query-First Table Design Before Writing Java

The primary query is "fetch recent events for tenant T on day D." Choose:

- **Partition key:** `(tenant_id, bucket_day)`, scoping queries to one tenant and one UTC day.
- **Clustering key:** `(occurred_at, event_id)`, sorting chronologically and breaking ties for equal timestamps.
- **Regular columns:** `event_type`, `payload`.

In a single-node Cassandra learning setup:

```sql
CREATE KEYSPACE IF NOT EXISTS event_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS event_lab.events_by_tenant_day (
    tenant_id uuid,
    bucket_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, bucket_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

Using `SimpleStrategy` with replication factor 1 is **strictly for the practice environment**. In multi-datacenter Cassandra deployments, plan topology and replication (typically `NetworkTopologyStrategy`), and select consistency levels matching requirements.

Target read query:

```sql
SELECT tenant_id, bucket_day, occurred_at, event_id,
       event_type, payload
FROM event_lab.events_by_tenant_day
WHERE tenant_id = ? AND bucket_day = ?
LIMIT ?;
```

Default ordering follows the declared `CLUSTERING ORDER BY`; no in-memory sorting of the entire result set in Java is needed. Both `tenant_id` and `bucket_day` must appear **together**, as they form the partition key. `event_id` in the clustering key differentiates rows sharing the same `occurred_at`.

### 2.1. Why Bucket by Day?

Using only `tenant_id` as the partition key lets a long-lived tenant build an unboundedly huge partition. Daily bucketing caps partition growth over time. Still, daily buckets **do not guarantee small partitions**: a tenant producing millions of events per day may need hourly buckets or controlled sharding.

Convert `occurredAt` to `bucketDay` in **UTC** so events near timezone boundaries are not placed into the wrong day:

```java
LocalDate bucketDay =
    event.occurredAt().atZone(ZoneOffset.UTC).toLocalDate();
```

Never derive the date from the server's default timezone, because instances in different regions could write the same event to different partitions.

### 2.2. Two Business Constraints to Remember

1. **Multi-day queries:** a single `GET?day=...` request reads one partition. Reading a 7-day range requires fanning out across corresponding partitions, capping days, and merging order/latency in the service—never scanning the whole table.
2. **Event ID uniqueness:** the primary key includes both `occurred_at` and `event_id`. Resending **all key components identically** upserts a single row; resending the same `eventId` with a different `occurredAt` creates **two rows**. If system-wide deduplication by `eventId` is required, design a dedicated constraint/registry rather than assuming this key enforces it.

## 3. Setting Up Spring Boot WebFlux and Cassandra Reactive

Examples use **Java 17+**, **Spring Boot 3.x**, Boot-compatible **Spring Data Cassandra**, and Java Driver 4.x managed by Spring Boot dependency management. For other version lines, adjust imports/configs to match your APIs.

In `build.gradle` (Gradle Groovy), with the Spring Boot plugin and dependency management configured:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-data-cassandra-reactive'
    implementation 'org.springframework.boot:spring-boot-starter-validation'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'io.projectreactor:reactor-test'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:cassandra'
}
```

`application.yml` configuration for local Cassandra:

```yaml
server:
  port: 8080

spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: event_lab
    schema-action: none
    request:
      timeout: 3s

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics
```

`local-datacenter` must match the connected cluster's datacenter name; `datacenter1` is just a common local example. Setting `schema-action: none` prevents the app from **auto-creating or dropping tables**. Execute the CQL from section 2 via `cqlsh`/migration tools **before** starting the application. In production clusters, never run DDL from every application instance.

## 4. Entity Mapping with a Composite Primary Key

Separate the primary key `EventKey` from the row body `EventRow`. Spring Data Cassandra uses `@PrimaryKeyClass`, `@PrimaryKeyColumn`, `@Table`, and `@PrimaryKey` to map to the CQL table.

### 4.1. Primary Key

```java
package example.events;

import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class EventKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "bucket_day", ordinal = 1,
                      type = PrimaryKeyType.PARTITIONED)
    private LocalDate bucketDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 2,
                      type = PrimaryKeyType.CLUSTERED)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 3,
                      type = PrimaryKeyType.CLUSTERED)
    private UUID eventId;

    public EventKey() { }

    public EventKey(UUID tenantId, LocalDate bucketDay,
                    Instant occurredAt, UUID eventId) {
        this.tenantId = tenantId;
        this.bucketDay = bucketDay;
        this.occurredAt = occurredAt;
        this.eventId = eventId;
    }

    public UUID getTenantId() { return tenantId; }
    public LocalDate getBucketDay() { return bucketDay; }
    public Instant getOccurredAt() { return occurredAt; }
    public UUID getEventId() { return eventId; }

    public void setTenantId(UUID tenantId) { this.tenantId = tenantId; }
    public void setBucketDay(LocalDate bucketDay) { this.bucketDay = bucketDay; }
    public void setOccurredAt(Instant occurredAt) {
        this.occurredAt = occurredAt;
    }
    public void setEventId(UUID eventId) { this.eventId = eventId; }

    @Override
    public boolean equals(Object value) {
        if (this == value) return true;
        if (!(value instanceof EventKey other)) return false;
        return Objects.equals(tenantId, other.tenantId)
            && Objects.equals(bucketDay, other.bucketDay)
            && Objects.equals(occurredAt, other.occurredAt)
            && Objects.equals(eventId, other.eventId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, bucketDay, occurredAt, eventId);
    }
}
```

The `ordinal` attributes mirror the order of components in the CQL primary key. `DESC/ASC` ordering in this example is defined by the DDL; `schema-action: none` ensures the DDL remains the source of schema truth rather than letting the framework infer orderings. In real apps, verify column names, Java/CQL types, and mappings against your Spring Data release.

### 4.2. Event Entity

```java
package example.events;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_tenant_day")
public class EventRow {
    @PrimaryKey
    private EventKey key;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    public EventRow() { }

    public EventRow(EventKey key, String eventType, String payload) {
        this.key = key;
        this.eventType = eventType;
        this.payload = payload;
    }

    public EventKey getKey() { return key; }
    public String getEventType() { return eventType; }
    public String getPayload() { return payload; }

    public void setKey(EventKey key) { this.key = key; }
    public void setEventType(String eventType) {
        this.eventType = eventType;
    }
    public void setPayload(String payload) { this.payload = payload; }
}
```

`EventKey` represents the composite key, and `EventRow` holds the regular columns. To use a repository for exact primary-key operations:

```java
import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;

public interface EventRepository
        extends ReactiveCassandraRepository<EventRow, EventKey> {
}
```

`EventRepository.findById(key)` fits when the **full key** is known. For "all events of a tenant on a day," the next section uses `ReactiveCassandraOperations` to express partition-scoped CQL directly rather than guessing derived method names for composite-key fields.

## 5. Input and Output DTOs

Keep client payloads distinct from the Cassandra entity. Example using Java records and Spring Boot 3's Jakarta Bean Validation:

```java
package example.events;

import java.time.Instant;
import java.util.UUID;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record CreateEventRequest(
    @NotNull UUID eventId,
    @NotNull Instant occurredAt,
    @NotBlank @Size(max = 64) String type,
    @NotBlank @Size(max = 4096) String payload
) { }
```

```java
package example.events;

import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

public record EventResponse(
    UUID tenantId,
    LocalDate bucketDay,
    UUID eventId,
    Instant occurredAt,
    String type,
    String payload
) { }
```

Here `payload` is a short string to keep mapping simple. If payloads contain arbitrary JSON, consider data types, size limits, schema versioning, and sensitive-data controls. **Never** store unboundedly large event bodies inside a Cassandra partition.

`eventId` and `occurredAt` come from the client and **must stay identical across retries of the same event**. Real apps must validate event timestamp trustworthiness, reject timestamps too far in the past/future, and authenticate tenants; validation annotations here only check shape.

## 6. Reactive Service: Writing with Mono, Reading with Flux

`ReactiveCassandraOperations` exposes non-blocking query/insert operations using Reactive Streams. This is the core of the exercise:

```java
package example.events;

import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.UUID;

import org.springframework.data.cassandra.core.ReactiveCassandraOperations;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@Service
public class EventService {
    private final ReactiveCassandraOperations cassandra;

    public EventService(ReactiveCassandraOperations cassandra) {
        this.cassandra = cassandra;
    }

    public Mono<EventResponse> append(UUID tenantId,
                                      CreateEventRequest request) {
        LocalDate day = request.occurredAt()
            .atZone(ZoneOffset.UTC).toLocalDate();

        EventKey key = new EventKey(
            tenantId, day, request.occurredAt(), request.eventId());
        EventRow row = new EventRow(
            key, request.type(), request.payload());

        return cassandra.insert(row)
            .map(EventService::toResponse);
    }

    public Flux<EventResponse> readDay(UUID tenantId,
                                       LocalDate day,
                                       int limit) {
        Query query = Query.query(
            Criteria.where("tenant_id").is(tenantId)
                .and("bucket_day").is(day)
        ).limit(limit);

        return cassandra.select(query, EventRow.class)
            .map(EventService::toResponse);
    }

    private static EventResponse toResponse(EventRow row) {
        EventKey key = row.getKey();
        return new EventResponse(
            key.getTenantId(),
            key.getBucketDay(),
            key.getEventId(),
            key.getOccurredAt(),
            row.getEventType(),
            row.getPayload()
        );
    }
}
```

Explanation:

- `insert(row)` returns `Mono<EventRow>`. Upon subscription, Spring Data translates the entity to CQL and the Driver performs the write. On failure, `Mono` emits an error signal; **never return `201` before the write completes**.
- `readDay` uses `tenant_id` and `bucket_day` as **code-controlled column names**, while `tenantId` and `day` are **bound values** via Spring Data's query API. Every read stays scoped to one partition.
- `limit` is validated at the controller (section 7) before entering the query. `LIMIT` caps row count, not individual payload size; combine with payload size limits on ingestion.
- `map` converts each `EventRow` to a DTO without collecting the entire Flux via `collectList()`.

**Crucial distinction:** `ReactiveCassandraOperations` uses the reactive template API. Calling synchronous `CassandraTemplate` directly on WebFlux event-loop threads **blocks** even if wrapped in a method returning `Mono`. Never "fix" it with `Mono.just(blockingCall())`, which executes the blocking call eagerly during publisher assembly. Here we use true Spring Data Cassandra Reactive.

### 6.1. Idempotency and Indeterminate Outcomes

Cassandra `INSERT` is a primary-key upsert. If the HTTP client resends **the exact same `tenantId`, UTC day, `occurredAt`, and `eventId`**, the write targets the same row. However:

- If the client changes `occurredAt` across retries, a key component changes and two rows can be created.
- If the client reuses the key with a different `payload`, that is a **data overwrite**, not an immutable event-log guarantee.
- If you require "accept only the first write," design `IF NOT EXISTS` (LWT) on the same key and handle `applied=false`, weighing cost, consistency, and business requirements.
- A `WriteTimeoutException` does not prove Cassandra failed to write. Never retry infinitely or assume you can generate a fresh ID to "fix the error."

Strict event pipelines need a **stable event ID** contract, identical payloads on retry, appropriate deduplication, and explicit overwrite policies. This sample implements **same-key upsert**, not system-wide exactly-once semantics.

## 7. WebFlux Controller: JSON POST and NDJSON GET

The controller returns Publishers so WebFlux manages subscriptions and response serialization. Using `application/x-ndjson` lets clients stream each JSON object line by line rather than waiting for the server to assemble a full JSON array.

```java
package example.events;

import java.time.LocalDate;
import java.util.UUID;
import jakarta.validation.Valid;

import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/tenants/{tenantId}/events")
public class EventController {
    private final EventService service;

    public EventController(EventService service) {
        this.service = service;
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    @ResponseStatus(HttpStatus.CREATED)
    public Mono<EventResponse> append(
            @PathVariable UUID tenantId,
            @Valid @RequestBody Mono<CreateEventRequest> body) {
        return body.flatMap(request -> service.append(tenantId, request));
    }

    @GetMapping(produces = MediaType.APPLICATION_NDJSON_VALUE)
    public Flux<EventResponse> readDay(
            @PathVariable UUID tenantId,
            @RequestParam
            @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
            LocalDate day,
            @RequestParam(defaultValue = "50") int limit) {
        if (limit < 1 || limit > 100) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "limit must be between 1 and 100");
        }
        return service.readDay(tenantId, day, limit);
    }
}
```

With Spring Boot 3.x, `jakarta.validation.Valid` with the validation starter validates reactive request bodies. Verify empty bodies, missing fields, malformed JSON, and invalid dates in integration tests; exact validation error payloads depend on your Spring WebFlux version and exception handlers.

**Security note:** the controller trusts `tenantId` in the URL solely to teach the reactive flow. When adding Spring Security, derive the tenant from the principal or check permissions on the requested tenant. `@PathVariable UUID tenantId` **is not proof** that the caller is authorized to read/write that tenant's data.

## 8. Trying the API

After creating the keyspace/table and starting Spring Boot, pick sample IDs:

```text
tenantId = 11111111-1111-1111-1111-111111111111
eventId  = 22222222-2222-2222-2222-222222222222
```

Write an event:

```bash
curl -i -X POST \
  "http://localhost:8080/api/tenants/11111111-1111-1111-1111-111111111111/events" \
  -H "Content-Type: application/json" \
  -d '{
    "eventId": "22222222-2222-2222-2222-222222222222",
    "occurredAt": "2026-11-25T05:30:00Z",
    "type": "DEVICE_ONLINE",
    "payload": "{\"deviceId\":\"sensor-01\"}"
  }'
```

Expected HTTP `201 Created` and a body similar to:

```json
{
  "tenantId": "11111111-1111-1111-1111-111111111111",
  "bucketDay": "2026-11-25",
  "eventId": "22222222-2222-2222-2222-222222222222",
  "occurredAt": "2026-11-25T05:30:00Z",
  "type": "DEVICE_ONLINE",
  "payload": "{\"deviceId\":\"sensor-01\"}"
}
```

Read events for that day:

```bash
curl --no-buffer -i \
  -H "Accept: application/x-ndjson" \
  "http://localhost:8080/api/tenants/11111111-1111-1111-1111-111111111111/events?day=2026-11-25&limit=20"
```

The NDJSON response body has one JSON object per line:

```json
{"tenantId":"11111111-1111-1111-1111-111111111111","bucketDay":"2026-11-25","eventId":"22222222-2222-2222-2222-222222222222","occurredAt":"2026-11-25T05:30:00Z","type":"DEVICE_ONLINE","payload":"{\"deviceId\":\"sensor-01\"}"}
```

NDJSON **is not a JSON array**; clients must parse line by line. If the target partition has no events, the body stream completes with zero lines. Buffering HTTP clients or proxies may still coalesce chunks; `--no-buffer` helps observe streaming in `curl`, though it does not guarantee each line arrives in a separate TCP packet.

### 8.1. Inspecting Directly with CQL

```sql
SELECT event_id, occurred_at, event_type, payload
FROM event_lab.events_by_tenant_day
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND bucket_day = '2026-11-25'
LIMIT 20;
```

Depending on Cassandra/CQL version, a date string literal can be parsed as `date` in the predicate above; from Java, always bind `LocalDate` as shown in the service. To look up a single event by full key, supply both `occurred_at` and `event_id` (or design a dedicated lookup table for `eventId`-only queries).

## 9. Backpressure, Paging, and Load Bounds

`Flux` is a reactive stream; subscribers pace demand via `request(n)`. WebFlux streams chunks downstream and the reactive Java Driver supports on-demand page fetching. However, **never assume each `request(1)` corresponds to exactly one CQL request or network packet**; the Driver prefetches pages by page size and Cassandra serves rows in pages.

### 9.1. Distinguishing Three Bounds

| Bound | Effect | What It Does Not Solve |
| --- | --- | --- |
| `Query.limit(100)` / CQL `LIMIT 100` | Caps logical rows returned by the query | Individual row payloads can still be huge |
| Driver page size | Target rows fetched per page from Cassandra | Does not cap total rows if the client keeps draining all pages |
| Subscriber / WebFlux capacity | Paces processing and response writing | Does not fix poorly designed partition keys or query patterns |

A single row with a multi-MB `payload` can still cause trouble even with `limit=1`. That is why the example caps `payload` at 4096 characters. Production systems should enforce request body size limits at the gateway/server and consider storing large payloads in object storage, keeping only metadata/URIs in Cassandra.

### 9.2. Avoid Unbounded Flux Collection

The read path in the service does:

```java
return cassandra.select(query, EventRow.class)
    .map(EventService::toResponse);
```

Avoid the following when row counts can be large:

```java
// Unsuitable for large event streams:
return cassandra.select(query, EventRow.class)
    .collectList();
```

`collectList()` must wait for and buffer all elements in memory before emitting; while acceptable for tiny tightly bounded sets, it forfeits NDJSON streaming benefits. Similarly, calling `sort()` on a `Flux` buffers all elements to sort; rely on Cassandra clustering order whenever the query permits.

### 9.3. When Multi-Request Cursor Pagination Is Needed

This sample API returns **at most N events for one day**, without next-page pagination. To add "load more":

1. Define a versioned token containing the state required to continue the same **query shape**.
2. Choose between Java Driver paging state or a keyset/cursor built from appropriate clustering key components.
3. Pin tenant, day, sort direction, and consistency policy for subsequent reads.
4. Prevent callers from tampering with tokens to access another tenant; verify token integrity, bind to identity/tenant, and enforce reasonable expiration.
5. Understand that writes/deletes occurring between reads can alter results; Cassandra does not automatically provide an immutable cross-page snapshot.

Spring Data template `select(query)` can return a `Flux` spanning multiple Driver pages inside a single subscription. That **does not automatically create an HTTP cursor** for clients. Never reuse a paging state if the query or bind parameters change.

## 10. Error Handling Appropriate for a Distributed Model

### 10.1. Reads and Writes Have Distinct Errors

| Error | Behavior to Consider |
| --- | --- |
| Malformed input JSON or invalid `limit` | Return `400 Bad Request`, do not issue CQL |
| No events on that day | Return empty stream; not a Cassandra error |
| Cassandra connection lost or insufficient replicas | Return controlled infrastructure error, log/emit metrics |
| `ReadTimeoutException` or client read timeout | Bounded retries with backoff may be appropriate if SLA permits |
| `WriteTimeoutException` or post-send write timeout | Mutation **may have succeeded**; retries must reuse the exact key and payload |
| Overloaded / excessive requests | Throttle concurrency and shed load; never aggressively retry |
| Wrong entity/primary key mapping | Fix code and schema; retrying the same request never helps |

Avoid this pattern:

```java
// Wrong: turns every read/write error into a fake empty result.
return cassandra.select(query, EventRow.class)
    .onErrorResume(error -> Flux.empty());
```

That makes the API look like "no events exist" even while Cassandra is failing. Distinguish **not found / empty** from **unable to read data**. Use `@RestControllerAdvice` to map exceptions to consistent HTTP status codes while hiding internal details and logging appropriate error categories/trace IDs.

### 10.2. Where Should Retries Live?

- **Java Driver** retries handle selected CQL-layer conditions according to retry policies and the statement's idempotency flag.
- **Reactor/service** retries re-subscribe to the publisher, re-issuing the CQL statement.
- Retrying at multiple layers multiplies actual request volume, worsening cluster overload.

For read retries, use `Retry.backoff(...)` with small attempt limits, jitter, and transient-exception filters. For writes, verify keys and side effects are safe to replay, never altering `eventId` or `occurredAt` during retries. Never call unbounded `retry()` on either POST or GET.

### 10.3. Keep All I/O Reactive

Inside Controller/Service, **never call**:

```java
// Examples to avoid inside a WebFlux pipeline:
Mono.just(blockingCassandraTemplate.selectOne(...));
service.append(tenantId, request).block();
Thread.sleep(100);
```

If an external blocking library must be called in another part of the system, isolate and offload it onto a dedicated blocking-I/O scheduler in a controlled manner; that is an exception path, not a reason to replace the reactive driver with a blocking one here.

## 11. Testing End-to-End from HTTP to Real Cassandra

Mocking the service verifies controller routing, but cannot verify entity mapping, partition keys, CQL, or row ordering. For this practice, integration tests should run against real Cassandra via **Testcontainers**, combined with `WebTestClient` or `StepVerifier`.

### 11.1. Cases to Test

| Test Case | Expectation |
| --- | --- |
| POST a valid event | HTTP `201`, entity persisted with correct key and payload |
| GET matching tenant/day | Returns the written event with UTC `bucketDay` |
| GET different tenant on same day | Does not see the first tenant's event |
| Event near 00:00 UTC | Lands in the computed UTC day partition |
| Two events with identical timestamp, distinct `eventId` | Both coexist per clustering key |
| Repeated POST with identical key/payload | Does not increase row count |
| POST reusing `eventId` with different timestamp | May create another row; noted as model boundary |
| GET `limit=0` or `limit=101` | HTTP `400`, does not query Cassandra |
| Missing `eventId` or blank `type` | Validation error |
| Cassandra stopped / unreachable | Returns infrastructure error, never fake empty result |

### 11.2. Service-Layer Testing with StepVerifier

The snippet below illustrates an integration test with `EventService` wired to test Cassandra:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

class EventServiceIT {
    // In real tests: inject EventService from a Spring context
    // connected to a Cassandra Testcontainer.
    private EventService service;

    @Test
    void writeThenReadWithinTenantDay() {
        UUID tenantId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();
        Instant time = Instant.parse("2026-11-25T23:59:59Z");
        LocalDate day = LocalDate.parse("2026-11-25");

        CreateEventRequest request = new CreateEventRequest(
            eventId, time, "DEVICE_ONLINE", "payload");

        StepVerifier.create(
                service.append(tenantId, request)
                    .thenMany(service.readDay(tenantId, day, 10)))
            .expectNextMatches(event ->
                event.eventId().equals(eventId)
                    && event.bucketDay().equals(day)
                    && event.tenantId().equals(tenantId))
            .verifyComplete();
    }
}
```

This is an **illustrative test body**, not a standalone runnable JUnit class since `service` is uninitialized. Use `@SpringBootTest` or a test context configuration to inject `EventService` wired to Testcontainers. If other events exist in the same tenant/day fixture, use targeted assertions or a random `tenantId` as shown.

### 11.3. Starting the Cassandra Testcontainer Before Creating the Spring Context

Setup template for **Testcontainers 1.x**:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.testcontainers.containers.CassandraContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class EventApiIT {
    @Container
    static final CassandraContainer<?> cassandra =
        new CassandraContainer<>("cassandra:4.1");

    static {
        cassandra.start();
        try (CqlSession admin = CqlSession.builder()
                .addContactPoint(cassandra.getContactPoint())
                .withLocalDatacenter(cassandra.getLocalDatacenter())
                .build()) {
            admin.execute("""
                CREATE KEYSPACE IF NOT EXISTS event_lab
                WITH replication = {
                    'class': 'SimpleStrategy',
                    'replication_factor': 1
                }
                """);
            admin.execute("""
                CREATE TABLE IF NOT EXISTS event_lab.events_by_tenant_day (
                    tenant_id uuid,
                    bucket_day date,
                    occurred_at timestamp,
                    event_id uuid,
                    event_type text,
                    payload text,
                    PRIMARY KEY ((tenant_id, bucket_day),
                                 occurred_at, event_id)
                ) WITH CLUSTERING ORDER BY (
                    occurred_at DESC, event_id ASC
                )
                """);
        }
    }

    @DynamicPropertySource
    static void configure(DynamicPropertyRegistry registry) {
        registry.add("spring.cassandra.contact-points", cassandra::getHost);
        registry.add("spring.cassandra.port",
                     cassandra::getFirstMappedPort);
        registry.add("spring.cassandra.local-datacenter",
                     cassandra::getLocalDatacenter);
        registry.add("spring.cassandra.keyspace-name",
                     () -> "event_lab");
        registry.add("spring.cassandra.schema-action",
                     () -> "none");
    }

    @Autowired
    WebTestClient client;

    // Add POST/GET @Test methods in the next section.
}
```

Here the container starts and the schema is created **before** Spring initializes the Cassandra session pointing at keyspace `event_lab`. Creating the keyspace in `@BeforeAll` after the Spring context starts can fail because the keyspace does not yet exist. Context/Service Connection wiring varies across Spring Boot and Testcontainers versions; this template highlights keyspace initialization ordering explicitly.

### 11.4. Testing HTTP POST and Streaming GET

In the `EventApiIT` class configured above, add:

```java
import java.time.Instant;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import reactor.test.StepVerifier;

@Test
void postThenStreamEvents() {
    UUID tenant = UUID.randomUUID();
    UUID event = UUID.randomUUID();
    String occurredAt = "2026-11-25T05:30:00Z";

    client.post()
        .uri("/api/tenants/{tenantId}/events", tenant)
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(Map.of(
            "eventId", event.toString(),
            "occurredAt", occurredAt,
            "type", "DEVICE_ONLINE",
            "payload", "sensor-01"
        ))
        .exchange()
        .expectStatus().isCreated()
        .expectBody()
        .jsonPath("$.eventId").isEqualTo(event.toString());

    var response = client.get()
        .uri("/api/tenants/{tenantId}/events?day=2026-11-25&limit=10",
             tenant)
        .accept(MediaType.APPLICATION_NDJSON)
        .exchange()
        .expectStatus().isOk()
        .returnResult(EventResponse.class);

    StepVerifier.create(response.getResponseBody())
        .expectNextMatches(value ->
            value.eventId().equals(event)
                && value.tenantId().equals(tenant))
        .verifyComplete();
}
```

This test exercises the full **WebFlux -> service -> Spring Data Reactive -> Cassandra** pipeline. Because `tenant` is freshly generated, GET expects one row. To strengthen isolation testing, POST an event for Tenant B on the same day, then GET Tenant A and verify Tenant B's event does not appear in Tenant A's stream. Before production, also test **authorization** so Caller A cannot arbitrarily request Tenant B's URL.

## 12. Observing Latency and Avoiding Unnecessary Load

A reactive API can still overload Cassandra if each request generates excessive CQL or reads oversized partitions. Use **Spring Boot Actuator/Micrometer** alongside Java Driver metrics (if enabled) to monitor:

- `p50/p95/p99` latency for POST and GET, separated by success vs. error.
- Request rate, client timeouts, read/write timeouts, unavailable/overloaded responses.
- **In-flight** request counts and available pool streams per node; do not confuse them with requests queued upstream of the Driver.
- Requests/sec, `limit` values used, and payload sizes; never put high-cardinality `tenantId`/`eventId` into metric labels.
- Cassandra partition sizes, tombstone scans, GC, disk, and network usage as data grows.

Where to measure:

```mermaid
flowchart TD
    A[POST/GET slow] --> B{Slow before CQL or at CQL?}
    B -- Before CQL --> C[Check event loop, validation, serialization, queues]
    B -- At CQL --> D{Pool/driver saturated?}
    D -- Yes --> E[Reduce concurrency, inspect retries/throttling]
    D -- No --> F[Check partition size, query, replicas, disk, GC]
    E --> G[Re-measure latency and errors]
    F --> G
```

Do not increase page size, connection count, or retry count before identifying the bottleneck. For large event datasets, reactive tuning alone is insufficient without well-designed partitions/buckets and TTL/retention policies that account for tombstones.

## 13. Extension Exercises

Once both baseline APIs work, tackle these sequentially:

1. **Add tenant authorization:** integrate Spring Security and verify the caller is authorized to read/write the target `tenantId`; test that cross-tenant access is rejected.
2. **Bound event timestamps:** reject `occurredAt` values too far in the past/future so clients cannot write into arbitrary partitions or skew ordering.
3. **Add single-event GET API:** use `ReactiveCassandraRepository.findById(new EventKey(...))` when the client knows the full primary key; if only `eventId` is known, design a query-driven lookup table.
4. **Multi-page pagination:** build a versioned cursor bound to tenant/day/query shape, sign it, and validate tokens before use.
5. **Test retry stability:** POST the same key/payload twice and verify one row; test reusing `eventId` with a different timestamp to observe deduplication boundaries.
6. **Add retention:** experiment with TTL on appropriate columns and test expiration; evaluate tombstones when many events share a partition.
7. **Reactive error mapping:** add handlers returning controlled HTTP status codes for infra errors, tracking timeout metrics and never turning Cassandra failures into empty Fluxes.
8. **Bounded load test:** measure p95/p99 and in-flight counts while ramping concurrent POST/GET load; check for hot tenants/partitions.

### Acceptance Checklist

| Item | Required Outcome |
| --- | --- |
| Schema | Partition key `(tenant_id, bucket_day)`, clustered by time and ID |
| Writes | POST returns `201` after `Mono` completes; zero `block()` calls |
| Reads | GET uses full partition key and validated `limit` |
| Streaming | `application/x-ndjson` response, one JSON object per line |
| Mapping | `EventKey`/`EventRow` read/write `UUID`, `LocalDate`, and `Instant` properly |
| Data isolation | Tests confirm Tenant A never receives Tenant B's rows |
| Integration test | At least one POST -> Cassandra -> GET test via `WebTestClient` |
| Operational stability | Payload bounds, timeout metrics/detection, no infinite retries |
| Production security | Callers authenticated and tenant permissions checked prior to querying |

## 14. Self-Check Questions

1. Why not use `tenant_id` alone as the partition key when a tenant can emit events over multiple years?
2. Why must `bucket_day` be computed consistently in UTC across all instances?
3. What role does `event_id` play in the clustering key if two events share the exact same `occurred_at`?
4. Which APIs correspond to `Mono<EventResponse>` and `Flux<EventResponse>`, and why?
5. Why does wrapping synchronous `CassandraTemplate` in a `Flux` fail to make queries non-blocking?
6. Why does `application/x-ndjson` fit streaming results, and how does it differ from a JSON array?
7. Does `limit=100` guarantee at most 100 KB of response data?
8. Why is the Driver's page size not a cap on the total data volume an API reads?
9. If a POST hits a write timeout, can we conclude the row was not created?
10. If a second POST keeps `eventId` but changes `occurredAt`, why can two rows result?
11. When a client sends tenant ID in the URL, is safe bind-value parameterization enough for authorization?
12. What different aspects do mocked-repository tests vs. Cassandra Testcontainers tests prove?
13. If event lookup by `eventId` alone is needed without tenant/day, how must table design or query paths change?
14. If GET spans multiple days requiring global ordering, why can't you just add `WHERE bucket_day IN (...)` arbitrarily and expect Cassandra to merge order cleanly?

**Takeaway:** WebFlux solves how to **handle I/O and stream results**; Cassandra dictates how data is **partitioned, ordered, and read**. A real-world system performs reliably only when both sides are designed together: non-blocking reactive APIs, partition-key queries, bounded payloads and reads, retry-safe keys, tenant authorization, and latency/error observability on Cassandra.
