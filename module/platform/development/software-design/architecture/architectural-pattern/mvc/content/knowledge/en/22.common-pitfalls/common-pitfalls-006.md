# Overusing Base Classes and Shared Components

When an MVC application has many Controllers, Views, and Models, teams often try to eliminate duplicate code by creating base classes or shared components. A `BaseController` might centralize error handling, fetch the current user, and add common data to the View; a `BaseEntity` might hold IDs, creation timestamps, and modifiers; a fragment might reuse a search bar or form; a `BaseService` might provide CRUD operations for multiple use cases.

Reuse is necessary, yet premature or overly broad abstraction can make the architecture harder to understand. Subclasses must know too many parent details, a small change in a shared component can affect dozens of screens, and rules specific to individual use cases get forced into a generic API. Duplication drops, but coupling rises.

In MVC, responsibilities must remain clear: the Controller coordinates requests, the Model protects state and business rules, and the View presents data. A base class or shared component is only valuable when it encapsulates a genuinely stable responsibility, exposes a small contract, and is used in the same way by multiple callers. If two pieces of code only look similar syntactically while differing in meaning or reason to change, they should not necessarily be shared.

## Identifying Common Forms of Overuse

| Form of Overuse | Symptom | Consequence |
|---|---|---|
| Oversized Base Controller | Holds services, repositories, helpers, auth logic, mapping, and error handling for all Controllers | Child Controllers carry hidden dependencies and request flows become hard to follow |
| Inheriting to share a few lines of code | Subclass extends parent just to call a helper or read a field | Type relationship is misused; parent changes cause unexpected impact |
| Bloated Base Model/Base Entity | Every entity must carry the same fields, states, or lifecycles even when the domain does not require them | Domain model is forced into persistence/framework molds and carries irrelevant data |
| Generic CRUD Service | Every use case is squeezed into generic `create/update/delete/findAll` | Business rules and access permissions are hidden behind a generic API |
| Overly smart shared View fragment | Fragment accesses data itself, decides permissions, or contains many page-specific branches | View depends backward on business logic and becomes hard to reuse |
| Shared utility as a catch-all | A `CommonUtils` or `AppHelper` accumulates dozens of unrelated methods | Hard to name, test, and change safely |
| Single-use abstraction | An interface, factory, or hierarchy has only one implementation and no clear need for substitution | Increases class count and indirection without reducing coupling |

What they share is that a component is labeled "shared" merely because many places can access it, not because those places genuinely require the same contract.

## Inheritance and Reuse Are Not the Same Thing

Inheritance expresses an "is-a" relationship: a subclass can be used wherever the superclass is expected while preserving its contract. Code reuse is only a possible side benefit of inheritance, not sufficient justification for creating a parent-child relationship.

For example, `AdminTaskController extends BaseController` does not necessarily mean an `AdminTaskController` is a kind of `BaseController` in the domain model. Perhaps the subclass only wants `currentUser()` or `addFlashMessage()`. In that case, constructor dependency, a collaborator, or a small abstraction expresses intent far better.

### Signs of an Improper Inheritance Relationship

- Subclasses have to override parent methods just to disable inappropriate behavior.
- The parent class has many hooks like `beforeCreate`, `afterCreate`, `prepareAdminModel`, or `configureForMobile` because each subclass needs a different variant.
- Parent methods rely on `protected` fields that subclasses mutate on their own.
- Subclasses cannot substitute for the parent without causing surprises.
- The parent class changes for many unrelated reasons.
- Understanding one action requires reading the parent class, subclass, and multiple intermediate classes.

These are signs of violating or weakening the Liskov Substitution Principle (LSP), encapsulation, and separation of responsibilities. Not every override is wrong; the issue is whether the subclass upholds the contract published by the parent class.

## Base Controller Turning into a Dumping Ground for Logic

A pattern often seen in Spring MVC apps is creating a `BaseController` for Controllers to extend. Initially it holds one small helper, then gradually adds repositories, user services, permission services, mappers, message sources, audit services, and numerous protected methods.

Example of a problematic design:

```java
public abstract class BaseController {
    @Autowired
    protected TaskRepository taskRepository;

    @Autowired
    protected UserRepository userRepository;

    @Autowired
    protected PermissionService permissionService;

    @Autowired
    protected AuditService auditService;

    protected User currentUser() {
        return (User) SecurityContextHolder.getContext()
                .getAuthentication().getPrincipal();
    }

    protected void prepareCommonModel(Model model) {
        model.addAttribute("currentUser", currentUser());
        model.addAttribute("pendingTasks", taskRepository.countPending());
    }
}

@Controller
public class TaskController extends BaseController {
    @GetMapping("/tasks")
    public String list(Model model) {
        prepareCommonModel(model);
        model.addAttribute("tasks", taskRepository.findAll());
        return "tasks/list";
    }
}
```

Subclasses have access to all `protected` fields, so they can query the database or call the permission service at will. The true dependencies of `TaskController` are hidden in the parent class. A Controller that only needs to read a task list ends up inheriting audit and user repositories too. Whenever `prepareCommonModel()` changes, many pages can be affected even if they do not need the new data.

Field injection also hides dependencies from constructors and makes isolated testing harder. Accessing `SecurityContextHolder` directly in the parent class also ties Controllers to one specific authentication mechanism.

### Sharing by Responsibility Instead of Inheritance

If multiple pages need shared display data, create a component with a narrow contract to provide that exact data. If current user information is needed, obtain the principal at the security boundary or use a dedicated abstraction. If HTTP error handling is needed, use `@ControllerAdvice`. If permission checks are needed, place policies in the application/domain layer or use method security within the appropriate scope.

Example Controller declaring dependencies explicitly:

```java
@Controller
@RequestMapping("/tasks")
public class TaskController {
    private final ListTasksQuery listTasks;
    private final TaskPageDataProvider pageDataProvider;

    public TaskController(
            ListTasksQuery listTasks,
            TaskPageDataProvider pageDataProvider) {
        this.listTasks = listTasks;
        this.pageDataProvider = pageDataProvider;
    }

    @GetMapping
    public String list(
            @AuthenticationPrincipal AppPrincipal principal,
            Model model) {
        model.addAttribute("pageData", pageDataProvider.forUser(principal.userId()));
        model.addAttribute("tasks", listTasks.handle(principal.userId()));
        return "tasks/list";
    }
}
```

`TaskPageDataProvider` should exist only if the shared data genuinely has a single stable meaning and calculation. If each page needs different data, let each query/use case return the right data for that page rather than building a growing catch-all provider.

## Overusing BaseEntity and Base Classes in the Domain Model

A `BaseEntity` can be useful when multiple entities genuinely share the same identity concept or lifecycle metadata. However, if every class must inherit a base class merely to share `createdAt`, `updatedAt`, `tenantId`, `version`, `softDeleted`, `createdBy`, `updatedBy`, and other fields, the domain model may be forced into storage patterns.

Example:

```java
@MappedSuperclass
public abstract class BaseEntity {
    @Id
    @GeneratedValue
    protected Long id;

    protected Instant createdAt;
    protected Instant updatedAt;
    protected String createdBy;
    protected String updatedBy;
    protected boolean deleted;
    protected Long tenantId;
    @Version
    protected long version;
}
```

Not every entity has the same lifecycle. A `Money` or `EmailAddress` is a value object and needs neither IDs nor audit fields. A configuration record might not support soft delete. An entity belonging to a single tenant might not need `tenantId` exposed on every operation. Inheriting an overly broad `BaseEntity` can inadvertently expose setters or states meaningless to some objects.

### When Is a Base Class Reasonable?

A base class may be appropriate when:

- the parent-child relationship accurately reflects a domain concept or technical contract;
- all subclasses require the exact same invariants and semantics;
- shared behavior is stable and depends little on subclass specifics;
- the parent exposes a small API and does not force subclasses to know internal fields;
- subclasses can substitute for the parent without altering expected outcomes.

For example, a group of persistence entities might use `@MappedSuperclass` for IDs and optimistic versions if every entity in that group shares the same semantics. Still, audit metadata can be handled by an auditing listener or embedded value object; soft delete and tenant scoping must be designed around genuine domain and persistence requirements.

Do not put all technical fields into one class just to avoid repeating a few annotations. A few repeated mapping lines can cost far less than a flawed hierarchy.

## Generic CRUD Services Obscure Use Cases

A `BaseCrudService<T, ID>` typically provides `create`, `update`, `delete`, `findById`, and `findAll`. This pattern can suit simple administrative data, yet easily becomes a problem when used as the foundation for all business features.

Example:

```java
public abstract class BaseCrudService<T, ID> {
    protected abstract JpaRepository<T, ID> repository();

    public T get(ID id) {
        return repository().findById(id).orElseThrow();
    }

    public T update(ID id, T entity) {
        T existing = get(id);
        copyFields(entity, existing);
        return repository().save(existing);
    }

    public void delete(ID id) {
        repository().delete(get(id));
    }
}
```

`update()` gives no clue which fields are editable, who is allowed to edit, which states allow modification, or what events must be emitted. `delete()` can bypass order cancellation rules, account locking, audit logging, or dependency checks. A generic API gives the illusion of reuse while failing to express use cases.

### Extracting Meaningful Business Use Cases

Instead of a generic `update()`, create behaviors such as `ChangeTaskTitle`, `AssignTask`, `CompleteTask`, or `CancelOrder`. The application service loads the aggregate, checks the actor/permissions, calls the Model behavior, and saves changes in a transaction.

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

Repository abstractions can still be shared along persistence contracts. What should be avoided is using a CRUD superclass to replace distinct business decisions. If multiple operations genuinely share semantics, internal helpers or generic repositories can be used at the appropriate layer without losing use case names.

## Oversized Shared View Components

In server-side MVC applications, fragments/template components help reuse headers, navigation, form fields, pagination, or notifications. Problems arise when a fragment takes too many flags and decides data or business rules for every page.

Example of a hard-to-maintain fragment:

```html
<div th:fragment="taskPanel(task, admin, compact, showOwner, allowEdit, showBilling)">
  <!-- Many conditional branches for each screen type -->
</div>
```

When a fragment has a string of boolean parameters, it becomes very hard to know which combinations are valid. `admin=true` might show a button, `allowEdit=true` might hide another, while `showBilling` accesses an object that only exists on the admin page. The fragment has turned into a multi-purpose component with no clear contract.

### Splitting Fragments by Presentation Responsibility

Separate independently meaningful parts such as:

- `page-header`: title and breadcrumb;
- `form-field`: label, input, and validation errors;
- `pagination`: page links based on page metadata;
- `flash-messages`: temporary notifications;
- `task-status-badge`: displaying an already-normalized status.

A fragment receives needed data via explicit parameters or model attributes. It does not call repositories, fetch principals from the security context itself, or decide access permissions. Controllers/use cases provide data and display permissions; endpoints still verify permissions upon receiving actions.

A fragment can accept `canEdit` to show or hide a button, yet that is purely a presentation decision. Never treat that flag as access control. Users can still invoke endpoints directly.

### Avoiding Fragments Coupled to a Specific Page

If a fragment relies on global variables or implicit attribute names such as `currentProject`, `selectedOrder`, or `adminMode`, it depends on the calling page and becomes hard to reuse. Pass data via explicit contracts. When two screens need nearly identical presentation but differ in data or meaning, two small fragments are often better than one fragment loaded with flags.

## Shared Utilities Becoming God Objects

Classes like `CommonUtils`, `ApplicationHelper`, `BaseManager`, or `GlobalContext` often start with a few small functions and gradually accumulate unrelated logic. One class may format dates, read principals, call repositories, send emails, generate URLs, check permissions, and record audits.

This is a sign of violating the Single Responsibility Principle (SRP): the class has many reasons to change. It also obscures dependencies because any part of the app can invoke the global helper.

Instead of:

```java
CommonUtils.currentUser();
CommonUtils.formatDate(date);
CommonUtils.saveAudit(event);
CommonUtils.sendNotification(message);
```

Place behavior into components named after their responsibility:

```java
currentActorProvider.currentActor();
dateFormatter.format(date);
auditRecorder.record(event);
notificationSender.send(message);
```

You do not need an interface for every helper. A pure `DateFormatter` class can be a `final` class with static or simple instance methods. Interfaces are appropriate when swapping implementations, isolating external dependencies, or defining an application-layer port.

## Choosing Composition Over Inheritance

Composition means an object uses a collaborator to carry out a responsibility. It is usually appropriate when the goal is sharing behavior without asserting a parent-child type relationship.

For instance, instead of having multiple Controllers extend `BaseController` to retrieve actor info, inject an abstraction:

```java
public interface CurrentActorProvider {
    UserId currentUserId();
}
```

```java
@Component
public class SpringSecurityCurrentActorProvider
        implements CurrentActorProvider {

    @Override
    public UserId currentUserId() {
        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();
        if (authentication == null
                || !authentication.isAuthenticated()
                || !(authentication.getPrincipal() instanceof AppPrincipal principal)) {
            throw new UnauthenticatedException();
        }
        return principal.userId();
    }
}
```

Controllers or application adapters receive the provider through their constructor. In many use cases, passing `UserId`/`ActorContext` explicitly into commands is even clearer than having services look up the provider themselves. `CurrentActorProvider` fits at the boundary where framework context must be converted into application data; do not turn it into an implicit lookup across every layer.

Composition offers several benefits:

- dependencies are declared via constructors and remain visible;
- each collaborator can be tested independently;
- a behavior can be used across classes in unrelated hierarchies;
- changing one collaborator has minimal impact on type relationships;
- different implementations can be combined via configuration.

However, composition also has costs: too many tiny objects or meaningless wrappers make call flows hard to trace. Only extract a collaborator when it represents a clear responsibility or dependency boundary.

## Using Framework Mechanisms for Cross-Cutting Concerns

Some behaviors end up in a Base Controller because many endpoints need them. Spring MVC/Spring Security provide more specialized mechanisms:

| Shared Need | Suitable Mechanism | What to Avoid |
|---|---|---|
| Mapping exceptions to HTTP responses | `@ControllerAdvice`, `@ExceptionHandler` | Every Controller catching the same exceptions repeatedly |
| Endpoint authentication and protection | Spring Security filter chain, method security | Base Controller repeating token checks |
| Recording request/correlation IDs | Servlet Filter, observation/tracing | Every Controller generating IDs and logging manually |
| Handling common parameters | `HandlerMethodArgumentResolver` or appropriate `@ModelAttribute` | Reading request parameters across multiple parent classes |
| Input validation | Bean Validation, dedicated validators | Base Controller holding all validation conditions |
| Transactions | `@Transactional` on application services or appropriate boundaries | Controllers opening/closing transactions manually |
| Auditing | Application events, audit service, or appropriate interceptors | Subclasses calling a protected method with unclear semantics |
| Shared presentation data | View components/fragments with explicit contracts | A single `prepareModel()` querying multiple sources for every page |

Framework hooks must also be used intentionally. Do not move all logic into interceptors or advice merely to keep Controllers empty. A cross-cutting concern belongs at the right boundary and should remain narrowly scoped.

## Do Not Turn Shared Interfaces into Overly Broad Contracts

Overuse does not happen only with parent classes. An interface like `BaseCrudOperations<T>` can force every service to support `delete`, `findAll`, or `update`, even when certain aggregates must never be deleted or have no unpaginated list.

Following the Interface Segregation Principle (ISP), clients should not depend on methods they do not use. Split small capabilities or define ports per use case:

```java
public interface FindTaskDetails {
    Optional<TaskDetails> findDetails(TaskId id);
}

public interface SaveTask {
    void save(Task task);
}
```

Do not split interfaces merely to create more files. Start from client needs and architectural boundaries. A small, meaningful interface is better than a generic interface whose implementations throw `UnsupportedOperationException` for half its methods.

## Distinguishing True Duplication from Coincidental Similarity

Two pieces of code may look identical syntactically while differing in their reasons to change. For example:

- a task creation form and an invoice creation form both have a `title` field, yet validation rules and lifecycles differ;
- two Controllers both return a View named `detail`, yet one authorizes by owner and the other by tenant;
- two entities both have `createdAt`, yet one records technical insertion time while the other records business origination time;
- two services both have a `delete` method, yet one deletes a draft while the other cancels a contract and emits events.

Merging too early forces the abstraction to add parameters, flags, or hooks to handle differences. That is usually a sign that the concepts are not genuinely shared.

A useful guideline is waiting until there are a few real cases and you understand what is stable before creating an abstraction. However, do not wait for a security vulnerability or dangerous logic to be duplicated before centralizing it; policies that must stay uniform—such as permission checks or data encryption—should be centralized early once the contract is clear.

## Evaluating an Abstraction Before Creating It

Before creating a base class, shared component, or helper, answer:

1. **Same meaning or just similar syntax?** Do call sites share the same rules and reasons to change?
2. **What is the stable contract?** What do callers need to know, and what should stay hidden?
3. **Is there a genuine is-a relationship?** If not, would composition express it better?
4. **Is it substitutable?** Do subclasses/implementations preserve the same semantics and invariants?
5. **Who owns the data?** Is the shared component implicitly accessing repositories, requests, sessions, or global state?
6. **Are there multiple reasons to change?** Is the component bundling presentation, business logic, persistence, and security?
7. **What is the blast radius?** How many Controllers/Views/use cases could a single change break?
8. **Can it be tested independently?** Can you instantiate it with explicit dependencies and verify behavior?
9. **Is there an appropriate framework mechanism?** Could a filter, interceptor, advice, validator, or component solve it at the right boundary?
10. **Is the cost of abstraction lower than its benefit?** A few duplicated lines can be easier to follow than a generic hierarchy.

## Refactoring a Bloated Base Controller

You do not have to rewrite the entire application at once. You can reduce dependencies incrementally by group:

1. **List fields and methods used by subclasses.** Separate presentation helpers, security access, repositories, auditing, and business logic.
2. **Expose hidden dependencies via constructors.** First convert field injection to constructor injection so it is clear what each Controller actually needs.
3. **Extract cross-cutting concerns.** Move exception mapping to `@ControllerAdvice`, authentication to Spring Security, and request correlation to filters/observation.
4. **Create small collaborators for genuinely shared parts.** For example `TaskPageDataProvider` or `CurrentActorProvider`, with concrete contracts.
5. **Move rules into use cases/Model.** Controllers only parse requests, build commands, invoke use cases, and choose responses.
6. **Shrink the parent class.** If the parent still has one genuinely stable contract, consider keeping it; otherwise remove the hierarchy once all clients have migrated.
7. **Test every affected route.** Include responses, access permissions, model attributes, validation, errors, and redirects.

### Avoid Replacing a Base Controller with a God Service

A failed refactor often simply turns `BaseController` into a `CommonControllerService` with dozens of methods. Renaming does not shrink responsibility. Split by capability and use case; each collaborator should have an easily explained purpose.

## Refactoring Shared View Components

For shared fragments or components:

1. List all parameters, flags, and model attributes the component reads.
2. Identify what is purely presentational versus what is accessing business logic or persistence.
3. Move queries and permission decisions out to Controllers/use cases.
4. Define explicit inputs/outputs for the fragment.
5. Split components by responsibility such as form field, pagination, status badge, or navigation.
6. Keep components renderable with small fixture data in tests.
7. Inspect all pages using the component after changes to catch affected CSS, accessibility, and behavior.

If two fragments differ across almost every conditional branch, consider splitting them. Duplicating a few lines of markup is usually cheaper than a component with a dozen flags.

## Testing to Catch Ripple Effects

Shared components need tests for their own contract plus checks on representative clients. You do not necessarily have to retest every line of every subclass, but key variants must be covered.

| Component | Unit/Contract Test | Integration or Regression Test |
|---|---|---|
| Legitimate base class | Shared contract and default behavior | Representative subclasses preserve semantics |
| Shared service | Input/output, errors, boundaries, and side effects | Real use cases call collaborators properly |
| View fragment | Parameters, empty states, escaping, and display branches | Key pages render accurately after refactor |
| `@ControllerAdvice` | Error mapping and response schema | Endpoints return expected status/body for representative errors |
| Security/interceptor | Policies and scope of application | Public routes, protected routes, and exception routes |
| BaseEntity/mapping | Invariants and required mappings | Persistence, auditing, optimistic locking, and migrations |

### Contract Testing for Parent Classes

If an abstract base class is still needed, you can write shared contract tests for implementations to verify they obey the same rules. Tests should target public APIs and semantics rather than inspecting `protected` fields or internal call ordering.

If subclasses constantly have to override tests to skip contract checks, that is a signal the hierarchy no longer fits. Consider composition or splitting interfaces by capability.

### Regression Testing for Controllers and Views

When replacing `BaseController`, verify at minimum:

- routes and HTTP methods still match contracts;
- request binding and validation remain accurate;
- model attributes required by templates are still present;
- authentication/authorization has not been weakened;
- business rejections and technical errors map properly;
- redirects and flash messages still work;
- templates do not rely on removed implicit attributes.

A test that only checks a page returns 200 can miss critical data disappearing from the model or action buttons displaying incorrectly.

## Example Decision Guide: What to Use

| Need | Usually Appropriate Choice | Why |
|---|---|---|
| Multiple Controllers need the same error mapping | `@ControllerAdvice` | Framework provides the right hook at the MVC boundary |
| Multiple use cases check the same policy | Injected domain/application policy | Named rule, testable and usable outside HTTP |
| Multiple pages need the same static header | Shared fragment/component | Purely a presentation responsibility |
| Multiple Controllers need the current principal | `@AuthenticationPrincipal` or small web-adapter abstraction | Explicit security dependency without hierarchy |
| Multiple entities share ID/version semantics | Controlled base class or mapping composition | Genuinely shared technical contract |
| Multiple use cases have similar steps but different rules | Separate use cases, possibly sharing internal helpers | Preserves business names and semantics |
| Multiple components need date formatting | Pure formatter or formatting service | No need to inherit Controller/View |
| Multiple clients need the same use case | Shared application service via separate adapters | UI/API does not own duplicate business logic |

## Mistakes to Avoid When Reusing

- **Inheriting just to grab a helper:** creates fake type relationships. Inject a collaborator or use a pure function.
- **Base Controller holding all dependencies:** subclasses get overly broad access and hidden dependencies. Declare concrete dependencies in constructors.
- **Parent class with many protected fields:** breaks encapsulation and couples subclasses to internals. Keep APIs small and prefer composition.
- **BaseEntity holding all metadata:** forces entities into persistence molds. Share only fields with shared semantics.
- **Generic CRUD replacing use cases:** bypasses invariants and permissions. Use business-named behaviors.
- **Fragments with too many booleans:** hard-to-understand contracts and exploding combinations. Split components by responsibility.
- **CommonUtils becoming a God Object:** multiple reasons to change and hidden dependencies. Split by capability.
- **Creating abstractions just because two snippets look alike:** ignores differences in meaning. Confirm shared reasons to change first.
- **Using interfaces for every class:** adds indirection with no benefit. Abstract only when there is a boundary or need for substitution.
- **Replacing a big parent class with a big service:** only relocates the problem. Keep each component single-purpose.
- **Failing to test shared clients:** ripple effects go undetected. Maintain contract tests and representative regression tests.

## Pre-Merge Review Checklist

- Inheritance relationships reflect genuine "is-a" semantics and preserve parent contracts.
- Parent classes contain no dependencies or state unnecessary for subclasses.
- Controllers declare dependencies explicitly via constructors.
- Views do not call repositories or decide business rules themselves.
- Domain Models are not forced to inherit a class merely to reuse technical fields.
- Generic services do not obscure use case names and semantics.
- Shared fragments have explicit inputs, minimal flags, and no business queries.
- Cross-cutting concerns use appropriate framework hooks when suitable.
- Refactoring does not introduce a new God Object.
- Abstractions have multiple clients sharing a real contract or a clear reason for substitution.
- Tests cover shared contracts and critical clients/routes.
- Changes have a bounded blast radius and do not weaken authorization.

## Workflow for Choosing the Right Level of Reuse

When you spot duplicated code, proceed in order:

1. **Understand why it is duplicated:** determine whether the two snippets share meaning or merely structure.
2. **Find the ownership boundary:** is business logic, UI, persistence, security, or infrastructure responsible?
3. **Name the contract:** describe what the component guarantees and what it does not.
4. **Choose the mechanism:** pure function, collaborator, policy, component/fragment, framework hook, interface, or inheritance.
5. **Keep the API small:** avoid numerous booleans, protected fields, and ambiguous hooks.
6. **Verify substitutability:** do implementations/subclasses preserve shared semantics?
7. **Evaluate dependencies:** do clients have to know internal details of the component?
8. **Write contract tests:** verify shared behavior and critical branches.
9. **Refactor incrementally:** migrate clients, run regression tests, and only then delete old code.
10. **Re-measure cost:** have class counts, dependencies, and cognitive load actually decreased?

## Self-Check Questions

1. Why can inheriting to share a few helper lines create more coupling than benefit?
2. What signs indicate a `BaseController` has become a dumping ground for logic?
3. When is `@MappedSuperclass` reasonable, and when is `BaseEntity` forcing the domain model?
4. Why can a generic CRUD service bypass use case invariants and permissions?
5. Through what kind of contract should a shared View fragment receive data, and what should it avoid doing itself?
6. How does composition differ from inheritance in expressing relationships and dependencies?
7. When should `@ControllerAdvice`, filters, interceptors, or policies be used instead of a parent class?
8. How do you distinguish true duplication from coincidental similarity?
9. What should be tested when refactoring components shared across multiple Controllers/Views?
10. Why does replacing `BaseController` with a large `CommonService` fail to solve the root problem?

Good reuse in MVC begins with a meaningful shared contract, not with hunting down every matching line of code. Inheritance fits when genuine substitutability exists; composition fits when collaborating on a responsibility; shared View components fit when presentation contracts are stable; framework hooks fit cross-cutting concerns. When Controllers, Models, and Views keep their proper responsibilities, shared components reduce duplication without introducing hidden dependencies or causing unexpected widespread breakage from a single edit.
