# Extracting Ports, Wrapping Legacy Dependencies With Adapters, and Wiring at the Composition Root

## 1. Refactoring Incrementally While Keeping the System Running

A legacy system may have use cases directly calling DAOs, SDKs, or frameworks. To move it toward Clean Architecture, you do not need to rewrite all persistence or split services in one shot. You can create a new boundary around existing dependencies, then migrate one consuming flow at a time onto that boundary.

Three core steps:

1. **Extract ports:** application defines the capabilities the use case needs in its own business language.
2. **Wrap legacy dependencies with adapters:** adapters implement the ports and translate models, parameters, results, or errors from the legacy API.
3. **Wire at the Composition Root:** initialization code selects concrete adapters and injects them into the use case.

This approach inverts source code dependency direction while still reusing legacy dependencies. Early on, an adapter can be just a thin translation layer delegating back to the legacy DAO. When conditions allow replacing the dependency, only the adapter needs to change.

This lesson belongs to the **Incremental Refactoring** chapter of the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE** module. The module applies Clean Architecture to separate business policies from UI, databases, and frameworks according to the **Dependency Rule**, while designing entities, use cases, boundaries, adapters, composition roots, and dependency testing.

## 2. Start From Existing Behavior

Suppose the legacy course enrollment flow calls a DAO directly:

```java
// LegacyEnrollmentService.java — legacy call pattern
import com.acme.legacy.enrollment.LegacyEnrollmentDao;
import com.acme.legacy.enrollment.LegacyEnrollmentRow;
import java.sql.Timestamp;
import java.util.UUID;

public final class LegacyEnrollmentService {
    private final LegacyEnrollmentDao dao;

    public LegacyEnrollmentService(LegacyEnrollmentDao dao) {
        this.dao = dao;
    }

    public boolean enroll(long studentNo, String courseCode) {
        var row = new LegacyEnrollmentRow(
            studentNo,
            courseCode,
            UUID.randomUUID().toString(),
            1,
            new Timestamp(System.currentTimeMillis())
        );
        return dao.insertIfAbsent(row) == 1;
    }
}
```

This flow couples application logic to the legacy API, legacy ID types, and the system clock. Before making changes, capture behavior with characterization tests: how new registrations succeed, how duplicates are rejected, how invalid courses are handled, and what data gets persisted.

Do not rush to alter business rules in the same step as extracting a port. The first goal is to introduce a seam and preserve observable behavior. If you change both boundaries and rules simultaneously, when tests fail it will be hard to pinpoint the cause.

## 3. Define Ports Around Application Needs

A port should not copy legacy DAO method names or data types verbatim. It must express what the use case needs.

Example small domain model:

```java
// domain/LearnerId.java
package com.acme.learning.enrollment.domain;

public record LearnerId(long value) {
    public LearnerId {
        if (value <= 0) throw new IllegalArgumentException("INVALID_LEARNER_ID");
    }
}
```

```java
// domain/CourseId.java
package com.acme.learning.enrollment.domain;

public record CourseId(String value) {
    public CourseId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("INVALID_COURSE_ID");
        }
    }
}
```

```java
// domain/EnrollmentId.java
package com.acme.learning.enrollment.domain;

public record EnrollmentId(String value) {
    public EnrollmentId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("INVALID_ENROLLMENT_ID");
        }
    }
}
```

```java
// domain/Enrollment.java
package com.acme.learning.enrollment.domain;

import java.time.Instant;
import java.util.Objects;

public record Enrollment(
    EnrollmentId id,
    LearnerId learnerId,
    CourseId courseId,
    Instant registeredAt
) {
    public Enrollment {
        Objects.requireNonNull(id);
        Objects.requireNonNull(learnerId);
        Objects.requireNonNull(courseId);
        Objects.requireNonNull(registeredAt);
    }
}
```

Application owns the output port:

```java
// application/port/out/EnrollmentWriteResult.java
package com.acme.learning.enrollment.application.port.out;

public enum EnrollmentWriteResult {
    CREATED,
    ALREADY_EXISTS
}
```

```java
// application/port/out/EnrollmentRepository.java
package com.acme.learning.enrollment.application.port.out;

import com.acme.learning.enrollment.domain.Enrollment;

public interface EnrollmentRepository {
    EnrollmentWriteResult createIfAbsent(Enrollment enrollment);
}
```

The name `createIfAbsent` expresses an operation with clear semantics: create if missing, otherwise return the corresponding result. The adapter must guarantee this operation is atomic, for example via a database unique constraint. Do not use separate `exists()` then `insert()` calls if concurrent requests are possible, because both requests could simultaneously see "does not exist".

The legacy example below assumes the DAO already has an `insertIfAbsent` operation protected by a unique key. If the current dependency only offers separate `existsActive()` and `insert()` methods, an adapter calling those two methods sequentially still does not provide atomicity. Add a unique constraint/transactional operation at the persistence boundary before claiming the new port guarantees `createIfAbsent`; if that cannot be done yet, explicitly document the concurrency limitation in the contract and related ADR.

The port contains no `LegacyEnrollmentRow`, `JdbcTemplate`, vendor status codes, or legacy library exceptions. It is a contract owned by application.

## 4. Wrap the Legacy API With an Adapter

Assume the legacy dependency has the following API and model. This is an illustrative shape for an existing legacy module; during migration, keep the legacy API intact and call it only through the adapter.

```java
// legacy/LegacyEnrollmentRow.java
package com.acme.legacy.enrollment;

import java.sql.Timestamp;

public record LegacyEnrollmentRow(
    long studentNumber,
    String courseCode,
    String enrollmentReference,
    int statusCode,
    Timestamp createdAt
) {}
```

```java
// legacy/LegacyEnrollmentDao.java
package com.acme.legacy.enrollment;

public interface LegacyEnrollmentDao {
    // Returns 1 if insert succeeds, 0 if unique key already exists.
    // Database protects atomicity via unique key (student_number, course_code).
    int insertIfAbsent(LegacyEnrollmentRow row);
}
```

The adapter converts internal types to legacy types, invokes the legacy API, and translates the result back to the application contract:

```java
// adapter/out/legacy/LegacyEnrollmentRepositoryAdapter.java
package com.acme.learning.enrollment.adapter.out.legacy;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.Enrollment;
import com.acme.legacy.enrollment.LegacyEnrollmentDao;
import com.acme.legacy.enrollment.LegacyEnrollmentRow;
import java.sql.Timestamp;
import java.util.Objects;

public final class LegacyEnrollmentRepositoryAdapter
        implements EnrollmentRepository {
    private static final int ACTIVE_STATUS = 1;

    private final LegacyEnrollmentDao legacyDao;

    public LegacyEnrollmentRepositoryAdapter(LegacyEnrollmentDao legacyDao) {
        this.legacyDao = Objects.requireNonNull(legacyDao);
    }

    @Override
    public EnrollmentWriteResult createIfAbsent(Enrollment enrollment) {
        var legacyRow = new LegacyEnrollmentRow(
            enrollment.learnerId().value(),
            enrollment.courseId().value(),
            enrollment.id().value(),
            ACTIVE_STATUS,
            Timestamp.from(enrollment.registeredAt())
        );

        int affectedRows = legacyDao.insertIfAbsent(legacyRow);
        return switch (affectedRows) {
            case 1 -> EnrollmentWriteResult.CREATED;
            case 0 -> EnrollmentWriteResult.ALREADY_EXISTS;
            default -> throw new IllegalStateException(
                "Unexpected legacy insert result: " + affectedRows
            );
        };
    }
}
```

The adapter is responsible for translating:

- `LearnerId` to `studentNumber`.
- `EnrollmentId` to `enrollmentReference`.
- `Instant` to `Timestamp`.
- Legacy internal status constant to `ACTIVE_STATUS`.
- Affected row count to `EnrollmentWriteResult`.

If the legacy API throws proprietary exceptions, the adapter must also translate them into application-internal errors or stable technical exceptions. Never let `LegacyDuplicateException`, ORM entities, or vendor responses pass across the port.

## 5. Use Cases Depend Only on Ports

The new use case does not import the legacy DAO:

```java
// application/port/out/EnrollmentIdGenerator.java
package com.acme.learning.enrollment.application.port.out;

import com.acme.learning.enrollment.domain.EnrollmentId;

public interface EnrollmentIdGenerator {
    EnrollmentId nextId();
}
```

```java
// application/EnrollLearner.java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.*;
import java.time.Clock;
import java.util.Objects;

public final class EnrollLearner {
    private final EnrollmentRepository enrollments;
    private final EnrollmentIdGenerator ids;
    private final Clock clock;

    public EnrollLearner(
            EnrollmentRepository enrollments,
            EnrollmentIdGenerator ids,
            Clock clock) {
        this.enrollments = Objects.requireNonNull(enrollments);
        this.ids = Objects.requireNonNull(ids);
        this.clock = Objects.requireNonNull(clock);
    }

    public EnrollmentWriteResult execute(LearnerId learnerId, CourseId courseId) {
        var enrollment = new Enrollment(
            ids.nextId(),
            learnerId,
            courseId,
            clock.instant()
        );
        return enrollments.createIfAbsent(enrollment);
    }
}
```

The use case depends solely on `EnrollmentRepository`, `EnrollmentIdGenerator`, and `Clock`. If you later replace the legacy DAO with a new JDBC adapter or remote service, application does not need to know which implementation was chosen.

## 6. Composition Root Wires Legacy Implementations Into New Ports

The Composition Root is the place that knows both abstractions and implementations. Example with Spring:

```java
// bootstrap/EnrollmentConfiguration.java
package com.acme.learning.bootstrap;

import com.acme.learning.enrollment.adapter.out.legacy.LegacyEnrollmentRepositoryAdapter;
import com.acme.learning.enrollment.application.EnrollLearner;
import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.EnrollmentId;
import com.acme.legacy.enrollment.LegacyEnrollmentDao;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class EnrollmentConfiguration {
    @Bean
    EnrollmentRepository enrollmentRepository(LegacyEnrollmentDao legacyDao) {
        return new LegacyEnrollmentRepositoryAdapter(legacyDao);
    }

    @Bean
    EnrollmentIdGenerator enrollmentIdGenerator() {
        return () -> new EnrollmentId(UUID.randomUUID().toString());
    }

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }

    @Bean
    EnrollLearner enrollLearner(
            EnrollmentRepository repository,
            EnrollmentIdGenerator ids,
            Clock clock) {
        return new EnrollLearner(repository, ids, clock);
    }
}
```

Spring appears only in bootstrap. `LegacyEnrollmentDao` can be provided by legacy configuration or the legacy module; the Composition Root connects it to the adapter. Domain and application do not import Spring or legacy packages.

In applications without Spring, constructor wiring in `main` or a bootstrap module serves the exact same role.

## 7. Migrate One Caller at a Time, Not the Whole System at Once

A safe roadmap:

1. **Characterize:** write tests recording outputs and side effects of the legacy flow.
2. **Extract port:** place interfaces in application, choosing methods that express use-case needs.
3. **Wrap:** write adapters calling legacy APIs and mapping models/results/errors.
4. **Wire:** register adapters in the Composition Root.
5. **Migrate one caller:** switch one use case onto the new port; other legacy callers keep running on the legacy path.
6. **Verify:** compare results, written data, errors, and metrics against pre-migration behavior.
7. **Repeat:** migrate each subsequent caller; once no direct callers remain, remove the legacy dependency path from application.

Do not dual-write to both the legacy and new paths if both paths produce side effects. That can create duplicate records or emit events twice. If shadow comparison is needed, compare only read results or run adapters in a non-writing mode; explicitly define which side effects are permitted.

During transition, you can keep a rollback configuration in the Composition Root to select either the legacy implementation or the new adapter. Do not place framework-dependent feature flags inside the domain. Once migration stabilizes, remove the rollback branch and unused legacy code.

## 8. Testing Ports and Adapters

### 8.1. Unit Testing the Use Case With Fake Ports

```java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class EnrollLearnerTest {
    @Test
    void createsEnrollmentThroughApplicationPort() {
        var captured = new AtomicReference<Enrollment>();
        EnrollmentRepository repository = enrollment -> {
            captured.set(enrollment);
            return EnrollmentWriteResult.CREATED;
        };

        var useCase = new EnrollLearner(
            repository,
            () -> new EnrollmentId("enrollment-42"),
            Clock.fixed(
                Instant.parse("2026-06-01T09:00:00Z"),
                ZoneOffset.UTC
            )
        );

        var result = useCase.execute(
            new LearnerId(7),
            new CourseId("course-9")
        );

        assertEquals(EnrollmentWriteResult.CREATED, result);
        assertEquals("enrollment-42", captured.get().id().value());
        assertEquals(7, captured.get().learnerId().value());
        assertEquals("course-9", captured.get().courseId().value());
        assertEquals(
            Instant.parse("2026-06-01T09:00:00Z"),
            captured.get().registeredAt()
        );
    }
}
```

The test proves the use case invokes its internal contract and constructs the right data. It does not need to know whether the adapter connects to a legacy DAO or a new database.

### 8.2. Unit Testing the Adapter for Mapping

A fake DAO records the legacy row sent by the adapter:

```java
package com.acme.learning.enrollment.adapter.out.legacy;

import com.acme.learning.enrollment.application.port.out.EnrollmentWriteResult;
import com.acme.learning.enrollment.domain.*;
import com.acme.legacy.enrollment.*;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class LegacyEnrollmentRepositoryAdapterTest {
    @Test
    void mapsApplicationEnrollmentToLegacyRow() {
        var inserted = new AtomicReference<LegacyEnrollmentRow>();
        LegacyEnrollmentDao dao = row -> {
            inserted.set(row);
            return 1;
        };
        var adapter = new LegacyEnrollmentRepositoryAdapter(dao);
        var instant = Instant.parse("2026-06-01T09:00:00Z");

        var result = adapter.createIfAbsent(new Enrollment(
            new EnrollmentId("enrollment-42"),
            new LearnerId(7),
            new CourseId("course-9"),
            instant
        ));

        assertEquals(EnrollmentWriteResult.CREATED, result);
        assertEquals(7L, inserted.get().studentNumber());
        assertEquals("course-9", inserted.get().courseCode());
        assertEquals("enrollment-42", inserted.get().enrollmentReference());
        assertEquals(1, inserted.get().statusCode());
        assertEquals(Timestamp.from(instant), inserted.get().createdAt());
    }

    @Test
    void translatesExistingLegacyRowToAlreadyExists() {
        LegacyEnrollmentDao dao = row -> 0;
        var adapter = new LegacyEnrollmentRepositoryAdapter(dao);

        var result = adapter.createIfAbsent(new Enrollment(
            new EnrollmentId("enrollment-43"),
            new LearnerId(7),
            new CourseId("course-9"),
            Instant.parse("2026-06-01T09:00:00Z")
        ));

        assertEquals(EnrollmentWriteResult.ALREADY_EXISTS, result);
    }
}
```

Both tests protect the adapter's mapping and semantics. If the legacy schema changes or the DAO is replaced, these tests pinpoint which translation needs updating.

### 8.3. Integration Testing With Real Dependencies

Fakes do not prove unique constraints or transactions. With a test/container database, verify:

- Calling `createIfAbsent` twice for the same learner/course creates only one row.
- Two concurrent requests racing on the same key: the unique constraint protects the outcome.
- Failure mid-transaction: no partial row is left behind.
- Timestamp and status values read back accurately after writing.

If a legacy API supposedly guarantees atomicity, integration tests should verify that exact contract before the adapter relies on it.

## 9. Common Mistakes When Extracting Ports

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Port copies the legacy API verbatim | Core retains old technology names and semantics | Name ports after application needs |
| Port placed next to implementation | Application depends on outer rings | Move port into application |
| Adapter only renames methods while leaking legacy DTOs | Legacy dependencies still leak across boundaries | Map requests, responses, and errors |
| Composition Root lives inside use cases | Core knows frameworks and wiring | Move configuration out to bootstrap |
| Migrating many callers in one batch | Hard to isolate bugs and roll back | Migrate one flow at a time |
| Dual-writing during transition | Duplicate side effects | Choose a single authoritative write path |
| Testing only fake repositories | Fails to verify SQL/constraints/transactions | Add adapter integration tests |
| Keeping legacy paths indefinitely post-migration | Two access paths continue diverging | Find remaining callers then remove legacy paths cleanly |

## 10. Migration Completion Checklist

- [ ] Characterization tests exist for legacy behavior.
- [ ] Ports are defined in application and use internal types.
- [ ] Adapters implement ports, wrap legacy dependencies, and translate data/errors.
- [ ] Atomicity, idempotency, and transactions of write operations are defined.
- [ ] The Composition Root selects and injects adapters.
- [ ] Use cases do not import legacy or framework packages.
- [ ] Use case unit tests use fake ports.
- [ ] Adapter unit tests verify mapping and error translation.
- [ ] Integration tests verify constraints/transactions on real dependencies.
- [ ] Each caller is migrated and verified before removing legacy paths.

**Conclusion:** Extracting ports, wrapping legacy dependencies, and wiring at the Composition Root allows introducing the Dependency Rule into a running system without rewriting everything. Keep ports in application language, let adapters absorb legacy models and errors, and migrate callers one by one with tests protecting behavior. Once all callers pass through the new boundary, legacy dependencies can be replaced or removed in the outer rings.
