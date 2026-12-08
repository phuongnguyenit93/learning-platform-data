# Shared Objects and Per-Request Data

In an MVC web application, multiple requests can be processed concurrently and pass through the same Controller, service, or repository. Some objects are created once and shared throughout the application's runtime; other data is meaningful only for a single request or a single use-case execution. If per-user data is placed in a shared object, one request can overwrite another request's data, causing information leaks or hard-to-reproduce bugs.

Proper design requires defining **object lifecycle**, **state ownership scope**, and **concurrent access behavior**. Shared objects should hold immutable configuration, services that do not retain per-request state, or resources protected by appropriate synchronization mechanisms. Per-request data should reside in local variables, method parameters, request-scoped objects, or a fresh data structure created for that execution.

In MVC, the Controller receives requests and coordinates; the Model and application services enforce rules; the View presents results. This separation is only safe when per-request data is not mistakenly stored in shared fields and shared components are capable of serving concurrent requests.

## 1. What Are Shared Objects and Per-Request Data?

A **shared object** is an object that can be accessed by multiple requests, threads, or components during the same period. Examples:

- Controllers or application services created with singleton scope.
- Repositories and clients connecting to external services.
- Shared configuration objects.
- Caches shared across requests.
- Resource managers or global counters.

**Per-request data (request-local data)** is data that belongs solely to a single HTTP processing pass. Examples:

- Path variables, query parameters, and freshly bound form data.
- Principal or authenticated user information for the current request.
- Validation errors.
- DTOs or commands created from the payload.
- ViewModels used to build the response.
- Correlation IDs and request-specific diagnostic information.

A useful way to distinguish them is to ask: "If two users send requests at the same time, are both executions allowed to see and modify this same value?" If the answer is no, that data should not be placed in a mutable field of a shared object.

| Characteristic | Shared Object | Per-Request Data |
|---|---|---|
| Usage scope | Multiple requests or components | Single request execution |
| Lifecycle | Usually outlives a request | Begins when processing the request and ends after the response |
| Examples | Stateless services, repositories, configuration | Form DTOs, validation errors, ViewModels |
| Primary risks | Race conditions, mutated shared state, data leaks | Retaining references too long or leaking into another request |
| Organization | Immutable, stateless, or thread-safe | Local variables, parameters, request scope |

Not every shared object is dangerous. A service with no per-request mutable state can be safely used by many threads. Conversely, an object created specifically for a request can still cause bugs if it holds a reference to an unprotected shared mutable object.

## 2. Object Lifecycles in an MVC Application

A web request typically passes through several components. The framework may instantiate a Controller once, while parameters and data objects are created per method invocation.

~~~mermaid
flowchart TD
    A["Application starts"] --> B["Create shared beans"]
    B --> C["Controller / Service / Repository"]
    D["Request A"] --> E["Request-local data A"]
    F["Request B"] --> G["Request-local data B"]
    C --> H["Process request A"]
    C --> I["Process request B"]
    E --> H
    G --> I
    H --> J["Response A"]
    I --> K["Response B"]
~~~

In this example, two requests can share the Controller and Service, yet each request has its own data. The Controller must not store form A in a field and let request B read that field. Instead, data is passed via method parameters or per-invocation command objects.

### 2.1. Lifecycle Does Not Equal Concurrency Safety

An object with a long lifecycle is not automatically unsafe. What matters is whether multiple threads can access it simultaneously and whether it holds mutable state.

- Objects that are immutable after initialization are usually easy to share safely.
- Stateless objects that do not store per-request data in fields can generally serve concurrently.
- Shared mutable objects require protection mechanisms or redesigned ownership scope.
- Request-scoped objects can still end up shared if the application explicitly passes their references to another thread.

A singleton Controller can be safe if it holds only thread-safe shared dependencies and places all processing data in local variables. A newly created request DTO can still be unsafe if multiple threads modify it without coordination rules.

### 2.2. Bean Lifecycles in Spring

Spring supports several bean scopes. Scope determines how the container manages instance lifecycles; it does not automatically guarantee thread safety for mutable objects.

| Scope | Lifecycle and Scope | Common Use Cases |
|---|---|---|
| singleton | One instance per bean definition in a Spring IoC container | Controllers, stateless services, repositories |
| prototype | Container creates a new instance each time the bean is requested | Stateful objects needing separate instances |
| request | One instance within the scope of a single HTTP request | Request-dependent context or data |
| session | One instance within a user's HTTP session | Wizards or intentional session state |
| application | One instance bound to the `ServletContext` | Shared application data within a web application |
| websocket | One instance within a WebSocket session | State specific to a WebSocket connection |

Singleton in Spring does not mean a single instance across an entire server cluster. Each application context or each application instance can have its own singleton instance. If running three server instances, each instance can have its own singleton service.

Prototype also does not automatically create a new object on every method call of a singleton. If a prototype bean is injected directly into a singleton, dependency resolution typically occurs when the singleton is created; the singleton holds onto that instance. If a fresh prototype is needed each time, you can use `ObjectProvider`, `Provider`, or an appropriate lookup mechanism.

## 3. Singleton Controllers and the Bug of Storing State in Fields

In Spring MVC, Controllers are usually singletons. One instance can receive many concurrent requests. Therefore, mutable fields containing user or request data are a common source of bugs.

Unsafe example:

~~~java
@Controller
class ProfileController {
    private String currentUserName;

    @GetMapping("/profile")
    String profile(@AuthenticationPrincipal AppPrincipal principal,
                   Model viewModel) {
        currentUserName = principal.name();
        viewModel.addAttribute("userName", currentUserName);
        return "profile";
    }
}
~~~

Suppose two requests arrive nearly simultaneously:

1. Request A from user An sets `currentUserName = "An"`.
2. Request B from user Binh sets `currentUserName = "Bình"`.
3. Request A reads the field and puts `"Bình"` into the `ViewModel`.
4. User An can see user Binh's name.

This is both a race condition and a cross-user data leak risk. The bug may only appear under concurrent load, so manual single-request testing often misses it.

The fix is to keep the data in local variables:

~~~java
@Controller
class ProfileController {

    @GetMapping("/profile")
    String profile(
        @AuthenticationPrincipal AppPrincipal principal,
        Model viewModel
    ) {
        String currentUserName = principal.name();
        viewModel.addAttribute("userName", currentUserName);
        return "profile";
    }
}
~~~

Each method invocation has its own stack frame and local variables. The Controller remains a singleton, but the username data is no longer shared through a field.

### 3.1. Which Fields Can a Controller Hold?

The following fields are generally appropriate:

- Injected dependencies such as services or mappers that are safe to share.
- `static final` constants or immutable configuration.
- Components that hold no per-request state and are designed for concurrent access.

The following fields should be avoided or require an explicit synchronization design:

- `currentUser`, `currentRequest`, `currentForm`.
- Query result lists mutated per request.
- Validation errors or a single user's `ViewModel`.
- Temporary variables used to store the ID of the resource currently being processed.
- Hand-rolled mutable counters or caches without synchronization mechanisms.

Do not turn a mutable field into `static` to "share across the application." `static` widens the sharing scope and usually makes lifecycle, testing, configuration, and data isolation harder to control.

## 4. Shared Services Should Be Stateless or Thread-Safe

Services are typically declared as singletons to save resources and share dependencies. This works well if the service holds no state that changes per request.

Stateless service example:

~~~java
@Service
class PriceCalculator {
    BigDecimal calculate(
        BigDecimal unitPrice,
        int quantity,
        BigDecimal discountRate
    ) {
        return unitPrice
            .multiply(BigDecimal.valueOf(quantity))
            .multiply(BigDecimal.ONE.subtract(discountRate));
    }
}
~~~

The method uses only parameters and local variables. No field stores values from a previous calculation. Multiple requests can invoke the same instance without overwriting each other's data.

Dangerous stateful service example:

~~~java
@Service
class ReportService {
    private List<String> currentRows = new ArrayList<>();

    List<String> buildReport(ReportRequest request) {
        currentRows.clear();
        currentRows.addAll(loadRows(request));
        return currentRows;
    }
}
~~~

Two requests calling `buildReport` concurrently can clear or add items to the same list. Request A may receive a report containing rows from request B.

Create a local collection for each invocation:

~~~java
@Service
class ReportService {

    List<String> buildReport(ReportRequest request) {
        List<String> rows = new ArrayList<>();
        rows.addAll(loadRows(request));
        return List.copyOf(rows);
    }
}
~~~

The local `List` belongs to the current invocation. `List.copyOf` returns a list that cannot be modified via standard collection APIs, making the result safer to share once report construction is complete.

### 4.1. Immutable Objects Enable Safe Sharing

An immutable object does not allow its observable state to change after initialization. Common practices:

- Use `record` or a `final` class with `final` fields.
- Provide no setters.
- Copy input collections and return unmodifiable collections.
- Do not expose references to internal mutable objects.
- Complete initialization before publishing the object to other threads.

Example:

~~~java
public record AppSettings(
    String defaultLocale,
    int pageSize,
    Set<String> allowedFileTypes
) {
    public AppSettings {
        allowedFileTypes = Set.copyOf(allowedFileTypes);
    }
}
~~~

A `record` makes components `final`, and `Set.copyOf` creates a copy that cannot be modified through the `Set` API. If elements inside the `Set` are themselves mutable, shallow copying still does not make the elements immutable. Consider the entire object graph, not only the outermost fields.

### 4.2. Thread-Safe Does Not Mean Only Using Concurrent Collections

`ConcurrentHashMap` protects individual operations on a map, but does not automatically make an entire multi-step workflow atomic.

For example, an operation to "check balance then deduct money" cannot be protected merely by using a `ConcurrentHashMap` for balances. The rule requires a transaction or proper synchronization covering read, check, and update together.

Similarly, `synchronized` on a method does not automatically solve consistency across multiple server instances. In-memory locks only coordinate threads sharing the same lock within the same runtime scope. When an application runs across multiple instances, an appropriate storage-layer or distributed mechanism is needed.

## 5. Per-Request Data Should Be Passed Explicitly

The simplest way to keep data in the right scope is to pass it via parameters and return values.

~~~java
@PostMapping("/tasks")
String create(
    @Valid @ModelAttribute("form") CreateTaskForm form,
    BindingResult errors,
    @AuthenticationPrincipal AppPrincipal principal,
    Model viewModel
) {
    if (errors.hasErrors()) {
        return "tasks/new";
    }

    CreateTaskCommand command = new CreateTaskCommand(
        form.title(),
        principal.userId()
    );

    TaskResult result = taskService.create(command);
    viewModel.addAttribute("taskId", result.id());
    return "tasks/created";
}
~~~

In this example:

- `form` is bound for the current request.
- `principal` represents the authenticated identity of the request.
- `command` is the input data for the use case.
- `result` is the outcome of the service call.
- `viewModel` carries data for the current response.

There is no need to store these values in fields of the Controller or Service. When the method finishes, local variables are no longer accessible via normal execution paths; objects can be garbage collected once no references remain.

### 5.1. DTOs and Commands Should Be Short-Lived

Request DTOs, commands, result DTOs, and ViewModels are usually created for a single execution. They should be designed so they do not accidentally become a shared state store.

If a DTO contains mutable collections, consider copying the input data or using immutable collections. Do not keep a request DTO in a singleton cache for reuse in subsequent requests.

Do not pass `HttpServletRequest`, `HttpServletResponse`, or request-scoped servlet objects into a singleton service to store in a field. If a service needs a value from the request, extract that value in the Controller and pass it via an appropriate parameter.

## 6. Request Scope in Spring

Spring request scope creates a separate bean instance for each HTTP request. This scope is useful when multiple components within the same request need to share a request-local context without passing parameters through too many layers.

Example:

~~~java
@Component
@RequestScope
class RequestContext {
    private String correlationId;
    private UUID userId;

    public String getCorrelationId() {
        return correlationId;
    }

    public void setCorrelationId(String correlationId) {
        this.correlationId = correlationId;
    }

    public UUID getUserId() {
        return userId;
    }

    public void setUserId(UUID userId) {
        this.userId = userId;
    }
}
~~~

An interceptor or filter can initialize the correlation ID; other components in the same request can read `RequestContext`. When a request-scoped bean is injected into a singleton, Spring typically uses a scoped proxy to defer lookup to the instance bound to the current request.

Points to note:

- Request scope exists only during a request lifecycle managed by the web context.
- Do not access a request-scoped bean when there is no active request, such as in a background job running after the response.
- Do not put `RequestContext` into a static field or keep a reference to it after the request ends.
- Request scope does not automatically make data immutable or thread-safe if the same request has multiple threads processing concurrently.

If only a few values are needed, passing them through parameters can be clearer than creating an application-wide shared context.

## 7. Session Scope Differs from Request Scope

Session scope binds data to an HTTP session, meaning it can persist across multiple requests of the same session. It is not data specific to a single request.

For example, a wizard may store the completed step in the session. However, one session can send multiple nearly concurrent requests, such as when a user opens two tabs. If both tabs modify a mutable session object, they can still overwrite each other's state.

| Scope | Examples | Notes |
|---|---|---|
| Request | Newly submitted form, validation errors, correlation ID | Each request has its own copy |
| Session | Wizard step, temporary cart ID, session info | Multiple requests in the same session can access concurrently |
| Application/shared | Configuration, shared cache, singleton services | Multiple users and requests can access |
| Database | Orders, profiles, tasks | Requires transactions and concurrent update control |

Do not store large entities or authoritative business state in the session purely for convenience. You can keep an ID or a bounded draft in the session, while long-lived data should reside in an appropriate store.

With Spring, `@SessionScope` or `@SessionAttributes` can be helpful for multi-step flows. You must define completion timing, timeout, logout handling, and how to prevent two tabs from unintentionally sharing a single wizard object.

## 8. ThreadLocal and Request Context

`ThreadLocal` binds a value to the current thread. Some libraries use it to provide contexts such as security context, locale, or transaction context without passing them through every method.

However, threads in a web server are usually reused across many requests. If data is placed in a `ThreadLocal` and not cleared promptly, the next request running on the same thread may accidentally read stale data.

Illustrative example:

~~~java
private static final ThreadLocal<String> CURRENT_TENANT =
    new ThreadLocal<>();

void handleRequest(String tenantId) {
    try {
        CURRENT_TENANT.set(tenantId);
        process();
    } finally {
        CURRENT_TENANT.remove();
    }
}
~~~

The `finally` block ensures the value is removed whether processing succeeds or throws an exception. In real applications, prefer context propagation mechanisms provided by the framework instead of building `ThreadLocal` manually for everything.

### 8.1. ThreadLocal Does Not Automatically Propagate to Async Threads

When a request hands work off to an executor, `CompletableFuture`, or another thread, standard `ThreadLocal` values are not automatically transferred. The background thread may not see the original request's security context or tenant context.

A safer approach is to pass the needed data explicitly:

~~~java
UUID userId = principal.userId();
UUID taskId = command.taskId();

executor.execute(() -> {
    backgroundService.process(taskId, userId);
});
~~~

If broader context propagation is needed, use a propagation mechanism compatible with your framework and executor. Do not hold onto `HttpServletRequest` or request-scoped beans for use after the response has finished.

In reactive applications, execution can hop across threads; the assumption that "one request always stays on the same thread" no longer holds. Use the reactive platform's context mechanism or pass data explicitly.

## 9. Shared Objects and Caching

A cache is a classic example of a shared object. Multiple requests can read and update the same cache entry. You must determine:

- Does the key distinguish tenant or user when data is personal?
- Is the cached value immutable or copied upon return?
- Are cache updates synchronized with the database?
- When does a cache entry expire?
- Do two requests loading the same key simultaneously cause duplicate load?
- Is sensitive data being shared across the wrong scope?

For instance, a cache of country lists or public configuration can be shared. A cache of personal profiles must have keys and access control designed properly; you cannot use a generic key based solely on endpoint name.

A `ConcurrentHashMap` can protect the map structure against concurrent access, but it does not address expiration policies, cache stampede, invalidation, stale data, or database consistency. Use a cache solution with a clear contract instead of treating a concurrent collection as a complete cache.

## 10. Transactions and Concurrent Updates in the Model

Per-request data does not mean only one user operates on business data. Two requests can update the same record simultaneously. The Model must protect invariants and consistency at the authoritative source.

Common mechanisms:

- **Transactions:** group storage operations that must succeed or roll back together.
- **Optimistic locking:** use a version field to detect whether the record has changed since it was read.
- **Pessimistic locking:** lock the resource for the required duration when contention risk is high.
- **Unique constraints:** enforce uniqueness at the database level, even under concurrent requests.
- **Atomic operations:** use atomic update statements when business rules allow.

Do not rely on a boolean variable in a singleton service to lock an operation across all requests. A variable like `isProcessing` can be overwritten, does not distinguish users or resources, and does not coordinate across multiple instances.

Optimistic locking example in JPA:

~~~java
@Entity
class Task {
    @Id
    private UUID id;

    @Version
    private long version;

    private String title;
}
~~~

If two transactions edit the same version simultaneously, one transaction may fail during flush or commit. The application should turn that conflict into an appropriate response, such as prompting the user to reload data or returning HTTP 409 per the API contract.

## 11. Security in State Management

Setting the right data lifecycle is also a security requirement.

- Do not hold usernames, tokens, form data, or current permissions in mutable fields of a singleton.
- Do not trust data sent by the client just because it resides in a hidden input, cookie, or request DTO.
- Do not reuse an old request context for a new request.
- Do not store sensitive information in a shared cache without key isolation and access policies.
- Do not pass session or request data to background jobs without explicitly defining which data is permitted.
- On logout or session expiration, invalidate state according to its lifecycle.
- For multi-tenant data, always bind queries and cache keys to the server-authenticated tenant scope.

A shared-field bug can not only produce wrong responses but also expose another user's data. Therefore, concurrency testing and data isolation checks should be treated as part of security testing.

## 12. Comprehensive Example: Concurrency-Safe Controller

A common design uses a singleton Controller injecting a stateless service; each request has its own form and command; the Model or repository handles persistent state.

~~~java
@Controller
@RequestMapping("/tasks")
class TaskController {
    private final TaskService taskService;

    TaskController(TaskService taskService) {
        this.taskService = taskService;
    }

    @PostMapping
    String create(
        @Valid @ModelAttribute("form") CreateTaskForm form,
        BindingResult errors,
        @AuthenticationPrincipal AppPrincipal principal,
        RedirectAttributes redirectAttributes
    ) {
        if (errors.hasErrors()) {
            return "tasks/new";
        }

        CreateTaskCommand command = new CreateTaskCommand(
            form.title(),
            principal.userId()
        );

        TaskResult result = taskService.create(command);

        redirectAttributes.addFlashAttribute(
            "notice", "Task created."
        );

        return "redirect:/tasks/" + result.id();
    }
}
~~~

The service is shared but stores no request data in fields:

~~~java
@Service
class TaskService {
    private final TaskRepository repository;

    TaskService(TaskRepository repository) {
        this.repository = repository;
    }

    @Transactional
    TaskResult create(CreateTaskCommand command) {
        Task task = Task.create(
            command.title(),
            command.ownerId()
        );

        Task saved = repository.save(task);
        return new TaskResult(saved.getId(), saved.getTitle());
    }
}
~~~

Each `create` call has its own `command`. The service can be shared because its dependency is injected and request state resides in parameters and local variables. The transaction protects the save operation per persistence configuration; task creation rules live in the Model.

For this design to be safe, the repository and dependencies must also adhere to the framework's concurrent access contract. Do not assume every dependency is thread-safe simply because it is injected into a singleton.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Storing `currentUser` or `currentRequest` in a Controller field | Other requests can overwrite or read wrong data | Use local variables, parameters, or request scope |
| Assuming singletons are always thread-safe | Race conditions on mutable fields | Design stateless/immutable objects or synchronize at the right scope |
| Assuming a prototype injected into a singleton is always fresh | The singleton may hold one prototype instance from startup | Use `ObjectProvider`/`Provider` when a new instance is needed |
| Using mutable `static` fields to share state | Wide sharing scope, hard to isolate and test | Use managed dependencies or an appropriate state store |
| Using session scope like request scope | Multiple tabs/requests overwrite session state | Manage concurrency and isolate data by business flow |
| Using `ThreadLocal` without `remove()` | Thread pool can reuse stale data | Clear in `finally` or use context propagation |
| Passing request objects to background tasks | Using expired or non-thread-safe data | Create an immutable command/snapshot to pass |
| Thinking `ConcurrentHashMap` solves all races | Multi-step sequences are still non-atomic | Use transactions, atomic operations, or proper locking |
| Keeping mutable entities in a shared cache | Requests can mutate each other's data | Cache immutable DTOs or controlled copies |

## 14. Testing Lifecycles and Concurrent Access

Testing a single request in isolation is insufficient to catch shared-data bugs. You need to test two concurrent requests, multiple requests sharing a session, and requests handled across multiple instances.

| Scope | What to Verify |
|---|---|
| Controller | No mutable fields holding user or request data |
| Service | Concurrent invocations do not mix parameters or results |
| Request scope | Each request receives its own context and the context does not persist after response |
| Session scope | Concurrent requests on the same session follow concurrency rules |
| Cache | Keys isolate users/tenants and values are not unexpectedly mutated |
| Persistence | Transactions, versions, and constraints prevent invalid state |
| Async | Background tasks receive required data and do not depend on ended requests |

Specific scenarios:

1. Send two concurrent profile requests for two different users; each response must contain the matching identity.
2. Send multiple concurrent task creation requests; no titles or `ownerId`s are mixed across requests.
3. Open two tabs in the same session and update two wizards; state does not overwrite if business rules require separation.
4. Run a background task after the response ends; the task still has the needed data without reading the request object.
5. Call a service concurrently with different inputs; each call's outcome must be independent.
6. Two transactions update the same entity; the conflict is detected and reported clearly.
7. Test the cache with two tenants; no cross-tenant data is returned.

You can use integration tests, load tools, or concurrency tests with synchronized start points to increase the likelihood of reproducing race conditions. Do not simply add random sleeps and treat that as proof of thread safety.

## 15. Process for Choosing State Storage Scope

When creating a new object or field, determine:

1. Who owns the data: a single request, a session, the entire application, or the database?
2. How long does the data live?
3. Can multiple threads access it simultaneously?
4. Is the object mutable? If so, who is allowed to modify it?
5. Can an immutable object or local variable be used instead?
6. If using a scope longer than a request, what are the synchronization and expiration mechanisms?
7. Is the data sensitive or user/tenant-dependent?
8. If handing off to an async task, what data needs to be passed explicitly?
9. If the application runs multiple instances, does the state require a shared store?
10. Are there tests for concurrent requests and post-response lifecycles?

If data is only needed for a single processing pass, prefer local variables or parameters. If multiple components in the same request need a shared context, request scope may fit. If data spans multiple requests for the same user, a session may suit temporary data. If data is long-lived business state, store it in an authoritative data store and protect concurrent updates.

## 16. Key Takeaways

Shared objects and per-request data have different lifecycles and ownership scopes. Singleton Controllers, services, and repositories can serve multiple concurrent requests if they do not store per-request state in mutable fields and their shared dependencies have safe access mechanisms.

Form data, principals, validation errors, commands, and ViewModels should belong to the current invocation. Pass data through parameters or use request scope when there is a clear reason. Session scope spans multiple requests and also requires handling concurrent access, especially when users open multiple tabs.

`ThreadLocal` must be cleaned up and does not automatically propagate across asynchronous tasks. Caches, transactions, and concurrent collections each have specific protection boundaries; no single mechanism replaces proper design of state ownership. When lifecycles and data scopes are clearly defined, MVC layers can handle concurrent requests without mixing state or leaking user data.
