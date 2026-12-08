# Model Represents Data, State, and Business Behavior

In MVC, the Model represents the data and the business rules that govern that data. The Model tells the application which concepts exist, what state they are in, and which actions are permitted. For example, in a task management application, the Model might represent a task, its completion state, deadline, assignee, and rules such as not being able to complete a task that has already been cancelled.

The Model is the part that helps the application maintain business consistency. The View can display data, and the Controller can receive requests, but the rules that determine valid state must be placed where they can be enforced regardless of whether an operation comes from a web interface, an API, a background job, or another processing flow.

## What Does Model Mean in MVC?

The Model is not merely a structure holding a few data fields. It represents a part of the problem domain that the application solves. A Model may include:

- **Data:** the information the application needs to remember, such as task ID, title, deadline, and owner.
- **State:** the current condition of an object or process, such as newly created, in progress, completed, or cancelled.
- **Business behavior:** valid operations on the data, such as changing the deadline, assigning a task, or marking it completed.
- **Rules and invariants:** conditions that must always hold true, such as the title cannot be blank or a cancelled task cannot transition to completed.
- **Business coordination capability:** the services and contracts needed to execute a workflow involving multiple objects or data sources.

The Model therefore answers three basic questions: what is the application managing, what are its valid states, and what actions can change that state.

### Distinguishing the Model from Stored Data

The Model is not synonymous with a database table, a data row, or an ORM-mapped class. A database describes how data is stored; the Model describes the meaning and rules of data in the business domain. A `tasks` table may have a `status` column, but looking at that column alone does not tell you which state transitions are valid or which conditions must be satisfied before completing a task.

An entity class can be both ORM-mapped and contain domain behavior, yet the two concepts remain distinct. Small applications sometimes use the same class for both roles. When business or storage requirements grow more complex, the domain object can be separated from the persistence structure to reduce dependency on database technology.

### Distinguishing the MVC Model from `Model` in Spring MVC

In Spring MVC, a Controller method often accepts a parameter of type `org.springframework.ui.Model` to pass attributes into the View, for example `model.addAttribute("tasks", tasks)`. This object is primarily a data container used during response rendering. It does not represent the entire business Model of the MVC architecture.

When reading documentation or source code, you need to rely on context to understand whether the word "Model" refers to the business domain part or the framework's object for passing data to the View.

## Core Responsibilities of the Model

### Representing Business Concepts and State

The Model describes important concepts of the system using meaningful objects, values, and relationships. In a task management application, these concepts might be `Task`, `User`, `Project`, `Deadline`, and `TaskStatus`.

State should be represented by a clearly defined data type. For example, using the `TaskStatus` enum restricts the set of values instead of scattering arbitrary strings such as `"done"`, `"finished"`, or `"complete"` across multiple places.

```java
public enum TaskStatus {
    OPEN,
    IN_PROGRESS,
    COMPLETED,
    CANCELLED
}
```

An explicit state type makes code easier to read, reduces typos, and allows state transitions to be controlled in one place.

### Enforcing Invariants

An invariant is a condition that must remain true throughout the lifecycle of an object or a group of objects. The Model must enforce invariants even when data arrives from another Controller, another API, or a background job.

For example, a task must not have a blank title; a cancelled task cannot be completed; an end date must not be earlier than a start date. If these conditions are only validated in an HTML form, another client can still send an invalid request.

### Executing Business Behavior

A Model should not consist solely of getters and setters for every field. When an action has rules, it should be expressed as a method named after its business meaning, such as `complete()`, `cancel()`, or `assignTo(userId)`. The method can check the current state before updating.

```java
public final class Task {
    private final long id;
    private final String title;
    private TaskStatus status;

    public Task(long id, String title) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("Title must not be blank");
        }
        this.id = id;
        this.title = title.trim();
        this.status = TaskStatus.OPEN;
    }

    public void start() {
        if (status != TaskStatus.OPEN) {
            throw new IllegalStateException(
                    "Only an open task can be started");
        }
        status = TaskStatus.IN_PROGRESS;
    }

    public void complete() {
        if (status != TaskStatus.IN_PROGRESS) {
            throw new IllegalStateException(
                    "Only an in-progress task can be completed");
        }
        status = TaskStatus.COMPLETED;
    }

    public void cancel() {
        if (status == TaskStatus.COMPLETED) {
            throw new IllegalStateException(
                    "Cannot cancel a completed task");
        }
        status = TaskStatus.CANCELLED;
    }

    public long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public TaskStatus getStatus() {
        return status;
    }
}
```

In this example, calling code cannot arbitrarily set any status via a setter. It asks the object to perform a clearly named behavior. `Task` checks its status before changing it to protect its own rules.

### Coordinating Business Logic Through Services

Not every rule belongs to a single entity. A workflow may involve multiple objects, check user permissions, fetch data from a repository, or call an external service. In such cases, a business service can coordinate the steps while the entity still enforces rules tied directly to its own state.

For example, assigning a task may require checking that the assignee is still active, the requester has permission to manage the project, and the task belongs to the corresponding project. Checks involving multiple objects fit a business service; the rule "a cancelled task cannot be assigned" can still be enforced inside `Task`.

## Components That Commonly Collaborate with the Model

In a large application, the Model may be implemented by several collaborating types of components. The exact division depends on the scale and complexity of the business domain.

| Component | Role | Example |
|---|---|---|
| Entity | An object with an identity and lifecycle | `Task`, `Project` |
| Value Object | A value defined by its content, typically immutable | `EmailAddress`, `Money`, `DateRange` |
| Domain Service | Business rules that do not naturally belong to a specific entity | Evaluating task assignment eligibility |
| Repository | Provides a way to retrieve and store domain objects | `TaskRepository` |
| Domain Event | Records that a business-significant event has occurred | `TaskCompleted` |

Not every MVC application needs all of these components. A small application may only need a few Model classes and a repository. Adding classes should stem from the need to keep rules clear, testable, and easy to change.

### Entity and Value Object

An Entity has a stable identity. Two `Task` objects with the same title can still be two different tasks because they have different identifiers. An Entity typically has state that changes over time.

A Value Object is defined by its values. Two `EmailAddress` values with the same address can be considered equivalent. A Value Object is typically immutable to prevent an unintended change from altering the meaning of data that has already been validated.

```java
public record EmailAddress(String value) {
    public EmailAddress {
        if (value == null || !value.matches("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$")) {
            throw new IllegalArgumentException("Invalid email address");
        }
    }
}
```

This is an illustrative example of a simple Value Object; real-world email validation expressions should be adjusted to product rules and do not replace address verification through an email delivery workflow.

### Repository and Persistence Details

A Repository provides a contract for the Model or business services to find and save objects without knowing SQL query details, table names, or ORM libraries. The repository interface typically resides on the business side; the concrete implementation belongs to the persistence or infrastructure layer. For example:

```java
import java.util.Optional;

public interface TaskRepository {
    Optional<Task> findById(long id);
    void save(Task task);
}
```

The repository implementation may use JDBC, JPA, or another storage source. Controllers should not write queries themselves to enforce business rules; Views should not access repositories directly either.

## Relationship Between the Model, Controller, and View

The Model, Controller, and View collaborate in a flow without taking over each other's responsibilities:

- The Controller receives the request, converts input data into an appropriate command, and invokes a service or the Model.
- The Model checks rules, reads or updates state, and provides the business result.
- The Controller interprets the result into a response, selects a View, or formats the returned data.
- The View presents the data and state to the user.

```mermaid
flowchart LR
    V[View] -->|Request and input data| C[Controller]
    C -->|Business command| M[Model]
    M -->|Business result| C
    C -->|Presentation data and response| V
    M <--> R[(Repository / storage source)]
```

The Model does not need to know which form, URL, or template the request came from. This allows the same business logic to be used by multiple Controllers or multiple communication channels. Similarly, the View does not need to know whether the object is stored with JDBC or JPA; it only needs presentation data matching the contract provided by the Controller.

### The Model Should Not Depend on the UI

If an entity contains template names, HTML markup, or HTTP request-specific details, the Model has become coupled to a particular presentation mechanism. That makes the same business logic difficult to reuse in an API, a mobile application, or a background job.

Instead of returning HTML from the Model, return a business-meaningful result. The Controller can convert that result into View attributes, JSON, or another response depending on the communication channel.

### The Model Should Not Accept Uncontrolled Input Data

Do not bind the entire request directly into an entity and allow every field to be modified. A request may include attributes the user is not allowed to edit, such as `ownerId`, `role`, `approved`, or `status`. Use a form object or command containing only permitted fields, then let the business service determine trusted values from the authenticated context.

## Processing Flow of a Business Action

Suppose a user wants to complete a task. The Controller receives the request and invokes a service. The service looks up the task via the repository, instructs the entity to execute `complete()`, and saves the change. If the current state does not allow completion, the Model rejects the action and the Controller translates the error result into an appropriate response.

```mermaid
sequenceDiagram
    actor User as User
    participant Controller
    participant Service as TaskService
    participant Repository as TaskRepository
    participant Task as Task Model
    User->>Controller: POST /tasks/42/complete
    Controller->>Service: completeTask(42)
    Service->>Repository: findById(42)
    Repository-->>Service: Task
    Service->>Task: complete()
    alt Valid state transition
        Task-->>Service: State updated
        Service->>Repository: save(Task)
        Repository-->>Service: Saved
        Service-->>Controller: Success
    else State rule violation
        Task-->>Service: Business error raised
        Service-->>Controller: Failure result
    end
    Controller-->>User: Redirect or appropriate error
```

In a real application, the read, check, and save operations usually need to be inside an appropriate transaction boundary to avoid partial updates. If multiple concurrent requests modify the same object, consider optimistic locking, pessimistic locking, or an appropriate synchronization mechanism to protect state.

## Error Handling and State Protection

The Model should distinguish errors caused by invalid data from errors caused by actions not allowed in the current state. For example:

- A blank title is invalid data when creating a task.
- Completing a cancelled task is an action violating state rules.
- Not finding a task is a lookup result with no matching object.
- A user lacking permission to complete a task is an authorization error, usually determined by the security layer or business service based on a trusted identity.

The Controller is responsible for mapping these results to HTTP statuses or messages for the View. Stack traces, SQL statements, or internal system details should not be sent to the user. At the same time, errors should be clear enough to log and investigate on the server side.

For critical operations, consider atomicity: either all business changes are persisted, or no partial changes are left behind. Transactions are typically managed at the application service layer. The Model protects object rules, while transactions protect the consistency of a group of storage operations.

## Testing the Model

Because the Model contains business rules, many cases can be tested without starting a web server, rendering HTML, or sending HTTP requests.

For `Task`, test cases can include:

| Case | Expected Result |
|---|---|
| Create a task with a valid title | Task has status `OPEN` |
| Create a task with a blank title | Rejected with a data validation error |
| Start an open task | Transitions to `IN_PROGRESS` |
| Complete an in-progress task | Transitions to `COMPLETED` |
| Complete an open task | Rejected by state rules |
| Cancel a completed task | Rejected by state rules |

A unit test for completion behavior can be written as follows:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class TaskTest {
    @Test
    void completesTaskThatIsInProgress() {
        Task task = new Task(42L, "Write documentation");
        task.start();

        task.complete();

        assertEquals(TaskStatus.COMPLETED, task.getStatus());
    }

    @Test
    void cannotCompleteTaskThatIsStillOpen() {
        Task task = new Task(42L, "Write documentation");

        assertThrows(IllegalStateException.class, task::complete);
    }
}
```

Business service tests can use fake or mock repositories to verify object lookup, behavior coordination, and saving results. Separate integration tests verify ORM mapping, transactions, and real queries. Do not rely solely on Controller tests to catch every domain rule error.

## Signs of a Poorly Designed Model

Some common warning signs include:

- **The Model has only getters and setters:** all rules are scattered across Controllers or other services. Move behavior directly tied to state back into the domain object.
- **The Model depends on HTTP or the UI:** entities know about URLs, sessions, templates, or HTML markup. Keep those details at the communication and presentation boundaries.
- **The Model depends too deeply on the ORM:** business rules only work when a persistence context or specific query is present. Consider separating persistence contracts from domain objects if this hinders testing.
- **The Controller mutates state arbitrarily:** the Controller calls multiple setters to construct a complex state without checking transitions. Provide clearly named behaviors so the Model enforces its rules.
- **One Model class contains everything:** a single class manages accounts, billing, notifications, and network access. Split it according to meaningful business concepts and responsibilities.
- **Using the entity as the form for every operation:** requests can overwrite sensitive fields. Restrict input data using a form object or command.

A complex domain model is not needed for every application. If data and rules are simple, a lean Model class may suffice. When state has many transitions, rules span multiple objects, or storage requirements change, split components based on the actual problem.

## Self-Review Questions

When reviewing the Model of a feature, ask yourself:

1. Which business concepts are being represented?
2. Which states are valid, and which transitions are allowed?
3. Which invariants must always be protected?
4. Which behaviors belong on the entity, and which require a coordinating service?
5. Are storage details leaking into business rules?
6. Does the Model depend on HTTP, Controllers, or templates?
7. Can core rules be tested without spinning up the UI?

A good Model makes business state and behavior easy to understand, keeps critical rules where they can be enforced, and provides a stable contract for the Controller to coordinate and the View to present results.
