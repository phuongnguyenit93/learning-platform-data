# Treating Thin Controllers as an Excuse to Create Unnecessary Intermediate Layers

In an MVC application, the Controller should focus on receiving requests, passing input data to a use case, and selecting an appropriate response. This principle is often called **thin controller**. However, there is a fairly common misconception: keeping a Controller thin requires pushing every line of code into a new class. The result is a simple operation passing through `Facade`, `Manager`, `Processor`, `Handler`, `Service`, `Adapter`, and `Repository`, while most of those classes merely call the next method in the chain.

Increasing the number of classes does not automatically make a system easier to maintain. If each class lacks its own responsibility, rule, change boundary, or policy, it simply creates more places to read and navigate when fixing bugs. A thin Controller is one with clear responsibilities; it is not the Controller with the fewest lines at any cost.

This lesson distinguishes helpful separation of responsibilities from habitual layer creation, using Spring MVC examples to spot pass-through layers, choose the right Service/Repository/Model boundaries, and refactor proportionally to real needs.

## 1. What Does Thin Controller Actually Mean?

The Controller is an adapter at the HTTP boundary. It understands URLs, HTTP methods, request parameters, form binding, user identity, and response construction. A Controller should typically:

- Receive requests and bind data to appropriate input types.
- Apply communication-boundary checks such as `@Valid` and parameter formatting.
- Obtain actor info from the authenticated context rather than trusting client-declared user IDs.
- Invoke the appropriate use case or query.
- Turn results into a View, redirect, status, headers, or response DTO.
- Map known errors into responses matching the web contract.

A Controller should not own critical business rules, multi-operation transactions, resource-level authorization policies, or complex integration workflows. Those responsibilities belong to Services, Models, or dedicated components as appropriate.

```mermaid
flowchart LR
    U[HTTP request] --> C[Controller]
    C -->|Bind, validate, identify actor| A[Application use case]
    A --> D[Domain Model]
    A --> R[Repository]
    R --> DB[(Database)]
    DB --> R
    R --> A
    A --> C
    C --> V[View / HTTP response]
```

A Controller can have many lines of code and still be thin if those lines handle HTTP protocol concerns and response presentation. Conversely, a 10-line Controller that decides state rules itself and updates multiple tables can still hold misplaced business logic.

## 2. Misconception: Every Small Responsibility Needs Its Own Class

Consider completing a task. An over-layered design might look like this:

```mermaid
flowchart TD
    C[TaskController] --> F[TaskFacade]
    F --> S[TaskService]
    S --> M[TaskManager]
    M --> P[TaskProcessor]
    P --> A[TaskRepositoryAdapter]
    A --> R[SpringDataTaskRepository]
    R --> DB[(Database)]
```

If each class simply receives `taskId`, calls the next class, and returns the exact same result, the system gains no meaningful business or technical boundary. When looking for where task status is checked, a reader has to open multiple files to trace the delegation chain.

An intermediate layer deserves to exist only when it performs meaningful work, such as:

- Orchestrating a multi-step transactional use case.
- Protecting an invariant or business rule.
- Converting between two models that change for independent reasons.
- Isolating an external system or storage technology.
- Providing a policy shared across multiple flows.
- Creating a module boundary that must be tested or substituted independently.

If a class does none of those things, consider removing it or folding it into the component that owns the real responsibility.

## 3. Signs a Class Is Merely a Pass-Through Layer

An intermediate class usually adds no value if most of its body is forwarding calls.

```java
@Service
public class TaskFacade {
    private final TaskService taskService;

    public TaskFacade(TaskService taskService) {
        this.taskService = taskService;
    }

    public TaskResult complete(long taskId) {
        return taskService.complete(taskId);
    }
}
```

If `TaskFacade` does not check permissions, orchestrate multiple use cases, transform contracts, or add policies—and exists solely to call `TaskService`—it is a pass-through layer.

Common signs:

- Methods call a single method on a dependency and immediately `return` the result.
- Classes named `Manager`, `Helper`, `Processor`, or `Facade` lack a clearly describable responsibility.
- Interfaces and implementations always come in one-to-one pairs where the implementation just forwards calls without creating a substitution boundary.
- The same data is wrapped across multiple identical DTOs without changing meaning or trust level.
- A simple operation must pass through many files before reaching actual behavior.
- Tests must mock multiple intermediate layers without verifying any additional rules.
- Renaming one method forces edits across a chain of classes just to rename the forwarded call.

A short class can still be valuable—for instance, an adapter translating an external protocol. Conversely, a long class can be a sign of bundling too many responsibilities. Evaluate by role and reason to change, not line count alone.

## 4. Example of an Over-Layered Design

Suppose an endpoint handles a request to complete a task:

```java
@RestController
@RequestMapping("/api/tasks")
class TaskController {
    private final TaskFacade facade;

    TaskController(TaskFacade facade) {
        this.facade = facade;
    }

    @PostMapping("/{id}/complete")
    TaskResponse complete(@PathVariable long id) {
        return facade.complete(id);
    }
}

@Service
class TaskFacade {
    private final TaskService service;

    TaskFacade(TaskService service) {
        this.service = service;
    }

    TaskResponse complete(long id) {
        return service.complete(id);
    }
}

@Service
class TaskService {
    private final TaskManager manager;

    TaskService(TaskManager manager) {
        this.manager = manager;
    }

    TaskResponse complete(long id) {
        return manager.complete(id);
    }
}

@Component
class TaskManager {
    private final TaskRepositoryAdapter adapter;

    TaskManager(TaskRepositoryAdapter adapter) {
        this.adapter = adapter;
    }

    TaskResponse complete(long id) {
        return adapter.complete(id);
    }
}

@Repository
class TaskRepositoryAdapter {
    private final SpringDataTaskRepository repository;

    TaskRepositoryAdapter(SpringDataTaskRepository repository) {
        this.repository = repository;
    }

    TaskResponse complete(long id) {
        TaskEntity task = repository.findById(id).orElseThrow();
        task.setStatus("COMPLETED");
        repository.save(task);
        return new TaskResponse(task.getId(), task.getTitle(), task.getStatus());
    }
}
```

There are multiple problems here:

1. `TaskFacade`, `TaskService`, and `TaskManager` have no distinct responsibilities.
2. The state-transition rule ended up inside a class named repository adapter.
3. There is no visible use case transaction boundary.
4. The Controller does not extract an actor, so the example lacks per-user authorization.
5. Returning a DTO is coupled into the data-access class, tying persistence and API representation together.

Adding layers did not separate rules better; it merely pushed behavior into an inappropriate location.

## 5. Right-Sized Design: One Controller, One Use Case Service, and Repository

If the operation has state-transition rules and requires a transaction, an application service boundary makes sense. The Domain Model enforces invariants; the Repository loads and saves aggregates.

Controller:

```java
@Controller
@RequestMapping("/tasks")
public class TaskPageController {
    private final TaskApplicationService taskService;

    public TaskPageController(TaskApplicationService taskService) {
        this.taskService = taskService;
    }

    @PostMapping("/{id}/complete")
    public String complete(
            @PathVariable long id,
            @AuthenticationPrincipal AppUserPrincipal actor,
            RedirectAttributes redirectAttributes) {

        taskService.complete(id, actor.userId());
        redirectAttributes.addFlashAttribute("notice", "Task completed.");
        return "redirect:/tasks/" + id;
    }
}
```

Application service:

```java
@Service
public class TaskApplicationService {
    private final TaskRepository taskRepository;
    private final TaskAccessPolicy accessPolicy;
    private final Clock clock;

    public TaskApplicationService(
            TaskRepository taskRepository,
            TaskAccessPolicy accessPolicy,
            Clock clock) {
        this.taskRepository = taskRepository;
        this.accessPolicy = accessPolicy;
        this.clock = clock;
    }

    @Transactional
    public void complete(long taskId, long actorId) {
        Task task = taskRepository.findById(taskId)
                .orElseThrow(() -> new TaskNotFoundException(taskId));

        accessPolicy.checkCanComplete(actorId, task);
        task.complete(clock.instant());
    }
}
```

Domain Model:

```java
@Entity
public class Task {
    @Id
    private Long id;

    private String title;

    private Instant createdAt;

    @Enumerated(EnumType.STRING)
    private TaskStatus status;

    private Instant completedAt;

    public void complete(Instant now) {
        if (status == TaskStatus.CANCELLED) {
            throw new InvalidTaskTransitionException();
        }

        if (status == TaskStatus.COMPLETED) {
            return;
        }

        if (status != TaskStatus.IN_PROGRESS) {
            throw new InvalidTaskTransitionException();
        }

        status = TaskStatus.COMPLETED;
        completedAt = now;
    }
}
```

Repository:

```java
public interface TaskRepository extends JpaRepository<Task, Long> {
}
```

This design has fewer layers, yet every component has a clear reason to exist:

- Controller translates the HTTP request into a use case call and chooses the redirect.
- Application service orchestrates loading the aggregate, checking permissions, and managing the transaction.
- Domain Model protects state-transition rules.
- Repository provides data access.

If an application uses Spring Data JPA directly, the repository interface is already a data-access abstraction. There is no need to create an extra `TaskRepositoryAdapter` just to forward `repository.findById()` and `repository.save()` when there is no conversion boundary or technology to isolate.

The example assumes `Task` is a managed entity inside a JPA transaction; state changes are flushed by dirty checking on commit, so calling `save()` again is not strictly necessary. If an application's repository uses a different aggregate or persistence style, saving may differ.

## 6. Not Every Endpoint Needs Another Service

An application service is useful when it represents a use case or transaction boundary. Yet if an endpoint performs a simple query with no rules, does not combine multiple data sources, and does not need an independent application boundary, creating a service solely to forward calls may be unnecessary.

For example, an internal page reading a projection:

```java
public interface TaskListRow {
    Long getId();
    String getTitle();
    TaskStatus getStatus();
}

// Add this projection method to the TaskRepository declared above.
List<TaskListRow> findAllProjectedByOrderByCreatedAtDesc();
```

In a small application, the Controller can invoke the projection directly:

```java
@Controller
@RequestMapping("/tasks")
class TaskListController {
    private final TaskRepository taskRepository;

    TaskListController(TaskRepository taskRepository) {
        this.taskRepository = taskRepository;
    }

    @GetMapping
    String list(Model model) {
        model.addAttribute(
                "tasks", taskRepository.findAllProjectedByOrderByCreatedAtDesc());
        return "tasks/list";
    }
}
```

This is a deliberate choice for a simple, read-only, screen-specific query. It trades the Controller knowing about the Spring Data repository to avoid a pass-through layer. Once the query requires authorization, multi-condition filtering, reuse across clients, caching, transactions, or business policies, extract an appropriate query service/use case.

There is no rule saying a Controller must never depend on a Repository. What matters is preventing Controllers from becoming where business logic executes or coupling to persistence in ways that break boundaries the system actually needs.

## 7. Distinguishing Classes That Are Commonly Over-Created

A class's name does not determine its value. Look at its concrete responsibility.

| Component | Should Exist When | May Be Unnecessary When |
|---|---|---|
| Application Service | Represents a use case, coordinates components, transactions, actors, or application policies | Merely forwards one call without adding a boundary |
| Domain Service | Business rule does not naturally belong to a single entity/value object | Merely wraps a field assignment or repository call |
| Repository | Queries and saves aggregates, isolates persistence | Framework repository already fits and a wrapper only forwards |
| Facade | Simplifies a complex subsystem or coordinates multiple use cases | Acts as an alias for a single service |
| Mapper/Assembler | Substantial conversion between models, shared mapping rules, or explicit control needed | Copies 2–3 fields in one place with no custom logic |
| Adapter | Translates external protocols, schemas, or dependencies to internal models | Performs no translation and creates no dependency boundary |
| Interface/Port | Needed for dependency inversion, multiple implementations, boundary mocks, or module protection | Exists only because of a "every class needs an interface" convention |
| Manager/Helper/Processor | Has a specialized responsibility with an accurate name | Used as a generic name for a forwarding class or arbitrary logic bucket |

A class can start simple and evolve when requirements emerge. There is no need to anticipate every future change upfront with an interface or wrapper.

## 8. When Is an Application Service Actually Useful?

An application service is not just a class sitting between Controller and Repository. It represents an application-level use case.

A service adds value when it needs to do one or more of the following:

- Load one or more aggregates and coordinate an action.
- Define a transaction boundary for the entire operation.
- Check permissions based on actor and resource.
- Invoke domain policies or domain services.
- Coordinate repositories with external services.
- Write outbox events or record audit events per policy.
- Standardize use case outcomes across multiple adapters such as HTML Controllers, REST Controllers, message consumers, or scheduled jobs.

For instance, creating an order may need to check inventory, apply pricing policies, create the order, record a payment intent, and emit an event. The application service is the right place to coordinate those steps, while the Controller simply translates request data and returns the response.

If a service has only one method `return repository.findById(id);`, ask whether it establishes a genuine use case boundary or merely adds a layer to satisfy an architectural diagram. For simple queries, a projection or repository may suffice; if the service enforces permissions, transactions, or query policies, it has a clearer justification.

## 9. Domain Services Are Not Where Everything Goes Either

Another mistake happens when thinning the Controller pushes all logic into a giant `TaskService` class. The service then becomes a "God Service".

Place behavior where it belongs:

- State-dependent rules of a task usually belong in `Task`.
- Values with their own rules such as `Money` or `DateRange` can be value objects.
- Rules coordinating multiple objects that do not belong naturally to one entity can be domain services or policies.
- Request orchestration, transactions, and dependencies belong in application services.
- HTTP binding, redirects, and Views belong in Controllers.

For example, `Task.complete()` protects state rules itself. `TaskApplicationService.complete()` looks up the task, checks the actor, calls the behavior, and sets the transaction. The two methods have distinct responsibilities, making this a meaningful separation.

Do not create `TaskCompletionManager`, `TaskCompletionProcessor`, and `TaskCompletionHelper` if all three simply forward the same `complete()` call.

## 10. Interfaces and Implementations Do Not Always Need to Come in Pairs

A common pattern:

```java
public interface TaskService {
    Optional<Task> findById(long id);
}

@Service
public class TaskServiceImpl implements TaskService {
    private final TaskRepository repository;

    public TaskServiceImpl(TaskRepository repository) {
        this.repository = repository;
    }

    @Override
    public Optional<Task> findById(long id) {
        return repository.findById(id);
    }
}
```

An interface helps when it defines a stable port that another module depends on, has multiple adapters/implementations, or is needed for dependency inversion. Yet if the interface merely duplicates every public method of a single class with no substitution need or module boundary, it can add extra files without meaningfully reducing coupling.

Spring can inject a concrete class directly via its constructor. If a second implementation or port split arises later, the interface can be extracted when the real need arrives.

Do not confuse mockability as the sole reason to create an interface. Mockito can mock non-final classes in many setups; more importantly, tests should focus on behavior and boundaries that need isolation rather than creating abstractions just so a test framework can run.

## 11. Repository Wrappers Can Obscure Rather Than Isolate Persistence

Spring Data JPA repositories already provide an abstraction over storage operations. A wrapper class like the following usually creates no value:

```java
@Repository
class TaskRepositoryAdapter {
    private final SpringDataTaskRepository delegate;

    Optional<TaskEntity> findById(long id) {
        return delegate.findById(id);
    }
}
```

If the adapter does not translate entities into domain models, change query semantics, combine multiple data sources, or protect a module boundary, it only renames the call.

Adapters make sense in Hexagonal architecture or when you need to:

- Translate from a persistence schema to domain objects.
- Combine multiple tables or data sources behind one domain contract.
- Isolate an external library or system API.
- Implement alternative storage strategies unknown to the core.
- Shield business modules from framework dependencies.

In those cases, let the interface express domain/application needs while the implementation resides in infrastructure. If a project accepts depending on Spring Data JPA in the application layer, using the repository interface directly can be a simple, sensible choice.

## 12. Dedicated Mapper or Inline Mapping?

Mappers are useful when converting between models with different structures or rules. However, not every DTO needs its own mapper class.

Small mappings used in only one place can be written inline at the query/service:

```java
TaskListItem item = new TaskListItem(
        task.getId(),
        task.getTitle(),
        task.getStatus().name());
```

When mapping is complex, reused across multiple use cases, involves null/default/enum rules, needs isolated testing, or uses MapStruct, a dedicated mapper can make the code clearer:

```java
@Mapper(componentModel = "spring")
public interface TaskResponseMapper {
    TaskResponse toResponse(Task task);
}
```

Do not build a chain of `FormMapper -> CommandMapper -> DomainMapper -> EntityMapper -> ResponseMapper` if each step just copies the same fields without changing meaning. Convert at boundaries where the model genuinely changes.

## 13. DTOs for Every Layer Can Create Unnecessary Overhead

DTOs help separate contracts and restrict data. Yet creating a new type for every hop between two classes can fill the system with near-identical records:

```text
CreateTaskForm
CreateTaskRequestDto
CreateTaskServiceInput
CreateTaskCommandDto
CreateTaskDomainInput
CreateTaskEntityData
CreateTaskResponseDto
```

Not every name in that list is wrong. A form object and an API request DTO may differ because they serve different clients. A command may differ from a request DTO because it expresses business intent. Entities have their own structure and lifecycle. Response DTOs may expose only a subset of data.

Yet if two types share the same meaning, fields, and lifecycle, duplicating them creates repetitive mapping and forces editing many files whenever a field changes. Differentiate DTOs by real boundaries, not by how many layers the data passes through.

## 14. Do Not Split Layers Just to Make Tests Easy to Mock

A long chain of abstractions often leads to interaction-heavy tests:

```java
given(taskFacade.complete(42L)).willReturn(result);
given(taskService.complete(42L)).willReturn(result);
given(taskManager.complete(42L)).willReturn(result);
given(repositoryAdapter.complete(42L)).willReturn(result);
```

Tests end up mocking every forwarding layer to step through a single action. They verify the current call structure rather than the behavior users rely on.

A cleaner design enables testing at meaningful boundaries:

- Unit tests on `Task.complete()` verify state rules.
- Unit tests on `TaskApplicationService` verify orchestration, permissions, and transactional collaborators when needed.
- MVC tests verify routes, binding, status codes, redirects, or responses.
- Integration tests verify Repositories and transactions against the database.

You do not need separate unit tests for a class containing one line `return dependency.call()`, unless that class has a specific contract or behavior to protect. Tests should verify what can go wrong, not the count of classes present.

## 15. Transaction Boundaries Are a Good Reason for an Application Service

A use case may update multiple aggregates or tables. If each repository call runs its own separate transaction, the overall operation can end up partially saved if a later step fails.

For example, completing a task while recording history and creating an outbox event. An application service can define the transaction for the database changes:

```java
@Transactional
public void complete(long taskId, long actorId) {
    Task task = taskRepository.findById(taskId)
            .orElseThrow(() -> new TaskNotFoundException(taskId));
    accessPolicy.checkCanComplete(actorId, task);
    task.complete(clock.instant());
    historyRepository.save(TaskHistory.completed(taskId, actorId));
    outboxRepository.save(TaskCompletedEvent.from(task, actorId));
}
```

Here the Service is not a pass-through. It defines a use case and a meaningful transaction boundary. There is no need to add a `TaskTransactionManager` just to call this method, unless that class actually manages a distinct shared transaction policy.

For external side effects such as sending emails or calling payment gateways, a database transaction cannot roll back external systems. You can write an outbox record within the transaction and process it via a worker. A worker/outbox processor is a separate component with a real reason to exist: it handles delivery, retries, and deduplication.

## 16. Split by Reason to Change, Not by Verb in Method Names

A class-naming approach that easily leads to bloat is creating one class per action:

```text
TaskCreateHandler
TaskUpdateHandler
TaskDeleteHandler
TaskCompleteHandler
TaskReopenHandler
```

This is not automatically wrong. Dedicated command handlers can be useful in CQRS systems, message processing, or use cases with independent lifecycles. Yet if those classes merely delegate to the same service without distinct policies, they create extra navigation hops.

Group by responsibility and reason to change:

- An application service can hold related use cases for the same aggregate.
- A query service can group read queries by screen needs.
- A policy can be extracted when a rule is shared across flows or configured independently.
- A dedicated adapter can be extracted when external integrations change independently of business logic.

There is no mandatory maximum number of methods for a service. When a service becomes hard to understand because it serves unrelated groups of reasons to change, split along those groups.

## 17. Package by Layer or by Feature?

Adding unnecessary intermediate layers often accompanies overly layer-heavy package structures:

```text
controller/
service/
manager/
facade/
processor/
repository/
mapper/
dto/
```

In large apps, readers must jump across many folders to understand a single feature. Organizing by feature keeps related components together:

```text
tasks/
  web/
    TaskPageController.java
    CreateTaskForm.java
  application/
    TaskApplicationService.java
    TaskQueryService.java
  domain/
    Task.java
    TaskStatus.java
  infrastructure/
    JpaTaskRepository.java
```

This is just one option. Small projects can use simpler packages. What matters is not creating a package merely because a new class needs somewhere to live; keep a structure that helps readers locate a feature's behavior and boundaries.

## 18. When Should a New Class Be Extracted?

Before creating a class, check a few questions:

| Question | If the Answer Is "Yes" | If the Answer Is "No" |
|---|---|---|
| Does the class have a distinct responsibility describable in one specific sentence? | There is a reason to split | You may be splitting superficially |
| Does it own a rule or policy that must be protected? | It may be an appropriate Model, policy, or service | It may just be forwarding |
| Does it define a transaction or use case boundary? | An application service adds value | A repository wrapper may be premature |
| Does it isolate an external dependency or volatile technology? | An adapter/port may make sense | An interface/adapter may be ceremony |
| Do multiple callers share behavior with the same meaning? | A shared component may help | Avoid speculative abstractions |
| Can its behavior be tested independently and meaningfully? | Splitting may create a good seam | Testing a one-line delegate has low value |
| Does splitting make modules know less about other details? | Reduces coupling | May just scatter coupling across more files |

Not every answer needs to be "yes". One strong, clearly stated reason can justify a dedicated class.

## 19. Refactoring from an Over-Layered Design to a Right-Sized Structure

If a use case passes through too many layers, you do not have to rewrite the entire system. Refactor step by step:

1. Trace the actual path from Controller to database or external system.
2. Note what each class currently does, ignoring class names.
3. Mark classes that merely forward calls versus classes holding real logic.
4. Move business rules to the appropriate Model, policy, or application service.
5. Place transactions at the use case boundary if the operation requires atomicity.
6. Merge pass-through classes that lack distinct contracts.
7. Keep adapters or interfaces when they guard a genuine dependency boundary.
8. Adjust tests to verify behavior instead of internal call chains.
9. Run relevant unit, MVC, and integration tests.
10. Measure complexity after refactoring: navigation hops, intermediate types, and ease of locating rules.

Good refactoring does not necessarily minimize class count to the bare minimum. The goal is for every remaining class to have an easily explained reason to exist.

## 20. Common Pitfalls

| Mistake | Consequence | Improvement |
|---|---|---|
| Treating thin Controller as a Controller allowed zero logic | Extra classes created just to move a few lines | Keep HTTP handling in Controller; move meaningful business rules to Model/Service |
| One Service per method | Many overlapping classes and hard-to-find use cases | Group by use case and reason to change |
| Creating a Facade just to call one Service | Adds one more navigation hop | Remove class if there is no orchestration or separate API |
| Creating an interface for every implementation | More files with no substitution boundary | Create ports/interfaces only when dependency inversion or multiple implementations are needed |
| Wrapping Spring Data Repositories with wrappers that preserve identical semantics | Coupling remains while adding indirection | Use the repository directly or create an adapter performing real translation |
| Dumping all logic into a God Service | Service becomes hard to understand and test | Place behavior in aggregates, value objects, policies, or specialized services |
| Creating DTOs for every internal call | Repetitive mapping and bloated data models | Split DTOs along real communication boundaries |
| Extracting a Mapper for a few simple assignments | Increases ceremony | Map inline; extract when mapping has rules or reuse |
| Mocking every intermediate layer | Tests couple to structure rather than behavior | Test at meaningful boundaries |
| Organizing packages by class-name suffix | Features scattered across many folders | Consider packaging by feature and responsibility |

## 21. Checklist for Keeping Controllers Thin Without Over-Engineering

When designing an MVC endpoint, ask yourself:

1. Is the Controller handling HTTP, binding, validation, and selecting the response?
2. Are business rules located in the appropriate Model or policy?
3. Is an application service genuinely orchestrating a use case or transaction?
4. Is any class simply calling a dependency without adding responsibility?
5. Do interfaces protect real module or dependency boundaries?
6. Do repository wrappers alter query semantics or data models?
7. Are DTOs separated because contracts differ, or just because each layer wanted a new name?
8. Do tests verify behavior, data, and responses rather than delegate chains?
9. Can a newcomer trace the request flow and find business rules quickly?
10. If an intermediate class were removed, would any policy, atomicity, or substitutability be lost?

Thin controller is a principle about placing responsibilities in the right spots, not a contest to minimize line counts in Controllers. An MVC application usually needs only the boundaries that genuinely separate web protocols, use cases, business rules, and storage. Application services, domain services, repositories, mappers, facades, or adapters can all be useful when they own a distinct responsibility. When they merely forward calls, collapse them. Good design keeps enough structure to protect rules and allow independent change, while sparing readers from stepping through layers that add no new information.
