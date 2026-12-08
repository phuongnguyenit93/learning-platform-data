# Testing Model Business Rules

In MVC, the Model represents the state and behavior of the business domain. The Model may reject an operation, transition state, or protect an invariant based on current data. These decisions must be tested directly to ensure the application always obeys its rules, regardless of whether an action originates from an HTML form, a REST API, a background job, or a message consumer.

For instance, a task can only be completed when it is in progress; a shipped order cannot be cancelled; order quantities must be greater than zero; and an assignee must be a member of the project. These are rules of the Model or business policy, not details of the Controller or View. Model testing should focus on behavior observable through the public contract: what inputs are accepted, what state is produced, and what conditions cause an operation to be rejected.

Model rule tests are typically fast unit tests independent of Spring MVC, HTTP, and the database. Concerns that depend on persistence, transactions, or concurrent requests require integration testing at their respective boundaries. Distinguishing test levels properly helps detect defects right where the rules are enforced.

## Identifying the Model under test

In an MVC context, the word "Model" can refer to different things. This lesson focuses on the **Domain Model**: entities, aggregates, value objects, domain services, and policies that hold business rules.

Do not confuse the Domain Model with `org.springframework.ui.Model` in Spring MVC. Spring's `Model` object is a data container passed to the View during a single request; it is not an object that protects domain state and invariants.

Domain objects commonly requiring tests include:

- **Entity:** has an identity and state that changes via behavior, such as `Task`, `Order`, or `Account`.
- **Aggregate root:** controls changes inside a consistency boundary, such as `Order` managing its line items.
- **Value object:** represents a value governed by its own rules, such as `Money`, `EmailAddress`, or `PositiveQuantity`.
- **Domain service or policy:** expresses a business decision that does not naturally belong to a single entity, such as an assignment policy or eligibility calculation.
- **Domain event:** records a business event that occurred, such as `TaskCompleted` or `OrderPaid`.

Testing should start from behaviors and rules, not from a checklist of getters, setters, or individual private methods. A valuable test must prove a meaningful business condition.

## Distinguishing Model unit tests from MVC-layer tests

| Test level | What to verify | Common tools or approaches |
|---|---|---|
| Model unit test | Invariants, state transitions, calculations, and business decisions | JUnit, AssertJ, plain in-memory data |
| Domain Service/Policy unit test | Policy outcomes across domain facts | JUnit, parameterized tests, table-driven test cases |
| Application Service unit test | Orchestration order, repository/port calls, and use case outcome | Fakes or mocks for boundary ports |
| Controller test | Binding, request validation, routing, responses, and error mapping | Spring MockMvc, security test support |
| Repository integration test | Mappings, queries, transactions, and constraints | Test database or Testcontainers |
| Integration/concurrency test | Consistency when multiple components or requests run concurrently | Real transactions, multiple threads/transactions, and an appropriate database |

A unit test for `Task.complete()` does not need to initialize an `ApplicationContext`, `DispatcherServlet`, `MockMvc`, or a database. If a test only aims to verify the rule "a cancelled task cannot be completed", instantiate `Task` in memory, call the behavior, and assert the outcome.

Conversely, a Model unit test cannot prove that JPA optimistic locking works properly or that a database constraint actually prevents two concurrent transactions from inserting duplicates. Those guarantees belong to integration testing.

## Designing the Model for testable rules

A testable Model typically exhibits the following traits:

- State changes only through methods carrying business meaning.
- Constructors or factories enforce preconditions upon creation.
- Controllers cannot call arbitrary setters to bypass rules.
- No dependency on HTTP requests, sessions, templates, or `SecurityContextHolder`.
- No hidden calls to the system clock, network, or database inside a pure behavior.
- Relies on abstractions or receives facts via parameters when external information is needed.
- Returns meaningful business outcomes or errors for callers to handle.

For example, instead of exposing `setStatus(TaskStatus status)`, the Model exposes `start()`, `complete()`, and `cancel()`. Each method validates the current state before mutating it. Tests can invoke the exact action requested by users and assert the resulting state.

## Example: testing a task lifecycle

Suppose a task management application defines the states `OPEN`, `IN_PROGRESS`, `COMPLETED`, and `CANCELLED`. The rules are defined as follows:

- A newly created task starts in the `OPEN` state.
- Only an `OPEN` task can be started.
- Only an `IN_PROGRESS` task can be completed.
- An `OPEN` or `IN_PROGRESS` task can be cancelled.
- A completed or cancelled task cannot be cancelled again.
- A cancelled task cannot be renamed.
- The title upon creation or renaming must be non-blank and must not exceed 120 characters.

This is the business contract for the example. If your application's domain has different rules, adapt the tests to the agreed rules rather than mechanically copying the example states.

### Model with public behavior

```java
public enum TaskStatus {
    OPEN,
    IN_PROGRESS,
    COMPLETED,
    CANCELLED
}
```

```java
public record TaskId(long value) {
    public TaskId {
        if (value <= 0) {
            throw new IllegalArgumentException("TaskId must be greater than 0");
        }
    }
}
```

```java
public final class TaskRuleViolation extends RuntimeException {
    public TaskRuleViolation(String message) {
        super(message);
    }
}
```

```java
public final class Task {
    private static final int MAX_TITLE_LENGTH = 120;

    private final TaskId id;
    private String title;
    private TaskStatus status;

    private Task(TaskId id, String title) {
        this.id = Objects.requireNonNull(id);
        this.title = normalizeTitle(title);
        this.status = TaskStatus.OPEN;
    }

    public static Task create(TaskId id, String title) {
        return new Task(id, title);
    }

    public void start() {
        if (status != TaskStatus.OPEN) {
            throw new TaskRuleViolation(
                    "Only an open task can be started");
        }
        status = TaskStatus.IN_PROGRESS;
    }

    public void complete() {
        if (status != TaskStatus.IN_PROGRESS) {
            throw new TaskRuleViolation(
                    "Only an in-progress task can be completed");
        }
        status = TaskStatus.COMPLETED;
    }

    public void cancel() {
        if (status == TaskStatus.COMPLETED || status == TaskStatus.CANCELLED) {
            throw new TaskRuleViolation(
                    "Cannot cancel a finished task");
        }
        status = TaskStatus.CANCELLED;
    }

    public void rename(String newTitle) {
        if (status == TaskStatus.CANCELLED) {
            throw new TaskRuleViolation(
                    "Cannot rename a cancelled task");
        }
        title = normalizeTitle(newTitle);
    }

    private static String normalizeTitle(String value) {
        if (value == null || value.isBlank()) {
            throw new TaskRuleViolation("Title cannot be blank");
        }
        String normalized = value.trim();
        if (normalized.length() > MAX_TITLE_LENGTH) {
            throw new TaskRuleViolation("Title exceeds 120 characters");
        }
        return normalized;
    }

    public TaskId id() { return id; }
    public String title() { return title; }
    public TaskStatus status() { return status; }
}
```

The example assumes `java.util.Objects` is imported. The Model holds state in fields and mutates it only through domain-named behaviors. The `create()` factory enforces invariants at initialization; `rename()` reuses the same title normalization rule. There is no public setter allowing callers to arbitrarily set `COMPLETED` or `CANCELLED`.

## Testing factories and creation invariants

The first tests should verify that the object is created in a valid state and that inputs are normalized according to contract.

```java
class TaskTest {
    @Test
    void createsOpenTaskAndTrimsTitle() {
        Task task = Task.create(new TaskId(42), "  Write documentation  ");

        assertThat(task.id()).isEqualTo(new TaskId(42));
        assertThat(task.title()).isEqualTo("Write documentation");
        assertThat(task.status()).isEqualTo(TaskStatus.OPEN);
    }

    @ParameterizedTest
    @NullAndEmptySource
    @ValueSource(strings = {"   ", "\t", "\n"})
    void rejectsBlankTitle(String title) {
        assertThatThrownBy(() -> Task.create(new TaskId(42), title))
                .isInstanceOf(TaskRuleViolation.class)
                .hasMessage("Title cannot be blank");
    }

    @Test
    void rejectsTitleLongerThan120Characters() {
        String title = "x".repeat(121);

        assertThatThrownBy(() -> Task.create(new TaskId(42), title))
                .isInstanceOf(TaskRuleViolation.class)
                .hasMessage("Title exceeds 120 characters");
    }

    @Test
    void acceptsTitleAtMaximumLength() {
        String title = "x".repeat(120);

        Task task = Task.create(new TaskId(42), title);

        assertThat(task.title()).hasSize(120);
    }
}
```

The examples use JUnit 5 and AssertJ. Common imports include `org.junit.jupiter.api.Test`, `org.junit.jupiter.params.ParameterizedTest`, `org.junit.jupiter.params.provider.NullAndEmptySource`, `ValueSource`, and AssertJ assertions.

Boundary testing should cover:

- `null` values if the contract allows null inputs to reach the Model;
- empty strings and whitespace-only strings;
- length right at the limit;
- length one unit past the limit;
- Unicode characters if length limits are meaningful to users.

Note that `String.length()` in Java counts UTF-16 code units, not visible grapheme clusters. If business requirements limit visible characters, choose an appropriate Unicode counting strategy and write tests for accented characters or emojis. Avoid leaving "character" ambiguously defined in the contract.

## Testing state transitions

For Models with a state machine, both valid and rejected transitions must be tested. Testing only the happy path is insufficient; most state bugs arise when an object is in an unexpected state.

### Testing valid transitions

```java
@Test
void startsOpenTask() {
    Task task = newOpenTask();

    task.start();

    assertThat(task.status()).isEqualTo(TaskStatus.IN_PROGRESS);
}

@Test
void completesTaskInProgress() {
    Task task = newOpenTask();
    task.start();

    task.complete();

    assertThat(task.status()).isEqualTo(TaskStatus.COMPLETED);
}

@Test
void cancelsOpenTask() {
    Task task = newOpenTask();

    task.cancel();

    assertThat(task.status()).isEqualTo(TaskStatus.CANCELLED);
}

@Test
void cancelsTaskInProgress() {
    Task task = newInProgressTask();

    task.cancel();

    assertThat(task.status()).isEqualTo(TaskStatus.CANCELLED);
}
```

Test helpers can build initial states through public behaviors:

```java
private Task newOpenTask() {
    return Task.create(new TaskId(42), "Write documentation");
}

private Task newInProgressTask() {
    Task task = newOpenTask();
    task.start();
    return task;
}

private Task newCompletedTask() {
    Task task = newInProgressTask();
    task.complete();
    return task;
}

private Task newCancelledTask() {
    Task task = newOpenTask();
    task.cancel();
    return task;
}

private Task taskIn(TaskStatus status) {
    Task task = newOpenTask();
    switch (status) {
        case OPEN -> { }
        case IN_PROGRESS -> task.start();
        case COMPLETED -> {
            task.start();
            task.complete();
        }
        case CANCELLED -> task.cancel();
    }
    return task;
}
```

Do not use reflection to overwrite the `status` field to stage test states. Doing so bypasses the Model's own API and can construct states the real system could never produce. Use factories, fixture builders, or valid behaviors to prepare state.

### Testing invalid transitions

```java
@Test
void cannotCompleteOpenTask() {
    Task task = newOpenTask();

    assertThatThrownBy(task::complete)
            .isInstanceOf(TaskRuleViolation.class)
            .hasMessage("Only an in-progress task can be completed");

    assertThat(task.status()).isEqualTo(TaskStatus.OPEN);
}

@Test
void cannotStartCompletedTask() {
    Task task = newCompletedTask();

    assertThatThrownBy(task::start)
            .isInstanceOf(TaskRuleViolation.class);

    assertThat(task.status()).isEqualTo(TaskStatus.COMPLETED);
}

@Test
void cannotCancelCompletedTask() {
    Task task = newCompletedTask();

    assertThatThrownBy(task::cancel)
            .isInstanceOf(TaskRuleViolation.class);

    assertThat(task.status()).isEqualTo(TaskStatus.COMPLETED);
}

@Test
void cannotRenameCancelledTask() {
    Task task = newCancelledTask();

    assertThatThrownBy(() -> task.rename("New title"))
            .isInstanceOf(TaskRuleViolation.class);

    assertThat(task.title()).isEqualTo("Write documentation");
    assertThat(task.status()).isEqualTo(TaskStatus.CANCELLED);
}
```

When an action is rejected, verify that critical state remains unchanged. A test that only checks for an exception may miss a bug where the method mutated a field before throwing. Perform guard checks before mutating state, and verify post-rejection state in tests.

## Using a state transition table to avoid missing branches

For a state machine, construct a matrix of current states versus actions. The matrix makes clear which combinations need testing.

| Current state | `start()` | `complete()` | `cancel()` | `rename()` |
|---|---|---|---|---|
| `OPEN` | Succeeds → `IN_PROGRESS` | Rejected | Succeeds → `CANCELLED` | Succeeds |
| `IN_PROGRESS` | Rejected | Succeeds → `COMPLETED` | Succeeds → `CANCELLED` | Succeeds |
| `COMPLETED` | Rejected | Rejected | Rejected | Succeeds per example rule |
| `CANCELLED` | Rejected | Rejected | Rejected | Rejected |

This matrix is part of the business specification. When adding a new state such as `BLOCKED` or `ARCHIVED`, update the matrix and corresponding tests. If an action is undefined for a given state, explicitly decide whether it should be rejected, treated as a no-op (idempotent), or return the prior completed result.

Parameterized tests can verify multiple rejected states concisely:

```java
@ParameterizedTest
@EnumSource(value = TaskStatus.class,
        names = {"OPEN", "COMPLETED", "CANCELLED"})
void completeIsRejectedOutsideInProgress(TaskStatus initialStatus) {
    Task task = taskIn(initialStatus);

    assertThatThrownBy(task::complete)
            .isInstanceOf(TaskRuleViolation.class);
    assertThat(task.status()).isEqualTo(initialStatus);
}
```

`taskIn(initialStatus)` should construct each state through public behaviors. For example, `OPEN` needs no extra calls, `IN_PROGRESS` calls `start()`, `COMPLETED` calls `start()` then `complete()`, and `CANCELLED` calls `cancel()`. Do not add setters solely for tests.

## Testing Value Objects

Value objects can usually be verified with a small set of unit tests because they require neither a repository nor entity lifecycle management. Verify:

- validity constraints upon creation;
- value normalization if specified by the contract;
- value-based equality and hash code;
- operations preserving invariants;
- boundary cases and null values.

Example `PositiveQuantity`:

```java
public record PositiveQuantity(int value) {
    public PositiveQuantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be greater than 0");
        }
    }
}
```

```java
class PositiveQuantityTest {
    @Test
    void acceptsPositiveQuantity() {
        assertThat(new PositiveQuantity(1).value()).isEqualTo(1);
    }

    @ParameterizedTest
    @ValueSource(ints = {0, -1, -100})
    void rejectsZeroAndNegativeValues(int value) {
        assertThatThrownBy(() -> new PositiveQuantity(value))
                .isInstanceOf(IllegalArgumentException.class);
    }
}
```

For `Money`, tests should verify that different currencies cannot be added directly if the domain forbids it, along with rounding rules, decimal precision, and behavior with negative amounts. Use `BigDecimal` instead of `double` when representing monetary values requiring decimal accuracy. Tests should cover values right at boundaries, such as zero, negative values, and excess decimal places.

For `EmailAddress`, do not attempt to validate every RFC edge case with a custom regex and treat it as a complete specification. Define the product's accepted policy, test realistic cases, and use email verification when proving ownership is required.

## Testing Domain Services and Policies

A rule may depend on multiple objects without naturally belonging to a single entity. In such cases, a domain service or policy can accept pre-loaded domain facts and return a decision.

Example task assignment policy:

```java
public record AssignmentFacts(
        boolean projectActive,
        boolean assigneeIsMember,
        boolean hasRequiredSkill,
        int currentOpenTasks,
        int openTaskLimit) {
}
```

```java
public final class TaskAssignmentPolicy {
    public void ensureAllowed(AssignmentFacts facts) {
        if (!facts.projectActive()) {
            throw new TaskRuleViolation("Project is closed");
        }
        if (!facts.assigneeIsMember()) {
            throw new TaskRuleViolation("Assignee is not a project member");
        }
        if (!facts.hasRequiredSkill()) {
            throw new TaskRuleViolation("Missing required skill");
        }
        if (facts.currentOpenTasks() >= facts.openTaskLimit()) {
            throw new TaskRuleViolation("Open task limit reached");
        }
    }
}
```

This policy is pure with respect to its input facts, so tests do not need mocked databases or external service calls:

```java
class TaskAssignmentPolicyTest {
    private final TaskAssignmentPolicy policy = new TaskAssignmentPolicy();

    @Test
    void allowsAssignmentWhenAllConditionsAreSatisfied() {
        AssignmentFacts facts = new AssignmentFacts(
                true, true, true, 2, 5);

        assertThatCode(() -> policy.ensureAllowed(facts))
                .doesNotThrowAnyException();
    }

    @Test
    void rejectsAssignmentToInactiveProject() {
        AssignmentFacts facts = new AssignmentFacts(
                false, true, true, 2, 5);

        assertThatThrownBy(() -> policy.ensureAllowed(facts))
                .isInstanceOf(TaskRuleViolation.class)
                .hasMessage("Project is closed");
    }

    @Test
    void rejectsAssigneeWhoIsNotProjectMember() {
        AssignmentFacts facts = new AssignmentFacts(
                true, false, true, 2, 5);

        assertThatThrownBy(() -> policy.ensureAllowed(facts))
                .isInstanceOf(TaskRuleViolation.class);
    }

    @Test
    void rejectsAssigneeAtOpenTaskLimit() {
        AssignmentFacts facts = new AssignmentFacts(
                true, true, true, 5, 5);

        assertThatThrownBy(() -> policy.ensureAllowed(facts))
                .isInstanceOf(TaskRuleViolation.class);
    }
}
```

Beyond individual cases, test the limit boundaries: `currentOpenTasks = limit - 1` is accepted; equal to `limit` is rejected; greater than `limit` is also rejected. If negative counts or invalid limits can occur, specify where they are guarded and add tests.

The application service is responsible for loading `Project`, `User`, and `Task` from repositories, building `AssignmentFacts`, invoking the policy, and updating the Model. Policy tests do not prove that queries load the right data; application service tests or integration tests must verify that coordination.

## Testing time-dependent rules

If a rule involves deadlines, expiration dates, or lock windows, avoid calling `LocalDate.now()` or `Instant.now()` directly across the Model. Reading the system clock makes tests sensitive to when they run and prone to failing near date/time boundaries.

Pass time into the behavior or inject a `Clock` at the appropriate boundary. For example:

```java
public boolean isOverdue(Clock clock) {
    return dueDate != null
            && LocalDate.now(clock).isAfter(dueDate)
            && status != TaskStatus.COMPLETED;
}
```

```java
@Test
void taskBecomesOverdueAfterDueDate() {
    Clock clock = Clock.fixed(
            Instant.parse("2026-05-11T00:00:00Z"),
            ZoneOffset.UTC);
    Task task = taskWithDueDate(LocalDate.of(2026, 5, 10));

    assertThat(task.isOverdue(clock)).isTrue();
}
```

Tests should cover right on the due date, before the due date, and after the due date, specifying the business time zone clearly. If deadlines are evaluated against a local calendar date, use the designated `ZoneId` rather than defaulting to UTC or the server's local time zone.

## Testing calculations and combined rules

Some Models perform calculations with multiple conditions: discounted prices, taxes, fees, caps, or quantity allocations. For these rules, tests must make inputs, units, rounding modes, and order of application explicit.

For example, with pricing:

- specify the currency;
- specify whether a discount is percentage-based or a fixed amount;
- specify the order in which discounts, taxes, and fees apply;
- define decimal scale and rounding mode;
- handle totals that are zero, negative, or exceed limits.

Write tests using business examples that can be verified independently by hand calculation or decision tables. For multi-condition combinations, tabular tests help uncover interaction bugs that isolated tests might miss.

| Condition | Example value | What to verify |
|---|---|---|
| No discount | 100.00 | Total equals base price plus tax/fees per rules |
| Maximum discount | Discount equals cap | Does not exceed allowed discount |
| Discount over cap | Discount exceeds limit | Capped or rejected according to policy |
| Zero total | Free order | Does not produce a negative payment amount |
| Different currencies | VND and USD | Not added directly without a conversion rule |

Do not assert only a single final numeric result. When appropriate, assert the breakdown—such as subtotal, discount, tax, and total—to pinpoint which rule failed.

## Testing Aggregate invariants

An aggregate root protects consistency within a business boundary. For example, `Order` may manage its list of `OrderLine` items, total amount, and status. External code should not be able to add line items directly to a collection and forget to update the total or validate quantities.

Aggregate tests should verify:

- only the aggregate root exposes state-mutating behavior;
- every behavior preserves invariants across the root and child objects;
- failed operations leave no partial state behind;
- aggregate calculations are recomputed or maintained accurately;
- terminal states prevent unauthorized modifications.

For example, if `Order.addLine(product, quantity)` must check that the order is still in draft state and the quantity is positive, tests must verify both the line items and the order total after adding. When adding fails, tests verify that both the list and the total remain unchanged.

Avoid writing one test for every getter on `OrderLine`. Focus on the aggregate contract exposed to external clients.

## Testing business errors and rejections

A Model can represent rejection using domain exceptions, result types, or structured error objects. The choice depends on language and architecture, but tests must verify both the error type and the post-rejection state.

If using exceptions:

- assert the exact domain exception type;
- assert error codes or stable messages if they are part of the contract;
- verify no unintended state mutations occurred;
- avoid asserting stack traces or implementation details outside the contract.

If using a result type such as `Result<Success, DomainError>`, test both the success branch and each error variant. Do not merely check that the result is `false` if callers need the reason to respond or branch further.

Do not use domain exceptions to replace simple syntax validation at the web boundary. For instance, an unparseable date string is typically caught during binding/DTO validation, whereas a syntactically valid date that violates domain rules can be rejected by the Model or policy.

## Testing domain events

If a Model behavior emits a domain event, tests can verify that the event is recorded when the action succeeds and not emitted when the action is rejected.

For example, when `Task.complete()` succeeds, the aggregate can record `TaskCompleted(taskId, completedAt)`. Tests should verify:

- event type;
- aggregate identifier;
- essential business payload;
- timestamp or actor if required by the event contract;
- the event is not emitted twice if the behavior is non-repeatable.

Do not test how events are published over Kafka or a message broker inside Model unit tests. Unit tests only verify that the domain event is produced; adapters or application services are responsible for publishing and should be tested at a different level.

## Avoiding external dependencies in Model unit tests

A Model unit test should be fast and deterministic. Avoid the following dependencies:

- databases or ORMs;
- HTTP clients, email providers, or message brokers;
- real system time;
- uncontrolled random numbers;
- unnecessary filesystem or temporary directory access;
- Spring `ApplicationContext` if the rules do not require the framework.

If a Model needs an external value such as time, an exchange rate, or a configuration-loaded policy, pass those facts in as parameters or via an abstraction. Tests can supply fixed values so results are repeatable.

Do not mock the object under test or mock every method on an entity. Over-mocking tests implementation details instead of behavior. For pure Models, instantiate real objects and invoke real behaviors; fake boundary dependencies only when there is a valid reason.

## Designing test data and fixtures

Test data should be small, clear, and express only the conditions required for the rule. Avoid creating a giant fixture with dozens of unrelated attributes.

You can use private factories inside test classes:

```java
private Task taskNamed(String title) {
    return Task.create(new TaskId(42), title);
}
```

For complex aggregates, a test data builder can help construct valid states. Builders should invoke public APIs or domain factories rather than mutating private fields via reflection. If a builder allows constructing impossible states, it can mask design flaws.

Each test must be independent: free from execution order, mutable static data, or leftover state from preceding tests. Using fixed IDs in unit tests is generally better than random IDs because results are easier to read and reproduce.

## Naming conventions and test structure

Test names should describe the condition and expected outcome. Common patterns include:

- `createsOpenTaskWhenTitleIsValid()`
- `rejectsBlankTitle()`
- `completesTaskInProgress()`
- `rejectsCompletionWhenTaskIsOpen()`
- `keepsStateUnchangedWhenCancellationIsRejected()`

Use the Arrange–Act–Assert structure:

1. **Arrange:** create the Model and set up its initial state.
2. **Act:** invoke the exact behavior under test.
3. **Assert:** verify state, outcome, or error per contract.

Each test should have one clear reason to fail. If a single test verifies multiple unrelated behaviors, split it so failures pinpoint the exact violated rule.

## Covering rules with a test matrix

Before writing tests, list the rules and corresponding scenarios. For example, for `Task`:

| Rule | Valid cases | Rejected cases | State after error |
|---|---|---|---|
| Title on creation | Non-blank, max 120 characters | Null, blank, over limit | No object created |
| Start | `OPEN` | `IN_PROGRESS`, `COMPLETED`, `CANCELLED` | State unchanged |
| Complete | `IN_PROGRESS` | `OPEN`, `COMPLETED`, `CANCELLED` | State unchanged |
| Cancel | `OPEN`, `IN_PROGRESS` | `COMPLETED`, `CANCELLED` | State unchanged |
| Rename | Non-cancelled state and valid title | `CANCELLED`, blank or overly long title | Title and state unchanged |

A matrix helps spot missing cases, though not every combination needs a separate test method if they share the same rule and can use parameterized tests. Prioritize boundary cases, conditional branches, and high-consequence operations.

## When is Property-based Testing useful?

For rules with large input domains or many arithmetic operations, property-based testing can generate numerous values to verify a general invariant rather than just a few hardcoded examples.

Example properties:

- title normalization never produces an empty string from valid input;
- positive quantities after multiplication or addition remain within defined limits;
- the sum of line items equals the total exposed by the aggregate;
- `Money` addition preserves currency and adheres to precision rules.

Libraries such as jqwik integrate with JUnit 5 to generate inputs. Property tests do not replace readable example-based tests; they complement them by discovering unexpected edge cases and combinations. When a failure is found, save the seed or distill it into a specific regression test so the bug does not recur.

## When is Mutation Testing useful?

Code coverage shows which lines or branches ran, but does not prove assertions are strong enough. Mutation testing introduces small changes into the code—such as changing `>=` to `>`, inverting a condition, or removing a check—and verifies whether tests detect the mutation.

For example, if an open-task limit rule is `currentOpenTasks >= openTaskLimit`, tests that only use values below the limit may still pass if someone changes the operator to `>`. Adding a test right at the limit catches that boundary bug.

Mutation testing can be valuable for Models containing critical business rules. However, there is no need to run it across every module or treat mutation score as an exclusive target. Use it to spot weak assertions in high-risk business logic.

## Distinguishing Model unit tests from transaction and concurrency tests

A rule can hold within a single Model instance and still be violated when multiple requests execute concurrently. For example, a policy limiting a user to five open tasks:

1. Request A reads the current count as four.
2. Request B also reads the current count as four.
3. Both pass the policy check because `4 < 5`.
4. Both persist a new task.
5. The result is six tasks, exceeding the limit.

Unit tests of `TaskAssignmentPolicy` still pass because each check runs in isolation. The bug lies at the concurrent read/write boundary. Integration tests with real transactions and appropriate safeguards—such as locks, optimistic versioning, constraints, or atomic updates—are required.

| Question | Is a Model unit test enough? | Additional testing |
|---|---|---|
| Is `complete()` from `OPEN` rejected? | Yes | No database needed |
| Does `Money` round according to rules? | Yes | No database needed |
| Does the repository map status accurately? | No | Repository integration test |
| Does the transaction roll back when saving fails? | No | Integration test with real transaction |
| Can two concurrent requests exceed the limit? | No | Concurrency test with database and real synchronization |
| Does the Controller return 409 when the Model rejects? | No | Controller/HTTP integration test |

## Testing errors and response mapping in MVC

The Model should raise meaningful domain errors; the Controller or exception handler translates them into protocol-level responses.

For example:

- `TaskRuleViolation` caused by a disallowed state can map to a business message or HTTP 409;
- malformed form inputs can be handled by binding/validation and return the page with field errors;
- a missing task can map to 404;
- infrastructure failures must not be presented as business errors.

Do not assert HTTP status codes in Model unit tests. Verify domain errors in unit tests, and verify error mapping in Controller tests or `@ControllerAdvice` tests. This separation keeps the Model decoupled from Spring MVC.

## Misleading testing practices

- **Testing only getters and setters:** yields high coverage without proving any business rule. Test behaviors and post-action state.
- **Staging state with reflection:** constructs states that the real system cannot produce. Use factories or public behaviors.
- **Mocking the entity under test:** tests fake interactions rather than real Model behavior. Instantiate real objects in memory.
- **Checking only that an exception was thrown:** misses bugs where state was partially mutated before failing. Assert state after rejection.
- **Testing only the happy path:** misses illegal state transitions. Use a state matrix and boundary tests.
- **Using real time or unseeded randomness:** produces flaky, hard-to-reproduce tests. Fix the `Clock`, seed, or inputs.
- **Booting the entire Spring context for pure Models:** slows tests down and couples rules unnecessarily to the framework. Write direct unit tests.
- **Asserting on private details:** internal refactors break tests even when behavior is unchanged. Assert via public APIs.
- **Using coverage as the sole proof:** executed lines do not mean outcomes were verified. Review mutation testing and assertion quality.
- **Assuming unit tests prove concurrency:** sequential tests cannot confirm transaction/locking behavior. Add concurrent integration tests.

## Workflow for building a Model test suite

When adding or changing business rules, follow this sequence:

1. **Read the Model contract:** identify the relevant entities, value objects, aggregates, and policies.
2. **List invariants:** conditions that must hold on creation and after each behavior.
3. **Draw a state matrix:** note which actions are allowed or rejected in each state.
4. **Identify boundary inputs:** null, blank, limits, values just below/above thresholds, and condition combinations.
5. **Write success-path behavior tests:** assert public state and outcomes.
6. **Write rejection tests:** assert error types and verify state was not mutated unintentionally.
7. **Test policies/domain services:** cover decision branches and boundary thresholds.
8. **Ensure determinism:** fix time, inputs, and random sources; make no external calls.
9. **Add layer-appropriate tests:** verify repositories, transactions, HTTP, and concurrency at their own boundaries.
10. **Evaluate assertion quality:** verify whether tests would fail if a business condition were inverted or removed.

## Checklist when reviewing business rule tests

- Tests describe a specific business rule with clear names.
- Models are instantiated via valid factories or APIs, without reflection on private fields.
- Both success paths and rejected states/values are tested.
- Boundary values are tested, not only typical values.
- When an action fails, critical state remains unchanged.
- Value objects verify invariants, equality, and necessary operations.
- Domain services/policies are tested across domain facts and decision branches.
- Tests avoid database, HTTP, Spring context, or system clock dependencies when unnecessary.
- Domain errors are tested separately from HTTP responses.
- Transaction, persistence, and concurrency guarantees have corresponding integration tests.
- Assertions verify business outcomes rather than implementation details.

Testing Model business rules ensures that critical behaviors are protected right where state and invariants live. Pure unit tests should verify factories, value objects, state transitions, aggregates, and domain policies with deterministic data. Controllers, repositories, and transactions are tested at their own boundaries. Combining state matrices, boundary inputs, and targeted integration tests catches both rule bugs and coordination bugs without coupling the Model to the web UI.
