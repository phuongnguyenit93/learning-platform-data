# MVC in Layered Architecture

MVC (Model–View–Controller) and layered architecture address two related but distinct concerns. MVC organizes responsibilities in presentation and user interaction: the Controller receives actions, the Model provides relevant data and rules, and the View displays the results. Layered architecture organizes the entire application into groups of responsibilities such as presentation, use case orchestration, business logic, and persistence infrastructure.

Therefore, MVC is usually placed **inside the presentation layer** of a layered application. The Controller receives an HTTP request, translates the data into an application command, and invokes an application service; the service orchestrates business logic in the Model and accesses data through a repository; the View receives a ViewModel or response DTO to render. This combination keeps the UI unaware of how data is stored, while keeping business logic independent of HTTP, templates, or web frameworks.

The key takeaway is that MVC does not replace layered architecture, nor does it mean the entire application consists of only three classes: Model, View, and Controller. An MVC application can have many classes inside the Model, many application services, and many infrastructure adapters. Defining proper boundaries makes the system easier to change in the UI, test in business logic, and extend in storage mechanisms.

## 1. MVC and layered architecture address two organizational axes

MVC focuses on how a user request is received and presented:

- **Model:** data and behavior related to the state/business logic that the application needs to process.
- **View:** how data is represented to the user, such as an HTML page, a template, or a response format.
- **Controller:** the entry point for interaction, converting input into an appropriate operation and choosing the presentation result.

Layered architecture focuses on how to divide the application by technical and business responsibilities:

- **Presentation layer:** communicates with users or clients.
- **Application layer:** orchestrates use cases, transactions, and workflow steps.
- **Domain layer:** models core concepts, state, rules, and invariants.
- **Infrastructure layer:** databases, message brokers, file storage, email clients, and external systems.

These two ways of organizing complement each other. MVC describes the roles in the interaction part; layered architecture describes the areas of responsibility across the entire application.

~~~mermaid
flowchart TB
    subgraph P["Presentation layer — MVC"]
        V["View / Template"]
        C["Controller"]
        VM["Form / ViewModel / Response DTO"]
        C --> VM
        VM --> V
        V --> C
    end

    subgraph A["Application layer"]
        U["Use case / Application Service"]
        PORT["Repository Port / Gateway Port"]
    end

    subgraph D["Domain layer"]
        M["Domain Model"]
        RULE["Business Rules / Invariants"]
    end

    subgraph I["Infrastructure layer"]
        AD["Persistence / External Service Adapters"]
        DB[("Database")]
        EXT["External Services"]
    end

    C --> U
    U --> M
    M --> RULE
    U --> PORT
    AD -. "implements" .-> PORT
    AD --> DB
    AD --> EXT
~~~

The diagram shows the responsibility boundaries. When using dependency inversion, application/domain defines the ports it needs; infrastructure provides adapters implementing those ports. At runtime, the application calls the interface, and the injected adapter object performs the database or external service access.

## 2. Why shouldn't MVC be treated as the entire architecture?

A small application can start with Controller, Model, and View. As features grow, each part takes on different responsibilities:

- The Controller needs binding, validation, authorization, and navigation.
- The Model may contain entities, value objects, business rules, and state.
- The View needs formatted data, pagination, and notifications.
- The application needs transactions, repositories, caching, external service integration, and logging.

If everything is lumped into the three MVC groups without internal boundaries, the Controller easily becomes the place holding business logic; the Model can depend directly on the database; the View can query data directly. At that point, the MVC name still appears in the project, but separation of responsibilities has degraded.

Layered architecture adds the necessary boundaries so each component knows what it is responsible for and what it is allowed to depend on.

### 2.1. MVC does not mean three packages

A project does not have to have exactly three packages: `model`, `view`, `controller`. Such an organization may fit a very small application, but in larger applications it is often difficult to keep use cases and business modules separate.

You can organize by feature or bounded context, and inside each feature divide into presentation, application, domain, and infrastructure. This approach keeps files related to a feature close together while preserving architectural boundaries.

## 3. Role of each layer in a layered MVC architecture

### 3.1. Presentation layer: receiving and presenting

The presentation layer is responsible for converting external protocols into application calls and converting results into responses.

In a Spring MVC application, this part typically includes:

- Controllers receiving path variables, query parameters, forms, or JSON.
- Request DTOs / Form objects describing the data sent by the client.
- Input validation belonging to the communication contract.
- ViewModels / Response DTOs containing the data to be displayed.
- View templates or serializers producing HTML/JSON.
- Exception handlers mapping errors to HTTP responses.

The presentation layer should not decide core business rules or write SQL directly. It can validate input data according to the contract, but the Model must still protect invariants because a use case can be invoked from another API, background job, or test.

### 3.2. Application layer: orchestrating use cases

The application layer describes what the application does when an action occurs. For example:

- Create a task.
- Approve an order.
- Change the status of a record.
- Search a list by filters.
- Cancel a pending job.

An application service typically:
- Receives a normalized command/query.
- Checks the orchestration conditions of the use case.
- Calls the domain model to execute rules.
- Calls repositories or gateways through interfaces.
- Manages transaction boundaries.
- Returns the application result to the calling adapter.

The application layer should not depend on `HttpServletRequest`, a template engine, or Spring MVC response types. A use case should be callable from a Controller, a message handler, or a background job without needing to mock HTTP.

### 3.3. Domain layer: protecting business rules

The domain layer contains the core concepts and rules of the business domain. For example, in task management:

- `Task` and `TaskStatus`.
- The rule that a title cannot be blank.
- Only open tasks can be completed.
- A cancelled task cannot transition to in-progress.
- Value objects such as `TaskId` or `Priority`.

The domain model should not know whether a request came from a browser, which route invoked it, or which View renders the result. Rules must hold whether the operation comes from the web, an API, a message consumer, or a scheduled job.

### 3.4. Infrastructure layer: technical details

The infrastructure layer provides implementations for the needs declared by application/domain:

- JPA entities and Spring Data repositories.
- JDBC, SQL, or ORM mapping.
- Adapters implementing repository ports.
- Database, cache, and message broker connections.
- Email clients, HTTP clients, or object storage.
- Technical configuration and framework integration.

Infrastructure may depend on frameworks, database drivers, or vendor SDKs. Business layers should work through stable interfaces so they do not have to depend directly on these details.

## 4. Distinguishing the MVC Model from the Domain Model

The word "Model" often causes confusion because it is used in multiple contexts.

| Concept | Meaning |
|---|---|
| MVC Model | The data/state portion used by the Controller and View to represent an interaction |
| Domain Model | Entities, value objects, and rules modeling the business domain |
| Application Model | Data or results serving a use case |
| ViewModel | Data structure prepared specifically for a View |
| JPA Entity | Object mapped by the ORM to the storage structure |

These concepts can be related, but they are not necessarily the same object.

For example, in Spring MVC, the `org.springframework.ui.Model` parameter is an attribute container for the Controller to pass data to the View. It is neither the entire Domain Model nor a JPA Entity.

~~~java
@GetMapping("/tasks")
String list(Model model) {
    model.addAttribute("tasks", taskQueryService.findRecent());
    return "tasks/list";
}
~~~

Here, `Model` is a container for template rendering data. `taskQueryService` can return a ViewModel or DTO; the Controller puts the result into the attribute named `tasks`.

### 4.1. Why shouldn't a JPA Entity be passed straight to the View?

A JPA Entity is usually designed around persistence needs and data relationships. If an entity is passed directly into a template or JSON response:

- The View may accidentally trigger lazy loading.
- Bidirectional relationships may cause cycles during serialization.
- Internal fields may be exposed.
- Schema or mapping changes may break the UI.
- Clients may send back fields that are not allowed to be updated.
- The View may become too deeply coupled to domain/persistence structures.

You should create a ViewModel or Response DTO containing the exact data the UI needs. For update requests, use a separate Request DTO or Command instead of binding directly onto the entity.

## 5. Dependency rules between layers

A layered architecture needs to clearly define the dependency direction. In the traditional organization, presentation calls application, application calls domain and data-access interfaces. Infrastructure implements these interfaces.

~~~mermaid
flowchart TD
    P["Presentation"] --> A["Application"]
    A --> D["Domain"]
    I["Infrastructure"] -. "implements ports" .-> A
    I --> DB[("Database / External Systems")]
~~~

Useful principles:

1. Presentation may depend on application contracts.
2. Application may use the domain model and required ports.
3. Domain does not depend on Controller, View, Spring MVC, or database drivers.
4. Infrastructure may depend on frameworks and implement ports defined by inner layers.
5. Do not let the View access repositories directly.
6. Do not let application services accept or return HTTP types such as `ResponseEntity`.
7. Do not let domain exceptions depend on HTTP status codes.

Distinguish **source-code dependency direction** from **runtime call flow**. At runtime, an application service calls a repository interface; the actual injected object can be an adapter located in infrastructure. Dependency inversion keeps inner-layer source code from depending on external implementations.

### 5.1. Strict layering and open layering

Some systems use strict layering: a layer may only call the layer immediately below it. For example, presentation only calls application; application cannot directly call infrastructure implementations.

Some systems allow a layer to skip layers (relaxed/open layering) to serve specific needs. However, if a Controller calls a repository directly when a use case has rules, transactions, or authorization, logic easily becomes scattered.

Not every query needs a pass-through service just for forwarding. A lightweight query service or application query handler can be used. What matters is that every access path still respects policies and does not break responsibility boundaries.

## 6. Request processing flow in layered MVC

Consider the task creation feature:

1. The View displays a form.
2. The user submits a POST.
3. The Controller binds data into a Request DTO and runs validation.
4. The Controller obtains the authenticated identity from the security context.
5. The Controller creates a command and invokes the use case.
6. The Application service opens a transaction, invokes the domain model and repository port.
7. The Infrastructure adapter persists the data via ORM/database.
8. The Application service returns the result.
9. The Controller produces a redirect or response DTO.
10. The View renders the result.

~~~mermaid
sequenceDiagram
    actor User as User
    participant V as View
    participant C as Controller
    participant A as Application Service
    participant D as Domain Model
    participant R as Repository Port
    participant I as Persistence Adapter
    participant DB as Database

    User->>V: Enter task details
    V->>C: POST /tasks
    C->>C: Binding + validation
    C->>A: CreateTaskCommand
    A->>D: Task.create(...)
    D-->>A: Valid Task
    A->>R: save(task)
    R->>I: Call adapter implementing port
    I->>DB: INSERT
    DB-->>I: Save result
    I-->>A: Complete
    A-->>C: CreateTaskResult
    C-->>V: Redirect / response
    V-->>User: Display result
~~~

The runtime diagram can represent calls through interfaces and adapters. In implementation, the domain model is usually created or modified before the repository saves it; the repository port belongs to application/domain depending on the organization style. The main point is that the Controller does not control SQL itself, and the database does not decide how responses are presented.

### 6.1. Request and response are the presentation contract

A Request DTO should describe the data the client is allowed to send. A Response DTO or ViewModel describes the data the client is allowed to receive. Do not reuse the same entity for both directions.

For example:
- `CreateTaskRequest` has `title` and `dueDate`.
- `CreateTaskCommand` has `title`, `dueDate`, and `ownerId` obtained from the principal.
- `CreateTaskResult` has `taskId` and result status.
- `TaskDetailViewModel` has `title`, `statusLabel`, `dueDateText`, and allowed actions to display.

These types decouple the protocol from business logic and persistence.

## 7. Example package structure in Spring MVC

A structure by feature and layer can look like this:

~~~text
com.example.tasks
├── presentation
│   └── web
│       ├── TaskController.java
│       ├── CreateTaskForm.java
│       └── TaskDetailViewModel.java
├── application
│   └── task
│       ├── CreateTaskUseCase.java
│       ├── CreateTaskCommand.java
│       ├── CreateTaskResult.java
│       ├── CreateTaskService.java
│       └── TaskRepositoryPort.java
├── domain
│   └── task
│       ├── Task.java
│       ├── TaskId.java
│       ├── TaskStatus.java
│       └── TaskDomainException.java
└── infrastructure
    └── persistence
        └── task
            ├── TaskJpaEntity.java
            ├── SpringDataTaskRepository.java
            ├── TaskRepositoryAdapter.java
            └── TaskPersistenceMapper.java
~~~

Package names can vary by project scale and conventions. A large project can split by bounded context such as `tasks`, `orders`, `identity`, and inside each module divide into presentation/application/domain/infrastructure. Avoid creating giant global `controllers`, `services`, `repositories` packages that make cross-feature dependencies hard to control.

## 8. Example: Controller only coordinates communication

The form object represents user-entered data:

~~~java
public record CreateTaskForm(
    @NotBlank
    @Size(max = 120)
    String title
) {}
~~~

The Controller receives the request and converts it into a command:

~~~java
@Controller
@RequestMapping("/tasks")
class TaskController {
    private final CreateTaskUseCase createTask;

    TaskController(CreateTaskUseCase createTask) {
        this.createTask = createTask;
    }

    @GetMapping("/new")
    String newForm(Model model) {
        model.addAttribute("form", new CreateTaskForm(""));
        return "tasks/new";
    }

    @PostMapping
    String create(
        @Valid @ModelAttribute("form") CreateTaskForm form,
        BindingResult errors,
        @AuthenticationPrincipal AppPrincipal principal,
        RedirectAttributes redirect
    ) {
        if (errors.hasErrors()) {
            return "tasks/new";
        }

        CreateTaskCommand command = new CreateTaskCommand(
            form.title(),
            principal.userId()
        );

        CreateTaskResult result = createTask.handle(command);

        redirect.addFlashAttribute(
            "notice",
            "Task created."
        );

        return "redirect:/tasks/" + result.taskId();
    }
}
~~~

The Controller is responsible for:
- Binding and validation according to the form contract.
- Obtaining the authenticated identity from the framework.
- Creating the application command.
- Invoking the use case.
- Selecting a View or redirect.

The Controller does not write SQL itself, does not decide valid `Task` states itself, and does not hold a transaction across multiple repositories.

## 9. Application service orchestrates the use case

A use case can be declared via an interface:

~~~java
public interface CreateTaskUseCase {
    CreateTaskResult handle(CreateTaskCommand command);
}

public record CreateTaskCommand(
    String title,
    UUID ownerId
) {}

public record CreateTaskResult(
    UUID taskId,
    TaskStatus status
) {}
~~~

The implementation manages the transaction and invokes the domain:

~~~java
@Service
class CreateTaskService implements CreateTaskUseCase {
    private final TaskRepositoryPort tasks;

    CreateTaskService(TaskRepositoryPort tasks) {
        this.tasks = tasks;
    }

    @Transactional
    public CreateTaskResult handle(CreateTaskCommand command) {
        Task task = Task.create(
            command.title(),
            command.ownerId()
        );

        tasks.save(task);

        return new CreateTaskResult(
            task.id(),
            task.status()
        );
    }
}
~~~

An application service orchestrates a use case. It can check access conditions, fetch necessary data, call domain methods, and save the result. Core rules should still reside in the domain model or corresponding policy so that different callers follow the same rules.

There is no need to mechanically create an interface for every service. Interfaces are useful when they represent a port/use case, a module boundary, or a point for swapping implementations. For simple internal services, a concrete class can suffice.

## 10. Domain Model is unaware of HTTP or JPA

A domain object can protect invariants:

~~~java
public final class Task {
    private final UUID id;
    private final UUID ownerId;
    private String title;
    private TaskStatus status;

    private Task(UUID id, UUID ownerId, String title) {
        this.id = id;
        this.ownerId = ownerId;
        this.title = title;
        this.status = TaskStatus.OPEN;
    }

    public static Task create(String title, UUID ownerId) {
        if (title == null || title.isBlank()) {
            throw new TaskDomainException(
                "Task title is required"
            );
        }

        return new Task(
            UUID.randomUUID(),
            ownerId,
            title.trim()
        );
    }

    public void complete() {
        if (status != TaskStatus.OPEN) {
            throw new TaskDomainException(
                "Only open tasks can be completed"
            );
        }

        status = TaskStatus.DONE;
    }

    public UUID id() {
        return id;
    }

    public UUID ownerId() {
        return ownerId;
    }

    public String title() {
        return title;
    }

    public TaskStatus status() {
        return status;
    }
}
~~~

This example intentionally avoids JPA annotations or Spring MVC types in the domain. An infrastructure mapper converts between `Task` and `TaskJpaEntity`. If a project chooses to use JPA entities directly as domain objects, the trade-off must be understood: the domain becomes more coupled to the persistence framework, and testing or changing storage can become harder.

Do not turn every rule into Controller validation. Users can invoke another endpoint or a message handler to run the same use case; the domain must still reject invalid states.

## 11. Repository Port and Persistence Adapter

The application layer defines storage needs:

~~~java
public interface TaskRepositoryPort {
    void save(Task task);
    Optional<Task> findById(UUID taskId);
}
~~~

Infrastructure implements the port using Spring Data JPA:

~~~java
@Repository
class TaskRepositoryAdapter implements TaskRepositoryPort {
    private final SpringDataTaskRepository repository;
    private final TaskPersistenceMapper mapper;

    TaskRepositoryAdapter(
        SpringDataTaskRepository repository,
        TaskPersistenceMapper mapper
    ) {
        this.repository = repository;
        this.mapper = mapper;
    }

    @Override
    public void save(Task task) {
        repository.save(mapper.toEntity(task));
    }

    @Override
    public Optional<Task> findById(UUID taskId) {
        return repository.findById(taskId)
            .map(mapper::toDomain);
    }
}
~~~

The adapter handles mapping and calling the persistence implementation. The application service only knows `TaskRepositoryPort`, without needing to know about JPA repositories or table names.

For small applications, Spring Data repositories can be used directly in the application service to reduce boilerplate. In that case, you accept that the application layer depends on the framework/persistence abstraction. There is no single structure fitting every project; the level of separation should match complexity and change requirements.

## 12. View only presents prepared data

The View should not call repositories or contain business rules. A Controller or query service prepares the ViewModel:

~~~java
public record TaskDetailViewModel(
    UUID id,
    String title,
    String statusLabel,
    boolean canComplete
) {}
~~~

A query service can combine data and display permissions:

~~~java
public TaskDetailViewModel getDetails(
    UUID taskId,
    AppPrincipal principal
) {
    Task task = tasks.findById(taskId)
        .orElseThrow(TaskNotFoundException::new);

    authorization.requireCanView(principal, task);

    return new TaskDetailViewModel(
        task.id(),
        task.title(),
        statusLabels.labelFor(task.status()),
        authorization.canComplete(principal, task)
    );
}
~~~

This example illustrates a query service that can reside in the application layer. Computing `canComplete` to control display does not replace authorization checks when the user actually submits the complete command; the use case must still re-verify on the server.

The View receives the data and renders it:

~~~html
<h1 th:text="${task.title}">Task Title</h1>
<p th:text="${task.statusLabel}">Status</p>

<form th:if="${task.canComplete}"
      th:action="@{/tasks/{id}/complete(id=${task.id})}"
      method="post">
    <button type="submit">Complete</button>
</form>
~~~

The View does not need to know whether `Task` is stored in PostgreSQL or another system. It only needs a stable ViewModel contract.

## 13. Transactions and use case boundaries

In layered architecture, transactions are usually placed at the application service because that is where the entire business operation is orchestrated.

For example, an order approval use case might:
1. Load the order.
2. Check permissions and status.
3. Call the `approve` domain method.
4. Save the changes.
5. Record the approval history.

If these changes must succeed or fail together, they belong in the same transaction. The Controller should not open separate transactions per repository or keep a transaction open while the user fills out a form.

In Spring, `@Transactional` is typically placed on the use case / application service method. Pay attention to proxies, self-invocation, rollback rules, and propagation. A database transaction does not automatically cover emails or HTTP calls to external services; critical side effects may require after-commit events or a transactional outbox.

## 14. Validation and error handling across layers

Validation can happen at multiple boundaries, though not every kind of validation serves the same purpose:

- **Presentation validation:** checks whether the request has valid formatting, required fields, and size limits.
- **Application validation:** checks use case preconditions, permissions, and reference data.
- **Domain validation:** protects invariants, state transitions, and business rules.
- **Persistence constraints:** enforces uniqueness, foreign keys, NOT NULL, and final constraints at the database level.

The Controller can use `@Valid` and `BindingResult` to return the form with field-level errors. Application/domain can raise business exceptions. `ControllerAdvice` maps shared exceptions into HTTP responses or Error Views.

Do not let the domain throw `ResponseStatusException` or return `ResponseEntity`, as that couples business logic to HTTP. Similarly, do not let the Controller catch SQL errors and parse database messages to decide user notifications.

## 15. Security must also cross boundaries

Layered MVC helps determine where to place security controls:

- Authentication filters identify the request principal.
- Controllers bind the request and extract the authenticated principal.
- Application services check authorization to execute the use case.
- Domain protects invariants that cannot be bypassed.
- Repository queries scope data by tenant/owner when appropriate.
- Database constraints and least-privilege permissions protect data at the storage layer.
- ViewModels only expose fields the user is allowed to see.

Hiding a button in the View is not authorization. Clients can call endpoints directly. Every mutating operation or sensitive read must be checked on the server, in the use case or appropriate policy.

Do not expose full entities in responses if they contain internal fields. Do not accept `ownerId` or `role` from a form and trust it as the user's authority. The application service must obtain the identity from a trusted security context and enforce permissions on the specific resource.

## 16. Testing along architectural boundaries

Each layer can be tested with an appropriate scope:

| Scope | Test type | What to verify |
|---|---|---|
| Domain | Unit test | Rules, invariants, state transitions |
| Application | Unit/service test | Use case orchestration, calling the right ports, transaction policy via integration test |
| Persistence adapter | Integration test | Mapping, SQL/JPQL, constraints, transactions, and database |
| Controller | MVC slice test | Binding, validation, status, redirect, ViewModel |
| End-to-end flow | MVC integration test | HTTP request goes through the service and persists the right data |
| Security | Integration/security test | Permissions by role, owner, and tenant |

For example:
- A domain test verifies a cancelled `Task` cannot be completed.
- An application test verifies the use case rejects unauthorized users.
- A repository integration test verifies the query returns only tasks belonging to the corresponding tenant.
- A Controller test verifies a form with errors is re-rendered and preserves input data.
- An MVC integration test verifies a task-creation POST returns the right response and the database contains the record after commit.

Do not mock every dependency in a test and call it an integration test. Nor do you need a real database for every pure domain rule; unit tests are faster and more focused.

## 17. Common organization styles and trade-offs

### 17.1. MVC in traditional layered architecture

Typical structure:

~~~text
Presentation (Controller / View)
            |
            v
Application / Service
            |
            v
Domain / Business Model
            |
            v
Persistence / Repository
            |
            v
Database
~~~

Advantages:
- Easy to understand for CRUD and traditional server-rendered web applications.
- Relatively clear responsibility boundaries.
- Easy onboarding when conventions are consistent.

Trade-offs:
- If every layer merely forwards calls, it can create many low-value classes.
- If application depends directly on the persistence framework, it is hard to swap adapters.
- If domain is only a data structure, rules can drift into services or Controllers.

### 17.2. MVC with Ports and Adapters

In this organization, presentation and infrastructure are adapters; application/domain sits inside and defines the required ports.

~~~mermaid
flowchart LR
    WEB["Web MVC Adapter"] --> IN["Input Port / Use Case"]
    IN --> CORE["Application + Domain"]
    CORE --> OUT["Output Port"]
    OUT -. "implemented by" .-> DBAD["Database Adapter"]
    DBAD --> DB[("Database")]
~~~

Advantages:
- Use cases have minimal dependence on frameworks and databases.
- The web adapter can be replaced with an API or message adapter.
- Easy to mock ports in unit tests and swap adapters in integration tests.

Trade-offs:
- More interfaces, mappers, and adapters.
- Can be too heavy for small applications.
- Requires dependency and mapping discipline to avoid unnecessary boilerplate.

### 17.3. Organizing by feature combined with layers

For example:

~~~text
tasks/
  presentation/
  application/
  domain/
  infrastructure/

orders/
  presentation/
  application/
  domain/
  infrastructure/
~~~

This keeps related parts of a feature close together. It can be applied when a system has many business modules. You need to define which module is allowed to call which and avoid circular dependencies.

## 18. Common mistakes

| Mistake | Consequence | How to address |
|---|---|---|
| Treating MVC as the entire application architecture | Missing use case, domain, and infrastructure boundaries | Place MVC in the presentation layer |
| Controller containing business logic and SQL | Hard to test, reuse, and change the UI | Move orchestration to application, rules to domain |
| View accessing repositories | UI depends on persistence and queries are hard to control | Prepare a ViewModel before rendering |
| Passing JPA Entity directly to View/API | Exposed fields, lazy loading, and coupling | Use Request/Response DTOs or ViewModels |
| Domain depending on Spring MVC | Business logic becomes tied to HTTP/framework | Use protocol-independent types and exceptions |
| Application service only forwarding pointlessly | Increases boilerplate without creating real boundaries | Only introduce abstractions when use case/port semantics justify them |
| Infrastructure containing business rules | Logic becomes tied to the database or SDK | Move invariants back to domain/application |
| Controller calling repository directly to bypass use case | Inconsistent permissions, transactions, and rules | Call an application service / query handler |
| Treating a hidden button as authorization | Endpoints can still be invoked directly | Enforce permissions on the server |
| Organizing packages only by file type | Features cross-depend and become hard to change | Consider organizing by feature/module and layer |

## 19. Design workflow for a layered MVC feature

When building a new feature, you can follow this sequence:

1. Identify the user action and business use case.
2. Define the request contract and response/ViewModel.
3. Design the Controller to handle only communication, binding, and navigation.
4. Define the application service / use case for orchestration.
5. Place rules and invariants in the domain model or domain policy.
6. Define the ports needed for storage or external services.
7. Write infrastructure adapters implementing the ports.
8. Place transactions around use cases requiring atomicity.
9. Apply validation, authorization, and error mapping at the proper boundaries.
10. Test domain, application, persistence, and HTTP flow according to risk.
11. Check dependency directions and ensure no circular dependencies between modules.

You do not have to create every layer upfront. For a small feature, a clear service and repository may be enough. When business logic is complex or there are multiple adapters, separating ports, domain services, and persistence mappers becomes more valuable.

## 20. Key takeaways

MVC organizes presentation and interaction responsibilities; layered architecture organizes the entire application by responsibility. In an MVC web application, the Controller and View usually belong to the presentation layer. Application services orchestrate use cases, the Domain Model protects rules, and infrastructure provides persistence and technical integrations.

The MVC Model is not synonymous with a JPA Entity or the entire Domain Model. In Spring MVC, `org.springframework.ui.Model` is just a data container for the View. Use Request DTOs, Commands, Result DTOs, and ViewModels to separate communication contracts from business logic and storage.

Keep dependencies pointing inward toward core rules; Controllers should not write SQL, Views should not access repositories, the domain should not depend on HTTP, and application services should not return framework response types. Place transactions around use cases, enforce authorization on the server, and test each boundary with the appropriate test type.

When the two organizational styles are combined properly, MVC handles receiving and presenting interactions, while layered architecture keeps business logic and data independent of UI details. As a result, the application can swap templates, add APIs, or change storage adapters without rewriting core business rules.
