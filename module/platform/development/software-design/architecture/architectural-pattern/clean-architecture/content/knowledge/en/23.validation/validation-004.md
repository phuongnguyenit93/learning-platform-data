# Keeping Rules Always True in Entities and Value Objects Regardless of Input Source

## 1. Invariants must be protected where data is owned

A learner can enroll in a course via a REST API, queue consumer, import job, or CLI. An Enrollment can also be read back from the database. If checks only happen in the HTTP controller, those other paths can create invalid objects.

An **invariant** is a condition that must always hold for a valid object. For example: a course code matches its format, an ID is non-empty, an enrollment has all required fields, and its status only changes via permitted transitions.

In Clean Architecture, **Entities and Value Objects protect their own invariants**. Input adapters check request shape; use cases check rules requiring external facts; database constraints protect integrity when multiple writers exist. No single layer completely replaces the others.

This lesson belongs to the **Validation** chapter of the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE** module. The module separates business policy from interfaces, databases, and frameworks under the **Dependency Rule**, while designing entities, use cases, boundaries, adapters, composition roots, and dependency testing.

After this lesson, you will be able to distinguish input validation from domain invariants; create Value Objects that can only exist when valid; protect Entities via factories and methods; apply the same rules across HTTP, queues, imports, and persistence; combine domain validation with database constraints; and write tests for boundary values and state transitions.

## 2. Placing validation at the right boundaries

| Check type | Example | Owner |
| --- | --- | --- |
| Transport/input | Malformed JSON, missing field, file over limit | Inbound adapter |
| Value invariant | Malformed course code, empty ID | Value Object |
| Entity invariant | Enrollment missing ID, cancelling twice | Entity |
| Rule requiring system facts | Course registration closed, full capacity | Use case/domain policy via output ports |
| Integrity under contention | Two duplicate ACTIVE enrollments | Database constraint + transaction |

Object creation flow from a request:

```mermaid
flowchart LR
    Source["HTTP / Queue / CLI"]
    Parse["Parse transport data"]
    Command["Application command"]
    Factory["Value Object factory"]
    Entity["Entity factory / method"]
    Persist["Persistence adapter"]
    Source --> Parse --> Command --> Factory --> Entity --> Persist
```

Data read from the database must also go through validation:

```mermaid
flowchart LR
    Row[("Database row")]
    Mapper["Persistence mapper"]
    Rebuild["Domain reconstitution"]
    Valid["Valid domain object"]
    Invalid["Invalid stored data"]
    Row --> Mapper --> Rebuild
    Rebuild --> Valid
    Rebuild --> Invalid
```

Persisted data can come from old versions, migrations, operational scripts, or application bugs. Never assume the database always contains valid objects.

## 3. Value Object: only valid values can be created

A Value Object represents a domain-meaningful value with no separate identity. It should be immutable, compared by value, and validate invariants immediately upon creation.

### 3.1. CourseCode

Assume a course code is normalized to uppercase, 4–12 characters long, starts with a letter, and the rest contains only letters or digits.

```java
package com.acme.learning.course.domain;

import java.util.Locale;
import java.util.Objects;
import java.util.regex.Pattern;

public record CourseCode(String value) {
    private static final Pattern FORMAT =
        Pattern.compile("[A-Z][A-Z0-9]{3,11}");

    public CourseCode {
        Objects.requireNonNull(value, "course code is required");
        value = value.trim().toUpperCase(Locale.ROOT);
        if (!FORMAT.matcher(value).matches()) {
            throw new InvalidCourseCode();
        }
    }

    public static CourseCode of(String raw) {
        return new CourseCode(raw);
    }
}
```

```java
package com.acme.learning.course.domain;

public final class InvalidCourseCode extends RuntimeException {
    public InvalidCourseCode() {
        super("INVALID_COURSE_CODE");
    }
}
```

Both creation styles execute the canonical constructor:

```java
var a = CourseCode.of(" clean101 ");
var b = new CourseCode("CLEAN101");

assert a.equals(b);
assert a.value().equals("CLEAN101");
```

There is no setter allowing callers to mutate the value after creation. Normalization is only valid if the domain defines those two values as equivalent; do not auto-correct data if doing so alters meaning.

### 3.2. Why avoid public setters?

```java
// Unsafe: callers can break invariants after creation.
public class CourseCode {
    public String value;

    public void setValue(String value) {
        this.value = value;
    }
}
```

Prefer Java records with canonical validation or immutable classes with private constructors and public factories. For complex values like `Money`, validate amount and currency together; scale/rounding must follow an explicit currency policy rather than silently rounding to hide errors.

## 4. Entity: protecting invariants and state transitions

An Entity has identity and a lifecycle. Constructors check required fields; business methods protect transitions. For example, an `Enrollment` can only be cancelled while `ACTIVE`.

```java
package com.acme.learning.enrollment.domain;

import java.time.Instant;
import java.util.Objects;

public final class Enrollment {
    private final EnrollmentId id;
    private final LearnerId learnerId;
    private final CourseId courseId;
    private final Instant registeredAt;
    private EnrollmentStatus status;

    private Enrollment(
            EnrollmentId id,
            LearnerId learnerId,
            CourseId courseId,
            Instant registeredAt,
            EnrollmentStatus status) {
        this.id = Objects.requireNonNull(id);
        this.learnerId = Objects.requireNonNull(learnerId);
        this.courseId = Objects.requireNonNull(courseId);
        this.registeredAt = Objects.requireNonNull(registeredAt);
        this.status = Objects.requireNonNull(status);
    }

    public static Enrollment register(
            EnrollmentId id,
            LearnerId learnerId,
            CourseId courseId,
            Instant now) {
        return new Enrollment(
            id, learnerId, courseId,
            Objects.requireNonNull(now),
            EnrollmentStatus.ACTIVE
        );
    }

    public static Enrollment reconstitute(
            EnrollmentId id,
            LearnerId learnerId,
            CourseId courseId,
            Instant registeredAt,
            EnrollmentStatus status) {
        return new Enrollment(
            id, learnerId, courseId, registeredAt, status
        );
    }

    public void cancel() {
        if (status != EnrollmentStatus.ACTIVE) {
            throw new InvalidEnrollmentTransition(
                status, EnrollmentStatus.CANCELLED
            );
        }
        status = EnrollmentStatus.CANCELLED;
    }

    public EnrollmentId id() { return id; }
    public LearnerId learnerId() { return learnerId; }
    public CourseId courseId() { return courseId; }
    public Instant registeredAt() { return registeredAt; }
    public EnrollmentStatus status() { return status; }
}
```

```java
package com.acme.learning.enrollment.domain;

public enum EnrollmentStatus {
    ACTIVE, CANCELLED, COMPLETED
}
```

```java
package com.acme.learning.enrollment.domain;

public final class InvalidEnrollmentTransition
        extends RuntimeException {
    public InvalidEnrollmentTransition(
            EnrollmentStatus from,
            EnrollmentStatus to) {
        super("INVALID_ENROLLMENT_TRANSITION: " + from + " -> " + to);
    }
}
```

IDs should have distinct types to avoid passing the wrong one:

```java
package com.acme.learning.enrollment.domain;

import java.util.Objects;
import java.util.UUID;

public record EnrollmentId(UUID value) {
    public EnrollmentId { Objects.requireNonNull(value); }
}
```

```java
package com.acme.learning.enrollment.domain;

import java.util.Objects;
import java.util.UUID;

public record LearnerId(UUID value) {
    public LearnerId { Objects.requireNonNull(value); }
}
```

```java
package com.acme.learning.enrollment.domain;

import java.util.Objects;
import java.util.UUID;

public record CourseId(UUID value) {
    public CourseId { Objects.requireNonNull(value); }
}
```

Each public top-level record belongs in its own Java file. Do not invoke a hidden system clock inside the entity; the use case passes the timestamp into the factory so logic stays deterministic and easy to test. If there are time-based rules, pass `now` into the policy/factory.

## 5. Reconstitution: read-back data must also be valid

ORMs can hydrate persistence objects via private constructors or reflection. A clean approach is separating the persistence row from the domain entity, then having a mapper call `Enrollment.reconstitute`.

```java
package com.acme.learning.enrollment.adapter.out.persistence;

import java.time.Instant;

public record EnrollmentRow(
    String id,
    String learnerId,
    String courseId,
    String status,
    Instant registeredAt
) {}
```

```java
package com.acme.learning.enrollment.adapter.out.persistence;

public final class InvalidStoredEnrollment extends RuntimeException {
    public InvalidStoredEnrollment(Throwable cause) {
        super("INVALID_STORED_ENROLLMENT", cause);
    }
}
```

```java
package com.acme.learning.enrollment.adapter.out.persistence;

import com.acme.learning.enrollment.domain.*;
import java.util.UUID;

public final class EnrollmentMapper {
    public Enrollment toDomain(EnrollmentRow row) {
        try {
            return Enrollment.reconstitute(
                new EnrollmentId(UUID.fromString(row.id())),
                new LearnerId(UUID.fromString(row.learnerId())),
                new CourseId(UUID.fromString(row.courseId())),
                row.registeredAt(),
                EnrollmentStatus.valueOf(row.status())
            );
        } catch (IllegalArgumentException | NullPointerException ex) {
            throw new InvalidStoredEnrollment(ex);
        }
    }
}
```

The mapper converts representations; the domain factory still checks nulls and invariants. If the database holds a status that is no longer supported, the mapper must fail. Never silently coerce an unknown status to `ACTIVE` or `CANCELLED`, because that masks corruption and alters business meaning.

Invalid persisted data can be quarantined, fixed via migration, or cause the read operation to fail explicitly. Log/monitor using controlled identifiers; do not log personal data or sensitive payloads.

## 6. Rules requiring external facts belong to the use case

Not every rule can be checked inside a constructor. "Does the course still have seats?" requires reading system state.

Minimal application contracts for the example:

```java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.domain.*;
import java.time.Instant;
import java.util.Optional;
import java.util.UUID;

public interface CourseRegistrationPort {
    Optional<CourseRegistrationFacts> findForRegistration(
        UUID tenantId, CourseId courseId
    );
}

public interface EnrollmentRepository {
    void save(Enrollment enrollment);
}

public interface Clock {
    Instant now();
}

public record CourseRegistrationFacts(
    boolean registrationOpen,
    int activeCount,
    int capacity
) {
    public CourseRegistrationFacts {
        if (activeCount < 0 || capacity < 0 || activeCount > capacity) {
            throw new IllegalArgumentException("INVALID_COURSE_CAPACITY_FACTS");
        }
    }
}

public record RegisterCommand(
    UUID tenantId,
    EnrollmentId enrollmentId,
    LearnerId learnerId,
    CourseId courseId
) {}

public record RegisterResult(Kind kind, EnrollmentId enrollmentId) {
    public enum Kind {
        COURSE_NOT_FOUND, REGISTRATION_CLOSED, COURSE_FULL, CREATED
    }

    public static RegisterResult courseNotFound() {
        return new RegisterResult(Kind.COURSE_NOT_FOUND, null);
    }
    public static RegisterResult registrationClosed() {
        return new RegisterResult(Kind.REGISTRATION_CLOSED, null);
    }
    public static RegisterResult courseFull() {
        return new RegisterResult(Kind.COURSE_FULL, null);
    }
    public static RegisterResult created(EnrollmentId id) {
        return new RegisterResult(Kind.CREATED, id);
    }
}
```

In a real project, each public top-level type resides in its own file. These contracts belong to the application; they do not import HTTP, ORMs, or database drivers.

```java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.domain.*;

public final class RegisterEnrollment {
    private final CourseRegistrationPort courses;
    private final EnrollmentRepository enrollments;
    private final Clock clock;

    public RegisterEnrollment(
            CourseRegistrationPort courses,
            EnrollmentRepository enrollments,
            Clock clock) {
        this.courses = courses;
        this.enrollments = enrollments;
        this.clock = clock;
    }

    public RegisterResult execute(RegisterCommand command) {
        var course = courses.findForRegistration(
            command.tenantId(), command.courseId()
        );

        if (course.isEmpty()) return RegisterResult.courseNotFound();
        if (!course.get().registrationOpen()) {
            return RegisterResult.registrationClosed();
        }
        if (course.get().activeCount() >= course.get().capacity()) {
            return RegisterResult.courseFull();
        }

        var enrollment = Enrollment.register(
            command.enrollmentId(),
            command.learnerId(),
            command.courseId(),
            clock.now()
        );
        enrollments.save(enrollment);
        return RegisterResult.created(enrollment.id());
    }
}
```

This is a simplified example focusing on rule ownership; ports and results are application contracts. In production, checking capacity and writing the enrollment must live inside an appropriate consistency boundary. Two concurrent requests could both see the last seat if they merely read the count and insert independently.

Do not inject a repository or HTTP client into an Entity so the entity queries on its own. The use case coordinates aggregates via output ports; the Entity protects its own state.

## 7. Same invariant for every data source

| Source | What does the adapter do? | Where is the domain created? |
| --- | --- | --- |
| REST API | Parse JSON, check fields/size/types | Use case creates Value Objects and Entities |
| Queue | Parse envelope, schema/version/source | Consumer calls input port; use case creates domain objects |
| CSV/import | Parse encoding, report row/column errors | Import use case creates Value Objects |
| CLI/job | Parse arguments/configuration | Use case creates domain objects |
| Database | Map row and check enums/IDs/nulls | Mapper calls reconstitution factory |
| Unit test | Provide valid or intentionally invalid data | Domain factory/constructor |

Every source calls the same factory: `CourseCode.of(rawCourseCode)`. Do not write different regexes in the controller, consumer, and import job. Adapters can validate early to return friendly errors, but the authoritative invariant remains in the Value Object.

### 7.1. Bean Validation is a boundary convenience

```java
public record CreateCourseRequest(
    @jakarta.validation.constraints.NotBlank
    @jakarta.validation.constraints.Size(max = 12)
    String courseCode
) {}
```

After transport validation, the controller/application mapper still calls `CourseCode.of(request.courseCode())`. Annotations help fail early at HTTP; they do not protect queue consumers, imports, or persistence reconstitution. The domain does not need to import `jakarta.validation`.

## 8. Database constraints protect data under contention

```sql
CREATE TABLE enrollments (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    learner_id UUID NOT NULL,
    course_id UUID NOT NULL,
    status VARCHAR(20) NOT NULL,
    registered_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT ck_enrollment_status
        CHECK (status IN ('ACTIVE', 'CANCELLED', 'COMPLETED'))
);

CREATE UNIQUE INDEX uq_active_enrollment
ON enrollments (tenant_id, learner_id, course_id)
WHERE status = 'ACTIVE';
```

Domain validation is still needed because in-memory objects must also be valid and unit tests need to verify rules without opening a database. Database constraints are still needed because two requests can read stale state concurrently and both write.

A standard `CHECK` constraint cannot compare the count of multiple enrollment rows against capacity in the `Course` table. You need transactions/row locks, atomic counters/reservations, or an appropriate consistency model; a unique index protects uniqueness, not quotas automatically.

## 9. Turning validation errors into meaningful responses

The domain should not know HTTP statuses. It can throw domain exceptions with stable codes or return result types; the inbound adapter/error mapper translates them into responses.

| Case | Typical API response |
| --- | --- |
| Malformed JSON or missing field | 400 |
| Invalid Value Object | 400 or 422 per API contract |
| Unauthorized | 403 |
| Course not found | 404 |
| Course full/registration closed | 409 |
| Database unavailable | 503 |

Do not catch every `RuntimeException` and return 400. Programming errors, invalid persisted data, and infrastructure errors must be classified separately. Never return stack traces or SQL details to clients.

## 10. Testing invariants with JUnit 5

### 10.1. Value Object: normalization and boundary values

```java
package com.acme.learning.course.domain;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CourseCodeTest {
    @Test
    void trimsAndNormalizesToUppercase() {
        var code = CourseCode.of(" clean101 ");
        assertEquals("CLEAN101", code.value());
    }

    @Test
    void rejectsTooShortCode() {
        assertThrows(
            InvalidCourseCode.class,
            () -> CourseCode.of("ABC")
        );
    }

    @Test
    void rejectsInvalidFirstCharacter() {
        assertThrows(
            InvalidCourseCode.class,
            () -> CourseCode.of("1CLEAN")
        );
    }

    @Test
    void rejectsSpecialCharacters() {
        assertThrows(
            InvalidCourseCode.class,
            () -> CourseCode.of("CLEAN-101")
        );
    }

    @Test
    void equalNormalizedValuesAreEqual() {
        assertEquals(
            CourseCode.of("clean101"),
            CourseCode.of(" CLEAN101 ")
        );
    }
}
```

### 10.2. Entity: testing state transitions

```java
package com.acme.learning.enrollment.domain;

import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class EnrollmentTest {
    private Enrollment activeEnrollment() {
        return Enrollment.register(
            new EnrollmentId(UUID.randomUUID()),
            new LearnerId(UUID.randomUUID()),
            new CourseId(UUID.randomUUID()),
            Instant.parse("2026-01-10T09:00:00Z")
        );
    }

    @Test
    void newEnrollmentIsActive() {
        assertEquals(
            EnrollmentStatus.ACTIVE,
            activeEnrollment().status()
        );
    }

    @Test
    void activeEnrollmentCanBeCancelled() {
        var enrollment = activeEnrollment();
        enrollment.cancel();
        assertEquals(EnrollmentStatus.CANCELLED, enrollment.status());
    }

    @Test
    void cancelledEnrollmentCannotBeCancelledAgain() {
        var enrollment = activeEnrollment();
        enrollment.cancel();

        assertThrows(
            InvalidEnrollmentTransition.class,
            enrollment::cancel
        );
    }
}
```

### 10.3. Persistence mapper: invalid legacy data must be caught

```java
package com.acme.learning.enrollment.adapter.out.persistence;

import com.acme.learning.enrollment.domain.EnrollmentStatus;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class EnrollmentMapperTest {
    private final EnrollmentMapper mapper = new EnrollmentMapper();

    @Test
    void mapsValidStoredRowThroughDomainFactory() {
        var row = new EnrollmentRow(
            UUID.randomUUID().toString(),
            UUID.randomUUID().toString(),
            UUID.randomUUID().toString(),
            "ACTIVE",
            Instant.parse("2026-01-10T09:00:00Z")
        );

        assertEquals(
            EnrollmentStatus.ACTIVE,
            mapper.toDomain(row).status()
        );
    }

    @Test
    void rejectsUnknownPersistedStatus() {
        var row = new EnrollmentRow(
            UUID.randomUUID().toString(),
            UUID.randomUUID().toString(),
            UUID.randomUUID().toString(),
            "PAUSED_UNKNOWN",
            Instant.parse("2026-01-10T09:00:00Z")
        );

        assertThrows(
            InvalidStoredEnrollment.class,
            () -> mapper.toDomain(row)
        );
    }

    @Test
    void rejectsMalformedPersistedId() {
        var row = new EnrollmentRow(
            "not-a-uuid",
            UUID.randomUUID().toString(),
            UUID.randomUUID().toString(),
            "ACTIVE",
            Instant.parse("2026-01-10T09:00:00Z")
        );

        assertThrows(
            InvalidStoredEnrollment.class,
            () -> mapper.toDomain(row)
        );
    }
}
```

### 10.4. Testing database constraints separately

Integration tests with a real database should verify that disallowed statuses are rejected; duplicate `ACTIVE` enrollments for the same tenant/learner/course are rejected by the unique index; transactions roll back when inserts fail; and two concurrent requests do not exceed capacity.

Fake repositories do not prove unique indexes or locking work. Unit tests prove domain invariants; integration tests prove the adapter/database honors the contract.

## 11. Common pitfalls

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Validate only in the controller | Queues/imports/internal calls bypass it | Check invariants in VOs/entities |
| Public setters on important fields | Object can become invalid after creation | Immutable VOs, transition methods |
| Constructors do not check null | Invalid objects travel deep into the system | Factories/canonical constructors |
| Domain imports Spring/Jakarta Validation | Core depends on framework | Pure Java validation |
| ORM hydrates domain entities directly | Can bypass factories | Persistence models + mappers |
| Invalid legacy data mapped to defaults | Masks corruption | Reject, quarantine, or migrate |
| Querying database inside Entity | Domain depends on infrastructure | Use case + output ports |
| Checking quota only in Java | Race conditions exceed capacity | Transactions/locking + DB constraints |
| Catching every exception and returning 400 | Hides programming/infrastructure errors | Error mapping by error category |

## 12. Adoption workflow and checklist

1. List invariants for each Entity and Value Object.
2. Separate rules checkable from values alone from rules requiring external facts.
3. Build immutable Value Objects with validating constructors/factories.
4. Control Entity constructors and state transitions; do not expose arbitrary setters.
5. Create a validated reconstitution path for persisted data.
6. Keep transport validation in inbound adapters.
7. Place cross-aggregate rules in use cases/domain policies via ports.
8. Add database constraints for uniqueness, references, and concurrency.
9. Write unit tests for valid/invalid values, state transitions, and policies.
10. Write integration tests for mappers, transactions, and constraints.

During review, confirm that every Value Object is created through a validated factory; Entities only change through business methods; mappers call reconstitution; the domain imports no frameworks; and the database has constraints for invariants needing protection under concurrency.

## 13. Practice exercises

1. **CourseCode:** Create an uppercase Value Object, 4–12 characters, starting with a letter. Write tests for normalization, invalid characters, and boundary lengths.
2. **Certificate:** Design statuses `DRAFT`, `ISSUED`, `REVOKED`. Only `DRAFT` can be issued and only `ISSUED` can be revoked. Write tests for every transition.
3. **Upload:** Classify an oversized file, wrong content type, instructor lacking permission, malware, and duplicate storage key. Identify which responsibilities belong to the boundary, use case, scanner adapter, and database.
4. **Legacy row:** The database contains status `PAUSED` while the domain only supports `ACTIVE`, `CANCELLED`, `COMPLETED`. Design the mapper, monitoring, and migration; explain why it should not auto-map to `CANCELLED`.
5. **Capacity race:** Two learners compete for the last seat. Propose transactions/locking or atomic reservations alongside constraints so capacity is never exceeded.

**Conclusion:** Invariants must be protected inside **Entities and Value Objects**, where values and state are owned. Boundaries validate protocol data; use cases coordinate rules requiring external facts; persistence mappers reconstitute objects via validating factories; and database constraints protect integrity under contention. When every creation and mutation path goes through validating constructors, factories, or methods, the domain does not have to trust that every caller remembers to check — and the **Dependency Rule** holds because policies depend on neither frameworks nor databases.
