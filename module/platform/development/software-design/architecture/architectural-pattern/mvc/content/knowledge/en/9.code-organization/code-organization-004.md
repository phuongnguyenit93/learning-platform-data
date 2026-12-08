# Placing Application Services, Repositories, and Adapters

In an MVC application, the Controller receives requests and coordinates interactions, the Model represents state and business rules, and the View presents results. As the application grows, the Controller should not directly execute every business step, query the database, or call external services. Additional components with clear responsibilities should be organized: an **application service** orchestrates a use case, a **repository** provides contracts for reading and writing domain data, and an **adapter** connects internal contracts to frameworks, databases, or external systems.

For example, a task creation feature might flow through `TaskController`, `CreateTaskService`, `TaskRepository`, and `JpaTaskRepositoryAdapter`. The Controller reads the request and creates a command; the application service executes the use case; the repository provides the ability to save the task; the adapter uses JPA to write data. Each component focuses on one part of the flow, so storage or communication mechanisms can change with minimal impact on business logic.

## Three Component Types Solving Three Responsibilities

| Component | Key Question | Typical Responsibilities | Should Not Do |
|---|---|---|---|
| Application service | Which steps does this use case need to coordinate? | Business orchestration, transaction management, calling the Model and ports | Build HTML, handle SQL details, or hold all domain rules |
| Repository | How do we find and save business objects? | Provide data retrieval/persistence contracts | Decide UI flow or orchestrate the entire use case |
| Adapter | How do we connect internal contracts to external technology? | Transform requests/responses, map data, call frameworks or external systems | Place core domain rules inside technology details |

These three component types can live in the same application and communicate via interfaces. They are not three mandatory layers for every project. For a very small feature, fewer classes can be used; when technology replacement, independent testing, or multi-step orchestration is needed, clear separation is beneficial.

## Application Services Orchestrate a Use Case

An application service represents an action provided by the application, such as creating a task, completing a task, listing tasks, or approving a request. It accepts data converted into an appropriate type, coordinates domain objects and data access ports, and returns a result to the caller.

Responsibilities typically belonging to an application service:

- defining the sequence of steps in a use case;
- loading required objects through repositories;
- invoking behaviors on entities or domain services to enforce rules;
- coordinating multiple repositories or ports when a use case requires multiple data sources;
- defining transaction boundaries for read/write operations;
- calling ports for external side effects such as sending notifications or emitting events;
- returning a meaningful result to the Controller or another adapter.

An application service typically does not contain detailed state rules of an entity. For example, the service might load a `Task` and call `task.complete()`. The `Task` entity is responsible for deciding whether the current state allows completion. The service orchestrates loading, invoking behavior, and saving changes.

### Example: Model Holds Rules, Service Orchestrates

```java
public final class Task {
    private final TaskId id;
    private final String title;
    private TaskStatus status;

    private Task(TaskId id, String title, TaskStatus status) {
        this.id = id;
        this.title = title;
        this.status = status;
    }

    public static Task create(TaskId id, String title) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("Title must not be blank");
        }
        return new Task(id, title.trim(), TaskStatus.OPEN);
    }

    public void complete() {
        if (status != TaskStatus.IN_PROGRESS) {
            throw new IllegalStateException(
                    "Only an in-progress task can be completed");
        }
        status = TaskStatus.COMPLETED;
    }

    public TaskId id() {
        return id;
    }

    public String title() {
        return title;
    }

    public TaskStatus status() {
        return status;
    }
}
```

`Task` protects its own rules. It knows nothing about HTTP requests, template names, Spring transactions, or database table structures.

An application service can orchestrate the creation operation:

```java
public interface CreateTaskUseCase {
    TaskId handle(CreateTaskCommand command);
}
```

```java
@Service
public class CreateTaskService implements CreateTaskUseCase {
    private final TaskRepository taskRepository;
    private final TaskIdGenerator taskIdGenerator;

    public CreateTaskService(
            TaskRepository taskRepository,
            TaskIdGenerator taskIdGenerator) {
        this.taskRepository = taskRepository;
        this.taskIdGenerator = taskIdGenerator;
    }

    @Override
    @Transactional
    public TaskId handle(CreateTaskCommand command) {
        Task task = Task.create(
                taskIdGenerator.nextId(), command.title());
        taskRepository.save(task);
        return task.id();
    }
}
```

This is an abridged example: `CreateTaskCommand`, `TaskId`, `TaskIdGenerator`, `TaskRepository`, and `TaskStatus` are application/domain types that need to be defined. `@Transactional` places a transaction boundary around the use case in a Spring application; if using another framework, the corresponding transaction mechanism can be used.

### How Does an Application Service Differ from a Domain Service?

The two types of services serve different purposes:

- **Application service** orchestrates a use case at the application level: receiving commands, loading objects, invoking behaviors, saving changes, and managing transactions.
- **Domain service** expresses a business rule that does not naturally belong to a specific entity or value object. It typically works with domain concepts and does not coordinate HTTP or choose Views.

For example, `CompleteTaskService` may load the task, verify user context, call `task.complete()`, and save it. A `TaskAssignmentPolicy` could be a domain service if the assignment rule must coordinate assignee capacity and project status without belonging solely to any single entity.

Do not create a service merely to forward a single call without a reason involving contracts, orchestration, or boundaries. Conversely, if a Controller contains multiple steps and needs to be reused by multiple entry channels, a dedicated application service is usually the right choice.

## Repositories Provide Data Access Contracts

A repository hides storage mechanisms and provides operations close to business needs. Instead of letting an application service write SQL or call ORM APIs directly, the service depends on an interface such as `TaskRepository`.

```java
import java.util.Optional;

public interface TaskRepository {
    Optional<Task> findById(TaskId id);
    void save(Task task);
}
```

This contract describes what the use case needs: finding a task by identifier and saving a task. It does not reveal tables, SQL queries, `EntityManager`, or the persistence library.

### Where Should Repository Interfaces Live?

The interface location depends on architectural organization:

- In a simple layered architecture, the interface can live alongside the Model module or data access module if dependency boundaries are already clear.
- In Hexagonal Architecture or Clean Architecture, the interface is typically treated as an output port and placed on the inside, near the application/domain layer that needs it. The storage adapter on the outside implements that interface.
- Some projects place repository interfaces in domain because they represent collections of domain objects; others place them in application because queries serve a specific use case. Choose the placement based on contract ownership and the data types the contract returns.

The key point is that business logic does not depend on the persistence implementation class. If the interface directly returns `JpaTaskEntity`, a framework's `Page`, or an ORM-specific type, infrastructure details have leaked through the contract. In that case, consider using domain types, projections, or application result types.

### Repositories Are Not Where Every Query Belongs

Repositories typically provide read/write operations by aggregate or business need. For reporting screens or complex read-only queries, a dedicated query service or read model can be used instead of forcing every query into an entity's repository. Avoid two extremes: a single catch-all repository containing every query in the entire system, or a separate interface for every small SQL query without creating a meaningful contract.

## Adapters Connect Internal Ports to External Technology

An adapter translates between the contract an application wants to use and the protocol or API provided by an external component. This idea commonly appears in Ports and Adapters (Hexagonal Architecture): the application core defines ports; adapters at the boundary implement ports or invoke ports from outside.

There are two common adapter directions:

- **Inbound adapter:** receives external interactions and calls use cases. MVC Controllers, REST endpoints, command-line handlers, or message consumers can play this role.
- **Outbound adapter:** called by the application through a port to interact with the outside. Examples include a JPA adapter saving data, an adapter calling an email service, an adapter sending messages, or an adapter accessing a partner API.

```mermaid
flowchart LR
    WEB[Browser / HTTP] --> WA[Web Controller\nInbound Adapter]
    WA --> IP[Use Case Port]
    IP --> APP[Application Service]
    APP --> DOMAIN[Model / Domain]
    APP --> OP1[TaskRepository Port]
    APP --> OP2[Notification Port]
    OP1 --> DBAD[JpaTaskRepositoryAdapter\nOutbound Adapter]
    DBAD --> DB[(Database)]
    OP2 --> MAIL[EmailAdapter\nOutbound Adapter]
    MAIL --> EMAIL[Email Provider]
```

In the diagram, the Controller is an inbound adapter calling a use case. The application service depends on outbound ports. The JPA adapter and email adapter implement those ports to connect with external technologies. Source code dependency direction should point from adapters inward toward contracts; the business core does not need to import JPA classes or an email SDK.

### Example Persistence Adapter with Spring Data JPA

A Spring Data interface belongs solely to infrastructure implementation:

```java
interface SpringDataTaskRepository
        extends JpaRepository<TaskJpaEntity, Long> {
}
```

The adapter implements the `TaskRepository` port and converts between domain entities and persistence entities:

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
        TaskJpaEntity entity = mapper.toEntity(task);
        jpaRepository.save(entity);
    }
}
```

`TaskJpaEntity` describes how data is stored; `Task` represents the domain concept. `TaskPersistenceMapper` converts between the two forms. In simple applications, the same class can be used for both entity and model if doing so does not leak persistence into business rules. When separation is needed, the adapter is the proper place to keep mapping logic.

### Adapter for External Services

Suppose when creating a task, the application needs to ask a notification service to send an email. The application layer defines a port in the application's language:

```java
public interface TaskNotificationPort {
    void taskCreated(TaskId taskId, String title, UserId recipientId);
}
```

An external adapter translates this call into the email provider's request:

```java
@Component
public class EmailTaskNotificationAdapter implements TaskNotificationPort {
    private final EmailGateway emailGateway;

    public EmailTaskNotificationAdapter(EmailGateway emailGateway) {
        this.emailGateway = emailGateway;
    }

    @Override
    public void taskCreated(TaskId taskId, String title, UserId recipientId) {
        emailGateway.sendTaskCreatedMessage(
                recipientId.value(), taskId.value(), title);
    }
}
```

The application service only knows `TaskNotificationPort`, not the provider's SDK, endpoints, or request structure. The adapter is responsible for translation and handling communication errors according to integration policies.

If email sending is not allowed to fail the task creation operation, do not arbitrarily call the email service synchronously inside the database transaction and assume both systems roll back together. An event can be written to an outbox within the same transaction and a worker can send the notification after commit. The exact implementation depends on system consistency and reliability requirements.

## Inbound Adapters in MVC

An MVC Controller is also an adapter. It translates the HTTP protocol into use case calls and translates use case results into web responses.

```java
public record CreateTaskRequest(
        @NotBlank @Size(max = 120) String title) {
}

public record CreateTaskResponse(long id) {
}
```

```java
@RestController
@RequestMapping("/api/tasks")
public class TaskController {
    private final CreateTaskUseCase createTask;

    public TaskController(CreateTaskUseCase createTask) {
        this.createTask = createTask;
    }

    @PostMapping
    public ResponseEntity<CreateTaskResponse> create(
            @Valid @RequestBody CreateTaskRequest request) {

        TaskId id = createTask.handle(
                new CreateTaskCommand(request.title()));

        URI location = URI.create("/api/tasks/" + id.value());
        return ResponseEntity.created(location)
                .body(new CreateTaskResponse(id.value()));
    }
}
```

The Controller converts `CreateTaskRequest` into `CreateTaskCommand`, calls the use case, and converts `TaskId` into a response DTO. The application core does not need to know JSON field names, HTTP statuses, or Spring annotations. For HTML-rendered applications, the adapter can return a View name and template data instead of JSON; the translation role at the boundary remains similar.

## Placing Components in the Package Structure

There are two common organization approaches: by technical layer or by feature. Both can maintain MVC and adapter boundaries if dependencies are controlled.

### Package by Layer

```text
com.example.app
├── controller
│   ├── TaskController.java
│   └── CreateTaskRequest.java
├── application
│   ├── CreateTaskService.java
│   ├── CreateTaskUseCase.java
│   ├── CreateTaskCommand.java
│   └── port
│       └── out
│           └── TaskRepository.java
├── domain
│   ├── Task.java
│   ├── TaskId.java
│   └── TaskStatus.java
└── infrastructure
    └── persistence
        ├── JpaTaskRepositoryAdapter.java
        ├── SpringDataTaskRepository.java
        ├── TaskJpaEntity.java
        └── TaskPersistenceMapper.java
```

Layer-based structure is easy to recognize in small and medium projects. However, when there are many features, `controller`, `service`, and `repository` packages can become containers for hundreds of unrelated classes.

### Package by Feature with Internal Boundaries

```text
com.example.app
└── task
    ├── web
    │   ├── TaskController.java
    │   ├── CreateTaskRequest.java
    │   └── TaskViewMapper.java
    ├── application
    │   ├── CreateTaskService.java
    │   ├── CreateTaskUseCase.java
    │   ├── CreateTaskCommand.java
    │   └── port
    │       └── out
    │           └── TaskRepository.java
    ├── domain
    │   ├── Task.java
    │   ├── TaskId.java
    │   └── TaskStatus.java
    └── infrastructure
        └── persistence
            ├── JpaTaskRepositoryAdapter.java
            ├── SpringDataTaskRepository.java
            ├── TaskJpaEntity.java
            └── TaskPersistenceMapper.java
```

Feature-based organization keeps `task` components close together, while subpackages still express boundaries. When modules grow large, a feature can be extracted into a separate module exposing only necessary contracts.

There is no single directory structure that is right for every project. Choose a structure that helps the team locate where code belongs, restricts dependencies, and avoids creating overly large shared packages.

## Dependency Direction and Dependency Injection

If an application service directly imports `JpaTaskRepositoryAdapter`, business logic becomes coupled to JPA. Switching to JDBC, MongoDB, or a fake data source in tests also requires modifying the application service.

With Dependency Inversion, the application service depends on the `TaskRepository` interface; the persistence adapter implements that interface. The framework's Dependency Injection provides the implementation when constructing objects.

```mermaid
flowchart TD
    A[TaskController] --> B[CreateTaskUseCase]
    B -. implemented by .-> C[CreateTaskService]
    C --> D[TaskRepository port]
    E[JpaTaskRepositoryAdapter] -. implements .-> D
    F[Spring configuration / DI] --> C
    F --> E
```

The diagram emphasizes two things: the interface is the contract the use case needs; the framework wires implementations at the composition root or application configuration. Source code dependency arrows should point inward toward abstractions, even though at runtime the service object receives a concrete adapter.

For example, Spring can automatically inject `JpaTaskRepositoryAdapter` because it is a bean implementing `TaskRepository`. If multiple implementations exist, configure `@Primary`, `@Qualifier`, or explicit bean declarations to avoid ambiguous selection. Do not let an application service call `new JpaTaskRepositoryAdapter(...)` itself; instantiating and wiring implementations belongs to application configuration.

## Transactions and Use Case Boundaries

An application service is usually the appropriate place to establish transaction boundaries because it represents a use case that may consist of multiple read/write operations needing to stay consistent together.

For example, moving a task to another project might require:

1. loading the task and target project;
2. checking project transfer policies;
3. updating the task's relationship;
4. saving changes;
5. recording a business event or outbox entry for further processing.

If persistence steps must be atomic, the application service can open a transaction spanning them. Repositories should not open independent transactions per statement if doing so splits the use case into unintended separate transactions. Transaction strategy also depends on the framework, propagation, isolation, and system requirements.

Not every external operation can participate in a database transaction. Calling a partner API, sending an email, or publishing a message may not roll back along with the database. For critical side effects, consider outbox, retry, idempotency, or sagas depending on the workflow.

## Testing Each Part Through Contracts

Separating services, repositories, and adapters enables testing at different levels:

- **Application service tests:** use fake or mock repositories to verify orchestration order, commands, and results. Can verify the service calls Model behaviors and saves on success.
- **Model tests:** invoke entities/domain services directly to verify invariants and state transitions, without needing Spring or a database.
- **Repository adapter tests:** use a test database or appropriate container to verify mapping, queries, and transactions.
- **Web adapter tests:** use MockMvc or equivalent tools to verify routes, binding, validation, responses, and DTO mapping.
- **Integration adapter tests:** use stub servers or fake providers to verify request/response translation and error handling for external systems.
- **Use case integration tests:** verify the full flow from Controller through service and repository adapter to database when risk demands it.

An interface is useful when it creates a meaningful boundary and allows swapping implementations in tests or runtime environments. There is no need to mock every class or create interfaces for every getter; testing should focus on contracts and observable behavior.

## Common Organizational Mistakes

- **Application service becomes a "God Service":** a single class orchestrating every feature and holding too many rules. Split by use case or responsibility group.
- **Repository contains business logic:** methods like `approveIfEligibleAndNotify()` mix queries, decisions, and external side effects. Let the service coordinate, Model/policy decide rules, and the repository focus on storage.
- **Controller calls repositories directly for everything:** business flows become scattered across endpoints. Move reusable use cases into application services.
- **Adapter leaks framework types into the core:** application services accept `HttpServletRequest`, `JpaRepository`, email SDKs, or `ResponseEntity`. Convert to application-owned commands, results, and ports.
- **Repository returns persistence entities:** business classes depend on ORM annotations and lifecycle. Consider mappers and separate domain models when that dependency causes friction.
- **Creating valueless interfaces:** an interface with a single implementation that establishes no useful boundary can lengthen code without improving modifiability. Create abstractions when they represent genuine ports, contracts, or testing needs.
- **Putting everything in a shared package:** classes from multiple features get mixed together. Group by feature or subsystem when scale requires.
- **Calling external services inside long transactions:** holds locks longer and creates cross-system inconsistency risks. Consider outbox or asynchronous processing where appropriate.
- **Adapter contains domain rules:** logic deciding prices, permissions, or states sits in a mapper or API client class. Move rules back to the Model or domain services.

## Checklist When Placing a New Class

Before creating a class or package, ask yourself:

1. Is this class orchestrating a use case, expressing a domain rule, accessing data, or translating a protocol?
2. Who owns the contract the class needs to use? Should the contract sit on the inside or on the infrastructure side?
3. Does the application service depend on abstractions rather than framework implementations?
4. Does the repository return data types meaningful to the application or expose ORM details?
5. Is the adapter limited to translation and boundary communication?
6. Is the transaction placed where it covers the right use case?
7. Can each contract be tested without booting the entire system?
8. Does the new package help group code more clearly by feature and responsibility?

When organized properly, the Controller receives and converts requests; the application service orchestrates the use case; the Model protects domain rules; the repository provides storage contracts; adapters connect contracts to external technology. This structure makes an MVC application easy to change, test, and extend without making business boundaries depend on web or persistence details.
