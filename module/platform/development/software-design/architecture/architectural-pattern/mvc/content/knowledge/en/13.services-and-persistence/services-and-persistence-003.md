# Controllers Coordinate Use Cases Instead of Direct Persistence Operations

In MVC, the Controller receives requests and coordinates the interaction between the web interface and the business logic. When handling a request such as creating a task, assigning a task, or completing a task, the Controller should invoke a use case in the application layer. The use case coordinates the Model, repositories, and required services to complete the action. The Controller then turns the result into a View, redirect, or HTTP response.

A Controller should not write SQL directly, invoke `EntityManager`, open transactions, or directly manipulate ORM details to perform a feature. Those operations belong to the persistence boundary and application layer. When a Controller depends directly on the database, HTTP code becomes coupled to persistence structures; business rules are easily duplicated across endpoints and become difficult to reuse from APIs, background jobs, or message consumers.

For example, when a user submits a task creation form, the Controller reads and validates the request data, turns it into a `CreateTaskCommand`, and calls `CreateTaskUseCase`. The application service creates the domain object, enforces rules, persists via `TaskRepository` inside a transaction, and returns the identifier. The Controller uses that result to redirect to the details page or return a JSON response.

## Separation of Responsibilities in an MVC Flow

A typical MVC flow can be divided as follows:

| Component | Responsibility | Example |
|---|---|---|
| Controller | Receive request, convert input, invoke use case, choose response | Receive `POST /tasks` and call `createTask.handle(command)` |
| Application service / use case | Orchestrate an application action, coordinate Model and ports, define transaction | Create task and save changes |
| Model / domain service | Protect invariants and make business decisions | Reject completing a cancelled task |
| Repository port | Provide data read/write contract for the application | `TaskRepository.save(task)` |
| Repository adapter | Implement the contract using JPA, JDBC, or another technology | `JpaTaskRepositoryAdapter` |
| View / response mapper | Present the result or convert data into a response | Render `tasks/details` or return JSON |

The Controller coordinates at the delivery boundary; the application service coordinates at the use case level. These two kinds of coordination differ. The Controller knows about HTTP, forms, and View names; the application service knows about application actions, commands, the Model, and required ports. The application service should not know about URLs, HTTP sessions, or HTML templates.

```mermaid
flowchart TD
    A[Browser / API client] -->|HTTP request| B[Router / Dispatcher]
    B --> C[Controller]
    C -->|Command or Query| D[Application Service]
    D --> E[Model / Domain Service]
    D --> F[Repository Port]
    F --> G[Repository Adapter]
    G --> H[(Database)]
    D -->|Use case result| C
    C --> I[View / Response]
    I --> A
```

The diagram shows that the Controller does not need to know whether the adapter uses JPA or JDBC. It only needs the use case contract. The application service uses the repository port for reading and writing; the adapter implements storage details in the infrastructure layer.

## Use Cases Are the Unit of Business Orchestration

A use case describes a goal that a user or system wants to achieve, such as:

- creating a task;
- renaming a task;
- assigning a task to a team member;
- marking a task as completed;
- retrieving the list of tasks a user is permitted to view.

A use case may consist of multiple steps: loading data, checking permissions, evaluating rules, invoking Model behavior, persisting results, and triggering follow-up effects. These steps should be grouped in the application layer so that all input adapters can share the same workflow.

For example, `CreateTaskUseCase` can accept a command instead of directly taking an `HttpServletRequest` or a Spring form object:

```java
public record CreateTaskCommand(
        String title,
        LocalDate dueDate,
        UserId actorId) {
}

public interface CreateTaskUseCase {
    TaskId handle(CreateTaskCommand command);
}
```

The command represents the data the use case needs. It contains no HTTP-only details such as headers, cookies, sessions, or template names. If the same use case is invoked from a REST API, an HTML UI, or a background job, each adapter can translate its own input into the corresponding command.

### Application Service Implementing the Use Case

```java
@Service
public class CreateTaskService implements CreateTaskUseCase {
    private final TaskRepository taskRepository;
    private final TaskIdGenerator idGenerator;

    public CreateTaskService(
            TaskRepository taskRepository,
            TaskIdGenerator idGenerator) {
        this.taskRepository = taskRepository;
        this.idGenerator = idGenerator;
    }

    @Override
    @Transactional
    public TaskId handle(CreateTaskCommand command) {
        Task task = Task.create(
                idGenerator.nextId(),
                command.title(),
                command.dueDate(),
                command.actorId());

        taskRepository.save(task);
        return task.id();
    }
}
```

The application service executes the use case sequence: creating the Model via a factory, then persisting it through the repository. `Task.create(...)` is responsible for enforcing invariants belonging to a task. This example assumes `TaskRepository`, `TaskIdGenerator`, `TaskId`, `UserId`, and `Task` are already defined application/domain types.

`@Transactional` wraps the use case in a transaction in a Spring application. When the method finishes normally, the transaction can commit according to configuration; when an appropriate error occurs, the transaction is rolled back according to Spring's rollback rules. For other frameworks, use the corresponding transaction mechanism. Transactions should not be placed in the Controller because the Controller is not a stable business boundary and a single use case may be invoked from multiple channels.

## Repositories Provide Contracts, Adapters Implement Persistence

The application service needs to read and write data without knowing SQL statements or ORM details. A repository port provides a contract suited to the needs of the use case:

```java
public interface TaskRepository {
    Optional<Task> findById(TaskId id);
    void save(Task task);
}
```

An infrastructure adapter implements this contract:

```java
@Repository
public class JpaTaskRepositoryAdapter implements TaskRepository {
    private final SpringDataTaskRepository jpaRepository;
    private final TaskPersistenceMapper mapper;

    public JpaTaskRepositoryAdapter(
            SpringDataTaskRepository jpaRepository,
            TaskPersistenceMapper mapper) {
        this.jpaRepository = jpaRepository;
        this.mapper = mapper;
    }

    @Override
    public Optional<Task> findById(TaskId id) {
        return jpaRepository.findById(id.value())
                .map(mapper::toDomain);
    }

    @Override
    public void save(Task task) {
        jpaRepository.save(mapper.toEntity(task));
    }
}
```

The adapter converts between the `Task` domain object and the persistence entity. If an application uses the same class for both the domain entity and JPA entity, the mapper might not be needed; what matters is that the Controller does not depend directly on storage details. When technology, tests, or data structures need to change, the repository boundary limits the code affected.

Not every query needs a dedicated repository method per SQL statement. Complex read queries for reporting screens may fit a separate query service or read model. Regardless of organization, the Controller should call application contracts rather than constructing queries itself.

## Controllers Invoke Use Cases and Select Responses

The Controller receives the request, validates data at the web boundary, builds a command, and calls the use case. The Controller then selects how to respond depending on the client type.

### HTML-Rendering Controller Example

```java
@Controller
@RequestMapping("/tasks")
public class TaskController {
    private final CreateTaskUseCase createTask;

    public TaskController(CreateTaskUseCase createTask) {
        this.createTask = createTask;
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("form") CreateTaskForm form,
            BindingResult errors,
            Principal principal,
            RedirectAttributes redirectAttributes) {

        if (errors.hasErrors()) {
            return "tasks/new";
        }

        TaskId id = createTask.handle(new CreateTaskCommand(
                form.getTitle(),
                form.getDueDate(),
                userIdFrom(principal)));

        redirectAttributes.addFlashAttribute(
                "message", "Task created");
        return "redirect:/tasks/" + id.value();
    }
}
```

The Controller does not know how IDs are generated, how entities are saved, or how transactions are managed. It simply translates the form into a command, invokes the use case, and turns the result into a redirect. Actor information is taken from the authenticated principal; never trust an `actorId` sent by the client.

### JSON-Returning Controller Example

The same use case can be called from a REST adapter:

```java
@RestController
@RequestMapping("/api/tasks")
public class TaskApiController {
    private final CreateTaskUseCase createTask;

    public TaskApiController(CreateTaskUseCase createTask) {
        this.createTask = createTask;
    }

    @PostMapping
    public ResponseEntity<CreateTaskResponse> create(
            @Valid @RequestBody CreateTaskRequest request,
            Principal principal) {

        TaskId id = createTask.handle(new CreateTaskCommand(
                request.title(),
                request.dueDate(),
                userIdFrom(principal)));

        URI location = URI.create("/api/tasks/" + id.value());
        return ResponseEntity.created(location)
                .body(new CreateTaskResponse(id.value()));
    }
}
```

Both Controllers can share the same use case while having different request DTOs and responses. The application service does not need to be rewritten just because HTML UI and API use different presentation protocols.

## Why Should Controllers Not Perform Persistence Operations Directly?

Letting a Controller call repositories or `EntityManager` directly might feel convenient in a tiny example, but as an application grows, this approach creates several problems:

1. **Mixing delivery with business logic:** Controller methods read HTTP, decide actions, and persist data all at once.
2. **Duplicated workflows:** multiple endpoints end up repeating permission checks, state validations, updates, and saves inconsistently.
3. **Hard to reuse:** background tasks or message consumers have to call the Controller or duplicate logic to perform the same use case.
4. **Hard to test:** testing business rules requires initializing the web layer or mocking excessive persistence details inside the Controller.
5. **Persistence leakage:** Controllers may return ORM entities directly, exposing storage structures or triggering lazy loading during rendering.
6. **Hard to manage transactions:** transactions become tied to specific handlers, whereas a use case may involve multiple steps requiring atomicity.
7. **Hard to change technology:** the web layer depends on JPA, JDBC, or specific SQL statements.

Separating use cases is not about adding ceremonial layers. It establishes a stable place for business sequences and transaction boundaries, allowing multiple adapters to reuse the same action.

## Reading Data Should Also Go Through Application Contracts

Not only write operations need use cases. For read requests, the Controller can call a query service or application query handler to obtain data tailored for the View.

```java
public interface GetTaskDetailsQuery {
    TaskDetailsView handle(TaskId id, UserId viewerId);
}
```

```java
@Service
public class GetTaskDetailsService implements GetTaskDetailsQuery {
    private final TaskReadRepository taskReadRepository;

    public GetTaskDetailsService(TaskReadRepository taskReadRepository) {
        this.taskReadRepository = taskReadRepository;
    }

    @Override
    @Transactional(readOnly = true)
    public TaskDetailsView handle(TaskId id, UserId viewerId) {
        return taskReadRepository.findDetailsVisibleTo(id, viewerId)
                .orElseThrow(TaskNotFoundException::new);
    }
}
```

A query service can return a projection or View Model prepared for the screen. `@Transactional(readOnly = true)` is a hint for read-only transactions in certain configurations; it does not automatically guarantee that every database or provider blocks writes. Read repositories can be optimized independently without forcing the entire entity graph to be loaded.

In small applications, a Controller can call a service that provides both queries and commands. When query volume, optimization strategies, and read models diverge significantly, separating a query service helps keep responsibilities clear. Either way, the Controller should not assemble SQL or manipulate the ORM itself.

## Placing Transactions at the Use Case Boundary

A use case may require multiple persistence operations to succeed or fail together. For example, moving a task to another project may require loading the task, loading the target project, checking permissions, updating associations, and recording a change event.

If each repository opens and commits its own transaction, part of the changes could be persisted while the rest fail. The application service is usually the appropriate place to define a transaction covering the entire use case.

```mermaid
sequenceDiagram
    actor User as User
    participant Controller
    participant Service as AssignTaskService
    participant TaskRepo as TaskRepository
    participant ProjectRepo as ProjectRepository
    participant Model as Task Model
    participant DB as Database

    User->>Controller: POST /tasks/42/assign
    Controller->>Service: assign(command)
    Note over Service,DB: Start use case transaction
    Service->>TaskRepo: findById(42)
    TaskRepo->>DB: SELECT task
    DB-->>TaskRepo: Task record
    TaskRepo-->>Service: Task
    Service->>ProjectRepo: load project and check permissions
    ProjectRepo->>DB: SELECT project
    DB-->>ProjectRepo: Project record
    ProjectRepo-->>Service: Project
    Service->>Model: task.assignTo(userId)
    Model-->>Service: New state or rule error
    Service->>TaskRepo: save(task)
    TaskRepo->>DB: UPDATE task
    DB-->>TaskRepo: Success
    TaskRepo-->>Service: Saved
    Note over Service,DB: Commit transaction
    Service-->>Controller: Use case result
    Controller-->>User: Redirect / response
```

The diagram illustrates a transaction wrapping the use case. If the Model rejects the action or persistence fails, the transaction can roll back as configured. Success is returned only after operations complete according to the contract.

### External Side Effects and the Outbox

Sending emails, calling partner APIs, or publishing messages do not automatically participate in database transactions. If a service writes data and then sends an email, but the email fails, the two systems have inconsistent states. If the email is sent first and the transaction rolls back, the recipient receives notification for an unsaved change.

For events that must be delivered reliably, an outbox record can be written in the same transaction as the business change. A worker reads the outbox after commit and dispatches the event with retry and idempotency. This is an additional architectural decision; there is no need to use an Outbox for every minor notification.

## Distinguishing Request Errors from Use Case Errors

Controllers and application services can surface different categories of errors:

| Error Category | Example | Typically Detected At | How the Controller Responds |
|---|---|---|---|
| Binding / validation | Invalid date format, blank title | Binder or validator at web boundary | Re-render form or 400 |
| Not found | Task does not exist | Query/use case or repository result | 404 or not-found page |
| Unauthorized | User is not allowed to edit task | Security layer or use case/policy | 403 or response per policy |
| Rule violation | Cancelled task cannot be completed | Model/domain service | Business message or 409 |
| Infrastructure error | Database unavailable | Repository adapter | 500 or appropriate service error |

Controllers should not know JPA or SQL exception details. Storage adapters can translate infrastructure failures into application-level technical errors; centralized error handling maps them into safe responses. In larger applications, `@ControllerAdvice` can centralize exception handling and error formatting across Controllers.

## Security When Orchestrating Use Cases

Separating an application service does not automatically ensure security. The flow still needs to:

- authenticate identity via the application's security mechanism;
- extract the actor ID from the authenticated context, never trusting client-supplied IDs or roles;
- check permissions on the endpoint and on the specific resource;
- restrict input fields using request DTOs/form objects;
- enforce state rules inside the Model or domain services;
- use parameter binding in queries instead of concatenating request strings into SQL;
- encode output appropriately when rendering HTML;
- protect state-changing requests against CSRF when using cookies/sessions.

The View may hide action buttons to keep the UI clean, but the Controller or security layer and the application service must still enforce actions on the server side. Direct requests bypassing the View must remain subject to the exact same rules.

## Testing Along Each Boundary

When the Controller only orchestrates, each layer can be tested in a focused way:

### Testing Controllers

- routes and HTTP methods map correctly;
- request data binds and validates properly;
- the Controller invokes the use case with the expected command/query;
- the response selects the right View, redirect, status code, and DTO;
- use case errors are translated into responses according to contract.

Spring `MockMvc` can be used to send requests without starting the full web server. Mock the application service in Controller tests to focus on the HTTP boundary.

### Testing Application Services

- the use case loads the right objects through repositories;
- it invokes the right Model behavior or domain policies;
- it saves when the action succeeds;
- it does not save when rules reject the action;
- transactions and errors behave as expected.

Fake repositories or mocks can be used for orchestration unit tests. Behaviors depending on real transactions, locks, or queries should have dedicated integration tests.

### Testing Repository Adapters

- mapping between persistence entities and the Model is accurate;
- queries return expected results;
- changes are saved and reloaded intact;
- transactions, constraints, and locking work properly against a test database.

There is no need to assert SQL statements in every Controller test. Test behavior through contracts; adapter tests focus on the storage implementation of the contract.

## Signs a Controller Is Doing Too Much

- A Controller holds `EntityManager`, `JdbcTemplate`, or `DataSource` just to execute use cases.
- A Controller opens transactions or manually manages commits/rollbacks.
- A single handler contains multiple queries, multiple business steps, and multiple entity updates.
- Multiple Controllers duplicate the same status checks and data-saving workflow.
- A Controller returns ORM entities directly to Views or JSON serializers.
- Background jobs have to call the Controller or copy logic from handlers to perform the same action.
- Testing business rules requires initializing the entire MVC context even though HTTP is irrelevant.

When encountering these signs, identify the use case, move the business sequence into an application service, put persistence contracts in a repository, and keep technical details in adapters. Do not split classes just for extra interfaces; every boundary should represent a clear responsibility or a dependency worth controlling.

## Workflow for Designing a Use-Case-Driven Endpoint

When implementing a new MVC feature, follow this sequence:

1. **Describe the goal:** what outcome does the user want to achieve and what are the success conditions?
2. **Define the HTTP contract:** route, method, request DTO, response or View.
3. **Define the command/query:** application data needed to run the use case, decoupled from HTTP details.
4. **Identify rules:** which invariants belong to entities, which policies require domain services, and which permissions must be checked?
5. **Identify data:** which repository or query ports are needed; which projection can reads use?
6. **Place transactions:** which operations must succeed or roll back together?
7. **Implement the Controller:** bind, validate, build command/query, invoke use case, and map response.
8. **Test by boundary:** ensure Controllers, application services, Models, and storage adapters have appropriate tests.

## Self-Assessment Questions

When reviewing a Controller, ask:

1. Does the Controller primarily receive requests and select responses?
2. Is the business sequence placed in a use case callable from multiple adapters?
3. Does the Controller depend directly on SQL, ORM, or database details?
4. Does the repository provide an application-friendly contract while hiding implementation details?
5. Are state rules protected inside the Model or domain services?
6. Does the transaction wrap the exact use case requiring atomicity?
7. Are business errors and infrastructure failures mapped to safe responses?
8. Can the Controller be tested without re-testing all business rules and persistence?

The Controller should serve as the entry point for the web flow and coordinator returning results to the interface. The application service executes the use case, the Model protects rules, the repository provides the storage contract, and the adapter implements that contract with specific technology. Organizing MVC this way keeps responsibilities clear, allows business logic to be reused across channels, and minimizes ripple effects when the UI or persistence changes.
