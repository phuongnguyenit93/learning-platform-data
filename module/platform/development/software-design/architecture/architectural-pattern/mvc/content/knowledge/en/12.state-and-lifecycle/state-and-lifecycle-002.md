# Scope and Lifetime of Model, View, and Controller

In MVC, Model, View, and Controller have different responsibilities, so the data and objects belonging to each part also have different lifetimes. Understanding lifecycles properly helps avoid accidentally retaining state across requests, leaking data between users, using ORM objects after a session has ended, or creating a UI that is out of sync with the data.

In a web application, a request is usually processed over a short period: the browser sends a request, the Controller coordinates business logic, the View produces a response, and then the request ends. However, not everything participating in that flow has the same lifespan. A Controller managed by the framework may exist for the entire lifetime of the application; data passed for a single render usually exists only for that request; a domain object may be loaded and modified within a transaction; data saved in a database may outlive the application process; and the DOM in the browser exists until the page is replaced or updated.

Therefore, it is necessary to distinguish between **architectural role**, **in-memory object lifetime**, **request/session/application data scope**, and **data persistence lifecycle**. These concepts are related, not identical.

## What Does Lifecycle Mean in MVC?

A lifecycle describes when a component or piece of data is created, over what period it is used, with whom it is shared, and how it ends. Lifetime/scope indicates how long and within what boundary an object can be accessed.

For example, in a task management application:

- A `GET /tasks/42` request creates a processing context specific to that visit.
- `TaskController` may be a singleton bean created once at application startup and serving many requests.
- A `Task` object may be loaded from the database during request processing and managed inside the transaction's persistence context.
- `org.springframework.ui.Model` receives data solely to render the current page.
- A template generates HTML while building the response; the corresponding DOM is kept by the browser after receiving the HTML.
- The task record in the database continues to exist after the request, Controller, or application process terminates.

You cannot infer lifecycle from a class name alone. A class named `TaskModel` might be a domain object created per request, while a class named `TaskController` might be a singleton. Look at where the object is instantiated, how its scope is managed, and where state is stored.

## Request Flow and Participating Lifecycles

In server-side web MVC, each request typically creates a new processing chain. A Router/Dispatcher routes the request to a Controller; the Controller invokes services and the Model; then presentation data is handed to the View to produce the response.

```mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Dispatcher as Dispatcher
    participant Controller
    participant Service as Application Service
    participant Model as Model / Repository
    participant View as View Renderer

    User->>Browser: Open task page
    Browser->>Dispatcher: GET /tasks/42
    Dispatcher->>Controller: Route request to handler
    Controller->>Service: Request detail data
    Service->>Model: Load and validate data
    Model-->>Service: Business result
    Service-->>Controller: Presentation data
    Controller->>View: View name + request data
    View-->>Dispatcher: HTML response
    Dispatcher-->>Browser: HTTP response
    Browser-->>User: Display page
```

Once the response has been sent, the request scope ends. Temporary request data does not automatically survive into the next request. Subsequent requests generally have to reload required state from storage or receive data through an explicitly designed mechanism such as a session, cookie, or token.

## Controller Lifecycle

The Controller is the entry point that receives and coordinates requests. The Controller object's lifecycle is determined by the framework or application initialization mechanism; it does not necessarily match the request lifecycle.

### Singleton Controllers in Spring MVC

In Spring, beans default to `singleton` scope: the container creates one instance per bean definition in the `ApplicationContext` and reuses that instance. `@Controller` and `@RestController` classes are typically singletons unless another scope is declared. Consequently, the same Controller instance can handle many requests, including concurrently across multiple threads.

A singleton Controller should keep shared dependencies in `final` fields injected via constructor. Request-specific data must live in method parameters, local variables, or properly scoped objects. Never store the current user's name, resource ID, current form, or query result of one request in a field that another request could overwrite.

```java
@Controller
@RequestMapping("/tasks")
public class TaskController {
    private final TaskQueryService taskQueryService;

    public TaskController(TaskQueryService taskQueryService) {
        this.taskQueryService = taskQueryService;
    }

    @GetMapping("/{id}")
    public String details(@PathVariable long id, Model model) {
        TaskDetailsView details = taskQueryService.getDetails(id);
        model.addAttribute("task", details);
        return "tasks/details";
    }
}
```

`taskQueryService` is a dependency shared according to its bean lifecycle; `id`, `details`, and `model` belong to that handler invocation. `Model` in this signature is a container of data for the request's View, not the domain Model representing the entire business domain.

### Why Not Store Request State in Fields?

The following example is unsafe:

```java
@Controller
public class UnsafeTaskController {
    private long currentTaskId;

    @GetMapping("/tasks/{id}")
    public String details(@PathVariable long id, Model model) {
        currentTaskId = id;
        // Subsequent steps may have currentTaskId overwritten by another request.
        return "tasks/details";
    }
}
```

Two concurrent requests can overwrite `currentTaskId`, causing data or decisions from one request to mix with another. Use local variables or pass the ID directly through service calls. If state is needed across multiple requests, choose a session or appropriate store and clearly define access control, expiration, and synchronization.

### When to Use Request Scope or Session Scope?

Spring supports several bean scopes. Common scopes include:

| Scope | Overview Lifecycle | Usage Examples |
|---|---|---|
| `singleton` | One instance per `ApplicationContext` | Stateless controllers, shared services, repositories |
| `prototype` | Container creates a new instance on each bean request | Short-lived objects needing separate instances; must understand destruction handling |
| `request` | One instance within the scope of a single HTTP request | Processing context used only within one request |
| `session` | Bound to a user's HTTP session | Multi-step wizard state or session preferences |
| `application` | One instance within the web application's `ServletContext` | Application-wide shared data, if needed and synchronized |

Do not switch a Controller to request scope just to hold a few request variables. Handler parameters and local variables are usually simpler. If a singleton bean needs to use a request-scoped bean, Spring can use a scoped proxy or a provider mechanism to obtain the instance for the current request.

Session scope should only be used for state that genuinely needs to span multiple requests within the same session. Do not store sensitive data or copies of long-lived business state in the session without expiration policies, access control, and concurrent modification handling. Multiple browser tabs can share a session and update the same data.

## Model Lifecycle

The term "Model" can refer to several types of objects. You must clarify whether you mean the domain model, the data object for the View, or persisted state.

### Domain Model and In-Memory Entities

The Domain Model represents business concepts, state, and behavior. Classes like `Task`, `Project`, or `User` are defined in source code and exist as long as the class is loaded, but individual instances are typically created as needed, loaded from a repository, or built from commands.

In a stateless web application, a domain instance is usually loaded within a use case or transaction, validated and mutated, and then saved. After the request completes, the application does not necessarily keep that same instance in memory. The next request can load a new instance representing the same persisted record.

This does not mean business data is lost. Distinguish between:

- **In-memory instance:** a specific Java object, which may become unreferenced after the use case finishes.
- **Persisted state:** data written in a database or store that can be reloaded later.
- **Type definition:** a class or record describing structure and behavior, existing for the class loader's lifecycle.

A Model can outlive a single request if the application intentionally holds it in a session, cache, or long-running process. However, keeping entities alive for long periods increases the risk of stale data, synchronization difficulties, and resource leaks. Choose the lifecycle based on need rather than assuming every Model must live for the entire session.

### Distinguishing Domain Model from `org.springframework.ui.Model`

In Spring MVC, the handler's `Model` parameter is an abstraction for adding attributes that the View will use when rendering. For example:

```java
@GetMapping("/tasks")
public String list(Model model) {
    model.addAttribute("tasks", taskQueryService.findTasks());
    model.addAttribute("pageTitle", "Task List");
    return "tasks/list";
}
```

This `Model` object belongs to the request's MVC processing context. It is not a place to store long-term business state and does not replace entities, repositories, or application services. Once the response has been rendered, the data in this container does not automatically become state for the next request.

### Entity Lifecycle in JPA

If using JPA, an entity also has its own persistence lifecycle. This lifecycle is not synonymous with the MVC lifecycle:

```mermaid
stateDiagram-v2
    [*] --> New: new entity
    New --> Managed: persist or managed in context
    Managed --> Detached: persistence context closed / clear / detach
    Managed --> Removed: remove
    Removed --> Detached: commit, record deleted
    Detached --> Managed: merge (returns managed instance)
    Managed --> Managed: changes and dirty checking
```

- **New/Transient:** a newly created object not yet managed by a persistence context.
- **Managed/Persistent:** an entity currently managed by a persistence context; changes can be tracked via dirty checking.
- **Detached:** an entity that was once managed but is no longer attached to that persistence context.
- **Removed:** an entity marked for deletion in the persistence context; the deletion is synchronized on flush/commit within the transaction.

In Spring, the persistence context is typically bound to a transaction or managed via Open EntityManager in View configuration. Do not rely on an entity remaining managed after a service returns. If the View accesses lazy relationships after the persistence context has closed, a `LazyInitializationException` can occur. A safe approach is usually to load all required data in the use case and map it to a DTO/View Model before rendering.

`merge()` does not simply turn the detached instance itself into a managed one; JPA returns a managed instance containing the merged state. Therefore, use the object returned from `merge()` if you need to continue working with the managed instance.

## View Lifecycle

View also has multiple meanings depending on the execution environment.

### Server-Rendered Views

In server-side MVC, the View is typically a template or renderer component. It is used while building the response: receiving data, formatting it, and generating HTML. Once the response is generated, rendering finishes; the template does not stay alive as a UI object listening for new requests.

Each page-rendering request typically produces a new response. Data intended for the View should be passed explicitly via model attributes or a View Model, not stored in shared fields of the template engine.

### View in the Browser

HTML is received by the browser and parsed into the DOM. The DOM along with associated JavaScript objects live in the page until replaced, navigated away from, reloaded, or updated. This lifespan can be longer than the request that generated the HTML.

For example, a user may keep a list page open for several minutes and make multiple asynchronous requests to filter or update data. The View in the browser continues to exist, while each request sent to the server has its own lifecycle. UI state such as the active tab or search box content can live on the client; authoritative business state still resides on the server or in storage.

### View in Single Page Applications (SPAs)

In a Single Page Application, a UI component can be mounted when a route opens, updated many times as state changes, and unmounted when the user leaves the screen. The component lifecycle is managed by the client-side framework. It differs from the server-side Controller or Model lifecycle.

An SPA page can live across multiple API requests. Do not assume displayed data is always fresh: you must define when to refetch, handle optimistic updates, handle out-of-order late responses, and resolve conflicts when multiple tabs modify data concurrently.

## Comparing Common Lifecycles

| Component / Object | Typical Scope in Web MVC | Can It Outlive a Request? | Appropriate Place to Hold State |
|---|---|---|---|
| Spring Controller | Singleton per `ApplicationContext` | Yes, usually the entire application lifecycle | Only thread-safe shared dependencies; request data in local variables |
| Request context | One HTTP request | No | Request attributes or handler parameters |
| Spring `Model` | One View processing/rendering pass | Usually no | Data intended only for the current response |
| Domain entity instance | One use case/transaction is the common choice | Possible, but must be intentional | Database as durable state source; cache/session only with explicit policy |
| JPA managed entity | Persistence context | Can span multiple operations within the same context | Persistence context and transaction |
| Server-side View/template | One render pass | Templates may be cached, but render data belongs to the request | View Model/request model |
| Client-side DOM/component | One page or route/component lifecycle | Yes, across multiple API requests | Client state; does not replace authoritative server state |
| Session data | Multiple requests of the same session | Yes, until expiration or invalidation | Session store, with timeout and access control |
| Database record | Per retention policy | Yes, across multiple requests and restarts | Database or persistent store |

The table above describes common organization patterns, not mandatory rules for every framework. A framework may support different scopes or persistence management; check the actual configuration.

## Sharing State Across Requests

HTTP is generally designed around a stateless model: each request needs to carry enough information for the server to process it or reference state stored elsewhere. If a workflow needs to remember data across multiple steps, an appropriate state storage mechanism must be chosen.

### Request Scope

Used for data needed only within a single processing pass, such as a correlation ID, authenticated information, or temporary data for rendering. Request scope is not suitable for storing information needed in the next request.

### Session Scope

Sessions can be used for multi-step wizards, unauthenticated shopping carts, or session-based UI preferences. You must set expiration times, limit size, protect cookies/session IDs, and account for multiple tabs or multiple devices. In a multi-instance system, sessions must be shared or appropriately routed if session affinity is not used.

Do not store entire entity graphs or ORM-managed objects in the session. Data can become stale, non-serializable, or tied to a closed persistence context. Usually it is better to store an identifier and minimal data, then reload fresh state from the repository when processing the next request.

### Database and Cache

A database is typically the source of durable state. Caches can reduce read costs, but require expiration and invalidation policies when data changes. Do not treat a cache or a singleton field as the source of truth if the application requires business consistency.

### Cookies and Tokens

Cookies or tokens can carry a session identifier or signed claims. Do not put sensitive data or mutable business state on the client without proper protection, expiration, and validation mechanisms. Data sent back by the client always needs to be verified against the contract and server-side permissions.

## Safety with Concurrent Requests

A long lifecycle does not automatically make an object safe to share. A singleton Controller can receive many concurrent requests; a user's session can be updated by multiple tabs simultaneously; the same Model record can be modified by two parallel transactions.

Some principles:

- Keep Controllers stateless; do not use mutable fields to store request-specific data.
- Singleton dependencies must be thread-safe when shared, or manage synchronization themselves if mutable state is genuinely required.
- Do not assume a session has only one active request at a time.
- Use optimistic locking, versioning, or atomic update mechanisms when multiple requests can modify the same entity.
- Do not keep entities managed beyond the persistence context just to pass them to the View or a subsequent request.
- For operations with external side effects, clearly define idempotency, retries, and handling of late events.

For example, if two requests read a `Task` at version 3 and both modify it, optimistic locking allows one transaction to commit and rejects the other because the version has changed. The application must translate that conflict into a meaningful response, such as prompting the user to reload the data.

## Common Mistakes in Lifecycle Management

- **Controller holding request data in fields:** concurrent requests can overwrite one another and cause data leaks between users. Use parameters or local variables.
- **Confusing `org.springframework.ui.Model` with the domain Model:** render data gets treated as business state. Separate DTOs/View Models from entities and repositories.
- **Keeping ORM entities in the session:** entities can become stale or detached, and lazy relationships may become inaccessible. Store IDs/minimal data and reload when needed.
- **Letting the View load data directly from a repository:** the View depends on persistence and may trigger unexpected queries. Prepare data in the application layer.
- **Using singletons for objects with per-user state:** data can be shared across the wrong scope. Choose an appropriate scope or data structure.
- **Using the session as the primary store:** state can be lost on expiration, is hard to synchronize across instances, and is difficult to control under concurrent updates. Store important business data in a database.
- **Not handling stale data in the browser:** the View may display state that has already changed in another request. Use versioning, reloading, or an appropriate update mechanism.
- **Assuming the end of a request means data was saved:** a transaction may roll back or fail to commit. Only report success after the use case completes according to contract.

## Testing Lifecycle and Scope

Lifecycles can be tested at multiple levels:

- **Controller:** send sequential or concurrent requests with different IDs/users and verify that data is not mixed up.
- **Request scope:** verify that temporary data from one request does not appear in another request.
- **Session:** verify that data meant to span requests persists within the proper scope, expires per policy, and does not leak between sessions.
- **Persistence:** test that entities are saved, reloaded, detached, and updated within transactions as expected.
- **View:** verify that templates receive the right data for the current request; for SPAs, verify component mount/unmount and that late responses do not overwrite newer state.
- **Concurrency:** send competing updates and verify that optimistic locking, constraints, or synchronization mechanisms protect the state.

An important test for a singleton Controller is to send two parallel requests with two different IDs, then verify that each response contains the corresponding data. This test can catch accidentally storing an ID or query result in a mutable Controller field.

## How to Choose a Scope and Lifetime

When creating an object or deciding where to store state, ask yourself:

1. Is the data needed only for a single processing pass, or must it persist across multiple requests?
2. Does the data need to be shared across users, across tabs, or across multiple application instances?
3. Is the data authoritative business state that must be persisted durably?
4. Is the object mutable and could it be accessed concurrently by multiple threads/requests?
5. If kept alive for a long time, could the data go stale, consume resources, or depend on a persistence context?
6. Under which scope is the framework managing the bean or entity in the actual configuration?
7. Can we store only an ID or a small DTO and reload state when needed?

In web MVC, Controllers typically outlive requests, data for the View typically lives for a single render, and business Models can be loaded and persisted across multiple requests without necessarily keeping the same object instance in memory. When the right scope is chosen for each kind of data, the application avoids unintended shared state, reduces concurrency bugs, and maintains clear boundaries between UI, coordination, and business logic.
