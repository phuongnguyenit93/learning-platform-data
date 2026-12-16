# Using Characterization Tests to Capture Behavior Before Separating Boundaries

## 1. Why Capture Behavior Before Refactoring?

In a long-running system, actual behavior is often scattered across controllers, services, ORM callbacks, queries, transactions, and external integrations. Documentation may describe one rule, yet users and other systems depend on what the program actually does.

A **characterization test** is written to observe and lock down current behavior before changing structure. The test answers: given specific inputs and initial state, what result does the system currently return, what data does it change, and what interactions does it trigger?

The goal of this step is to create a safety net for refactoring:

- Detect unintended changes when moving logic between controllers, services, domain, and adapters.
- Uncover implicit rules missing from documentation.
- Record edge cases and compatibility behaviors that callers rely on.
- Enable separating one boundary at a time while comparing behavior before and after.

A characterization test does not prove by itself that current behavior is correct. It proves that the test accurately describes the observed behavior. Deciding whether to keep, fix, or remove a behavior is a separate evaluation step.

## 2. Distinguishing Characterization Tests From Specification Tests

| Test Type | Question | Where Expectations Come From |
| --- | --- | --- |
| Specification test | What should the system do? | Business requirements or acceptance criteria |
| Characterization test | What is the system currently doing? | Observed output from the current version |
| Regression test | Has confirmed behavior broken? | Contracts accepted by the team |
| Golden-master/approval test | Has a large output changed? | Reviewed and approved snapshots |

Characterization tests often become regression tests after the team reviews and accepts which behaviors to preserve. Do not turn every current output into a permanent specification.

For instance, if the system currently permits enrolling in a closed course due to a date-check bug, a characterization test can surface that. The team must categorize it:

- Valid policy behavior missing from docs: keep it and document it.
- Legacy behavior callers depend on, even if non-ideal: evaluate compatibility and plan changes.
- Business or security bug: do not freeze the bug as a contract; write a specification test for the correct behavior and fix it intentionally.

## 3. Choosing the Right Observation Boundary

A useful test observes what callers can see without locking onto internal details that will change during refactoring.

For a course enrollment use case, observations might include:

- Return value or error code.
- Whether an enrollment was created, with which learner/course/status/date.
- Whether a confirmation email was requested to be sent, and to whom.
- Transaction commit/rollback or post-call data state.
- HTTP status and response body if the API contract is within refactoring scope.

Do not assert that the service calls private methods in a particular order, has exactly three helpers, or instantiates a specific implementation class. If refactoring preserves observable outcomes while changing internal structure, tests must still pass.

Before writing tests, determine the scope: testing the service/use case through a public API, testing an HTTP endpoint, or testing the full flow through a database and messaging system. One test does not need to cover every layer at once.

## 4. Legacy Example: Course Registration Flow

Suppose an application has a legacy service that returns status strings, accesses repositories, reads the system date, and sends emails. The logic has not yet been separated into clean domain/use case/ports.

Current observed behavior:

1. Course not found → returns `COURSE_NOT_FOUND`.
2. Course closed → returns `COURSE_CLOSED`.
3. Learner already enrolled → returns `ALREADY_REGISTERED`.
4. Prerequisites not met → returns `PREREQUISITE_REQUIRED`.
5. Valid → saves enrollment with current date, sends email, and returns `REGISTERED`.

This is a hypothetical example to illustrate the method. When working on a real system, obtain results from running code, fixture data, and current contracts rather than mechanically copying the values in this example.

### 4.1. Minimal Dependency Seams

In legacy code, repository or mailer interfaces may already exist. If not, use a test database, fake server, or narrow wrapper to observe behavior. Adding seams for testing does not mean architectural refactoring is complete.

Illustrative types:

```java
// legacy/registration/LegacyCourse.java
package example.legacy.registration;

public record LegacyCourse(
        String id,
        boolean open,
        boolean prerequisitesMet) {}
```

```java
// legacy/registration/LegacyEnrollment.java
package example.legacy.registration;

import java.time.LocalDate;

public record LegacyEnrollment(
        String learnerId,
        String courseId,
        LocalDate registeredOn) {}
```

```java
// legacy/registration/LegacyCourseRepository.java
package example.legacy.registration;

import java.util.Optional;

public interface LegacyCourseRepository {
    Optional<LegacyCourse> find(String courseId);
}
```

```java
// legacy/registration/LegacyEnrollmentRepository.java
package example.legacy.registration;

public interface LegacyEnrollmentRepository {
    boolean exists(String learnerId, String courseId);
    void save(LegacyEnrollment enrollment);
}
```

```java
// legacy/registration/LegacyMailer.java
package example.legacy.registration;

public interface LegacyMailer {
    void sendRegistrationConfirmation(String learnerId, String courseId);
}
```

### 4.2. Legacy Service to Characterize

```java
// legacy/registration/LegacyRegistrationService.java
package example.legacy.registration;

import java.time.Clock;
import java.time.LocalDate;
import java.util.Objects;

public final class LegacyRegistrationService {
    private final LegacyCourseRepository courses;
    private final LegacyEnrollmentRepository enrollments;
    private final LegacyMailer mailer;
    private final Clock clock;

    public LegacyRegistrationService(
            LegacyCourseRepository courses,
            LegacyEnrollmentRepository enrollments,
            LegacyMailer mailer,
            Clock clock) {
        this.courses = Objects.requireNonNull(courses);
        this.enrollments = Objects.requireNonNull(enrollments);
        this.mailer = Objects.requireNonNull(mailer);
        this.clock = Objects.requireNonNull(clock);
    }

    public String register(String learnerId, String courseId) {
        var course = courses.find(courseId);
        if (course.isEmpty()) {
            return "COURSE_NOT_FOUND";
        }
        if (!course.get().open()) {
            return "COURSE_CLOSED";
        }
        if (enrollments.exists(learnerId, courseId)) {
            return "ALREADY_REGISTERED";
        }
        if (!course.get().prerequisitesMet()) {
            return "PREREQUISITE_REQUIRED";
        }

        enrollments.save(new LegacyEnrollment(
                learnerId, courseId, LocalDate.now(clock)));
        mailer.sendRegistrationConfirmation(learnerId, courseId);
        return "REGISTERED";
    }
}
```

The example passes `Clock` via the constructor so tests control the date. If a real service calls `LocalDate.now()` directly or instantiates repositories/clients itself, introduce a minimal seam (clock wrapper, constructor injection, test database, or HTTP stub) to observe behavior without rewriting logic before capturing it.

## 5. Creating Deterministic Fixtures and Fakes to Observe Side Effects

Fakes let tests control initial state and observe changes after calling the service. Data, dates, and IDs must be fixed so tests do not depend on the environment.

```java
// test/registration/InMemoryCourseRepository.java
package example.legacy.registration;

import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryCourseRepository implements LegacyCourseRepository {
    private final Map<String, LegacyCourse> courses = new HashMap<>();

    void add(LegacyCourse course) {
        courses.put(course.id(), course);
    }

    @Override
    public Optional<LegacyCourse> find(String courseId) {
        return Optional.ofNullable(courses.get(courseId));
    }
}
```

```java
// test/registration/InMemoryEnrollmentRepository.java
package example.legacy.registration;

import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryEnrollmentRepository implements LegacyEnrollmentRepository {
    private record Key(String learnerId, String courseId) {}
    private final Map<Key, LegacyEnrollment> rows = new HashMap<>();

    @Override
    public boolean exists(String learnerId, String courseId) {
        return rows.containsKey(new Key(learnerId, courseId));
    }

    @Override
    public void save(LegacyEnrollment enrollment) {
        rows.put(
                new Key(enrollment.learnerId(), enrollment.courseId()),
                enrollment);
    }

    Optional<LegacyEnrollment> find(String learnerId, String courseId) {
        return Optional.ofNullable(
                rows.get(new Key(learnerId, courseId)));
    }

    int size() {
        return rows.size();
    }
}
```

```java
// test/registration/RecordingMailer.java
package example.legacy.registration;

import java.util.ArrayList;
import java.util.List;

final class RecordingMailer implements LegacyMailer {
    record SentTo(String learnerId, String courseId) {}
    private final List<SentTo> sent = new ArrayList<>();

    @Override
    public void sendRegistrationConfirmation(
            String learnerId, String courseId) {
        sent.add(new SentTo(learnerId, courseId));
    }

    List<SentTo> sentMessages() {
        return List.copyOf(sent);
    }
}
```

These fakes only simulate the behavior needed for service tests. They do not prove that real SQL, transactions, unique constraints, or mail providers work properly; those parts require separate integration/contract tests.

## 6. Writing Characterization Tests for Current Behavior

The tests below call the legacy service's public method and assert results along with side effects. They do not inspect private methods or class structure.

```java
// test/registration/LegacyRegistrationCharacterizationTest.java
package example.legacy.registration;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class LegacyRegistrationCharacterizationTest {
    private static final Instant NOW =
            Instant.parse("2026-12-10T09:00:00Z");

    private InMemoryCourseRepository courses;
    private InMemoryEnrollmentRepository enrollments;
    private RecordingMailer mailer;
    private LegacyRegistrationService service;

    @BeforeEach
    void setUp() {
        courses = new InMemoryCourseRepository();
        enrollments = new InMemoryEnrollmentRepository();
        mailer = new RecordingMailer();
        service = new LegacyRegistrationService(
                courses,
                enrollments,
                mailer,
                Clock.fixed(NOW, ZoneOffset.UTC));
    }

    @Test
    void successfulRegistrationPersistsAndSendsConfirmation() {
        courses.add(new LegacyCourse("course-42", true, true));

        String result = service.register("learner-7", "course-42");

        assertEquals("REGISTERED", result);
        var saved = enrollments.find("learner-7", "course-42").orElseThrow();
        assertEquals(LocalDate.of(2026, 12, 10), saved.registeredOn());
        assertEquals(1, enrollments.size());
        assertEquals(
                java.util.List.of(
                        new RecordingMailer.SentTo("learner-7", "course-42")),
                mailer.sentMessages());
    }

    @Test
    void missingCourseReturnsCurrentErrorWithoutSideEffects() {
        String result = service.register("learner-7", "missing");

        assertEquals("COURSE_NOT_FOUND", result);
        assertEquals(0, enrollments.size());
        assertTrue(mailer.sentMessages().isEmpty());
    }

    @Test
    void closedCourseIsRejectedBeforeEnrollment() {
        courses.add(new LegacyCourse("course-42", false, true));

        String result = service.register("learner-7", "course-42");

        assertEquals("COURSE_CLOSED", result);
        assertEquals(0, enrollments.size());
        assertTrue(mailer.sentMessages().isEmpty());
    }

    @Test
    void duplicateRegistrationDoesNotCreateAnotherRowOrEmail() {
        courses.add(new LegacyCourse("course-42", true, true));
        enrollments.save(new LegacyEnrollment(
                "learner-7", "course-42", LocalDate.of(2026, 12, 1)));

        String result = service.register("learner-7", "course-42");

        assertEquals("ALREADY_REGISTERED", result);
        assertEquals(1, enrollments.size());
        assertTrue(mailer.sentMessages().isEmpty());
    }

    @Test
    void missingPrerequisiteReturnsCurrentErrorWithoutSideEffects() {
        courses.add(new LegacyCourse("course-42", true, false));

        String result = service.register("learner-7", "course-42");

        assertEquals("PREREQUISITE_REQUIRED", result);
        assertEquals(0, enrollments.size());
        assertTrue(mailer.sentMessages().isEmpty());
    }
}
```

These tests capture the current precedence order: course exists, course open, duplicate check, then prerequisite check. If the legacy service had a different order and callers observed a different error code when multiple conditions failed simultaneously, write a test for that case. Do not reorder checks to what you think makes sense before recording existing behavior.

## 7. Covering Observable Behavior, Not Chasing Coverage

A characterization suite should prioritize branches that impact callers and data:

| Category | Example Input | What to Capture |
| --- | --- | --- |
| Success | Course open, not registered, prerequisites met | Result code, enrollment, date, email |
| Not found | Non-existent course ID | Error code, no data written |
| Status | Closed course | Error code and side effects |
| Duplicate | Enrollment already exists | Whether another row/email is created |
| Precondition | Missing prerequisites | Error code and post-call data |
| Time boundary | Registering right at open/close time | Timestamp and timezone |
| Unusual data | Empty ID, null status, legacy data | Current exception/response |
| Integration failure | Mail timeout, database error | Transaction and returned error |

Code coverage only shows which lines/branches executed, not whether tests assert what callers care about. A test that calls a service and only asserts `result != null` can achieve coverage without protecting the contract.

For APIs, add tests across the HTTP boundary to record status codes, response schemas, headers, and error formats if that is within refactoring scope. For complex repositories, use database tests to observe real queries, constraints, and transactions.

## 8. Golden Master and Snapshots: Use Selectively

When outputs are large or hard to assert field-by-field (reports, complex JSON, spreadsheets), you can save a snapshot/golden master for comparison:

```java
String actual = reportExporter.export(reportInput);

assertEquals(
        Files.readString(Path.of("src/test/resources/report-approved.json")),
        actual);
```

Snapshots are useful only when inputs are deterministic and diffs are reviewed. Before comparing, normalize non-business parts such as JSON key ordering, whitespace, generated timestamps, or random IDs. Never strip out meaningful differences just to make tests pass.

When a snapshot changes, review the diff and answer:

1. Is this an internal structural change that does not affect the contract?
2. Is this a requested and approved behavior change?
3. Or is this a regression caused by refactoring?

Never bulk-update snapshots automatically. Approving a snapshot must be a reviewed decision, not a cleanup action for failing tests.

## 9. Controlling Nondeterminism in Legacy Systems

Sources of nondeterminism frequently make characterization tests flaky:

- Current time and machine timezone.
- UUIDs/random numbers.
- Return ordering from queries without `ORDER BY`.
- Shared data across tests or unreset databases.
- Network, retries, queues, and background job schedules.

Prefer injecting `Clock`, ID generators, or data sources through seams when possible. If production code cannot be edited yet, use fixed fixtures, an isolated test database, fake HTTP servers, and order-independent assertions when order is not part of the contract.

Do not stub a dependency in a way that hides the behavior you need to capture. For example, if the goal is to verify repository queries, replacing the repository with a fake will mask SQL errors. Pick a harness suited to the boundary under observation.

## 10. Recording Quirks and Classifying Behavior Before Separating Layers

After running tests against the legacy version, tabulate the results:

| Observed Behavior | Classification | Decision |
| --- | --- | --- |
| `COURSE_CLOSED` error code returned by API | Contract used by callers | Preserve during refactoring |
| Email sent only after enrollment saves successfully | Critical side effect | Preserve and test ordering/transaction |
| Timestamp uses server timezone | Current behavior with unclear intent | Verify requirement; may need controlled migration |
| Allows registration when prerequisite missing due to bug | Defect | Do not freeze as contract; write test for right rule and fix separately |
| Returned list order unstable due to missing sort | Unguaranteed behavior | Do not assert order if callers do not rely on it; define new contract if needed |

Separate into three groups: **behavior to preserve**, **behavior to change intentionally**, and **incidental behavior**. Tests protect the first group; the second requires new specification tests and reviewed changes; the third should not be locked down if no caller depends on it.

## 11. Using Characterization Tests to Separate Boundaries Step by Step

Once the suite describes sufficient behavior to preserve, refactor in small slices:

1. Run tests on legacy code and save green results as the baseline.
2. Create seams for dependencies blocking tests (`Clock`, repository, gateway) if needed.
3. Extract pure rules into domain objects/policies without changing outcomes.
4. Move orchestration into use cases; keep controllers solely translating requests and responses.
5. Define output ports in application for external dependencies.
6. Move implementations to adapters and wire via the composition root.
7. Re-run the same characterization suite after every slice.
8. Add separate specification tests when fixing legacy behaviors identified as defects.
9. Remove temporary tests/harnesses only once the new contract has replacement tests and no callers remain dependent.

For example, after extraction, `LegacyRegistrationService.register` may become `RegisterCourseUseCase.execute`. Original tests should gradually transition into use case tests or API contract tests while keeping the same assertions on outcomes and side effects. There is no need to keep legacy method names or old structure.

### 11.1. Comparing Before and After Behavior

A strong check is running the same inputs/fixtures through both legacy and new implementations in a test environment:

```java
var before = legacyService.register(learnerId, courseId);
var after = newUseCase.execute(command);

assertEquals(mapLegacyResult(before), mapNewResult(after));
assertEquals(legacyRepository.snapshot(), newRepository.snapshot());
assertEquals(legacyMailer.sentMessages(), newMailer.sentMessages());
```

This is differential testing; use it only when both implementations can run independently with equivalent fixtures. Never share mutable database state between the two runs. Result mapping functions must normalize non-contract differences and never mask business discrepancies.

## 12. Anti-Patterns and Practice Checklist

| Anti-Pattern | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Writing tests for desired behavior instead of observing legacy code | Tests do not describe the baseline | Run the harness against the current implementation |
| Locking every bug into a contract | Refactoring preserves defects | Classify defects and write new specification tests |
| Asserting private methods/internal call order | Tests break when structure changes | Assert public outputs, state, and side effects |
| Checking only generic status/results | Misses data mutations or emails | Assert all significant observations |
| Using fakes when SQL needs testing | Masks persistence bugs | Integration tests with a database |
| Snapshots containing timestamps/random data | Flaky tests | Fix sources or normalize within proper bounds |
| Updating snapshots just to turn CI green | Legitimizes regressions | Review diffs and approve intentionally |
| Refactoring too much before re-running tests | Hard to pinpoint breaking changes | Split into small slices and run the suite after each step |

Checklist before separating boundaries:

- [ ] Identified callers and contracts within scope of the change.
- [ ] Tests exist for success, errors, boundaries, and important side effects.
- [ ] Fixtures, clock, IDs, and data are reproducible.
- [ ] Tests observe through public boundaries without locking implementation.
- [ ] Legacy behavior is classified: preserve, intentionally change, or incidental.
- [ ] Integration tests exist for databases/protocols where fakes cannot represent them.
- [ ] The same suite can be re-run after each refactoring step.

## 13. Conclusion

Characterization tests capture the true behavior of a legacy system before changing its structure. They protect observable contracts—outcomes, data, errors, and side effects—while exposing implicit rules so the team can decide which behaviors to preserve and which to fix.

Create deterministic fixtures, choose the right test harness for the boundary under observation, assert external outcomes, and refactor in small slices. Do not turn every bug or incidental detail into a contract. When behavior must change, add specification tests for the desired outcome and make intentional changes. In this way, separating domain, use cases, ports, and adapters can proceed incrementally while keeping risk controlled.

**Self-assessment question:** Before moving a rule from a legacy service into a new domain object or use case, which test proves how the system currently responds, and which behaviors has the team truly committed to preserving? If you can answer with reproducible fixtures and assertions, you have a reliable baseline for refactoring.
