# Why the Model Is Not Synonymous with a Database Table or Entity

In a task management application, a user sees a **Task** with a title, assignee, due date, and status. When the user clicks the complete button, the application must decide whether that operation is valid, update the status, and reflect the result in the UI.

We can store tasks in a `tasks` table and use a Java object mapped by an ORM to read and write individual rows. However, the concept of **Model** in the Model–View–Controller (MVC) pattern is broader than both the database table and that mapped object. The Model represents the information and state the application cares about, along with the rules and behaviors tied to the business domain. Tables and ORM entities are ways that can be used to store or implement part of the Model.

Distinguishing these three concepts prevents the application from being overly dictated by database structure, while keeping business rules consistent whether data is accessed from a web page, an API, or a background job.

## 1. What Does Model Mean in MVC?

In MVC, the three components take on three groups of responsibilities:

| Component | Focus | Example in Task Management |
|---|---|---|
| **Model** | State, meaningful data in the application domain, and rules governing them | A task has a status and assignee; a cancelled task cannot be completed |
| **View** | Presenting information and providing interactive controls | Detail page displaying title, status, and Complete button |
| **Controller** | Receiving requests, coordinating processing, and choosing the response | Receives `POST /tasks/42/complete`, invokes the use case, and returns a redirect or JSON |

The Model answers questions such as:

- What concepts is the application managing, and what are their states?
- What actions can an object perform?
- What conditions must always hold true for data to be meaningful and valid?
- When an action occurs, how does business state change?

Therefore, the Model is not just a bag of properties. Depending on the design, it may include domain objects, value objects, groups of objects with a consistency boundary (aggregates), business rules, and domain services that coordinate multiple objects. In a small application, these parts may be simple with few classes; in a large application, they are typically organized more explicitly.

This term carries nuances across frameworks. In this lesson, **Model** refers to the state and business meaning of the application. An object named `Model` provided by a framework to pass attributes to a template is a presentation data container (view model), not necessarily the Domain Model.

```mermaid
flowchart LR
    U[User] --> V[View]
    V -->|Request| C[Controller]
    C --> A[Use Case / Application Service]
    A --> M[Business Model]
    M <--> P[Persistence Layer]
    A --> C
    C --> V
    V --> U
```

The diagram shows a common way of organizing a layered web application. Application Service and the persistence layer are common implementation layers; they are not two mandatory additions to the definition of MVC. In a simple application, the Controller may call the Model or Repository directly. Regardless of how it is organized, the Model remains the part that expresses the application's state and rules.

## 2. A Database Table Is a Storage Structure

A database table is designed to store and query data according to a specific database management system. It has a table name, columns, data types, primary keys, foreign keys, indexes, and storage-level constraints.

For example, the `tasks` table might have this structure:

| Column | Illustrative Data Type | Storage Meaning |
|---|---|---|
| `id` | `BIGINT` | Record identifier key |
| `title` | `VARCHAR(200)` | Stored title |
| `status` | `VARCHAR(30)` | Status code |
| `assignee_id` | `BIGINT` | Foreign reference to assignee |
| `due_at` | `TIMESTAMP` | Due date |
| `completed_at` | `TIMESTAMP NULL` | Completion timestamp, if any |

The table tells us how data is organized and stored. The table itself does not fully describe the meaning of a `complete` action, such as which statuses are allowed to transition to completed, who has permission to perform it, or which timestamp needs to be recorded. Those rules belong to the application's business logic.

A single business concept can be stored across multiple tables. For example, status change history can be stored in `task_status_history`; assignee details reside in the `users` table; task labels can reside in `task_labels` and the join table `task_label_assignments`. When loading a Task, the application can combine data from these tables into a Model that is meaningful to the business.

The reverse is also true: a table may contain columns serving storage, auditing, or query optimization purposes that business users do not regard as standalone attributes of the Task concept. For instance, `created_at`, `updated_at`, `version`, or a soft-delete flag may be necessary for storage infrastructure without being domain behavior.

```mermaid
flowchart TB
    subgraph Domain[Business Concept]
        T[Task Model]
        T --> A[Information and state]
        T --> B[State transition rules]
        T --> C[Assignee and labels]
    end
    subgraph Storage[Storage Structure]
        X[(tasks)]
        Y[(users)]
        Z[(task_status_history)]
        W[(task_label_assignments)]
    end
    T -. data mapping .-> X
    C -. reference .-> Y
    T -. history .-> Z
    C -. association .-> W
```

The mapping path between the Model and the database can change over time. An application may split a large table into several tables, rename columns, add indexes, or migrate to another storage engine while the business concept of Task remains unchanged.

## 3. An ORM Entity Is a Data-Mapping Object

ORM (Object–Relational Mapping) helps a program work with relational data through objects. An ORM entity typically maps a record or part of a relational structure, holding an identifier, attributes, and relationships managed by the ORM.

For example, with JPA, a class can be mapped to the `tasks` table:

```java
@Entity
@Table(name = "tasks")
public class TaskEntity {
    @Id
    private Long id;

    private String title;

    // Stored status code; an adapter is responsible for converting to the domain type.
    private String status;

    @Column(name = "assignee_id")
    private Long assigneeId;

    private Instant dueAt;
    private Instant completedAt;

    @Version
    private long version;

    // Getters, setters, and constructor omitted.
}
```

The `TaskEntity` class reflects how data is stored and may contain ORM-specific details such as `@Table`, `@Column`, `@Version`, fetch associations, or constructors required by the framework. It helps convert between database rows and in-memory objects.

However, an ORM entity does not automatically guarantee all business rules of a Task. If the class only has getters and setters, any code with access can change `status` arbitrarily. In that case, state transition rules risk being duplicated across multiple Controllers or Services.

The distinction to keep in mind is:

- **Table** describes the storage structure in the database.
- **ORM entity** describes the mapped object used by the ORM to read and write data.
- **Business Model** describes the concepts, state, and rules the application must protect.

These three concepts may be implemented in the same class in a simple application, yet they still answer different design questions.

## 4. Example: Task Model Protecting Business Rules

Suppose the application's workflow allows a task to transition from `IN_PROGRESS` to `COMPLETED`, but forbids completing a task that has already been cancelled. This rule must apply whether the request comes from an HTML page, an API, or an automated job.

A domain Model can express the rule directly in the state-changing behavior:

```java
public enum TaskStatus {
    OPEN,
    IN_PROGRESS,
    COMPLETED,
    CANCELLED
}

public final class Task {
    private final TaskId id;
    private String title;
    private TaskStatus status;
    private Instant completedAt;

    public Task(TaskId id, String title, TaskStatus status) {
        this.id = Objects.requireNonNull(id);
        this.title = Objects.requireNonNull(title);
        this.status = Objects.requireNonNull(status);
    }

    public void complete(Instant now) {
        if (status == TaskStatus.CANCELLED) {
            throw new InvalidTaskTransitionException(
                    "Cannot complete a cancelled task.");
        }

        if (status != TaskStatus.IN_PROGRESS) {
            throw new InvalidTaskTransitionException(
                    "Task must be in progress.");
        }

        status = TaskStatus.COMPLETED;
        completedAt = Objects.requireNonNull(now);
    }

    public TaskId id() { return id; }
    public String title() { return title; }
    public TaskStatus status() { return status; }
    public Instant completedAt() { return completedAt; }
}
```

This snippet focuses on business meaning: a Task can only be completed when it is in progress. `Task` does not need to know whether the request came from HTTP, which page is being displayed, or which table stores the data. The `TaskId` class can be a value object to avoid confusing task identifiers with other kinds of IDs.

This is a condensed example; a real application would need to add how objects are initialized or reconstituted from persisted data, rules for editing titles, assigning, cancelling tasks, and related invariants. Passing `now` makes it possible to test behavior without directly depending on the system clock.

An Application Service can coordinate loading, authorization checks, and saving the Model:

```java
@Transactional
public void completeTask(TaskId taskId, UserId actorId) {
    Task task = taskRepository.findById(taskId)
            .orElseThrow(() -> new TaskNotFoundException(taskId));

    permissionPolicy.requireCanUpdate(actorId, task);
    task.complete(clock.instant());
    taskRepository.save(task);
}
```

In this example:

- The Repository provides the Model from the persistence layer and accepts the Model to save it back.
- The permission policy determines whether the user has permission to execute the use case.
- The `Task` Model protects the state transition rules.
- The Application Service coordinates the steps within a transaction.

Permission checks and domain rules are related but not identical. A user with permission to update a task still cannot perform a state transition forbidden by business rules. Conversely, a domain-valid state transition does not mean every user is allowed to perform it.

## 5. When to Separate the Business Model from the ORM Entity?

There is no rule requiring every project to create two separate classes for every concept. The decision depends on business complexity, the number of interfaces, storage approach, and expected rate of change.

### Sharing a Single Class Can Be Appropriate

For simple CRUD features where data is mostly created, read, updated, and deleted, a JPA entity can simultaneously play the role of the Model. This reduces the number of classes and mapping code. It works well when:

- Business rules are few and easy to express directly in the entity.
- The storage structure closely matches the application's conceptual structure.
- There are not many different data representations across interfaces.
- The boundary between editable fields and internal fields is clearly controlled.

Even when sharing a class, Controllers should not arbitrarily modify every attribute. Provide meaningful behaviors and validate input data at the application boundary.

### Separating Helps When Business Logic Is Complex

When a business concept spans multiple tables, has many invariants, or needs to serve multiple interfaces, separating the domain Model from the persistence class often reduces coupling. For example:

```java
// Business object, carrying no JPA annotations.
public final class Task {
    // State, behavior, and rules of the Task.
}

// Object dedicated to ORM and storage structure.
@Entity
@Table(name = "tasks")
public class TaskJpaEntity {
    // ID, columns, version, and JPA mappings.
}
```

A mapper converts between the two forms:

```java
public final class TaskMapper {
    public Task toDomain(TaskJpaEntity row) {
        return Task.reconstitute(
                new TaskId(row.getId()),
                row.getTitle(),
                TaskStatus.valueOf(row.getStatus()),
                row.getCompletedAt());
    }

    public TaskJpaEntity toEntity(Task task) {
        TaskJpaEntity row = new TaskJpaEntity();
        row.setId(task.id().value());
        row.setTitle(task.title());
        row.setStatus(task.status().name());
        row.setCompletedAt(task.completedAt());
        return row;
    }
}
```

The `reconstitute`, getter, and setter methods in the example are illustrative APIs to be defined according to the actual design. The mapper makes clear that the business object and the storage object can have different structures.

Separation is useful when:

- One Model is built from multiple tables or multiple data sources.
- Business rules need to be tested independently of the ORM and database.
- Table schemas change frequently due to storage or performance requirements.
- The same business logic is invoked from web, API, message consumers, or background jobs.
- ORM entities carry many technical details that should not leak into business logic.

Separating classes also has a cost: mappers are needed, more code is written, and two-way conversion must be maintained. Separate only when the benefits of clearer boundaries and adaptability outweigh that cost.

## 6. Distinguishing Data Types Within a Request

A common mistake is using one object for every step: receiving the request, processing business logic, saving to the database, and returning results to the View. Each step has a different purpose and data ownership.

| Data Type | Role | Example |
|---|---|---|
| Request DTO / Form object | Describes the data the client is allowed to submit | `CompleteTaskRequest` or a form with a notes field |
| Domain Model | Represents business concepts and rules | `Task`, `TaskId`, `TaskStatus` |
| Persistence entity | Represents data the way the ORM stores it | `TaskJpaEntity` mapped to `tasks` table |
| ViewModel / Response DTO | Provides data suitable for the UI or API | `TaskDetailView` with title, status label, and assignee name |

Illustrative data flow:

```mermaid
flowchart LR
    A[Form / JSON request] --> B[Request DTO]
    B --> C[Controller]
    C --> D[Application Service]
    D --> E[Domain Model]
    E <--> F[Repository adapter]
    F <--> G[Persistence entity]
    G <--> H[(Database)]
    D --> I[ViewModel / Response DTO]
    I --> J[View / API response]
```

Not every application needs all of these classes. The diagram emphasizes different contracts rather than mandating a separate class for every arrow. In small applications, some types can be shared if responsibilities and modification rights remain clear.

### Example of the Risk When Binding Requests Directly to an Entity

Suppose an entity has `title`, `status`, `ownerId`, and `isAdmin` fields. If the Controller accepts the entity directly from the request, a client can submit extra fields that the form does not display. This is a mass assignment risk: data that should not be changed can still be bound onto the object.

Instead, accept a DTO containing only permitted fields:

```java
public record UpdateTaskRequest(
        @NotBlank @Size(max = 200) String title) {
}
```

The Controller validates the DTO and calls the use case. The Service identifies the current user and action permissions; the Model enforces domain rules. The server does not rely on whether the UI hid a field to decide update permissions.

## 7. The Model Across Different Types of Applications

The Model is not limited to a single UI style or storage technology.

**Server-side HTML rendering applications:** The Controller fetches Model data, prepares a ViewModel, and asks a template to render HTML. The Model does not need to know whether the template engine is Thymeleaf, JSP, or another tool.

**REST API backends:** The Controller receives JSON, invokes the use case, and returns a Response DTO. The same business Model can be used even though the JSON response has a different structure from an HTML page.

**Background jobs:** A message consumer or scheduled job can invoke the Application Service to process tasks. Rules in the Model still apply without creating an HTTP request or View.

This demonstrates that the Model expresses the meaning and rules of the application. It is not another name for a UI page, an HTTP request, or a table schema.

## 8. Common Misconceptions

| Misconception | Consequence | Appropriate Mindset |
|---|---|---|
| Every table must have exactly one Model | Business structure is forced to mirror storage structure | One Model can span multiple tables; one table may just be a storage detail |
| An ORM entity is always the entire Model | Business rules depend on how the ORM maps data | An entity can participate in the Model, but verify whether it truly protects behavior and invariants |
| The Model is just getters and setters | Rules scatter into Controllers or Services | Place behavior and invariants near the domain object owning the state |
| The Model must contain everything in the application | The Model bloats, mixing HTTP, UI, storage, and business logic | Separate Model, Controller, View, and coordination/infrastructure layers |
| Domain model and persistence entity must always be separated | Increases mapping code and unnecessary complexity | Choose the level of separation matching complexity and rate of change |
| Spring `Model` is the Domain Model | Confuses the template data carrier with the domain model | `org.springframework.ui.Model` is an attribute container passed from Controller to View |

In particular, in Spring MVC, a handler's `org.springframework.ui.Model` parameter is merely an attribute container for the View to use. For example:

```java
@GetMapping("/{id}")
public String detail(@PathVariable long id,
                     org.springframework.ui.Model viewModel) {
    TaskDetail task = taskService.getDetail(new TaskId(id));
    viewModel.addAttribute("task", task);
    return "tasks/detail";
}
```

Here, the `viewModel` variable is data passed to the template. The `Task` object retrieved from business logic is the actual Domain Model. Having the same name does not mean they share the same responsibility.

## 9. Testing the Model Without Database Dependencies

When business rules live in the Model, they can be tested directly with unit tests. There is no need to start a web server, construct HTTP requests, or connect to a database just to verify a state transition.

Example with JUnit:

```java
class TaskTest {
    @Test
    void completesTaskThatIsInProgress() {
        Task task = new Task(
                new TaskId(42L), "Write documentation", TaskStatus.IN_PROGRESS);
        Instant now = Instant.parse("2026-01-10T09:00:00Z");

        task.complete(now);

        assertEquals(TaskStatus.COMPLETED, task.status());
        assertEquals(now, task.completedAt());
    }

    @Test
    void rejectsCompletionOfCancelledTask() {
        Task task = new Task(
                new TaskId(42L), "Write documentation", TaskStatus.CANCELLED);

        assertThrows(InvalidTaskTransitionException.class,
                () -> task.complete(Instant.now()));
    }
}
```

Besides unit tests for the Model, there should be integration tests for mappers and Repositories to verify that data is read, mapped, and saved correctly. Controller tests verify that requests are translated into use case calls and appropriate responses. Each kind of test focuses on a specific boundary.

## 10. Questions to Check Whether a Class Is Properly Playing the Model Role

When reading or designing a class, ask yourself:

1. Which business concept or state is this class describing?
2. Does it enforce any rules that must always hold true?
3. Does it depend directly on HTTP, templates, sessions, or UI framework details?
4. Does it depend on table names, SQL statements, or ORM annotations solely for storage reasons?
5. If a table schema changes or an API interface is added, must the business rules in this class change too?
6. Can the class's core behavior be tested without booting the entire application?

If a single class receives requests, checks permissions, runs SQL, mutates state, formats HTML, and returns responses, it is carrying too many responsibilities. Look for appropriate boundaries to move communication to the Controller, presentation to the View, and storage to a Repository or adapter.

The Model in MVC is how an application represents business state and meaning. A database table is a storage structure; an ORM entity is a data-mapping object. They can be combined in a single class when business logic is simple, or separated when clearer boundaries are needed. What matters is that the application's rules have a reliable place where they are enforced, independent of how users submit requests and how the system stores data.
