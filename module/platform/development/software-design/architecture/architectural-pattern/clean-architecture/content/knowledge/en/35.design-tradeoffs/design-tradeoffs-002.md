# Choosing the Level of Isolation for Simple CRUD Applications and Complex Business Domains

## 1. Not Every Application Needs the Same Level of Isolation

Clean Architecture helps keep business policies independent of the UI, database, and frameworks. However, the level of isolation required depends on the nature of the system. An admin screen that only creates, edits, views, and deletes a few categories may not need many port/adapter layers. A system for course enrollment, graduation eligibility calculation, seat allocation, or payment processing usually has rules and lifecycles complex enough to warrant clear boundaries.

Choosing an architecture is a trade-off decision:

- More isolation makes changing technologies and testing policies easier, but introduces additional abstractions, mappings, and wiring.
- Less isolation enables faster delivery, less code, and easier tracing of CRUD flows, but can tightly couple use cases to the ORM/framework as business logic grows.
- A suitable design preserves current simplicity while leaving an evolution path when real reasons emerge.

The goal is not to maximize the number of classes. The goal is to place each rule where it can change and be tested at a reasonable cost.

## 2. View Architecture as a Spectrum of Choices

You can picture three common levels:

| Level | Structure | Suitable when |
| --- | --- | --- |
| Minimal CRUD | Controller → service → repository/framework → database | Few rules, operations are mainly saving/reading data |
| Modular layered | Modules by capability, services with clear responsibilities, domain types where needed; some framework dependencies are accepted | Moderate business logic, a few rules can be isolated separately |
| Clean Architecture with clear boundaries | Input port/use case → domain; application-owned output ports → adapters; composition root wires implementations | Many invariants, workflows, integrations, or independent technology changes |

These are options on a spectrum, not three rigid templates. You can use Clean Architecture for a critical capability inside a large CRUD application, or keep a simple CRUD module alongside a complex domain inside the same modular monolith.

## 3. Simple CRUD Applications: Prioritize Short, Clear Paths

Suppose an internal system manages a catalog of learning topics. Administrators create, rename, list, and delete topics. The rules only consist of a required name, length limit, and unique slug. There is no workflow, complex state-based authorization, cross-aggregate calculation, or external integration yet.

A feature-oriented module may be sufficient:

```text
course-topic/
  CourseTopicController.java
  CourseTopicService.java
  CourseTopicRepository.java
  CourseTopicEntity.java
  CourseTopicRequest.java
  CourseTopicResponse.java
```

Example service using Spring Data directly:

This is an excerpt from a Spring service; imports, DTOs, entities, the repository, and the `Slug` helper are omitted to focus on dependency decisions.

```java
@Service
@Transactional
public class CourseTopicService {
    private final CourseTopicRepository repository;

    public CourseTopicService(CourseTopicRepository repository) {
        this.repository = repository;
    }

    public CourseTopicResponse create(CourseTopicRequest request) {
        String name = request.name() == null
                ? "" : request.name().trim();
        if (name.isBlank() || name.length() > 80) {
            throw new IllegalArgumentException("Invalid topic name");
        }

        String slug = Slug.from(name);
        if (repository.existsBySlug(slug)) {
            throw new IllegalArgumentException("Topic slug already exists");
        }

        CourseTopicEntity saved =
                repository.save(new CourseTopicEntity(name, slug));
        return new CourseTopicResponse(
                saved.getId(), saved.getName(), saved.getSlug());
    }
}
```

This is a pragmatic choice: the service depends on a Spring Data repository and transaction annotation. Therefore, it does not achieve the strict framework independence of Clean Architecture. This dependency can be acceptable when the module is truly simple CRUD, technology boundaries are stable, and the cost of extracting ports does not yet yield commensurate benefit.

Follow a few principles to prevent simplicity from turning into hard-to-maintain code:

- Place the controller, service, repository, and entity together by feature; avoid giant shared packages organized solely by technical layer.
- Keep validation and CRUD operations close to the feature; do not create generic repositories/services just to wrap a single call.
- Use request/response DTOs so you do not accidentally expose the entire persistence entity.
- Place a unique constraint in the database for `slug`; checking in the service only improves error messages and does not prevent race conditions.
- Do not let the controller hold queries, transactions, and business rules.

If a service simply converts a request into an entity and calls `save`, adding separate input ports, output ports, mappers, and adapters may only increase the file count without improving change control.

## 4. Complex Business Domains: Isolate Policies from Technology

Consider course enrollment in a learning platform. An enrollment request may need to check:

- The learner is active and eligible.
- The course offering is open for registration.
- Prerequisites have been completed.
- The learner is not already enrolled in or has not already completed the course.
- Available seats and credit limits are not exceeded.
- Registration deadlines and exception policies.

These conditions have an ordering, may change each semester, and must remain consistent across concurrent requests. This is no longer CRUD. If a controller or service is coupled directly to an ORM while reading multiple tables, evaluating rules, and updating state, changing one policy can cause unintended side effects.

Here, domain and use cases should be isolated:

```mermaid
flowchart TB
    HTTP["HTTP / UI adapter"] --> IN["RegisterCourse input port"]
    IN --> UC["RegisterCourse use case"]
    UC --> DOM["Enrollment domain model"]
    UC --> P1["CourseCatalog output port"]
    UC --> P2["EnrollmentRepository output port"]
    UC --> P3["SeatReservation output port"]
    P1 --> A1["Catalog adapter"]
    P2 --> A2["Persistence adapter"]
    P3 --> A3["Seat / transaction adapter"]
```

Application defines what the use case needs. Adapters decide which tables to read, which ORM to use, which services to call, and how to map data. Domain preserves invariants such as a learner cannot enroll twice in the same course or cannot transition from cancelled back to active if policy forbids it.

### 4.1. Domain Model Focused on Invariants

Minimal domain types in the example:

The Java snippets in this section omit some packages/imports to focus on dependencies and behavior. Each public top-level type resides in its own file following the illustrative path.

```java
// domain/enrollment/LearnerId.java
public record LearnerId(String value) {}
```

```java
// domain/enrollment/CourseId.java
public record CourseId(String value) {}
```

```java
// domain/enrollment/EnrollmentId.java
public record EnrollmentId(java.util.UUID value) {
    public static EnrollmentId newId() {
        return new EnrollmentId(java.util.UUID.randomUUID());
    }
}
```

```java
// domain/enrollment/EnrollmentStatus.java
public enum EnrollmentStatus {
    ACTIVE,
    CANCELLED
}
```

```java
// domain/catalog/CourseOffering.java
public record CourseOffering(CourseId id, boolean isOpen) {}
```

```java
// domain/shared/DomainRuleViolation.java
public final class DomainRuleViolation extends RuntimeException {
    public DomainRuleViolation(String code) {
        super(code);
    }
}
```

Condensed example:

```java
public final class Enrollment {
    private final EnrollmentId id;
    private final LearnerId learnerId;
    private final CourseId courseId;
    private EnrollmentStatus status;

    private Enrollment(
            EnrollmentId id,
            LearnerId learnerId,
            CourseId courseId,
            EnrollmentStatus status) {
        this.id = id;
        this.learnerId = learnerId;
        this.courseId = courseId;
        this.status = status;
    }

    public static Enrollment register(
            EnrollmentId id,
            LearnerId learnerId,
            CourseId courseId,
            boolean courseOpen,
            boolean prerequisitesMet) {
        if (!courseOpen) {
            throw new DomainRuleViolation("COURSE_CLOSED");
        }
        if (!prerequisitesMet) {
            throw new DomainRuleViolation("PREREQUISITES_NOT_MET");
        }
        return new Enrollment(
                id, learnerId, courseId, EnrollmentStatus.ACTIVE);
    }

    public void cancel() {
        if (status != EnrollmentStatus.ACTIVE) {
            throw new DomainRuleViolation("ENROLLMENT_NOT_ACTIVE");
        }
        status = EnrollmentStatus.CANCELLED;
    }

    public EnrollmentId id() {
        return id;
    }

    public LearnerId learnerId() {
        return learnerId;
    }

    public CourseId courseId() {
        return courseId;
    }
}
```

This snippet only illustrates local invariants. In a real model, replace booleans with value objects or meaningful policies if conditions become richer; do not let an aggregate query a database or make HTTP calls to check prerequisites itself.

### 4.2. Application Owns Output Ports

```java
public interface CourseCatalog {
    // Application imports CourseOffering from the domain model.
    java.util.Optional<CourseOffering> find(CourseId courseId);
}

public interface EnrollmentRepository {
    boolean exists(LearnerId learnerId, CourseId courseId);
    void save(Enrollment enrollment);
}

public interface PrerequisiteChecker {
    boolean areSatisfied(LearnerId learnerId, CourseId courseId);
}
```

```java
// application/enrollment/RegisterCourseCommand.java
public record RegisterCourseCommand(
        LearnerId learnerId, CourseId courseId) {}
```

```java
// application/enrollment/CourseNotFound.java
public final class CourseNotFound extends RuntimeException {}
```

```java
// application/enrollment/DuplicateEnrollment.java
public final class DuplicateEnrollment extends RuntimeException {}
```

The use case coordinates the boundaries:

The use case snippet below also omits packages/imports; the ports, command, and model are declared above.

```java
public final class RegisterCourseService {
    private final CourseCatalog catalog;
    private final EnrollmentRepository enrollments;
    private final PrerequisiteChecker prerequisites;

    public RegisterCourseService(
            CourseCatalog catalog,
            EnrollmentRepository enrollments,
            PrerequisiteChecker prerequisites) {
        this.catalog = catalog;
        this.enrollments = enrollments;
        this.prerequisites = prerequisites;
    }

    public EnrollmentId execute(RegisterCourseCommand command) {
        CourseOffering course = catalog.find(command.courseId())
                .orElseThrow(CourseNotFound::new);
        if (enrollments.exists(command.learnerId(), command.courseId())) {
            throw new DuplicateEnrollment();
        }

        Enrollment enrollment = Enrollment.register(
                EnrollmentId.newId(),
                command.learnerId(),
                command.courseId(),
                course.isOpen(),
                prerequisites.areSatisfied(
                        command.learnerId(), command.courseId()));

        enrollments.save(enrollment);
        return enrollment.id();
    }
}
```

The use case knows nothing about `JpaRepository`, SQL, REST clients, or message brokers. It coordinates policies and ports. Pay attention to concurrency: checking `exists` then calling `save` does not prevent two concurrent requests from racing; the persistence adapter/database still needs a unique constraint or an appropriate locking mechanism.

## 5. Criteria for Deciding the Level of Isolation

Do not decide solely based on the number of tables or endpoints. Evaluate the following factors:

| Criterion | Favors minimal CRUD | Favors clear boundaries |
| --- | --- | --- |
| Business rules | Mostly required/range/unique checks | Many invariants and transitions |
| Workflow | Single write/read operation | Multiple steps, conditions, and exceptions |
| Domain model | CRUD closely matches database tables | Business concepts differ from storage schema |
| Integrations | Few, stable | Multiple providers or volatile protocols |
| Consistency | Single table, simple transaction | Multiple aggregates, reservations, outbox, or workflows |
| Technology change | Unlikely or low cost | Potential database/framework/provider change |
| Testing | CRUD tests are fast and clear enough | Need to test domain/use cases without starting infrastructure |
| Longevity and criticality | Small internal tool, narrow scope | Core capability, long-lived and high-risk |

No single criterion determines the architecture. For example, a CRUD module with regulatory audit requirements and multi-level authorization may need explicit ports for audit/authorization even if data storage itself remains simple.

## 6. What to Isolate and What Can Stay Simple

Even in a CRUD application, not everything needs a dedicated port. Conversely, in a complex domain, not every getter or mapper needs an abstraction.

**Isolate when:**

- There is a business policy that needs to be tested independently.
- A dependency is likely to change or hard to test (payment, email, identity, clock, file storage).
- An operation coordinates multiple data sources or external systems.
- Consistency, retries, auditing, or idempotency are explicit requirements.
- Multiple adapters must implement the same contract.

**Keep simple when:**

- Logic is only a one-to-one mapping with no distinct semantics.
- A class merely wraps a repository method without adding policy.
- There is only one stable implementation and the abstraction has no second consumer or reason for replacement.
- Adding a layer makes data flow harder to follow without improving testability or changeability.

Do not create `IRepository`, `IService`, `IManager` for every class out of habit. Name ports after capabilities the application needs, such as `CourseCatalog` or `PaymentGateway`, rather than technology names like `JpaCourseRepository`.

## 7. Real Costs of Each Choice

| Cost/benefit | Minimal CRUD | Clean Architecture with clear boundaries |
| --- | --- | --- |
| Initial files and wiring | Few | More |
| Initial CRUD delivery speed | Usually fast | Slower if the domain has no rules yet |
| Testing use cases without DB | Can be difficult if service is tied to ORM | Natural via fake/stub ports |
| Changing ORM/database | Can leak into services | Usually confined to adapters |
| Mapping | Few mapping layers | May involve multiple DTOs/projections |
| Tracing execution flow | Easy when features are small | Requires understanding ports/adapters |
| Protecting invariants | Easily scattered if service grows bloated | Clear home in domain/use cases |
| Maintenance as workflows grow | Coupling may emerge | Structured to manage change |

The cost of Clean Architecture is not just the number of classes. You have to maintain contracts, mappers, wiring, and tests for boundaries. The payoff appears when those boundaries enable independent change or reduce risk. Without corresponding change, an abstraction is pure overhead.

## 8. Testing Strategy Matched to Isolation Level

### 8.1. For Simple CRUD

- Unit test services for validation and small business branches.
- Controller tests for request/response formats and status codes.
- Repository integration tests for queries, unique constraints, and ORM mapping.
- No need to fake every repository if a test only verifies database queries.

Example of testing a service directly without starting a Spring context:

```java
@Test
void rejectsBlankTopicNameBeforeWriting() {
    var repository = org.mockito.Mockito.mock(CourseTopicRepository.class);
    var service = new CourseTopicService(repository);

    assertThrows(
            IllegalArgumentException.class,
            () -> service.create(new CourseTopicRequest("  ")));
    org.mockito.Mockito.verifyNoInteractions(repository);
}
```

This test verifies local validation. Unique slugs still require a repository/database integration test because two concurrent requests could both pass the `exists` check.

### 8.2. For Complex Business Domains

- Domain unit tests for invariants and state transitions using plain objects.
- Application unit tests for orchestration order and use case outcomes with fake/stub output ports.
- Adapter integration tests for SQL, transactions, serialization, and provider protocols.
- Contract tests to ensure adapters implement ports properly.
- Architecture tests to detect misdirected dependencies into frameworks or adapters.

### 8.3. Example: Testing a Use Case with Fakes

The fake repository holds state in memory; the catalog is replaced by a lambda returning a fixed result. These doubles suffice for use case unit tests; they do not simulate transactions or database queries.

```java
// test/enrollment/InMemoryEnrollmentRepository.java
package vn.edu.learning.application.enrollment;

import java.util.HashSet;
import java.util.Set;
import vn.edu.learning.domain.enrollment.*;

final class InMemoryEnrollmentRepository implements EnrollmentRepository {
    private final Set<String> keys = new HashSet<>();

    private String key(LearnerId learnerId, CourseId courseId) {
        return learnerId.value() + ":" + courseId.value();
    }

    @Override
    public boolean exists(LearnerId learnerId, CourseId courseId) {
        return keys.contains(key(learnerId, courseId));
    }

    @Override
    public void save(Enrollment enrollment) {
        keys.add(key(enrollment.learnerId(), enrollment.courseId()));
    }

    boolean isEmpty() {
        return keys.isEmpty();
    }
}
```

```java
// test/enrollment/RegisterCourseServiceTest.java
package vn.edu.learning.application.enrollment;

import static org.junit.jupiter.api.Assertions.*;

import java.util.Optional;
import org.junit.jupiter.api.Test;
import vn.edu.learning.domain.catalog.CourseOffering;
import vn.edu.learning.domain.enrollment.*;
import vn.edu.learning.domain.shared.DomainRuleViolation;

class RegisterCourseServiceTest {
    @Test
    void rejectsRegistrationWhenPrerequisitesAreMissing() {
        var learnerId = new LearnerId("learner-7");
        var courseId = new CourseId("course-42");
        CourseCatalog catalog = id ->
                Optional.of(new CourseOffering(id, true));
        var repository = new InMemoryEnrollmentRepository();
        PrerequisiteChecker prerequisites = (learner, course) -> false;
        var useCase = new RegisterCourseService(
                catalog, repository, prerequisites);
        var command = new RegisterCourseCommand(learnerId, courseId);

        assertThrows(DomainRuleViolation.class,
                () -> useCase.execute(command));
        assertTrue(repository.isEmpty());
    }
}
```

This test verifies one rule and its observable outcome: no enrollment is created when prerequisites are missing. Fakes do not prove that query adapters fetch the right data; that requires separate integration tests.

## 9. When Should You Evolve from CRUD to Clean Architecture?

You do not need to rewrite an entire module as soon as the first rule appears. You can evolve capability by capability:

1. Keep controllers thin and gather logic into feature services.
2. When a service starts holding multiple invariants, move those rules into domain objects or domain policies.
3. When framework/database dependencies in a use case make testing hard, define output ports for the dependencies causing coupling.
4. Move port implementations into adapters and wire them in the composition root.
5. Separate application commands/results from ORM entities if persistence schemas are dictating business contracts.
6. Add tests at the domain, use case, and adapter levels before splitting additional boundaries.

For instance, the `CourseTopic` module can remain minimal CRUD while the `Enrollment` module uses a domain model and ports. This is a sensible organization inside a modular monolith; there is no need to split into microservices just to establish boundaries.

### 9.1. Signs It Is Time to Consider Refactoring

- A service contains many `if/else` branches based on state and roles.
- The same rule is duplicated across controllers, jobs, and consumers.
- Changing the ORM changes use case or API signatures.
- Unit tests have to boot a database just to verify policy.
- A single request calls multiple external systems with no clear failure/consistency policy.
- Entities have only getters/setters while invariants are scattered across services.
- Heavy mocking/stubbing is needed because a class coordinates, queries, and formats responses all at once.

These signs are signals to inspect boundaries, not commands to create more classes. Identify the source of coupling before choosing a refactoring.

## 10. Mistakes When Choosing Isolation Level

| Mistake | Consequence | How to handle it |
| --- | --- | --- |
| Applying full ports/adapters to single-table CRUD | Unnecessary boilerplate and mapping | Start with a clear feature service |
| Keeping all logic in CRUD services as the domain grows | Scattered invariants, hard to test | Extract domain behavior and use cases |
| Using ORM entities as API/domain models everywhere | Persistence schema dictates changes | Separate models at boundaries when justified |
| Creating generic abstractions before knowing needs | Weak, hard-to-understand contracts | Define ports around real capabilities |
| Letting domain call repositories/HTTP directly | Violates the Dependency Rule | Have use cases coordinate through ports |
| Splitting microservices to solve code coupling | Increases operational cost and distributes transactions | Prioritize module boundaries first |
| Equating many interfaces with good architecture | Does not guarantee proper dependency direction | Check import directions and contract ownership |
| Refactoring an entire module at once | High risk, hard to verify behavior | Evolve one use case/capability at a time |

## 11. Recording Architectural Decisions

For choices with long-term impact, write a short Architecture Decision Record (ADR):

- **Context:** current business problem and scale.
- **Decision:** which modules use minimal CRUD and which need domain/use cases/ports.
- **Consequences:** wiring/testing/mapping costs and expected benefits.
- **Revisit triggers:** signals that should prompt the team to reconsider, such as new workflows, a second provider, mandatory auditing, or transactions spanning multiple aggregates.

An ADR prevents a temporary pragmatic choice from being mistaken as a rigid rule for every module. It also helps new team members understand why a framework dependency is accepted in one feature but disallowed in another.

## 12. Decision Checklist

Before adding a layer or port, ask yourself:

- Are the business rules complex or changing independently of the schema?
- Is there behavior that needs to be tested without a database/framework?
- Is this dependency replaceable, volatile, or hard to test?
- Does the port describe an application capability or merely rename a framework API?
- Does the new boundary reduce coupling or clarify transaction/failure semantics?
- Is the cost of mappers, wiring, and tests justified by the benefit?
- Can one capability be isolated instead of refactoring the whole module?

If there is no concrete benefit yet, keep the design simple and record triggers to revisit it later.

## 13. Conclusion

Simple CRUD applications usually benefit from short paths, feature-based modules, and thin services; accepting a deliberate degree of framework dependency can be reasonable when rules are few and technology is stable. Complex business domains require isolating invariants in the domain, coordinating through use cases, and defining output ports so adapters/frameworks remain on the outside.

Do not choose an architecture by counting classes. Choose the level of isolation based on rule complexity, workflows, integrations, consistency requirements, likelihood of change, and testing cost. Evolve capability by capability when there is evidence that coupling is hindering change; a single modular monolith can contain both minimal CRUD and Clean Architecture modules.

**Self-assessment question:** For the feature you are designing, what concrete benefit makes a port or adapter worth maintaining? If you cannot clearly state which change, invariant, or test improves, the current isolation level is probably sufficient.
