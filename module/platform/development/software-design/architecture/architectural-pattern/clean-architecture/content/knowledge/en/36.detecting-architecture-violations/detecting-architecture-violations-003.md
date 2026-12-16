# DTOs, Persistence Models, and Domain Entities Shared Across Every Boundary

## 1. Sharing One Model Couples Every Boundary Together

A course enrollment API may receive JSON, persist to a database, and enforce business rules. If all three responsibilities share a single `Enrollment` class, that class usually accumulates Jackson annotations, JPA annotations, and HTTP-facing fields:

~~~java
@Entity
public class Enrollment {
    @Id
    private UUID id;

    @JsonProperty("student_id")
    private UUID studentId;

    @ManyToOne(fetch = FetchType.LAZY)
    private CourseEntity course;

    private String status;
    private boolean adminOverride;
}
~~~

At first, this approach seems to save mappers. However, schema changes can alter JSON; API changes can affect ORM mapping; internal fields can be serialized accidentally; the domain model ends up carrying framework dependencies and becomes hard to test in isolation.

Clean Architecture requires separating business policy from the UI, database, and frameworks according to the Dependency Rule. Therefore, it is necessary to recognize three model kinds with distinct purposes:

- **Domain entity:** represents the business concept, protecting invariants and behavior.
- **Persistence model:** represents how data is stored and queried with an ORM or database schema.
- **DTO (Data Transfer Object):** represents data crossing a boundary, such as an HTTP request/response or application input/output.

This does not mean every class must be mechanically duplicated. Each boundary needs a model suited to its contract and ownership; when two models truly share the same responsibility, structure, and lifecycle, intentional sharing can be considered. Using one class as the default model across every boundary is the coupling signal worth examining.

After this lesson, learners will be able to:
- Distinguish domain entities, persistence models, and DTOs.
- Identify ORM/serialization leakage into the domain.
- Place mappers in the adapter that owns the boundary.
- Keep domain invariants and API contracts independent of the schema.
- Write tests for mapping, persistence, serialization, and dependency direction.

## 2. Three Models, Three Responsibilities

| Model | Question it answers | Example |
| --- | --- | --- |
| Domain entity | What states/behaviors does the business allow? | `Enrollment.confirm()` |
| Persistence model | How is data stored in tables/columns/relationships? | `EnrollmentRow` with JPA mapping |
| DTO | What data crosses a boundary? | `CreateEnrollmentRequest`, `EnrollmentResponse` |
| Application DTO | What data does the use case accept/return? | `EnrollStudentCommand`, `EnrollmentResult` |

### Domain Entity

A domain entity has identity, state, and business behavior. It protects invariants regardless of whether data arrives via REST, a message, or a database.

### Persistence Model

A persistence model serves ORM mapping, queries, indexes, foreign keys, lazy/eager loading, optimistic versioning, or schema migrations. It may contain annotations and relational structures tailored to the database.

### DTO

A DTO is data exchanged across a boundary. API request/response models must stay stable according to the consumer contract; application DTOs serve the use case and do not necessarily match JSON. Never send ORM entities or domain objects directly outside.

## 3. Boundaries and Mapper Placement in Clean Architecture

An enrollment creation flow might pass through:

~~~mermaid
flowchart LR
    HTTP["HTTP Request DTO"] --> IN["Inbound adapter mapper"]
    IN --> UC["Application input port / use case"]
    UC --> DOM["Domain entity"]
    UC --> OUT["Output port"]
    OUT --> PERSIST["Persistence adapter"]
    PERSIST --> ROW["Persistence model"]
    ROW --> DB[("Database")]
~~~

Reading data goes in the reverse direction: the persistence adapter converts the persistence model into a domain entity; the use case produces an output DTO; the inbound adapter converts the output into an HTTP response DTO.

Mapper placement principles:
- HTTP DTO ↔ application input/output DTO: inbound adapter.
- Domain entity ↔ persistence model: outbound persistence adapter.
- Message schema ↔ application command/event: message adapter.
- Domain entities do not know how to serialize JSON or map JPA.
- Persistence models must not be returned out of the adapter as part of the application contract.

The application layer may define its own input/output DTOs because that is the use case boundary. The REST adapter is responsible for converting the JSON transport model into the application input model.

## 4. Domain Entities Hold Invariants, Not Infrastructure Annotations

Example domain model:

~~~java
package com.acme.enrollment.domain;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class Enrollment {
    public enum Status { PENDING, CONFIRMED, CANCELLED }

    private final UUID id;
    private final UUID studentId;
    private final UUID courseId;
    private Status status;
    private Instant confirmedAt;

    private Enrollment(
        UUID id, UUID studentId, UUID courseId,
        Status status, Instant confirmedAt
    ) {
        this.id = Objects.requireNonNull(id);
        this.studentId = Objects.requireNonNull(studentId);
        this.courseId = Objects.requireNonNull(courseId);
        this.status = Objects.requireNonNull(status);
        this.confirmedAt = confirmedAt;
        validate();
    }

    public static Enrollment start(
        UUID id, UUID studentId, UUID courseId
    ) {
        return new Enrollment(
            id, studentId, courseId, Status.PENDING, null
        );
    }

    public static Enrollment reconstitute(
        UUID id, UUID studentId, UUID courseId,
        Status status, Instant confirmedAt
    ) {
        return new Enrollment(id, studentId, courseId, status, confirmedAt);
    }

    public void confirm(Instant at) {
        if (status != Status.PENDING) {
            throw new IllegalStateException("ENROLLMENT_NOT_PENDING");
        }
        confirmedAt = Objects.requireNonNull(at);
        status = Status.CONFIRMED;
        validate();
    }

    private void validate() {
        if (status == Status.CONFIRMED && confirmedAt == null) {
            throw new IllegalArgumentException("CONFIRMATION_TIME_REQUIRED");
        }
        if (status == Status.PENDING && confirmedAt != null) {
            throw new IllegalArgumentException("PENDING_CANNOT_HAVE_CONFIRMATION");
        }
    }

    public UUID id() { return id; }
    public UUID studentId() { return studentId; }
    public UUID courseId() { return courseId; }
    public Status status() { return status; }
    public Instant confirmedAt() { return confirmedAt; }
}
~~~

The domain does not import `jakarta.persistence`, Jackson, or Spring. Constructors/factories protect valid state; use cases call the `confirm` behavior rather than setting `status` arbitrarily.

`reconstitute` is meant for the persistence adapter to restore persisted state and still checks invariants. Do not use this factory to bypass validation when creating new business records.

## 5. Persistence Models Reflect the Schema, Not Replace the Domain

The JPA entity resides in the persistence adapter:

~~~java
package com.acme.enrollment.adapter.persistence;

import jakarta.persistence.*;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(
    name = "enrollments",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_enrollment_student_course",
        columnNames = {"student_id", "course_id"}
    )
)
class EnrollmentRow {
    @Id
    UUID id;

    @Column(name = "student_id", nullable = false)
    UUID studentId;

    @Column(name = "course_id", nullable = false)
    UUID courseId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    EnrollmentStatusRow status;

    @Column(name = "confirmed_at")
    Instant confirmedAt;

    @Version
    long version;

    protected EnrollmentRow() {}
}

enum EnrollmentStatusRow {
    PENDING, CONFIRMED, CANCELLED
}
~~~

The example above illustrates a simple schema mapping. In real projects, a persistence model may use separate enums, embedded values, foreign-key IDs, audit columns, or ORM relationships. Avoid letting ORM data types enter the domain.

It is not always necessary to build a JPA object graph for every relationship. Storing a foreign-key ID instead of `@ManyToOne` can reduce lazy-loading and coupling; the choice depends on the adapter's queries and transactions.

## 6. Mapper Between Domain and Persistence Model

The mapper belongs in the persistence adapter because the adapter owns the schema and ORM:

~~~java
package com.acme.enrollment.adapter.persistence;

import com.acme.enrollment.domain.Enrollment;

final class EnrollmentMapper {
    Enrollment toDomain(EnrollmentRow row) {
        return Enrollment.reconstitute(
            row.id,
            row.studentId,
            row.courseId,
            Enrollment.Status.valueOf(row.status.name()),
            row.confirmedAt
        );
    }

    EnrollmentRow toRow(Enrollment domain) {
        EnrollmentRow row = new EnrollmentRow();
        row.id = domain.id();
        row.studentId = domain.studentId();
        row.courseId = domain.courseId();
        row.status = EnrollmentStatusRow.valueOf(domain.status().name());
        row.confirmedAt = domain.confirmedAt();
        return row;
    }
}
~~~

The repository adapter uses the mapper at its entry/exit points:

~~~java
public final class SqlEnrollmentRepository implements EnrollmentRepository {
    private final SpringDataEnrollmentRepository jpa;
    private final EnrollmentMapper mapper;

    public SqlEnrollmentRepository(
        SpringDataEnrollmentRepository jpa,
        EnrollmentMapper mapper
    ) {
        this.jpa = jpa;
        this.mapper = mapper;
    }

    @Override
    public Optional<Enrollment> findById(UUID id) {
        return jpa.findById(id).map(mapper::toDomain);
    }

    @Override
    public void save(Enrollment enrollment) {
        jpa.save(mapper.toRow(enrollment));
    }
}
~~~

In this illustrative example, a simple `save` is suitable when the adapter controls inserts/updates and versioning. If updating a managed entity is needed, the adapter can load the row, apply selective mapping, and flush to preserve the optimistic version; do not arbitrarily copy `@Version` from the domain.

Mappers must explicitly handle:
- Enum/value mapping and null values.
- New/old fields during migrations.
- Optimistic locking/versioning.
- Relationships and aggregate ownership.
- Database defaults generated on insert.
- Preventing lazy proxies or ORM collections from escaping the adapter.

## 7. DTOs for API and Application Boundaries

The HTTP request contains only the data the client is allowed to send:

~~~java
package com.acme.enrollment.adapter.in.rest;

import jakarta.validation.constraints.NotNull;
import java.util.UUID;

public record CreateEnrollmentRequest(
    @NotNull UUID studentId,
    @NotNull UUID courseId
) {}
~~~

The application input model expresses the use case:

~~~java
package com.acme.enrollment.application.port.in;

import java.util.UUID;

public record EnrollStudentCommand(
    UUID studentId,
    UUID courseId
) {}
~~~

Output model:

~~~java
package com.acme.enrollment.application.port.in;

import java.time.Instant;
import java.util.UUID;

public record EnrollmentResult(
    UUID enrollmentId,
    String status,
    Instant confirmedAt
) {}
~~~

The HTTP response is a separate public contract:

~~~java
package com.acme.enrollment.adapter.in.rest;

import java.time.Instant;
import java.util.UUID;

public record EnrollmentResponse(
    UUID id,
    String state,
    Instant confirmedAt
) {}
~~~

The controller converts at the inbound adapter:

~~~java
@PostMapping("/enrollments")
ResponseEntity<EnrollmentResponse> create(
    @Valid @RequestBody CreateEnrollmentRequest request
) {
    EnrollmentResult result = enrollStudent.execute(
        new EnrollStudentCommand(request.studentId(), request.courseId())
    );

    return ResponseEntity.status(HttpStatus.CREATED).body(
        new EnrollmentResponse(
            result.enrollmentId(),
            result.status(),
            result.confirmedAt()
        )
    );
}
~~~

Clients see fields `id` and `state`; the application layer can use `enrollmentId` and `status`. Changing JSON naming or adding hypermedia does not require changing the domain.

## 8. Do Not Return Domain Entities or Persistence Entities Over the API

Returning entities directly introduces several risks:

| Risk | Example |
| --- | --- |
| Data exposure | Response serializes `internalNote`, `adminOverride`, or audit fields |
| Accidental contract change | Adding an entity field alters the JSON output |
| Lazy loading | Serializer accesses a relationship outside a transaction |
| Circular references | `Course` has `Enrollment`, and `Enrollment` references `Course` |
| ORM leakage | Proxies/annotations tied to the persistence provider |
| Mass assignment | Client sends fields the server should not allow updating |
| Bypassed business invariants | Controller binds directly to a mutable entity |

A request DTO is an input allowlist. Never accept a complete domain/entity object from the client and persist it directly. The use case must verify identity, authorization, and policy before invoking domain behavior.

## 9. Testing Each Boundary Independently

### Domain Test: Invariants Without ORM Dependencies

~~~java
@Test
void confirmsPendingEnrollment() {
    Enrollment enrollment =
        Enrollment.start(id, studentId, courseId);

    enrollment.confirm(Instant.parse("2026-01-10T10:00:00Z"));

    assertEquals(Enrollment.Status.CONFIRMED, enrollment.status());
}

@Test
void cannotConfirmTwice() {
    Enrollment enrollment =
        Enrollment.start(id, studentId, courseId);
    enrollment.confirm(Instant.parse("2026-01-10T10:00:00Z"));

    assertThrows(
        IllegalStateException.class,
        () -> enrollment.confirm(Instant.parse("2026-01-11T10:00:00Z"))
    );
}
~~~

This test proves domain policy without needing a Spring context or database.

### Mapper Test: Round-Trip Without Losing Business Data

~~~java
@Test
void mapsDomainToRowAndBack() {
    var domain = Enrollment.start(id, studentId, courseId);
    domain.confirm(Instant.parse("2026-01-10T10:00:00Z"));

    EnrollmentRow row = mapper.toRow(domain);
    Enrollment restored = mapper.toDomain(row);

    assertEquals(domain.id(), restored.id());
    assertEquals(domain.studentId(), restored.studentId());
    assertEquals(domain.courseId(), restored.courseId());
    assertEquals(domain.status(), restored.status());
    assertEquals(domain.confirmedAt(), restored.confirmedAt());
}
~~~

If the persistence model has fields that do not belong to the domain such as `version`, `createdAt`, or audit metadata, test mapping those fields separately in the adapter; do not force them into the domain if the business does not own them.

### Persistence Integration Test

Use a test database matching the production engine (e.g., Testcontainers) to verify:
- Inserted/read rows are mapped properly.
- Enums, nulls, timestamps, and unique constraints work.
- Optimistic locking detects concurrent updates.
- Migrations produce a compatible schema.
- Transaction rollbacks leave no partial rows behind.

Mapper unit tests do not prove that ORM flushing, SQL dialects, or migrations work.

### API Serialization/Contract Test

~~~java
@Test
void responseExposesOnlyPublicContractFields() throws Exception {
    var response = new EnrollmentResponse(id, "CONFIRMED", confirmedAt);

    String json = objectMapper.writeValueAsString(response);

    assertThat(json).contains("\"id\"");
    assertThat(json).contains("\"state\":\"CONFIRMED\"");
    assertThat(json).doesNotContain("studentId");
    assertThat(json).doesNotContain("adminOverride");
}
~~~

Add tests for request validation, backward compatibility, and status/error mapping. Do not test JSON by serializing the domain entity; test the exact DTO published by the API.

## 10. Architecture Tests to Catch Models Used Across the Wrong Boundary

ArchUnit can prevent the domain from depending on ORM/serialization frameworks and prevent the API adapter from depending on persistence models:

~~~java
@ArchTest
static final ArchRule domain_must_not_depend_on_persistence_or_json =
    noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAnyPackage(
            "jakarta.persistence..",
            "org.hibernate..",
            "com.fasterxml.jackson.."
        );

@ArchTest
static final ArchRule rest_adapter_must_not_expose_persistence_rows =
    noClasses()
        .that().resideInAPackage("..adapter.in.rest..")
        .should().dependOnClassesThat()
        .resideInAPackage("..adapter.persistence..");
~~~

The second rule may need adjustment if the application organizes adapters in different packages. The goal is that REST controllers have no knowledge of `EnrollmentRow`, JPA repositories, or ORM proxies. Mappers/assemblers placed at the appropriate inbound boundary keep conversion responsibilities clear.

Additional rules you can add:
- Domain does not import adapters.
- Application does not import `jakarta.persistence`, Spring MVC, or Jackson.
- REST DTOs are only used inside the inbound adapter.
- Persistence rows are only used inside the persistence adapter.
- No dependency cycles between boundary packages.

## 11. When Can a Model Be Shared?

There is no need to create three copies if there are not three different responsibilities. Sharing is reasonable when:
- The model is a small immutable value/contract without ORM or transport annotations.
- Two boundaries share the same ownership and the same semantics/version lifecycle.
- No internal fields are exposed and no invariants are bypassed.
- Sharing does not force the consumer to depend on the producer's schema or framework.

For example, `UUID`, `Money`, or `CourseId` can be used across multiple layers if they are pure value types with clear ownership. However, `EnrollmentRow` has a different lifecycle/schema from the `Enrollment` domain entity; `CreateEnrollmentRequest` has a different security/validation contract from both.

Do not create field-by-field mappers mechanically. Mapping can use constructors, static factories, MapStruct, or hand-written code. What needs protection is boundaries and semantics, not class count.

## 12. Anti-Patterns and Checklist

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| One class that is both `@Entity` and HTTP response | Framework and contract become coupled | Separate persistence model and response DTO |
| Controller binds directly to domain entity | Clients can modify internal fields | Request DTO + use case validation |
| Returning JPA entities from repository ports | ORM leakage, lazy loading | Adapter maps to domain |
| Domain imports Jackson/JPA | Domain is hard to isolate | Keep annotations/serialization in adapters |
| DTO contains business rules | Policies scatter across the UI/API layer | Domain/use cases hold invariants |
| Mapper lives in the domain | Domain knows about schema/transport | Place mapper in the adapter owning the boundary |
| DTO shared across every service | Version/release coupling | Versioned contracts and consumer-specific models |
| MapStruct silently ignores fields | Silent data loss | Explicit mapping and tests for critical fields |

Review checklist:
- Does the domain entity retain identity, invariants, and behavior?
- Does the persistence model remain solely inside the storage adapter?
- Do request/response DTOs reflect the public API contract?
- Do application input/output DTOs match the use case's needs?
- Does the mapper reside at the boundary owning both models?
- Are ORM proxies/entities prevented from escaping the persistence adapter?
- Are mass assignment and internal field exposure prevented?
- Are there tests for domain, mapper, persistence, serialization, and architecture?
- Can schema migrations change without forcing API contract changes?
- Does any model sharing have a clear ownership/semantics rationale?

## 13. Summary

Domain entities, persistence models, and DTOs solve three different problems: **business logic, storage, and data exchange**. Sharing them across every boundary causes ORM, schema, or API changes to ripple into unrelated parts, weakening the Dependency Rule and increasing the risk of data leaks.

In Clean Architecture, the domain holds invariants; the application defines use case input/output contracts; inbound adapters map HTTP/message DTOs; outbound adapters map persistence models; the composition root wires implementations together. Test each boundary to ensure mapping preserves semantics without framework leakage.

**Separate models by responsibility and ownership, not by a habit of creating extra classes.** Each model should change only for reasons belonging to the boundary it represents.
# DTOs, Persistence Models, and Domain Entities Shared Across Every Boundary

## 1. Sign of Violation: One Class Serving Every Boundary

A course enrollment API needs to receive JSON, enforce business rules, and persist data. If all three tasks share one `Enrollment` class, that class typically accumulates Jackson annotations, JPA annotations, and UI/API-facing fields:

~~~java
@Entity
public class Enrollment {
    @Id
    private UUID id;

    @JsonProperty("student_id")
    private UUID studentId;

    @ManyToOne(fetch = FetchType.LAZY)
    private CourseEntity course;

    private String status;
    private boolean adminOverride;
}
~~~

This approach appears to save mappers, but it creates coupling:
- Schema changes can alter the JSON response.
- API changes can force ORM mapping changes.
- Internal fields can accidentally be serialized to the client.
- The domain has to depend on frameworks and is hard to test in isolation.
- ORM lazy-loading, proxies, and transactions can leak outside the adapter.
- Clients can send fields that the business does not allow editing.

Clean Architecture requires separating business policy from the UI, database, and frameworks according to the Dependency Rule. Therefore, three types of models must be distinguished:

- **Domain entity:** represents the business concept, identity, invariants, and behavior.
- **Persistence model:** represents how data is stored and queried according to the schema and ORM.
- **DTO (Data Transfer Object):** represents data crossing a boundary, such as an HTTP request/response or application input/output.

This does not mean every class must be mechanically duplicated. Sharing should happen only when responsibilities, semantics, ownership, and change lifecycles are genuinely identical. Using one model by default for every boundary is the coupling signal to examine.

After this lesson, learners will be able to:
- Distinguish domain entities, persistence models, and DTOs.
- Identify ORM/serialization leakage into the domain.
- Place mappers in the adapter owning the boundary.
- Keep domain invariants and API contracts independent of the schema.
- Test domain behavior, mapping, persistence, serialization, and dependency direction.

## 2. Three Models, Three Responsibilities

| Model | Question it answers | Example |
| --- | --- | --- |
| Domain entity | What states/behaviors does the business allow? | `Enrollment.confirm()` |
| Persistence model | How is data stored in tables/columns/relationships? | `EnrollmentRow` with JPA mapping |
| API DTO | What contract may the client send/receive? | `CreateEnrollmentRequest`, `EnrollmentResponse` |
| Application DTO | What data does the use case accept/return? | `EnrollStudentCommand`, `EnrollmentResult` |

### Domain Entity

A domain entity has identity, state, and business behavior. It protects invariants whether data comes from REST, a message, or a database. It does not need to know column names, JSON properties, or ORM annotations.

### Persistence Model

A persistence model serves ORM mapping, queries, indexes, foreign keys, lazy/eager loading, optimistic versioning, and schema migrations. It may include annotations, technical fields, and relationships suited to the database.

### DTO

A DTO is data exchanged across a boundary. API request/response models reflect the client's public contract; application input/output DTOs serve the use case. These two kinds of DTOs can differ even when conveying the same meaning.

## 3. Mapping Lives at the Boundary Owning Both Models

An enrollment creation flow might pass through:

~~~mermaid
flowchart LR
    HTTP["HTTP Request DTO"] --> IN["Inbound adapter mapper"]
    IN --> CMD["Application command"]
    CMD --> UC["Use case"]
    UC --> DOM["Domain entity"]
    UC --> PORT["Output port"]
    PORT --> OUT["Persistence adapter"]
    OUT --> ROW["Persistence model"]
    ROW --> DB[("Database")]
~~~

Reading data goes in the reverse direction: the persistence adapter converts the persistence model into a domain entity; the use case creates an output model; the inbound adapter converts the output into an HTTP response DTO.

Mapper placement principles:
- HTTP DTO ↔ application input/output DTO: inbound adapter.
- Domain entity ↔ persistence model: outbound persistence adapter.
- Message schema ↔ application command/event: message adapter.
- Domain entities do not self-serialize JSON or map JPA.
- Persistence models do not escape the adapter as an application contract.

The application layer may own its input/output DTOs because that is the use case boundary. The REST adapter is responsible for converting the JSON transport model into the application input model.

## 4. Domain Entities Hold Invariants, Not Infrastructure Annotations

Example domain model:

~~~java
package com.acme.enrollment.domain;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class Enrollment {
    public enum Status { PENDING, CONFIRMED, CANCELLED }

    private final UUID id;
    private final UUID studentId;
    private final UUID courseId;
    private Status status;
    private Instant confirmedAt;

    private Enrollment(
        UUID id, UUID studentId, UUID courseId,
        Status status, Instant confirmedAt
    ) {
        this.id = Objects.requireNonNull(id);
        this.studentId = Objects.requireNonNull(studentId);
        this.courseId = Objects.requireNonNull(courseId);
        this.status = Objects.requireNonNull(status);
        this.confirmedAt = confirmedAt;
        validate();
    }

    public static Enrollment start(
        UUID id, UUID studentId, UUID courseId
    ) {
        return new Enrollment(
            id, studentId, courseId, Status.PENDING, null
        );
    }

    public static Enrollment reconstitute(
        UUID id, UUID studentId, UUID courseId,
        Status status, Instant confirmedAt
    ) {
        return new Enrollment(id, studentId, courseId, status, confirmedAt);
    }

    public void confirm(Instant at) {
        if (status != Status.PENDING) {
            throw new IllegalStateException("ENROLLMENT_NOT_PENDING");
        }
        confirmedAt = Objects.requireNonNull(at);
        status = Status.CONFIRMED;
        validate();
    }

    private void validate() {
        if (status == Status.CONFIRMED && confirmedAt == null) {
            throw new IllegalArgumentException("CONFIRMATION_TIME_REQUIRED");
        }
        if (status == Status.PENDING && confirmedAt != null) {
            throw new IllegalArgumentException("PENDING_CANNOT_HAVE_CONFIRMATION");
        }
    }

    public UUID id() { return id; }
    public UUID studentId() { return studentId; }
    public UUID courseId() { return courseId; }
    public Status status() { return status; }
    public Instant confirmedAt() { return confirmedAt; }
}
~~~

The domain does not import JPA, Jackson, or Spring. Constructors/factories protect valid state; the use case invokes the `confirm` behavior instead of setting `status` arbitrarily.

The `reconstitute` factory is intended for the persistence adapter to restore persisted state and still checks invariants. Do not use this factory to skip validation when creating new business records.

## 5. Persistence Models Reflect the Schema, Not Replace the Domain

The JPA entity lives inside the persistence adapter:

~~~java
package com.acme.enrollment.adapter.persistence;

import jakarta.persistence.*;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(
    name = "enrollments",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_enrollment_student_course",
        columnNames = {"student_id", "course_id"}
    )
)
class EnrollmentRow {
    @Id
    UUID id;

    @Column(name = "student_id", nullable = false)
    UUID studentId;

    @Column(name = "course_id", nullable = false)
    UUID courseId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    EnrollmentStatusRow status;

    @Column(name = "confirmed_at")
    Instant confirmedAt;

    @Version
    long version;

    protected EnrollmentRow() {}
}

enum EnrollmentStatusRow {
    PENDING, CONFIRMED, CANCELLED
}
~~~

The persistence enum is separated from the domain enum. That way the schema can use legacy names or dedicated storage codes without forcing the domain/API to change alongside them. Even if the two enums share the same names, the mapper should map them explicitly so any renaming gets reviewed.

It is not always necessary to build a JPA object graph for every relationship. Storing a foreign-key ID instead of `@ManyToOne` can reduce lazy-loading and coupling; the choice depends on the adapter's queries and transactions.

## 6. Mapper Between Domain and Persistence Model

The mapper belongs to the persistence adapter because the adapter owns the schema and ORM:

~~~java
package com.acme.enrollment.adapter.persistence;

import com.acme.enrollment.domain.Enrollment;

final class EnrollmentMapper {
    Enrollment toDomain(EnrollmentRow row) {
        return Enrollment.reconstitute(
            row.id,
            row.studentId,
            row.courseId,
            toDomainStatus(row.status),
            row.confirmedAt
        );
    }

    EnrollmentRow toRow(Enrollment domain) {
        EnrollmentRow row = new EnrollmentRow();
        row.id = domain.id();
        row.studentId = domain.studentId();
        row.courseId = domain.courseId();
        row.status = toRowStatus(domain.status());
        row.confirmedAt = domain.confirmedAt();
        return row;
    }

    private Enrollment.Status toDomainStatus(EnrollmentStatusRow status) {
        return switch (status) {
            case PENDING -> Enrollment.Status.PENDING;
            case CONFIRMED -> Enrollment.Status.CONFIRMED;
            case CANCELLED -> Enrollment.Status.CANCELLED;
        };
    }

    private EnrollmentStatusRow toRowStatus(Enrollment.Status status) {
        return switch (status) {
            case PENDING -> EnrollmentStatusRow.PENDING;
            case CONFIRMED -> EnrollmentStatusRow.CONFIRMED;
            case CANCELLED -> EnrollmentStatusRow.CANCELLED;
        };
    }
}
~~~

The repository adapter uses the mapper at its entry/exit points:

~~~java
public final class SqlEnrollmentRepository implements EnrollmentRepository {
    private final SpringDataEnrollmentRepository jpa;
    private final EnrollmentMapper mapper;

    public SqlEnrollmentRepository(
        SpringDataEnrollmentRepository jpa,
        EnrollmentMapper mapper
    ) {
        this.jpa = jpa;
        this.mapper = mapper;
    }

    @Override
    public Optional<Enrollment> findById(UUID id) {
        return jpa.findById(id).map(mapper::toDomain);
    }

    @Override
    public void save(Enrollment enrollment) {
        jpa.save(mapper.toRow(enrollment));
    }
}
~~~

The `save` example above illustrates inserts or a simple adapter. When updating an entity managed by the ORM, the adapter can load the row, apply selective mapping, and flush to preserve the optimistic version; do not arbitrarily copy `@Version` from the domain.

Mappers must explicitly handle enums, nulls, timestamps, migrations, database defaults, versioning, and aggregate ownership. Do not allow lazy proxies or ORM collections to escape the adapter.

## 7. DTOs for API and Application Boundaries

The HTTP request contains only the data the client is allowed to send:

~~~java
package com.acme.enrollment.adapter.in.rest;

import jakarta.validation.constraints.NotNull;
import java.util.UUID;

public record CreateEnrollmentRequest(
    @NotNull UUID studentId,
    @NotNull UUID courseId
) {}
~~~

The application input model expresses the use case:

~~~java
package com.acme.enrollment.application.port.in;

import java.util.UUID;

public record EnrollStudentCommand(
    UUID studentId,
    UUID courseId
) {}
~~~

Application output model:

~~~java
package com.acme.enrollment.application.port.in;

import java.time.Instant;
import java.util.UUID;

public record EnrollmentResult(
    UUID enrollmentId,
    Enrollment.Status status,
    Instant confirmedAt
) {}
~~~

The HTTP response is a separate public contract:

~~~java
package com.acme.enrollment.adapter.in.rest;

import java.time.Instant;
import java.util.UUID;

public record EnrollmentResponse(
    UUID id,
    String state,
    Instant confirmedAt
) {}
~~~

The controller converts at the inbound adapter:

~~~java
@PostMapping("/enrollments")
ResponseEntity<EnrollmentResponse> create(
    @Valid @RequestBody CreateEnrollmentRequest request
) {
    EnrollmentResult result = enrollStudent.execute(
        new EnrollStudentCommand(request.studentId(), request.courseId())
    );

    return ResponseEntity.status(HttpStatus.CREATED).body(
        new EnrollmentResponse(
            result.enrollmentId(),
            result.status().name(),
            result.confirmedAt()
        )
    );
}
~~~

Clients see fields `id` and `state`; the application can use `enrollmentId` and `status`. Changing JSON naming or adding hypermedia does not require changing the domain.

## 8. Do Not Return Domain Entities or Persistence Entities Over the API

Returning entities directly introduces several risks:

| Risk | Example |
| --- | --- |
| Data exposure | Response serializes `internalNote`, `adminOverride`, or audit fields |
| Accidental contract change | Adding an entity field alters the JSON output |
| Lazy loading | Serializer accesses a relationship outside a transaction |
| Circular references | `Course` has `Enrollment`, and `Enrollment` references `Course` |
| ORM leakage | Proxies/annotations tied to the persistence provider |
| Mass assignment | Client sends fields the server does not allow updating |
| Bypassed invariants | Controller binds directly to a mutable entity |

A request DTO is an input allowlist. Never accept a complete domain/entity object from the client and persist it directly. The use case must verify identity, authorization, and policy before invoking domain behavior.

## 9. Testing Domain and Mappers Independently

### Domain Test: Invariants Without ORM Dependencies

~~~java
@Test
void confirmsPendingEnrollment() {
    Enrollment enrollment =
        Enrollment.start(id, studentId, courseId);

    enrollment.confirm(Instant.parse("2026-01-10T10:00:00Z"));

    assertEquals(Enrollment.Status.CONFIRMED, enrollment.status());
}

@Test
void cannotConfirmTwice() {
    Enrollment enrollment =
        Enrollment.start(id, studentId, courseId);
    enrollment.confirm(Instant.parse("2026-01-10T10:00:00Z"));

    assertThrows(
        IllegalStateException.class,
        () -> enrollment.confirm(Instant.parse("2026-01-11T10:00:00Z"))
    );
}
~~~

This test proves domain policy without needing a Spring context or database.

### Mapper Test: Round-Trip Without Losing Business Data

~~~java
@Test
void mapsDomainToRowAndBack() {
    var domain = Enrollment.start(id, studentId, courseId);
    domain.confirm(Instant.parse("2026-01-10T10:00:00Z"));

    EnrollmentRow row = mapper.toRow(domain);
    Enrollment restored = mapper.toDomain(row);

    assertEquals(domain.id(), restored.id());
    assertEquals(domain.studentId(), restored.studentId());
    assertEquals(domain.courseId(), restored.courseId());
    assertEquals(domain.status(), restored.status());
    assertEquals(domain.confirmedAt(), restored.confirmedAt());
}
~~~

If the persistence model has fields that do not belong to the domain such as `version`, `createdAt`, or audit metadata, test mapping those fields separately in the adapter; do not force them into the domain if the business does not own them.

## 10. Testing Persistence and API Contracts

### Persistence Integration Test

Use a test database matching the production engine (e.g., Testcontainers) to verify:
- Inserted/read rows are mapped properly.
- Enums, nulls, timestamps, and unique constraints work.
- Optimistic locking detects concurrent updates.
- Migrations produce a compatible schema.
- Transaction rollbacks leave no partial rows behind.

Mapper unit tests do not prove that ORM flushing, SQL dialects, or migrations work.

### API Serialization/Contract Test

~~~java
@Test
void responseExposesOnlyPublicContractFields() throws Exception {
    var response = new EnrollmentResponse(id, "CONFIRMED", confirmedAt);

    String json = objectMapper.writeValueAsString(response);

    assertTrue(json.contains("\"id\""));
    assertTrue(json.contains("\"state\":\"CONFIRMED\""));
    assertFalse(json.contains("studentId"));
    assertFalse(json.contains("adminOverride"));
}
~~~

Add tests for request validation, backward compatibility, and status/error mapping. Do not test JSON by serializing the domain entity; test the DTO published by the API.

## 11. Architecture Tests to Catch Models Used Across the Wrong Boundary

ArchUnit can prevent the domain from depending on ORM/serialization frameworks and prevent the REST adapter from depending on persistence models:

~~~java
@ArchTest
static final ArchRule domain_must_not_depend_on_persistence_or_json =
    noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAnyPackage(
            "jakarta.persistence..",
            "org.hibernate..",
            "com.fasterxml.jackson.."
        );

@ArchTest
static final ArchRule rest_adapter_must_not_depend_on_persistence_rows =
    noClasses()
        .that().resideInAPackage("..adapter.in.rest..")
        .should().dependOnClassesThat()
        .resideInAPackage("..adapter.persistence..");
~~~

The second rule may need adjustment based on the actual package layout. The goal is that REST controllers have no knowledge of `EnrollmentRow`, JPA repositories, or ORM proxies. Mappers/assemblers placed at the inbound boundary keep conversion responsibilities clear.

Additional rules you can add:
- Domain does not import adapters.
- Application does not import JPA, Spring MVC, or Jackson.
- REST DTOs are only used inside the inbound adapter.
- Persistence rows are only used inside the persistence adapter.
- No dependency cycles between boundary packages.

## 12. When Can a Model Be Shared?

There is no need to create three copies if there are not three different responsibilities. Sharing is reasonable when:
- The model is a small immutable value/contract without ORM or transport annotations.
- Two boundaries share the same ownership and the same semantics/version lifecycle.
- No internal fields are exposed and no invariants are bypassed.
- Sharing does not force the consumer to depend on the producer's schema or framework.

For example, `UUID`, `Money`, or `CourseId` can be used across multiple layers if they are pure value types with clear ownership. However, `EnrollmentRow` has a different lifecycle/schema from the `Enrollment` domain entity; `CreateEnrollmentRequest` has a different security/validation contract from both.

Do not create field-by-field mappers mechanically. Mapping can use constructors, static factories, MapStruct, or hand-written code. What needs protection is boundaries and semantics, not class count.

## 13. Anti-Patterns and Checklist

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| One class that is both `@Entity` and HTTP response | Framework and contract become coupled | Separate persistence model and response DTO |
| Controller binds directly to domain entity | Clients can modify internal fields | Request DTO + use case validation |
| Returning JPA entities from repository ports | ORM leakage, lazy loading | Adapter maps to domain |
| Domain imports Jackson/JPA | Domain is hard to isolate | Keep annotations/serialization in adapters |
| DTO contains business rules | Policies scatter across the UI/API layer | Domain/use cases hold invariants |
| Mapper lives in the domain | Domain knows about schema/transport | Place mapper in the adapter owning the boundary |
| DTO shared across every service | Version/release coupling | Versioned contracts and consumer-specific models |
| MapStruct silently ignores fields | Silent data loss | Explicit mapping and tests for critical fields |

Review checklist:
- Does the domain entity retain identity, invariants, and behavior?
- Does the persistence model remain solely inside the storage adapter?
- Do request/response DTOs reflect the public API contract?
- Do application input/output DTOs match the use case's needs?
- Does the mapper reside at the boundary owning both models?
- Are ORM proxies/entities prevented from escaping the persistence adapter?
- Are mass assignment and internal field exposure prevented?
- Are there tests for domain, mapper, persistence, serialization, and architecture?
- Can schema migrations change without forcing API contract changes?
- Does any model sharing have a clear ownership/semantics rationale?

## 14. Summary

Domain entities, persistence models, and DTOs solve three different problems: **business logic, storage, and data exchange**. Sharing them across every boundary causes ORM, schema, or API changes to ripple into unrelated parts, weakening the Dependency Rule and increasing the risk of data leaks.

In Clean Architecture, the domain holds invariants; the application defines use case input/output contracts; inbound adapters map HTTP/message DTOs; outbound adapters map persistence models; the composition root wires implementations together. Test each boundary to ensure mapping preserves semantics without framework leakage.

**Separate models by responsibility and ownership, not by a habit of creating extra classes.** Each model should change only for reasons belonging to the boundary it represents.
