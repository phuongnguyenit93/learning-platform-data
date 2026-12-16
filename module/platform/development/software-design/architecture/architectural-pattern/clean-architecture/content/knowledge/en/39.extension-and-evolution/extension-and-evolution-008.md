# Tracking Change Propagation and Adjusting Boundaries as the Business Evolves

A good architecture is not one where changes never cross layers. When adding a new capability, legitimate changes typically flow from an adapter into a Use Case, through Domain policy, and out to a needed output port. Problems arise when a small change forces unrelated modules to change, or when a database/provider change exposes technical details inside Domain and Application.

**Change propagation** describes the scope of components that must be modified to satisfy a requirement. Tracking it reveals which boundaries properly protect policies, which boundaries are misplaced, and when modules should be split or merged. This lesson belongs to the **Extension and Evolution** chapter of the SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE module, aimed at separating business policies from UI, databases, and frameworks according to the Dependency Rule.

The focus is **"Tracking change propagation and adjusting boundaries as the business evolves."**

## 1. How do changes propagate?

When a new requirement arrives, components can be affected along different paths:

- **Business change:** modifying Domain invariants, policies, or decisions.
- **Use Case change:** modifying Application orchestration order or contracts.
- **Interface change:** modifying requests, responses, statuses, or protocols.
- **Infrastructure change:** modifying schemas, ORMs, provider SDKs, brokers, or deployment setup.
- **Operational change:** adding metrics, auditing, retries, timeouts, or observability requirements.

A single requirement can legitimately touch multiple layers. For example, adding a "waitlisted" status to a course enrollment API requires updating the Application result and the HTTP presenter. What is concerning is when changing storage forces controller edits, or changing a JSON response forces Domain changes.

~~~mermaid
flowchart TD
    CHANGE["Change request"] --> IMPACT["Impact analysis"]
    IMPACT --> DOMAIN["Domain policy"]
    IMPACT --> APP["Application / Use Case"]
    IMPACT --> IN["Inbound adapter"]
    IMPACT --> OUT["Outbound adapter"]
    DOMAIN --> TEST["Tests and contracts"]
    APP --> TEST
    IN --> TEST
    OUT --> TEST
    TEST --> REVIEW["Evaluate actual scope"]
    REVIEW --> BOUNDARY["Keep, split, or merge boundaries"]
~~~

The goal is not to minimize the number of modified files at all costs. The goal is to keep changes confined to components sharing the same reason to change while allowing collaborating boundaries to communicate through stable contracts.

## 2. Distinguishing intentional propagation from unexpected propagation

| Requirement | Expected components to change | Signs of abnormal propagation |
| --- | --- | --- |
| Waitlist ordering rule changes | Domain policy, Use Case, and waitlist adapter if contract changes | HTTP controller imports SQL/ORM to decide queue position |
| Switch PostgreSQL to another database | Persistence adapter, migrations, adapter integration tests | Domain entities or Use Cases change for the new SQL dialect |
| Change REST error format | HTTP presenter/response DTOs and controller tests | Application result includes `ResponseEntity` |
| Add a message broker | Messaging adapter, wiring, and required contracts | Use Case depends on `KafkaTemplate` |
| Change enrollment eligibility rule | Domain policy and Use Cases using that policy | Each controller implements its own copy of the rule |

A feature may need to touch multiple layers vertically. That is intentional propagation if each layer only translates or executes its own responsibility. Abnormal propagation occurs when one layer has to know details belonging to another layer, or when unrelated modules must be modified together due to an unstable contract.

## 3. Record actual change scope rather than relying on intuition

After every significant change, record a brief change-impact log:

| Field | Question to answer |
| --- | --- |
| Trigger | What requirement or incident initiated the change? |
| Policy owner | Which Domain/module owns the business rule? |
| Expected scope | Which packages, modules, and adapters are expected to change? |
| Actual scope | Which components actually changed? |
| Unexpected edges | Were any unrelated dependencies, APIs, or modules pulled in? |
| Test impact | Which tests had to be modified and why? |
| Follow-up | Should the boundary be kept, contract updated, or module split/merged? |

Example:

~~~text
Change: Allow placing learners on a waitlist when a course is full
Policy owner: Course registration
Expected: Domain registration policy, RegisterLearner use case,
          Waitlist port/adapter, HTTP response contract
Actual: Domain, Application, HTTP presenter, PostgreSQL adapter
Unexpected: CourseJpaEntity was imported inside the controller
Action: Move persistence details back to the adapter; keep presenter
        knowing only RegistrationResult
~~~

Recording the rationale matters more than merely counting files. If the presenter changed because the API needs to represent a new status, that is an intentional contract change. If the presenter had to change because a database column was renamed, that signals persistence models leaked outward.

## 4. Track co-change history

A single change is rarely enough to conclude a boundary is wrong. Inspect history across multiple features and look for packages that frequently appear together in the same pull request or commit.

You can explore changed files in Git:

~~~bash
git log --since="90 days ago" --name-only --pretty=format:
~~~

To inspect changes related to a specific area:

~~~bash
git log --since="90 days ago" --oneline --name-only -- src/main/java/com/acme/learning
~~~

When reading history, distinguish:

- **Legitimate co-change:** a Use Case and an adapter change together to add a new capability.
- **Coupling-driven co-change:** modifying one persistence field forces multiple callers to change.
- **Broad-refactor co-change:** renames, package moves, or formatting skew the statistics.
- **Shared-contract co-change:** multiple modules update together around a centrally managed schema or API.

Never treat co-change count as sole evidence. Combine history with the dependency graph, policy ownership, contract tests, and the cause of each modification.

## 5. Evolution example: from course registration to waitlist

Initially, the Use Case only allowed enrollment when seats were available. As the product matured, a new requirement arrived: if the course is full and waitlist mode is enabled, place the learner in the waitlist in order.

A poor design lumps HTTP, policy, persistence, and email into one service:

~~~java
// ANTI-PATTERN: service mixes multiple reasons to change.
public class CourseRegistrationService {
    private final CourseJpaRepository courses;
    private final EnrollmentJpaRepository enrollments;
    private final JavaMailSender mail;
    private final ObjectMapper mapper;

    public ResponseEntity<?> register(HttpServletRequest request) {
        // Parse HTTP, read JPA entities, check seat availability,
        // write enrollment, enqueue waitlist, and send email in one place.
        // ...
        return ResponseEntity.ok().build();
    }
}
~~~

When adding the waitlist, this class must also learn the queue schema, priority ordering, HTTP responses, and email sending. When replacing the mail provider or database, the same class keeps changing. Independent reasons to change are trapped inside a single boundary.

## 6. Place policies in Domain and orchestration in Application

Domain holds the core invariants of `Course`:

~~~java
// domain/course/Course.java
package com.acme.learning.domain.course;

public final class Course {
    private final String id;
    private final int capacity;
    private final boolean waitlistEnabled;
    private int enrolledCount;

    public Course(
            String id, int capacity, int enrolledCount, boolean waitlistEnabled) {
        if (capacity <= 0 || enrolledCount < 0 || enrolledCount > capacity) {
            throw new IllegalArgumentException("INVALID_COURSE_CAPACITY");
        }
        this.id = id;
        this.capacity = capacity;
        this.enrolledCount = enrolledCount;
        this.waitlistEnabled = waitlistEnabled;
    }

    public boolean hasSeat() {
        return enrolledCount < capacity;
    }

    public boolean waitlistEnabled() {
        return waitlistEnabled;
    }

    public void enroll() {
        if (!hasSeat()) throw new IllegalStateException("COURSE_FULL");
        enrolledCount++;
    }

    public String id() { return id; }
    public int enrolledCount() { return enrolledCount; }
}
~~~

The waitlist has its own lifecycle and ordering, so it can own a separate aggregate/port as its rules grow:

~~~java
// domain/waitlist/WaitlistEntry.java
package com.acme.learning.domain.waitlist;

import java.time.Instant;
import java.util.UUID;

public record WaitlistEntry(
        String id, String courseId, String learnerId, Instant createdAt) {
    public static WaitlistEntry create(
            String courseId, String learnerId, Instant now) {
        if (courseId == null || courseId.isBlank()
                || learnerId == null || learnerId.isBlank()) {
            throw new IllegalArgumentException("INVALID_WAITLIST_ENTRY");
        }
        return new WaitlistEntry(
                UUID.randomUUID().toString(), courseId, learnerId, now);
    }
}
~~~

Application defines the input/output contracts:

~~~java
// application/model/RegisterLearnerCommand.java
package com.acme.learning.application.model;

public record RegisterLearnerCommand(String courseId, String learnerId) {}
~~~

~~~java
// application/model/RegistrationResult.java
package com.acme.learning.application.model;

public sealed interface RegistrationResult
        permits RegistrationResult.CourseNotFound,
                RegistrationResult.Enrolled,
                RegistrationResult.Waitlisted,
                RegistrationResult.CourseFull {
    record CourseNotFound() implements RegistrationResult {}
    record Enrolled(String courseId, String learnerId)
            implements RegistrationResult {}
    record Waitlisted(String courseId, String learnerId, int position)
            implements RegistrationResult {}
    record CourseFull() implements RegistrationResult {}
}
~~~

Output ports express only the capabilities the Use Case needs:

~~~java
// application/port/out/CourseRepository.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.course.Course;
import java.util.Optional;

public interface CourseRepository {
    Optional<Course> findById(String courseId);
    void save(Course course);
}
~~~

~~~java
// application/port/out/EnrollmentRepository.java
package com.acme.learning.application.port.out;

public interface EnrollmentRepository {
    void add(String courseId, String learnerId);
}
~~~

~~~java
// application/port/out/WaitlistRepository.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.waitlist.WaitlistEntry;

public interface WaitlistRepository {
    // Atomically append to the end of the queue and return the assigned position.
    int enqueue(WaitlistEntry entry);
}
~~~

## 7. The Use Case coordinates the new boundaries

The input port and interactor orchestrate policy without knowing concrete REST or database details:

~~~java
// application/port/in/RegisterLearnerUseCase.java
package com.acme.learning.application.port.in;

import com.acme.learning.application.model.*;

public interface RegisterLearnerUseCase {
    RegistrationResult execute(RegisterLearnerCommand command);
}
~~~

~~~java
// application/usecase/RegisterLearnerInteractor.java
package com.acme.learning.application.usecase;

import com.acme.learning.application.model.*;
import com.acme.learning.application.port.in.RegisterLearnerUseCase;
import com.acme.learning.application.port.out.*;
import com.acme.learning.domain.waitlist.WaitlistEntry;
import java.time.Clock;

public final class RegisterLearnerInteractor implements RegisterLearnerUseCase {
    private final CourseRepository courses;
    private final EnrollmentRepository enrollments;
    private final WaitlistRepository waitlist;
    private final Clock clock;

    public RegisterLearnerInteractor(
            CourseRepository courses,
            EnrollmentRepository enrollments,
            WaitlistRepository waitlist,
            Clock clock) {
        this.courses = courses;
        this.enrollments = enrollments;
        this.waitlist = waitlist;
        this.clock = clock;
    }

    @Override
    public RegistrationResult execute(RegisterLearnerCommand command) {
        var course = courses.findById(command.courseId()).orElse(null);
        if (course == null) return new RegistrationResult.CourseNotFound();

        if (course.hasSeat()) {
            course.enroll();
            courses.save(course);
            enrollments.add(course.id(), command.learnerId());
            return new RegistrationResult.Enrolled(
                    course.id(), command.learnerId());
        }

        if (!course.waitlistEnabled()) {
            return new RegistrationResult.CourseFull();
        }

        var entry = WaitlistEntry.create(
                course.id(), command.learnerId(), clock.instant());
        int position = waitlist.enqueue(entry);
        return new RegistrationResult.Waitlisted(
                course.id(), command.learnerId(), position);
    }
}
~~~

`Clock` is injected for deterministic time testing. The interactor does not import Spring, JPA, HTTP, or email SDKs. An HTTP presenter can map `Enrolled` to `201`, `Waitlisted` to `202` or `200` per the API contract, and `CourseFull` to `409`; a message consumer can use the same input port while rendering outcomes for a different protocol.

The example above focuses on boundaries and orchestration flow. In production, updating seat counts, creating enrollments, and enqueuing require explicit transaction/concurrency semantics. You can use optimistic locking on `Course`, atomic reservations in the persistence adapter, and queue positions assigned inside the transaction. Never rely on a bare `hasSeat()` read to guard against overbooking under concurrent requests.

## 8. Testing behavior after adding a capability

Fake adapters allow testing Application without booting a database:

~~~java
package com.acme.learning.application.usecase;

import com.acme.learning.application.port.out.CourseRepository;
import com.acme.learning.domain.course.Course;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class FakeCourseRepository implements CourseRepository {
    private final Map<String, Course> courses = new HashMap<>();

    void put(Course course) { courses.put(course.id(), course); }

    @Override
    public Optional<Course> findById(String id) {
        return Optional.ofNullable(courses.get(id));
    }

    @Override
    public void save(Course course) {
        courses.put(course.id(), course);
    }
}
~~~

~~~java
package com.acme.learning.application.usecase;

import com.acme.learning.application.port.out.EnrollmentRepository;
import java.util.ArrayList;
import java.util.List;

final class FakeEnrollmentRepository implements EnrollmentRepository {
    final List<String> enrolledLearners = new ArrayList<>();

    @Override
    public void add(String courseId, String learnerId) {
        enrolledLearners.add(courseId + ":" + learnerId);
    }
}
~~~

~~~java
package com.acme.learning.application.usecase;

import com.acme.learning.application.port.out.WaitlistRepository;
import com.acme.learning.domain.waitlist.WaitlistEntry;
import java.util.ArrayList;
import java.util.List;

final class FakeWaitlistRepository implements WaitlistRepository {
    final List<WaitlistEntry> entries = new ArrayList<>();

    @Override
    public int enqueue(WaitlistEntry entry) {
        entries.add(entry);
        return entries.size();
    }
}
~~~

The tests below verify the three main branches:

~~~java
package com.acme.learning.application.usecase;

import com.acme.learning.application.model.RegisterLearnerCommand;
import com.acme.learning.application.model.RegistrationResult;
import com.acme.learning.domain.course.Course;
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.*;

class RegisterLearnerInteractorTest {
    private final Clock clock = Clock.fixed(
            Instant.parse("2026-01-10T10:00:00Z"), ZoneOffset.UTC);

    @Test
    void enrollsLearnerWhenSeatIsAvailable() {
        var courses = new FakeCourseRepository();
        courses.put(new Course("course-1", 2, 1, true));
        var enrollments = new FakeEnrollmentRepository();
        var waitlist = new FakeWaitlistRepository();

        var useCase = new RegisterLearnerInteractor(
                courses, enrollments, waitlist, clock);

        var result = useCase.execute(
                new RegisterLearnerCommand("course-1", "learner-1"));

        assertInstanceOf(RegistrationResult.Enrolled.class, result);
        assertEquals(2, courses.findById("course-1").orElseThrow().enrolledCount());
        assertEquals(List.of("course-1:learner-1"), enrollments.enrolledLearners);
        assertTrue(waitlist.entries.isEmpty());
    }

    @Test
    void queuesLearnerWhenCourseIsFullAndWaitlistIsEnabled() {
        var courses = new FakeCourseRepository();
        courses.put(new Course("course-2", 1, 1, true));
        var enrollments = new FakeEnrollmentRepository();
        var waitlist = new FakeWaitlistRepository();

        var useCase = new RegisterLearnerInteractor(
                courses, enrollments, waitlist, clock);

        var result = useCase.execute(
                new RegisterLearnerCommand("course-2", "learner-2"));

        assertEquals(
                new RegistrationResult.Waitlisted(
                        "course-2", "learner-2", 1), result);
        assertTrue(enrollments.enrolledLearners.isEmpty());
        assertEquals(1, waitlist.entries.size());
    }

    @Test
    void rejectsFullCourseWhenWaitlistIsDisabled() {
        var courses = new FakeCourseRepository();
        courses.put(new Course("course-3", 1, 1, false));
        var enrollments = new FakeEnrollmentRepository();
        var waitlist = new FakeWaitlistRepository();

        var useCase = new RegisterLearnerInteractor(
                courses, enrollments, waitlist, clock);

        var result = useCase.execute(
                new RegisterLearnerCommand("course-3", "learner-3"));

        assertInstanceOf(RegistrationResult.CourseFull.class, result);
        assertTrue(enrollments.enrolledLearners.isEmpty());
        assertTrue(waitlist.entries.isEmpty());
    }
}
~~~

These tests prove the new policy is orchestrated through dedicated ports: when seats exist, enroll; when full and enabled, enqueue; when full and disabled, return `CourseFull`. Separate adapter tests must verify FIFO order, atomic position assignment, and transactions/locking against a real database.

## 9. Evaluate boundaries after multiple changes

Do not split a module simply because a single feature touched two packages. Look at whether those changes share a single reason and a single cadence of evolution.

| Observation across multiple change requests | Potentially appropriate action |
| --- | --- |
| Course registration and waitlist always change together around shared invariants | Keep in the same bounded context; they can still be separate aggregates |
| Waitlist has its own queue ordering, expiry, promotion, and retention, changing independently | Split into a Waitlist module/boundary with clear ports |
| Multiple Use Cases duplicate the "are seats available?" rule | Move policy to a shared Domain owner |
| Every adapter must be updated when HTTP responses change | Check whether Application is leaking HTTP DTOs/statuses |
| Only the persistence adapter changes when the schema changes | The boundary is isolating well; no need to split further |
| Two modules continually import each other's internals | Re-examine ownership, contracts, and merging vs. splitting |

Split a boundary when there are independent reasons to change, clear ownership, and sufficiently stable contracts. Merge boundaries when two parts always change together, share the same invariant, and splitting only produces roundabout communication. A small module can still be a good boundary; package count is not the goal.

## 10. Measuring propagation across releases

You can track several indicators over time:

- **Change amplification:** the number of modules modified outside the expected scope of a change request.
- **Co-change frequency:** how often two modules change together and why.
- **Contract churn:** how often public ports/DTOs change and force other callers to update.
- **Cross-boundary leakage:** the number of dependencies from the core to frameworks/adapters or external types.
- **Test blast radius:** the number of unrelated test suites that break due to an internal change.

Do not apply one fixed numeric threshold to every project. Compare trends within the same codebase, classify root causes, and weigh the size of the change request. A large legitimate change may touch multiple modules; a tiny bug fix that breaks dozens of callers is a much stronger signal of a weak boundary.

A change-impact matrix can be stored alongside a pull request:

~~~text
Feature: Waitlist enrollment
Expected modules: domain.course, application.registration,
                  application.waitlist-port, adapter.persistence,
                  adapter.http
Actual modules:   same as expected
Unexpected:       none
Contract changes: RegistrationResult adds Waitlisted
Tests:            domain + use case + HTTP + persistence integration
Decision:         keep registration boundary; observe waitlist lifecycle
~~~

## 11. Guarding boundaries with architecture tests

Architecture tests turn the Dependency Rule into a repeatable check. For instance, Domain/Application must not import adapters or frameworks:

~~~java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.acme.learning")
class CoreBoundaryTest {
    @ArchTest
    static final ArchRule coreDoesNotDependOnAdapters =
            noClasses()
                .that().resideInAnyPackage("..domain..", "..application..")
                .should().dependOnClassesThat()
                .resideInAnyPackage(
                        "..adapter..",
                        "..infrastructure..",
                        "org.springframework..",
                        "jakarta.persistence..");
}
~~~

You can also check for module cycles:

~~~java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

@AnalyzeClasses(packages = "com.acme.learning")
class PackageCycleTest {
    @ArchTest
    static final ArchRule slicesAreAcyclic =
            slices()
                .matching("com.acme.learning.(*)..")
                .should().beFreeOfCycles();
}
~~~

Rules must scan the actual packages in scope. They do not replace change-impact reviews: a clean dependency graph can still have poor boundaries if one module has to change for multiple independent reasons. Conversely, co-change across layers within a single Use Case is not by itself a violation.

## 12. When should you split or merge boundaries?

Use these questions to guide decisions:

**Split when:**

- There is a distinct policy or lifecycle that evolves independently from the current module.
- There are different owners or responsible teams.
- Independent deployment, scaling, or security is required.
- The contract between the two parts is clear enough to avoid sharing internals.
- History shows one part changes frequently without needing the other.

**Merge when:**

- Two parts protect the same invariant and almost always change together.
- The contract between them is overly chatty, requiring many steps to complete a single business operation.
- There is no need for independent ownership, deployment, or operations.
- Splitting merely converts import coupling into network/API call coupling without reducing risk.

Do not split a Domain entity solely because the class is large; first check whether its behaviors belong to the same invariant. Do not merge all adapters into Application merely to reduce module count. Decisions must rest on reasons to change and policy ownership.

## 13. Safe boundary evolution workflow

1. Pick a representative change request and state its expected scope of change.
2. Trace the dependency graph, runtime flow, and contracts used by the feature.
3. Record the files/modules actually modified along with the reason.
4. Classify legitimate changes versus unexpected propagation.
5. Identify the policy owner; move rules back into Domain/Application if they currently sit in an adapter.
6. Create or adjust a port only when it protects a meaningful capability/boundary.
7. Move implementations/mappings out to adapters and update the Composition Root.
8. Run the relevant Domain, Use Case, adapter integration, and architecture tests.
9. Monitor subsequent change requests to confirm the new boundary actually reduces propagation.
10. If splitting/merging did not improve ownership or change scope, adjust again rather than keeping a structure out of sunk cost.

Prefer refactoring in small slices with tests guarding behavior before and after. You do not need to reorganize an entire module just to resolve one specific dependency path.

## 14. Anti-patterns to avoid

| Anti-pattern | Consequence | Remedy |
| --- | --- | --- |
| Counting edited files and concluding the boundary is bad | Ignores the size and cause of the change | Classify modules and root causes |
| Splitting modules one-to-one per entity | Too many interfaces and fragmented communication | Organize around policies and reasons to change |
| Merging everything into a giant service | Every change pulls in unrelated responsibilities | Divide along owned boundaries |
| Creating a port for every class | Unnecessary indirection and mapping | Create ports only for dependencies/boundaries worth protecting |
| Extracting a microservice after a single co-change | Adds network and consistency overhead | Observe multiple changes over time first |
| Judging architecture good based on package names alone | Misses actual dependencies | Run architecture tests and review import graphs |
| Splitting waitlist while sharing Course internals directly | The new boundary remains coupled | Clear contracts, clear aggregate ownership |
| Skipping concurrency checks when adding a queue | Overbooking or duplicate position assignment | Optimistic locking/atomic operations and integration tests |

## 15. Review checklist

- [ ] Each change request has an expected scope and an actual scope.
- [ ] Intentional cross-layer changes are distinguished from dependency leakage.
- [ ] Domain policies have clear owners.
- [ ] Adapters only translate protocols/technologies and do not own policies.
- [ ] Ports describe needed capabilities and are owned by the inner layers.
- [ ] Co-changes are reviewed across multiple features with documented causes.
- [ ] Contract churn and test blast radius are tracked.
- [ ] Module splits/merges are based on ownership, lifecycle, and reasons to change.
- [ ] Transactions/concurrency are evaluated when modifying multiple aggregates or queues.
- [ ] Architecture tests guard dependency direction and acyclicity.
- [ ] Refactoring proceeds in small steps with regression tests.
- [ ] New boundaries are re-evaluated across subsequent change requests.

## 16. Summary

Tracking change propagation lets architecture evolve based on evidence from real changes. A new feature can legitimately touch Domain, Application, and adapters; what matters is ensuring each layer changes only for its own responsibility.

- Record expected scope and actual scope for significant changes.
- Use Git history, co-change, contract churn, and test blast radius to spot recurring coupling.
- Keep policies in Domain/Application, design ports around capabilities, and leave infrastructure details in adapters.
- Split boundaries when ownership/lifecycles are independent; merge when they share invariants and always change together.
- Enforce dependency direction with architecture tests and verify changes with tests at the right boundaries.
- Re-evaluate after multiple change requests rather than deciding from a single edit.

Final review question: **"Which modules did this change propagate to, did each module have a legitimate reason to change, and does past feature history show the same abnormal propagation path repeating?"** Answering all three grounds boundary adjustments in evidence rather than chasing package counts.
