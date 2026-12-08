# Moving Data Access to the Responsible Layer

In an MVC application, the Controller receives requests, validates data at the protocol boundary, invokes an application action, and selects a response or View. The View presents prepared data. The Model holds state and business rules. If the Controller writes SQL directly, calls `EntityManager`, accesses `JpaRepository`, or if templates load lazy relationships themselves, these responsibilities become mixed.

When data access is scattered across Controllers, Views, and Domain Models, a database change can force edits across many places. It becomes hard to test business logic without spinning up a database; transactions lack clear boundaries; repeated queries can cause N+1 issues; and persistence data can easily leak directly to the UI.

Improve the design by moving read/write operations to the component that owns that responsibility: Repository/DAO or persistence adapters perform storage access; Application Services/use cases orchestrate business logic and define transactions; Controllers convert requests into commands/queries and results into responses; Views receive only presentation data. The Domain Model still protects invariants and domain behavior, without needing to know HTTP, templates, or SQL details.

## Defining Each Layer's Responsibility Properly

An MVC flow can be divided into the following responsibilities:

| Component | Responsibility for Data | What It Should Not Do |
|---|---|---|
| Controller | Receive requests, bind/validate, get actor from trusted context, invoke use case, choose response | Write SQL, open transactions manually, contain complex queries, or decide database mappings |
| Application Service / Use Case | Orchestrate read/write operations, check use-case-level permissions, define transactions, invoke Model/ports | Hold JDBC/JPA details directly or return persistence entities to the View |
| Domain Model | Protect invariants, perform state transitions, enforce business rules | Depend on `HttpServletRequest`, templates, `EntityManager`, or open database connections itself |
| Repository / DAO / Persistence Adapter | Read, save, update, and translate data via storage mechanisms | Decide UI flow or own the entire use case |
| Query Service / Read Adapter | Produce read data tailored for screens/APIs, projections, filtering, and pagination | Bypass access permissions or decide domain write behavior |
| View / Template | Display prepared DTOs/View Models | Call repositories, run SQL, fetch data itself, or mutate domain state |

Not every project needs every single class or interface. In a small application, concrete application services and repositories may suffice. What matters is that every query and write operation has a clear owner that can be tested and changed independently.

## Looking at Data Flow Through MVC

```mermaid
flowchart TD
    A[HTTP Request] --> B[Controller]
    B -->|Command / Query| C[Application Service]
    C --> D[Domain Model / Policy]
    C -->|Repository Port| E[Persistence Adapter]
    E --> F[(Database)]
    F --> E
    E --> C
    C -->|DTO / Result| B
    B -->|View Model or Response DTO| G[View / JSON Response]
```

In architectures using dependency inversion, the Application Service depends on an abstraction like `TaskRepository`; a JPA/JDBC adapter implements that abstraction. Runtime calls flow from service to adapter, yet the application layer's source dependencies do not need to depend on Spring Data or specific SQL.

For simple applications, the application service may depend directly on a Spring Data repository if the project accepts framework coupling. When domain/application must be decoupled from infrastructure, place ports on the inside and persistence adapters on the outside. Do not add interfaces merely to increase file count; an interface is valuable when it establishes a dependency boundary or a replaceable contract.

## Why Controllers Should Not Access the Database Directly

The Controller is an HTTP adapter. Its job is to translate protocol calls into application calls. If a Controller queries data directly, it typically ends up needing to know:

- which entity is stored in which table;
- which relationships need fetching;
- how the ORM handles pagination and filtering;
- which transaction needs to be opened;
- how to handle optimistic locks and constraints;
- how to convert entities into JSON or View Models.

That knowledge couples the Controller to persistence. A use case invoked from web, desktop, scheduler, or message consumer could end up reimplemented because query and orchestration logic are tied to HTTP.

### Example of a Controller Accessing a Repository Directly

```java
@Controller
@RequestMapping("/tasks")
public class TaskController {
    private final TaskJpaRepository tasks;

    public TaskController(TaskJpaRepository tasks) {
        this.tasks = tasks;
    }

    @GetMapping
    public String list(Model model) {
        List<TaskEntity> rows = tasks.findAll();
        model.addAttribute("tasks", rows);
        return "tasks/list";
    }

    @PostMapping("/{id}/complete")
    public String complete(@PathVariable long id) {
        TaskEntity task = tasks.findById(id).orElseThrow();
        task.setStatus("COMPLETED");
        tasks.save(task);
        return "redirect:/tasks";
    }
}
```

The code looks short, yet the Controller is deciding persisted state directly. It can bypass the condition that only `IN_PROGRESS` tasks can be completed, actor permissions, audits, domain events, and the use case transaction. `findAll()` can also load too many records or expose entities with lazy relationships to templates.

### Moving Data Access into Use Cases

```java
@Controller
@RequestMapping("/tasks")
public class TaskController {
    private final ListTasksQuery listTasks;
    private final CompleteTaskUseCase completeTask;

    public TaskController(
            ListTasksQuery listTasks,
            CompleteTaskUseCase completeTask) {
        this.listTasks = listTasks;
        this.completeTask = completeTask;
    }

    @GetMapping
    public String list(
            @AuthenticationPrincipal AppPrincipal principal,
            Model model) {
        model.addAttribute("tasks", listTasks.handle(principal.userId()));
        return "tasks/list";
    }

    @PostMapping("/{id}/complete")
    public String complete(
            @PathVariable long id,
            @AuthenticationPrincipal AppPrincipal principal,
            RedirectAttributes redirectAttributes) {
        completeTask.handle(new CompleteTaskCommand(
                new TaskId(id), principal.userId()));
        redirectAttributes.addFlashAttribute("message", "Task completed");
        return "redirect:/tasks";
    }
}
```

The Controller does not know whether queries run via JPA, JDBC, or another API. It only knows the use case contracts. `AppPrincipal` represents the authenticated identity; the actor is taken from the security context, not an arbitrary `userId` from a form. The use case must still verify the user has permission on the task.

## Moving Read Queries into a Query Service or Repository

Not every read operation needs to load a full aggregate. List screens typically need a few display fields; detail screens may need data aggregated from multiple sources. Design queries around read needs instead of always calling `findAll()` and letting the Controller or View filter.

A query service can return a DTO:

```java
public record TaskRow(
        long id,
        String title,
        String status,
        String assigneeName) {
}
```

```java
public interface ListTasksQuery {
    Page<TaskRow> handle(UserId actorId, Pageable pageable);
}
```

The read adapter can use projections or direct queries to select only the needed columns:

```java
public interface TaskRowProjection {
    Long getId();
    String getTitle();
    String getStatus();
    String getAssigneeName();
}
```

```java
public interface SpringDataTaskQueries
        extends Repository<TaskEntity, Long> {

    @Query("""
        select t.id as id,
               t.title as title,
               t.status as status,
               u.displayName as assigneeName
        from TaskEntity t
        left join t.assignee u
        where t.ownerId = :actorId
        """)
    Page<TaskRowProjection> findRowsForOwner(
            @Param("actorId") long actorId,
            Pageable pageable);
}
```

The application query handler calls the adapter, converts projections into `TaskRow`, and returns to the Controller. This illustrative example must adapt field/entity names and JPQL syntax to the actual model. If authorization is by project/tenant rather than owner, query predicates must reflect the corresponding policy; never omit permission filters just to shorten an example.

### Why Are DTOs/Projections Suitable for Read Screens?

- load only the fields needed for display;
- avoid serializing ORM entities and lazy relationships;
- reduce risk of exposing internal fields;
- keep View/API contracts less coupled to persistence schemas;
- aggregate data without forcing domain entities into the shape of a specific screen.

There is no need to create a DTO for every method if the result is a simple primitive or single value. Create dedicated types when they clarify contracts or prevent persistence details from leaking.

## Moving Write Operations into Application Services and Domain Models

Write operations typically involve multiple steps: load the aggregate, verify actor/permissions, check business conditions, mutate state, and save results. The Application Service coordinates the steps; the Domain Model protects invariants; the Repository persists the aggregate.

```java
public interface TaskRepository {
    Optional<Task> findById(TaskId id);
    void save(Task task);
}
```

```java
public record CompleteTaskCommand(TaskId taskId, UserId actorId) {
}
```

```java
public interface CompleteTaskUseCase {
    void handle(CompleteTaskCommand command);
}
```

```java
@Service
public class CompleteTaskService implements CompleteTaskUseCase {
    private final TaskRepository tasks;
    private final TaskAccessPolicy accessPolicy;

    public CompleteTaskService(
            TaskRepository tasks,
            TaskAccessPolicy accessPolicy) {
        this.tasks = tasks;
        this.accessPolicy = accessPolicy;
    }

    @Override
    @Transactional
    public void handle(CompleteTaskCommand command) {
        Task task = tasks.findById(command.taskId())
                .orElseThrow(TaskNotFoundException::new);
        accessPolicy.ensureCanComplete(command.actorId(), task);
        task.complete();
        tasks.save(task);
    }
}
```

In the example, `Task.complete()` checks domain state itself. `TaskAccessPolicy` checks actor permissions per application policy. `@Transactional` sits at the use case boundary so loading, mutating, and saving occur within the same transaction. The Repository does not decide whether a task can be completed; it only provides storage operations.

With JPA, a managed entity in the persistence context may dirty-check automatically and not strictly require calling `save()` after mutation; calling `save()` may still be part of the repository contract or needed by specific adapters. Standardize repository semantics so `save()` does not create the false impression that it always executes SQL immediately.

## Distinguishing Repository, DAO, and Query Service

Terminology varies across projects, but they can be distinguished by purpose:

| Component | Primary Goal | Example |
|---|---|---|
| DAO (Data Access Object) | Encapsulate access operations to a data source or table/record | `JdbcTaskDao.findById()` |
| Repository | Provide an abstraction for retrieving/saving aggregates or domain object collections | `TaskRepository.findById()` and `save()` |
| Query Service | Serve read queries tailored for screen/report needs, usually returning projections/DTOs | `ListTasksQuery.handle()` |
| Persistence Adapter | Implement a port using JPA, JDBC, document store, or API | `JpaTaskRepositoryAdapter` |

A project can use Spring Data repositories directly as DAOs/repositories in simple applications. In layered or hexagonal architectures, repository interfaces usually sit on the application/domain side while adapters sit in infrastructure. There is no need to debate naming once responsibilities, transactions, and dependency directions are clear.

## Separating Storage Interfaces from JPA Implementations

When the application layer should not depend on Spring Data, define a port:

```java
public interface TaskRepository {
    Optional<Task> findById(TaskId id);
    void save(Task task);
}
```

The JPA implementation uses a Spring Data repository and a mapper:

```java
public interface SpringDataTaskRepository
        extends JpaRepository<TaskEntity, Long> {
}
```

```java
@Repository
public class JpaTaskRepositoryAdapter implements TaskRepository {
    private final SpringDataTaskRepository jpa;
    private final TaskMapper mapper;

    public JpaTaskRepositoryAdapter(
            SpringDataTaskRepository jpa,
            TaskMapper mapper) {
        this.jpa = jpa;
        this.mapper = mapper;
    }

    @Override
    public Optional<Task> findById(TaskId id) {
        return jpa.findById(id.value()).map(mapper::toDomain);
    }

    @Override
    public void save(Task task) {
        TaskEntity entity = mapper.toEntity(task);
        jpa.save(entity);
    }
}
```

This is a sketch. You must decide how the mapper handles existing entities so it does not overwrite unrelated fields or drop relationships. With JPA, many applications choose to let domain models also serve as persistence entities or use deliberate aggregate mapping; creating two classes for every table is not mandatory. If separating domain objects and JPA entities, the mapper must preserve IDs, versions, and relationships with proper semantics.

The key point is that the Controller does not depend on `SpringDataTaskRepository`. The application service only calls the `TaskRepository` port; JPA details are isolated inside the adapter.

## Do Not Put Database Access into the View

Templates need data to render, but that data must be prepared beforehand by the Controller/use case. When a View queries directly or touches lazy relationships, execution time and query counts become unpredictable.

Example of what not to do:

```html
<!-- Bad idea: template calls a helper accessing a repository during rendering -->
<span th:text="${taskService.findAssigneeName(task.id)}"></span>
```

Every row can fire a separate query; the template hides data access counts and is hard to test in isolation. Return `assigneeName` directly in `TaskRow`/View Model using an appropriate join or query.

### Preparing the View Model Before Rendering

```java
@GetMapping("/{id}")
public String detail(
        @PathVariable long id,
        @AuthenticationPrincipal AppPrincipal principal,
        Model model) {
    TaskDetailsView details = getTaskDetails.handle(
            new TaskId(id), principal.userId());
    model.addAttribute("task", details);
    return "tasks/detail";
}
```

The template only reads properties of `TaskDetailsView`, without needing to know whether they came from one query, multiple tables, or a cache. Data retrieval happens before rendering and can be measured/tested in the query service.

## Transactions Belong at the Use Case Boundary

A transaction defines a group of data operations that must commit or roll back as a unit. In MVC applications, the right boundary is usually the Application Service/use case because it knows the full business action.

For example, placing `@Transactional` on the Controller ties transactions to the HTTP protocol. Placing transactions on individual repository methods can leave multiple operations of one use case in separate transactions. Wrapping the entire request in an overly broad transaction can hold database connections open during View rendering or while waiting on clients.

A generally helpful guideline:

- write use cases use `@Transactional` on the application service method;
- query services use `@Transactional(readOnly = true)` when suited to the persistence provider;
- repositories execute storage operations within caller-managed transactions or defined semantics;
- never keep transactions open while rendering templates, streaming responses, or waiting on users.

`readOnly = true` is a hint to the transaction manager and provider; it is not an absolute security mechanism preventing all write statements. Understand the specific behavior of the database and ORM in use.

### Watch Out for Spring Proxies and Self-Invocation

In default proxy mode, internal calls from one method in the same bean to another method annotated with `@Transactional` usually bypass the proxy, so the annotation on the internally called method may not take effect as expected. Place transactions on public use case boundaries called from other beans, or organize services accordingly. Do not instantiate Spring services manually with `new` and expect annotations to work.

### Do Not Use Transactions to Mask All Consistency Issues

Database transactions do not automatically cover emails, HTTP calls, or message brokers. If a use case saves an order and then calls a payment provider, holding the database transaction open while waiting on the network can exhaust connections and increase lock times. Consider outbox, sagas, or stateful workflows when coordinating across multiple systems.

## Handling N+1 and Lazy Loading at the Right Layer

When a Controller fetches a list of entities and the View accesses lazy relationships per row, the ORM can trigger N+1 queries. For example, one query fetches 100 tasks, then the template accesses `task.assignee.name` and triggers 100 additional queries.

Remedies:

- query services use projection DTOs and required joins;
- repositories use `EntityGraph` or intentional fetch joins;
- paginate and limit data instead of loading everything;
- map DTOs inside a transaction when lazy relations must be accessed;
- avoid serializing entities with bidirectional relationships that cause cycles or unintended loading.

Do not solve N+1 by fetch-joining every relationship at once. Fetching multiple collections can multiply row counts, produce duplicate data, consume memory, or break pagination. Choose fetch plans per use case and inspect actual SQL queries.

## Pagination and Filtering Belong to Queries, Not Views

Views can display the current page and navigation links, yet queries must restrict data on the server side. Do not load entire tables and filter with Java streams or templates when data can grow large.

Example application query accepting `Pageable`:

```java
@Service
public class ListTasksQueryService implements ListTasksQuery {
    private final TaskReadRepository tasks;

    public ListTasksQueryService(TaskReadRepository tasks) {
        this.tasks = tasks;
    }

    @Transactional(readOnly = true)
    @Override
    public Page<TaskRow> handle(UserId actorId, Pageable pageable) {
        Pageable safePageable = PageRequest.of(
                pageable.getPageNumber(),
                Math.min(pageable.getPageSize(), 100),
                Sort.by(Sort.Direction.DESC, "createdAt"));
        return tasks.findRowsVisibleTo(actorId, safePageable);
    }
}
```

In production, also bound page numbers/offsets, allowlist sort fields, and handle invalid page sizes. Never interpolate raw sort strings from requests into SQL. Repositories must enforce permission/tenant predicates in the query or via an equivalent check; Controllers should not filter lists manually after loading data.

## Data Access Permissions Must Be Enforced on the Server

Moving queries into repositories does not automatically guarantee safety. A query like `findById(id)` can return another user's resource if the use case forgets to check permissions. Permissions can be enforced in two complementary ways:

- load the aggregate by ID and invoke a policy verifying the actor has permission;
- design queries with owner/tenant predicates so only records the actor is allowed to see are returned.

The choice depends on business logic and complexity. For commands that mutate state, checking permissions and invariants in the use case/Model remains essential even when queries already filter results. Never rely on hidden buttons in the View or hard-to-guess IDs.

### Tenant Scoping

In multi-tenant systems, tenant context must come from the authenticated identity/session and have membership verified. Do not accept `tenantId` from requests and pass it into queries unverified. You can pass `TenantId` explicitly into query/repository ports so scoping conditions are visible in the contract.

Example:

```java
Optional<Task> findByIdForTenant(TaskId id, TenantId tenantId);
```

This contract makes explicit that reads require tenant scoping. Tests must verify that tenant A cannot read or modify tenant B's data, even when knowing its ID.

## When Is a Model Allowed to Call a Repository?

In some interpretations of MVC or the Active Record pattern, a Model can directly expose read/save methods. For example, an Active Record has `save()` or `findById()`. That is a valid style in certain frameworks and small applications, though it combines domain behavior with persistence.

In a decoupled Domain Model approach, entities usually do not open connections or call repositories themselves. The Application Service retrieves aggregates via repositories, invokes domain behavior, and persists them back. This keeps the Model purer, easier to test, and independent of the database.

There is no single rule across all frameworks saying "Models must never access data." Distinguish clearly:

- **Model as presentation data:** should never query the database itself;
- **Domain Entity/Aggregate:** usually holds rules and state, while external repositories manage persistence;
- **Active Record Model:** may combine persistence with entities by framework design;
- **Application Service:** orchestrates use cases and sets transactions;
- **Repository/DAO:** encapsulates storage operations.

For MVC modules focused on separation of concerns, prefer Controller → Application Service → Repository/Adapter → Database, letting the Domain Model execute business rules.

## Testing After Moving Data Access

Separating data access enables testing each boundary:

| Layer | Test Type | What to Verify |
|---|---|---|
| Domain Model | Unit test | Invariants and state transitions independent of database |
| Application Service | Unit test with fake/mock ports | Proper orchestration order, actor, policies, and use case result |
| Repository Adapter | Integration test with database | Mapping, queries, transactions, constraints, pagination, and locking |
| Controller | MockMvc/controller test | Binding, validation, calling the right use case, and response/redirect |
| View | Template/component test | Renders DTO properly, escapes data, and performs no storage queries |
| Full Flow | Integration/E2E test | Request passes through security, use case, repository, and correct response |

### Unit Testing Application Services

Fake repositories can verify orchestration without a database:

```java
class CompleteTaskServiceTest {
    private final InMemoryTaskRepository tasks =
            new InMemoryTaskRepository();
    private final TaskAccessPolicy accessPolicy = new TaskAccessPolicy();
    private final CompleteTaskService service =
            new CompleteTaskService(tasks, accessPolicy);

    @Test
    void completesTaskWhenActorCanAccessIt() {
        Task task = Task.startNew(new TaskId(10), new UserId(7));
        task.start();
        tasks.save(task);

        service.handle(new CompleteTaskCommand(
                new TaskId(10), new UserId(7)));

        assertThat(tasks.findById(new TaskId(10)).orElseThrow().status())
                .isEqualTo(TaskStatus.COMPLETED);
    }
}
```

This is an illustrative example; factories and repositories in tests must match the project's real APIs. This unit test verifies rules and orchestration with a fake repository. It does not prove SQL statements, JPA mappings, or real transactions work properly; those parts require integration tests.

### Integration Testing Repositories

For repository adapters, use a compatible test database to verify:

- queries return expected records and projections;
- tenant/owner predicates are not missing;
- pagination and sorting produce stable results;
- relationships are fetched as planned;
- constraints and optimistic locking work;
- transactions roll back when a use case fails.

H2 can be helpful for fast tests, yet differs from PostgreSQL/MySQL in data types, locking, SQL dialect, and execution plans. For database-specific behaviors, use Testcontainers or a compatible database environment.

### Testing Controllers Without a Real Repository

MockMvc tests can replace use cases with mocks/fakes to verify the Controller forwards requests properly:

```java
mockMvc.perform(post("/tasks/10/complete")
        .with(user(appPrincipal))
        .with(csrf()))
    .andExpect(status().is3xxRedirection())
    .andExpect(redirectedUrl("/tasks"));

verify(completeTask).handle(
        new CompleteTaskCommand(new TaskId(10), new UserId(7)));
```

The example requires configuring MockMvc, Spring Security test support, and an appropriate principal. Controller tests do not need to check how many times a repository was called; that belongs to application service/adapter tests. Controller tests verify the protocol and the contract for calling the use case.

## Design Mistakes When Moving Data Access

- **Merely moving repository fields from Controller to a `CommonService` class:** responsibilities remain unclear if the service becomes a dumping ground for every query and rule. Split by use case or capability.
- **Repositories holding all business logic:** repositories should not decide whether an order can be completed. Leave decisions to use cases/Models.
- **Domain Models calling the database directly:** entities become hard to construct and test, and transactions become hidden. Move persistence out to repositories unless intentionally using Active Record.
- **Views accessing lazy relations:** rendering triggers unexpected queries. Prepare DTOs/projections before rendering.
- **Controllers returning JPA entities:** exposes persistence structure, lazy loading, and sensitive fields. Use response DTOs/View Models.
- **Using `findAll()` for large list pages:** wastes memory and time. Paginate and query only needed fields.
- **Placing transactions around the entire request:** transactions can span rendering or client waits. Place them at the use case boundary.
- **Placing transactions on individual repository methods without considering the use case:** multiple writes may fail to share one transaction. Define transactions around application actions.
- **Forgetting owner/tenant predicates:** moving queries to repositories can still leak cross-tenant data. Enforce permissions in queries and use cases.
- **Creating interfaces for every tiny repository:** adds layers without creating boundaries. Only introduce ports when they bring architectural or testing value.
- **Assuming `save()` always issues SQL immediately:** JPA uses dirty checking and lifecycle flushing. Understand persistence context semantics.
- **Not testing real queries:** green service unit tests do not prove SQL is valid. Supplement with repository integration tests.

## Process for Refactoring a Controller Accessing the Database

When spotting a Controller calling repositories or writing queries, migrate gradually:

1. **Identify the use case:** which read or write action is the Controller serving?
2. **Specify required data:** identify request, actor, result, and business errors.
3. **Create an application port/use case:** e.g., `ListTasksQuery` or `CompleteTaskUseCase`.
4. **Move orchestration out of the Controller:** load data, check permissions, call the Model, and save inside the service.
5. **Move queries into repository/query adapters:** choose aggregates, projections, or DTOs as appropriate.
6. **Define transaction boundaries:** place transactions on use cases; avoid keeping transactions open across rendering.
7. **Prepare presentation data:** return DTOs/View Models without letting templates touch persistence directly.
8. **Keep the Controller thin:** bind, build command/query, invoke use case, and choose response.
9. **Write tests along boundaries:** Model/service unit tests, repository integration tests, controller tests, and regressions.
10. **Re-measure:** check query counts, latency, loaded row counts, and blast radius.

You do not need to refactor every Controller at once. Pick one flow with repeated queries or critical rules, migrate it cleanly, and use that structure as a pattern for subsequent flows.

## Review Checklist

- Controller does not write SQL/JPA queries or operate repositories directly when architecture routes through use cases.
- Views/templates do not invoke repositories, data-access services, or unexpected lazy loads.
- Application Services are named after use cases and orchestrate business steps properly.
- Domain Models hold invariants and do not depend on HTTP/UI.
- Repository/DAO/persistence adapters encapsulate storage access.
- Read queries return projections/DTOs tailored to screen needs.
- Persistence entities are not returned directly to APIs/Views when inappropriate.
- Transactions sit at application action boundaries.
- Queries include pagination, limits, and appropriate owner/tenant predicates.
- No N+1 queries caused by templates or mappers traversing lazy relationships.
- Tests clearly distinguish unit tests from database integration tests.
- Changes do not weaken authentication, authorization, or auditing.

## Self-Assessment Questions

1. Why should a Controller not call `JpaRepository` directly for every operation?
2. How does a Repository differ from an Application Service in responsibility?
3. When should a screen use projections or DTOs instead of loading full aggregates?
4. Why can templates accessing lazy relationships cause N+1 queries?
5. Should transactions wrap use cases or individual HTTP requests? Why?
6. Is `readOnly = true` a mechanism that blocks all write statements?
7. When should repository ports live in the application/domain layer?
8. How do you enforce owner/tenant scoping on data queries?
9. What do service unit tests prove, and what do they not prove, about SQL/JPA?
10. When is Active Record a deliberate choice, and when should repositories be separated?

Moving data access to the responsible layer keeps MVC boundaries clean: the Controller translates requests into use cases; the Application Service orchestrates and manages transactions; the Domain Model protects rules; the Repository/DAO/adapter works with the database; and the View receives prepared presentation data. When queries are designed for read needs, writes go through use cases, and boundaries are tested independently, applications can evolve persistence more easily, avoid unexpected queries, and keep business rules consistent across multiple UI channels.
