# Validating Business Rules in the Model or Service

In an MVC application, the Controller receives requests and validates data at the web boundary, yet conditions that determine whether an action is valid according to business rules must be protected inside the Model or business services. If rules are placed only in the Controller or form, another API, background job, or new processing flow may accidentally bypass them.

For example, a form can verify that the user entered a task title and a properly formatted due date. However, whether a task can be completed depends on its current status; whether an employee can be assigned to a project may depend on skills, role, and project state. These decisions are business rules. They must be enforced at a point every caller goes through.

## Distinguishing Input Validation from Business Rule Checking

These two checks often happen close together but answer different questions:

| Check Type | Question | Example | Typical Appropriate Location |
|---|---|---|---|
| Input conversion and validation | Does the request match the expected format and contract? | `dueDate` is parseable, title is non-blank, page number is positive | Controller, binder, request DTO / form object |
| Business rules | Is the action valid given the current state and policy? | Can the task be completed? Does the user have sufficient quota? | Entity, value object, domain service, or coordinating application service |
| Authorization | Is the authenticated principal permitted to perform this action on this resource? | Is the user allowed to edit another team's task? | Security layer and server-side business policies |

A value may convert to an integer and still be invalid for business logic. For instance, `quantity=0` is a type-valid number that may violate a rule requiring quantity above 0. Similarly, a request with all fields present and properly formatted may still be rejected because the task is locked.

Browser-side validation must never be used to protect rules. The browser only assists UX; clients can send requests directly. The Controller may check early to give clear feedback, but critical rules must be enforced in the Model or a service shared across all channels.

## Placing Rules in the Model When They Belong to the Object Itself

The Model—especially entities and value objects—is well suited to protecting invariants and behaviors belonging to a domain concept. An invariant is a condition that must always hold true throughout the object's lifetime. When an action mutates state, the object checks conditions itself before updating.

For example, a task has states `OPEN`, `IN_PROGRESS`, `COMPLETED`, and `CANCELLED`. Only a task in progress can be completed; a cancelled task cannot be restarted.

```java
public enum TaskStatus {
    OPEN,
    IN_PROGRESS,
    COMPLETED,
    CANCELLED
}
```

```java
public final class Task {
    private final TaskId id;
    private String title;
    private TaskStatus status;

    public Task(TaskId id, String title) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("Title must not be blank");
        }
        this.id = id;
        this.title = title.trim();
        this.status = TaskStatus.OPEN;
    }

    public void start() {
        if (status != TaskStatus.OPEN) {
            throw new TaskRuleViolation("Only open tasks can be started");
        }
        status = TaskStatus.IN_PROGRESS;
    }

    public void complete() {
        if (status != TaskStatus.IN_PROGRESS) {
            throw new TaskRuleViolation(
                    "Only tasks in progress can be completed");
        }
        status = TaskStatus.COMPLETED;
    }

    public void cancel() {
        if (status == TaskStatus.COMPLETED) {
            throw new TaskRuleViolation("Cannot cancel a completed task");
        }
        status = TaskStatus.CANCELLED;
    }

    public void rename(String newTitle) {
        if (status == TaskStatus.CANCELLED) {
            throw new TaskRuleViolation("Cannot rename a cancelled task");
        }
        if (newTitle == null || newTitle.isBlank()) {
            throw new TaskRuleViolation("Title must not be blank");
        }
        title = newTitle.trim();
    }

    public TaskId id() { return id; }
    public String title() { return title; }
    public TaskStatus status() { return status; }
}
```

The methods `start()`, `complete()`, `cancel()`, and `rename()` express behavior in business language. Calling code asks the object to perform an action rather than setting state directly via setters. Thus, rules stay in one place whether the action originates from web MVC, an API, a message consumer, or a background job.

### Protecting Invariants in Constructors and Factories

Conditions that must hold as soon as an object is created should be checked in constructors or factories. For instance, `EmailAddress` should not exist with an invalid format; `Money` should not hold an invalid currency or a negative amount if the domain forbids it.

```java
public record PositiveQuantity(int value) {
    public PositiveQuantity {
        if (value <= 0) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }
    }
}
```

Value objects make invalid states harder to represent. Once created, other components can rely on that type's contract without repeating basic checks everywhere.

### Do Not Turn an Entity into a Dumping Ground for All Rules

An entity should hold rules tied to its own state and behavior. If a decision requires coordinating multiple objects or policies, cramming everything into one entity creates excessive dependencies and makes testing difficult. In such cases, a domain service or application service fits better.

## Using a Domain Service When Rules Span Multiple Objects

A domain service represents a business rule that does not naturally belong to a single entity or value object. It typically accepts domain objects or facts, evaluates policy, and produces a meaningful business outcome.

For example, task assignment rules may depend on:

- whether the project is active;
- whether the assignee is still a project member;
- whether the person has the required skill;
- whether the count of open tasks exceeds their limit;
- whether the task requires special permissions or certifications.

No single entity owns this entire decision. A policy / domain service can express the rule:

```java
public final class TaskAssignmentPolicy {
    public void ensureCanAssign(
            Project project,
            User assignee,
            Task task,
            int currentOpenTaskCount) {

        if (!project.isActive()) {
            throw new TaskRuleViolation("Cannot assign tasks to a closed project");
        }
        if (!project.hasMember(assignee.id())) {
            throw new TaskRuleViolation("Assignee does not belong to the project");
        }
        if (!assignee.hasSkill(task.requiredSkill())) {
            throw new TaskRuleViolation("Assignee lacks the required skill");
        }
        if (currentOpenTaskCount >= assignee.openTaskLimit()) {
            throw new TaskRuleViolation("Assignee has reached the task limit");
        }
    }
}
```

This policy accepts already-loaded facts and evaluates them. It does not read HTTP requests, access sessions, or know which View is displayed. Consequently, the rule can be invoked across multiple use cases.

### Should a Domain Service Access Repositories?

A domain service should focus on domain rules and is usually easiest to test when it receives required facts as parameters. The application service can load the project, user, task, and task count via repositories and pass them into the policy.

Some architectures allow domain services to depend on repositories or domain abstractions when that expresses the domain naturally. However, if the service depends directly on ORM, HTTP, or infrastructure details, business boundaries become hard to preserve. Distinguish domain contracts from persistence implementations and place queries so dependencies still point inward.

## Application Service Coordinates Checks and State Changes

An application service orchestrates a complete use case. It typically executes these steps:

1. Receive a typed command and the actor's identity.
2. Load required data via repositories.
3. Verify permissions or context-dependent policies.
4. Invoke domain services or entity behaviors.
5. Persist changes within an appropriate transaction.
6. Return a result so the Controller can build a response.

For instance, the task assignment use case can coordinate repositories and policy:

```java
@Service
public class AssignTaskService {
    private final TaskRepository taskRepository;
    private final ProjectRepository projectRepository;
    private final UserRepository userRepository;
    private final TaskAssignmentPolicy assignmentPolicy;

    public AssignTaskService(
            TaskRepository taskRepository,
            ProjectRepository projectRepository,
            UserRepository userRepository,
            TaskAssignmentPolicy assignmentPolicy) {
        this.taskRepository = taskRepository;
        this.projectRepository = projectRepository;
        this.userRepository = userRepository;
        this.assignmentPolicy = assignmentPolicy;
    }

    @Transactional
    public void assign(AssignTaskCommand command, UserId actorId) {
        Task task = taskRepository.findById(command.taskId())
                .orElseThrow(TaskNotFoundException::new);
        Project project = projectRepository.findById(task.projectId())
                .orElseThrow(ProjectNotFoundException::new);
        User assignee = userRepository.findById(command.assigneeId())
                .orElseThrow(UserNotFoundException::new);

        project.ensureManager(actorId);
        int openCount = taskRepository.countOpenByAssignee(assignee.id());
        assignmentPolicy.ensureCanAssign(project, assignee, task, openCount);

        task.assignTo(assignee.id());
        taskRepository.save(task);
    }
}
```

This snippet illustrates separation of responsibilities: the application service loads data and orchestrates the use case; `Project` verifies manager permission; the policy evaluates assignment conditions; the `Task` entity updates the assignee; the repository saves the result. In a real system, clearly define which rules belong to `Project` authorization, which belong to policy, and how limits are protected under concurrent operations.

### Distinguishing Application Service and Domain Service

| Criterion | Application Service | Domain Service |
|---|---|---|
| Purpose | Orchestrates a use case | Expresses business rules |
| Typical collaborators | Commands, repositories, transactions, ports | Entities, value objects, and domain facts |
| Aware of HTTP/View? | Should not be | No |
| Example | `AssignTaskService` | `TaskAssignmentPolicy` |
| Primary testing focus | Correct orchestration order and use case outcome | Accurate rule decisions for given input facts |

Not every rule needs a separate service. If behavior clearly belongs to an entity, keep it in the entity. Use a domain service only when it makes the rule clearer and no single object naturally owns that behavior.

## Returning Business Outcomes to Controller and View

The Controller should not rewrite business rules after receiving results. It needs to translate results into responses appropriate for the web protocol.

For example, a Controller calling the task-completion use case:

```java
@PostMapping("/{id}/complete")
public String complete(
        @PathVariable long id,
        Principal principal,
        RedirectAttributes redirectAttributes) {
    try {
        completeTaskService.complete(
                new TaskId(id), userIdFrom(principal));
        redirectAttributes.addFlashAttribute(
                "message", "Task has been completed");
        return "redirect:/tasks/" + id;
    } catch (TaskRuleViolation ex) {
        redirectAttributes.addFlashAttribute("error", ex.getMessage());
        return "redirect:/tasks/" + id;
    }
}
```

This example demonstrates mapping a business error to a message. In larger applications, centralize exception mapping with `@ControllerAdvice` or a unified result mechanism instead of repeating `try/catch` in every handler. For APIs, the same business error can be converted into a stable error code and appropriate HTTP status, such as `409` when resource state conflicts with the action.

User-facing messages should explain what they can do next without exposing internal details. Server-side logs can retain the technical information needed for investigation.

## Rules Depending on Current Data and Concurrency Issues

Some rules cannot be decided solely from data in the request. For example, "no overlapping bookings" requires checking saved bookings. "Users must not exceed their task quota" requires counting current state. The application service can load data and the domain service can evaluate the condition.

However, check-then-write can suffer from race conditions. Two concurrent requests may both read that a person has one slot remaining, both pass the policy, and both save a new task. The final state violates the quota even though each request ran the check.

For rules that must hold under concurrency, protect the decision at state-update time using appropriate mechanisms:

- transactions with a suitable isolation level;
- optimistic locking with a version column and retry on conflict;
- pessimistic locking when operations on a resource must be serialized;
- database constraints or atomic update statements;
- dedicated reservation/locking for resources that must be held.

Not every rule requires locks. Choose mechanisms based on contention levels, consistency requirements, and recoverability. A domain service can evaluate policy, but correctness across concurrent requests also relies on transactions and storage-level protection.

## Do Not Confuse Business Rules with Authorization Checks

Authorization and business rules may cooperate within a use case, yet they must be clearly distinguished:

- **Authentication:** determines who sent the request.
- **Authorization:** determines whether that principal has permission to access the endpoint or resource.
- **Business rule:** determines whether the action is valid according to domain state and policies.

For example, a logged-in user may have permission to open the tasks page without having permission to assign tasks. A team lead authorized to assign tasks still cannot assign a task to someone who is not a project member. Manager permissions may be checked in the security layer or policy; project membership is a business rule.

Do not trust `userId`, `role`, `isAdmin`, or `ownerId` sent by the client. Obtain identity from the authenticated context, load resources from trusted sources, and verify permissions server-side. Hiding buttons in the View is only a UX aid, never a substitute for endpoint and service checks.

## Testing Rules at the Right Boundary

When rules are placed in the right layer, they can be tested independently without booting the entire MVC application.

### Testing Entities and Value Objects

Verify invariants and state transitions:

- blank title is rejected on creation;
- task in progress can be completed;
- open task cannot be completed if rules require starting first;
- cancelled task cannot be renamed;
- value object rejects values outside its valid domain.

```java
class TaskTest {
    @Test
    void completesTaskInProgress() {
        Task task = new Task(new TaskId(42L), "Write documentation");
        task.start();

        task.complete();

        assertEquals(TaskStatus.COMPLETED, task.status());
    }

    @Test
    void rejectsCompletionWhenTaskIsOpen() {
        Task task = new Task(new TaskId(42L), "Write documentation");

        assertThrows(TaskRuleViolation.class, task::complete);
    }
}
```

This test assumes `TaskRuleViolation`, `TaskId`, and JUnit imports are defined. It calls the Model directly without needing a Controller, HTTP, or a database.

### Testing Domain Services

For the assignment policy, supply objects or facts representing each scenario:

| Facts | Expected Result |
|---|---|
| Active project, user is a member, has skill, and under task limit | Allow assignment |
| Project is closed | Reject |
| Assignee is not a project member | Reject |
| Missing required skill | Reject |
| Task limit reached | Reject |

Policy tests should focus on decisions based on facts. There is no need to mock HTTP requests or templates since they are unrelated to the rules.

### Testing Application Services

Verify that the service loads the right objects, checks permissions, calls policy, invokes Model behavior, and saves on success. When policy rejects, verify the repository does not persist changes. When a resource is missing, verify the use case returns an appropriate error.

### Integration and Concurrency Testing

Some rules depend on queries and transactions, so they require testing against a real repository/database or equivalent test environment. For quotas or bookings, issue two competing requests and verify the system cannot commit both when doing so violates the rule. Policy unit tests alone cannot prove locking or constraints work properly.

## Rule-Placement Anti-Patterns

- **Checking only in the Controller:** other endpoints or background jobs can bypass rules. Move invariants to the Model or shared business services.
- **Checking only in the View or JavaScript:** clients can bypass the UI. Always re-check on the server.
- **Putting all rules in one giant service:** the service becomes hard to understand and test. Separate entity behaviors, cross-object policies, and use-case orchestration.
- **Entities with only getters/setters:** anywhere can mutate state arbitrarily. Use domain-named behavior methods and limit public setters.
- **Domain services knowing about HTTP or ORM:** rules become coupled to frameworks. Pass domain types and required facts through clean contracts.
- **Duplicating the same rule across multiple endpoints:** copies easily drift out of sync. Use Model/policy as the single source of decision; Controller validation only supports early feedback.
- **Check-then-write without concurrency protection:** two concurrent requests can both pass stale checks. Use transactions, versioning, or proper constraints.
- **Using exceptions for all input errors:** ordinary parsing and validation errors should be represented via binding/validation mechanisms; business exceptions should express domain-invalid actions.

## How to Decide Where a Rule Belongs

When encountering a new condition, ask in order:

1. Does the condition depend only on one object's data or its own state? If yes, place behavior and invariants inside the entity or value object.
2. Does the condition coordinate multiple domain concepts without naturally belonging to one entity? Consider a domain service or policy.
3. Does the condition require loading data, coordinating repositories, managing transactions, or calling external systems? Place the use-case sequence in an application service.
4. Does the condition only describe whether the request has valid types, formats, and bounds? Place it in the request DTO, binder, or validation at the Controller boundary.
5. Does the condition depend on identity and access permissions? Check it in the security layer and server-side policies.
6. Could concurrent requests alter the condition between check and write? Add transaction protection or atomic updates.

In MVC, the Controller receives requests and coordinates, while the Model or business services must protect key domain decisions. Entities guard their own invariants; domain services express policies spanning multiple objects; application services orchestrate use cases and transactions. This division ensures all interaction channels obey the same rules and keeps business logic testable independently of the web UI.
