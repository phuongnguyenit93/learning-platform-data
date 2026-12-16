# Recording Architectural Decisions with Context, Alternatives, and Revisit Conditions

## 1. An ADR Preserves the Reason Behind a Decision

Architectural decisions often carry high cost of change: choosing module boundaries, data storage approaches, integration protocols, deployment models, or dependency directions. If only the final result is recorded in a diagram, future readers will not know which problem led to that choice, which alternatives were considered, or what conditions could make the choice no longer suitable.

An **Architecture Decision Record (ADR)** is a short record of a significant architectural decision. An ADR answers:

- What context and constraints currently exist?
- Which forces need to be balanced?
- What decision was chosen?
- Which alternatives were considered and why were they not chosen?
- What consequences, costs, and risks are accepted?
- What evidence or conditions will prompt the team to revisit it?

An ADR captures both reasoning and trade-offs, not just technology names. It helps the team avoid repeating old debates and helps maintainers understand why the system has its current shape.

This lesson belongs to the **Design Trade-offs** chapter of the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE** module. The module applies Clean Architecture to separate business policies from UI, databases, and frameworks under the **Dependency Rule**, while designing entities, use cases, boundaries, adapters, composition roots, and dependency tests.

## 2. Minimum Structure of a Useful ADR

An ADR typically contains the following sections:

| Section | Question to answer |
| --- | --- |
| ID and title | Which specific decision is being recorded? |
| Status, date, decision-makers | Is the decision proposed, accepted, or superseded? Who is accountable? |
| Context | What are the current problem, goals, and constraints? |
| Decision drivers / forces | What matters: consistency, delivery speed, operational cost, substitutability, security? |
| Decision | What will the team do and how far does the scope apply? |
| Alternatives | Which options were considered? Why were they not chosen? |
| Consequences | What are the benefits, costs, risks, and resulting follow-up work? |
| Verification | Which tests, metrics, or observations prove the decision is implemented properly? |
| Revisit conditions | Which events or evidence will trigger a re-evaluation? |

Context should state verifiable facts rather than merely writing "we need a scalable system". Describe the workload, team ownership, consistency, operational limits, or deployment constraints that actually matter.

A good ADR usually records **one primary decision**. If a single document simultaneously decides database, messaging, API versioning, and deployment topology, split it into linked ADRs so each decision can be reviewed independently.

## 3. Example: Placing a Persistence Port in Application

Below is an illustrative ADR for a course enrollment application using Clean Architecture.

### ADR-001: Isolate Persistence Behind an Application Output Port

**Status:** Accepted
**Date:** 2026-12-10
**Decision-makers:** Enrollment Development Team

#### Context

The course enrollment use case needs to persist `Enrollment` and protect invariants such as preventing duplicate registrations. The application is currently a modular monolith, deployed together and backed by one relational database. The team uses Spring JDBC.

Domain and application must remain independent of Spring/JDBC so use cases can be tested quickly and storage adapters can be replaced when practical reasons arise. There is currently no need for independent persistence deployment, independent scaling, or operating multiple databases.

Forces:

- Keep enrollment rules inside domain/application.
- Maintain transactions and constraints in the database.
- Reduce framework dependencies in the core.
- Keep deployment and operations simple.
- Enable testing use cases without a database.

#### Decision

Application owns the `EnrollmentRepository` output port. The use case depends on this port and receives `Enrollment` from the domain. `JdbcEnrollmentRepository` lives in `adapter.out.persistence`, implements the port, and uses Spring JDBC to write data. The Composition Root instantiates the adapter and injects it into the use case.

The database remains the current relational database. The adapter protects transactions and relies on a unique constraint on the learner/course pair to prevent duplicate enrollments. If a use case requires multiple persistence operations to be atomic together, the team will define an explicit transaction boundary rather than putting Spring annotations into the domain.

Example contract and implementation:

```java
// domain/Enrollment.java
package com.acme.learning.enrollment.domain;

import java.time.Instant;

public record Enrollment(
    String id,
    String learnerId,
    String courseId,
    Instant registeredAt
) {}
```

```java
// application/port/out/EnrollmentRepository.java
package com.acme.learning.enrollment.application.port.out;

import com.acme.learning.enrollment.domain.Enrollment;

public interface EnrollmentRepository {
    void save(Enrollment enrollment);
}
```

```java
// adapter/out/persistence/JdbcEnrollmentRepository.java
package com.acme.learning.enrollment.adapter.out.persistence;

import com.acme.learning.enrollment.application.port.out.EnrollmentRepository;
import com.acme.learning.enrollment.domain.Enrollment;
import org.springframework.jdbc.core.JdbcTemplate;
import java.sql.Timestamp;

public final class JdbcEnrollmentRepository
        implements EnrollmentRepository {
    private final JdbcTemplate jdbc;

    public JdbcEnrollmentRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void save(Enrollment enrollment) {
        jdbc.update(
            """
            INSERT INTO enrollments
                (id, learner_id, course_id, registered_at)
            VALUES (?, ?, ?, ?)
            """,
            enrollment.id(),
            enrollment.learnerId(),
            enrollment.courseId(),
            Timestamp.from(enrollment.registeredAt())
        );
    }
}
```

#### Alternatives Considered

| Option | Reason not chosen at this time |
| --- | --- |
| Use case calls `JdbcTemplate` directly | Fewer classes initially, but application depends on Spring JDBC and is harder to test independently. |
| Put Spring Data/JPA repositories in domain | ORM abstractions and persistence concerns risk leaking into the business model. |
| Split persistence into a separate service/database | No need for independent scaling, ownership, or availability yet; adds network failure, deployment, and operational overhead. |

These alternatives are not forbidden in every system. They do not fit the current context and constraints.

#### Consequences

**Positive**

- Domain/application need no Spring JDBC imports.
- Use cases can be tested with fake repositories.
- The JDBC adapter can be swapped without changing the use case's input contract.
- The Composition Root is the only place that needs to know the concrete implementation.

**Costs and Risks**

- Adds a port, adapter, and mapping between domain objects and data rows.
- The team must test SQL, constraints, and transactions in integration tests.
- If the abstraction only forwards one method without protecting a boundary, it can become redundant; keep the contract in application language.
- Transactions spanning multiple output ports need explicit design; do not assume each adapter opening its own transaction yields one atomic operation.

#### Verification

- Use case unit tests use a fake `EnrollmentRepository`, verifying business outcomes and the created enrollment.
- Database integration tests verify mapping, unique constraints, and rollback when writes fail.
- Architecture tests verify application does not depend on `adapter.out.persistence` or Spring JDBC.
- Monitor persistence errors, query latency, and lock contention in production.

#### Revisit Conditions

Reopen this ADR for re-evaluation when evidence appears such as:

- Persistence needs to scale or deploy independently from application.
- Multiple teams need independent ownership/releases for the data boundary.
- Database contention or read/write workloads prevent a single shared storage model from meeting SLOs.
- A new adapter introduces consistency or transaction requirements beyond the current boundary.

Do not split services merely because class count grows or because microservices are popular. While conditions have not appeared, keep the current decision and continue measuring.

## 4. Verify Decisions with Tests and Evidence

An ADR does not replace tests. The verification section must state how the team knows the decision is properly implemented.

ArchUnit example protecting the dependency direction recorded in the ADR:

Add the library to test scope (e.g., Gradle):

```kotlin
testImplementation("com.tngtech.archunit:archunit-junit5:1.4.1")
```

```java
package com.acme.learning.architecture;

import com.acme.learning.application.port.out.EnrollmentRepository;
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.classes;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
    packages = "com.acme.learning",
    importOptions = ImportOption.DoNotIncludeTests.class
)
class PersistenceBoundaryTest {
    @ArchTest
    static final ArchRule application_does_not_depend_on_jdbc_adapter =
        noClasses()
            .that().resideInAPackage("..application..")
            .should().dependOnClassesThat().resideInAnyPackage(
                "..adapter.out.persistence..",
                "org.springframework.jdbc.."
            );

    @ArchTest
    static final ArchRule jdbc_repository_implements_application_port =
        classes()
            .that().implement(EnrollmentRepository.class)
            .should().resideInAPackage("..adapter.out.persistence..");
}
```

Unit tests for the use case verify behavior through fakes, without testing JDBC details:

```java
// application/RegisterCommand.java
package com.acme.learning.enrollment.application;

public record RegisterCommand(String learnerId, String courseId) {}
```

```java
// application/RegisterResult.java
package com.acme.learning.enrollment.application;

public enum RegisterResult { CREATED }
```

```java
// application/EnrollmentIdGenerator.java
package com.acme.learning.enrollment.application;

@FunctionalInterface
public interface EnrollmentIdGenerator {
    String nextId();
}
```

```java
// application/RegisterEnrollment.java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.EnrollmentRepository;
import com.acme.learning.enrollment.domain.Enrollment;
import java.time.Clock;
import java.util.Objects;

public final class RegisterEnrollment {
    private final EnrollmentRepository repository;
    private final EnrollmentIdGenerator ids;
    private final Clock clock;

    public RegisterEnrollment(
            EnrollmentRepository repository,
            EnrollmentIdGenerator ids,
            Clock clock) {
        this.repository = Objects.requireNonNull(repository);
        this.ids = Objects.requireNonNull(ids);
        this.clock = Objects.requireNonNull(clock);
    }

    public RegisterResult execute(RegisterCommand command) {
        repository.save(new Enrollment(
            ids.nextId(), command.learnerId(), command.courseId(), clock.instant()
        ));
        return RegisterResult.CREATED;
    }
}
```

```java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.EnrollmentRepository;
import com.acme.learning.enrollment.domain.Enrollment;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class RegisterEnrollmentTest {
@Test
void savesEnrollmentThroughApplicationPort() {
    var saved = new AtomicReference<Enrollment>();
    EnrollmentRepository repository = saved::set;
    var useCase = new RegisterEnrollment(
        repository,
        () -> "enrollment-42",
        Clock.fixed(
            Instant.parse("2026-12-10T09:00:00Z"),
            ZoneOffset.UTC
        )
    );

    var result = useCase.execute(new RegisterCommand("learner-7", "course-9"));

    assertEquals(RegisterResult.CREATED, result);
    assertEquals("enrollment-42", saved.get().id());
    assertEquals("learner-7", saved.get().learnerId());
    assertEquals("course-9", saved.get().courseId());
    assertEquals(
        Instant.parse("2026-12-10T09:00:00Z"),
        saved.get().registeredAt()
    );
}
}
```

Separate integration tests must use a real database or test containers to prove unique constraints and transactions; fakes cannot prove those properties.

Beyond automated tests, track metrics tied to the rationale behind the architecture. If the decision was made to avoid database contention, monitor lock wait, transaction duration, and error rate. If the decision aims to keep the core framework-independent, architecture tests must catch an intentional reverse import.

## 5. Which Conditions Are Strong Enough to Revisit?

Avoid vague triggers like "when the system gets bigger". Describe observable signals:

| Weak trigger | Actionable trigger |
| --- | --- |
| "When there are many users" | P95 query latency or lock wait exceeds SLO across multiple measurement periods and indexing/query optimization cannot solve it. |
| "When the team grows" | Two teams are repeatedly blocked from releasing by the same persistence boundary and have clear independent owners/contracts. |
| "When scaling is needed" | Read workload degrades write latency, backed by load metrics and independent scaling targets. |
| "When more flexibility is needed" | A specific database/framework change forces core edits or business tests must boot the framework. |

You do not need to write a fixed number if no baseline exists yet. You can record how to measure, who monitors it, and when the next review occurs. When SLOs or operational thresholds exist, put the concrete thresholds in the ADR.

## 6. Managing the ADR Lifecycle

Common statuses:

- **Proposed:** under discussion, not yet accepted.
- **Accepted:** chosen and currently in effect.
- **Rejected:** considered but not chosen.
- **Superseded:** replaced by a newer ADR.
- **Deprecated:** no longer recommended, though there may not be a direct replacement yet.

Once an ADR is accepted, avoid rewriting history as if the old decision never existed. When context changes, create a new ADR, reference the old ADR, and state clearly which decision is replaced. The old record still explains why the system was once designed that way.

Place ADRs in an easy-to-find location, typically `docs/architecture/decisions/ADR-001-enrollment-persistence-boundary.md`. Use sequential IDs and descriptive titles. Link related ADRs when one decision depends on or supersedes another.

ADRs answer **why**. Current architecture documentation answers **how the system is currently organized**. Runbooks answer **how to operate and troubleshoot incidents**. Do not use ADRs in place of operations guides or API documentation.

## 7. Checklist Before Accepting an ADR

- [ ] Title describes a specific decision.
- [ ] Context includes relevant facts, constraints, and goals.
- [ ] Important decision drivers are clearly stated.
- [ ] Decision has clear enough scope and implementation approach to execute.
- [ ] At least one realistic alternative and the reason it was not chosen are present.
- [ ] Positive consequences, costs, and risks are all documented.
- [ ] Verification methods exist via tests, metrics, or observations.
- [ ] Revisit conditions are recognizable and actionable.
- [ ] Decision-makers, date, and status are recorded.
- [ ] Related ADRs are referenced; older decisions are superseded when needed.

## 8. Practice Exercises

1. Write an ADR deciding whether to use one shared database or a separate read store. Clearly describe read/write workloads, read-your-writes requirements, and operational costs.
2. Write three realistic alternatives, including at least one option simpler than the chosen one.
3. Add two negative consequences the team must accept and how each will be mitigated.
4. Define two measurable or observable revisit triggers; avoid phrases like "when we need to scale".
5. Write an architecture test or integration test proving part of the decision, then state clearly what that test does **not** prove.

**Conclusion:** An ADR is valuable when readers understand the context, decision, rejected alternatives, consequences, and revisit conditions without having to ask the original author. Record one decision per ADR, verify with appropriate tests/metrics, and create a new ADR when a decision is superseded. This practice keeps design history auditable and makes Clean Architecture trade-offs transparent.
