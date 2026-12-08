# Representing Flows with Component and Sequence Diagrams

In MVC, a web feature typically passes through multiple parts: the browser sends a request, the router locates the Controller, the Controller calls business logic, the Model checks and changes state, the repository reads or writes data, and the View generates a response to return to the browser. When a system has many layers and branching paths, relying solely on prose or reading source code can make relationships between parts hard to follow.

Component diagrams and sequence diagrams help examine the same feature from two complementary perspectives. A component diagram describes relatively stable structure: which components make up the system, which contracts they provide or consume, and how they depend on one another. A sequence diagram describes runtime behavior: which objects or components participate in a scenario, in what order messages flow, and how control changes under conditions or errors.

Combining both diagrams helps readers answer two questions: **how are the application's parts organized and connected?** and **in what order does a specific request travel through those parts?**

## Two Complementary Perspectives

| Perspective | Component Diagram | Sequence Diagram |
|---|---|---|
| Focus | Structure and dependency relationships | Time-ordered interaction sequence |
| Primary units | Component, interface, dependency | Actor, lifeline, message, activation |
| Question answered | Who depends on whom, and through which contract? | Who calls whom, when, and what is returned? |
| Typical scope | Architecture of an application or subsystem | A single use case or execution branch |
| What it omits | Detailed call ordering of one request | Complete static structure and all system dependencies |

Neither diagram replaces the other. A component diagram is not a time-ordered control flow chart; a sequence diagram is not a complete map of system architecture. When explaining a feature, it is best to include one sufficient structural diagram alongside one or more sequence diagrams for key scenarios.

## Component Diagrams in MVC Applications

### Components and Interfaces

In UML, a component is a unit with clear responsibilities and boundaries. A component may be a logical part of an application, a module, a service, or an independently replaceable unit. It does not necessarily correspond one-to-one with a single Java class or separate process.

Typical components in an MVC web application include:

- **HTTP client / browser:** sends requests and receives responses.
- **Router or Dispatcher:** maps URLs and HTTP methods to the appropriate handler.
- **Controller:** receives requests, reads inputs, orchestrates, and selects responses.
- **Application service:** coordinates a use case, invoking the Model and data access ports.
- **Domain Model:** represents state, behavior, and business rules.
- **Repository:** provides read/write contracts for domain data; implementations connect to a database or other data store.
- **View renderer and templates:** transform presentation data into HTML or the target UI format.

A component can expose a provided interface for others to call while requiring interfaces for services it depends on. For instance, `TaskRepository` is the contract `TaskService` requires to load and save tasks. `JpaTaskRepository` or `JdbcTaskRepository` can implement that contract.

In UML notation, provided interfaces are often drawn as small circles (lollipops) and required interfaces as half-circles (sockets). Diagrams can also use dependency arrows to indicate that a client component depends on a contract provider. When using a diagramming tool, keep arrow conventions consistent and label relationships that could otherwise be ambiguous.

### Example Component Diagram for a Task Management App

The diagram below depicts the logical structure of an MVC web application. Boxes represent components; labeled arrows indicate usage or dependency relationships. This is a high-level architectural diagram rather than a depiction of every class or runtime call.

```plantuml
@startuml
skinparam componentStyle uml2

actor "Browser" as Browser

package "Presentation Layer" {
  component "Dispatcher / Router" as Dispatcher
  component "TaskController" as Controller
  component "View Resolver / Renderer" as Renderer
  component "Task templates" as Templates
  component "Task View Model" as ViewModel
}

package "Application and Domain Layer" {
  component "TaskService" as Service
  component "Task Model\n(Entity / Policy)" as DomainModel
  interface "TaskRepository" as RepositoryPort
}

package "Infrastructure Layer" {
  component "JpaTaskRepository" as RepositoryImpl
  database "Task Database" as Database
}

Browser --> Dispatcher : HTTP request / response
Dispatcher --> Controller : route and invoke handler
Controller --> Service : command / query
Controller ..> ViewModel : build display data
Dispatcher --> Renderer : view name + model
Renderer --> Templates : render template
Service --> DomainModel : enforce rules
Service --> RepositoryPort : load / save
RepositoryImpl ..|> RepositoryPort : implements contract
RepositoryImpl --> Database : SQL / ORM

note right of Dispatcher
  The framework receives the Controller result,
  then picks a renderer to build the response.
end note

note bottom of RepositoryPort
  Controller and Model do not need to know
  whether the repository uses JPA or JDBC.
end note
@enduml
```

Key takeaways from the diagram:

1. The browser communicates with the application over HTTP. The Router/Dispatcher selects a Controller based on route and method.
2. The Controller depends on the application service to execute queries or commands. The Controller does not need to know SQL statements or how entities are stored.
3. The application service coordinates the Model and repository. The Model holds domain rules; the repository hides data access details.
4. The Controller provides the View name and presentation data. The framework or renderer chooses the template and generates the response.
5. The repository implementation depends on the database, whereas business logic depends only on the repository contract.

In a small application, several roles might reside in the same module or be provided by the framework. Diagrams should reflect actual system structure. Avoid drawing a separate component for every single class just to make a diagram look larger.

### How to Read Arrows and Relationships

When reading a component diagram, distinguish:

- **Calls or uses:** component A invokes a service offered by component B.
- **Contract dependency:** A requires an interface implemented by B; A should depend on the interface rather than B's implementation details.
- **Renders or supplies data:** Controller returns data and View selection; the framework uses that output to render.
- **Storage access:** repository implementation talks to the database. This is an infrastructure detail.

Do not interpret every arrow as "data flows in this direction". Dependency arrows show structural dependencies; runtime calls and return data may travel in opposite directions. Label relationships so readers never have to guess.

## Sequence Diagrams for an MVC Request

### Elements of a Sequence Diagram

A sequence diagram traces a single scenario along a vertical time axis from top to bottom. Key elements include:

- **Actor:** a user or external system initiating the interaction.
- **Participant:** an object or component taking part in the scenario, such as browser, Controller, service, and repository.
- **Lifeline:** a vertical dashed line representing the participant's existence over the scenario's duration.
- **Message:** an arrow representing a call, request, event, or response between participants.
- **Activation:** a narrow bar on a lifeline indicating the duration during which a participant executes an action.
- **Return message:** a message returning a result, usually drawn with a dashed line.
- **Combined fragment:** control blocks such as `alt`, `opt`, and `loop` representing conditional branches, optional actions, or loops.

Synchronous messages typically mean the caller waits for the operation to execute and return a result. Asynchronous messages indicate dispatching without waiting directly for a response over the same call path. Choose notation matching actual behavior; avoid using async arrows merely because a call traverses HTTP or code contains an `async` keyword.

### Example: Opening a Task Details Page

A GET scenario clarifies data reading and server-side View rendering in web MVC:

```mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant Browser as Browser
    participant Dispatcher as DispatcherServlet
    participant Controller as TaskController
    participant Service as TaskQueryService
    participant Repository as TaskRepository
    participant DB as Database
    participant Renderer as View Renderer
    participant Template as tasks/details

    User->>Browser: Open task 42
    Browser->>Dispatcher: GET /tasks/42
    Dispatcher->>Controller: Call handler details(42)
    Controller->>Service: getDetails(42, currentUser)
    Service->>Repository: findDetailsById(42)
    Repository->>DB: SELECT task and related data
    DB-->>Repository: Records
    Repository-->>Service: Query data
    Service-->>Controller: TaskDetailsView
    Controller-->>Dispatcher: View name + model
    Dispatcher->>Renderer: Resolve and render tasks/details
    Renderer->>Template: Pass TaskDetailsView
    Template-->>Renderer: HTML
    Renderer-->>Dispatcher: HTML content
    Dispatcher-->>Browser: HTTP 200 OK
    Browser-->>User: Display detail page
```

Reading top to bottom: the browser sends GET; the Dispatcher routes; the Controller calls the query service; the service fetches data via the repository; results map into `TaskDetailsView`; and the framework renders the template into HTML. The View never calls repositories or queries the database itself.

This diagram is a conceptual model. In a concrete framework, some steps may be performed by the same component—for example, handler adapter and `DispatcherServlet`, or renderer and template engine may be combined. Adjust participants to match real architecture when using diagrams for code reviews.

### Example: Submitting a Task Creation Form

A write request has more branches: conversion/validation errors, business errors, and success. The diagram below illustrates both primary branches:

```mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant Browser as Browser
    participant Dispatcher as DispatcherServlet
    participant Binder as DataBinder + Validator
    participant Controller as TaskController
    participant Service as TaskService
    participant Model as Task Model
    participant Repository as TaskRepository
    participant DB as Database
    participant View as View Renderer

    User->>Browser: Enter title and submit form
    Browser->>Dispatcher: POST /tasks
    Dispatcher->>Binder: Bind request to CreateTaskForm
    Binder->>Binder: Type conversion and validation
    alt Invalid data
        Binder-->>Dispatcher: BindingResult with errors
        Dispatcher->>Controller: Call handler with form and errors
        Controller-->>Dispatcher: tasks/new + form + errors
        Dispatcher->>View: Render form
        View-->>Dispatcher: HTML with error messages
        Dispatcher-->>Browser: HTTP 200 OK
        Browser-->>User: Display errors to fix
    else Valid data
        Binder-->>Dispatcher: Valid form
        Dispatcher->>Controller: Call handler with form
        Controller->>Service: create(CreateTaskCommand)
        Service->>Model: Create Task and check invariants
        Model-->>Service: Valid Task
        Service->>Repository: save(Task)
        Repository->>DB: INSERT task
        DB-->>Repository: Save result
        Repository-->>Service: Saved Task
        Service-->>Controller: Success result
        Controller-->>Dispatcher: redirect:/tasks
        Dispatcher-->>Browser: HTTP 303 / Location: /tasks
        Browser->>Dispatcher: GET /tasks
        Dispatcher->>Controller: Call handler list()
        Controller->>Service: listTasks(currentUser)
        Service->>Repository: findVisibleTasks(...)
        Repository->>DB: SELECT task list
        DB-->>Repository: Records
        Repository-->>Service: List data
        Service-->>Controller: TaskListView
        Controller-->>Dispatcher: tasks/index + model
        Dispatcher->>View: Render list
        View-->>Dispatcher: List HTML
        Dispatcher-->>Browser: HTTP 200 OK
        Browser-->>User: Display new task
    end
```

In Spring MVC, data binding and Bean Validation typically execute before the Controller method body runs. On errors, `BindingResult` lets the handler return the form along with errors. When valid, the Controller creates a command and calls the service. After saving succeeds, redirecting per Post/Redirect/Get ensures page refreshes do not immediately re-submit the POST.

The redirect status code may be 302 or 303 depending on framework and response configuration. With Post/Redirect/Get, 303 explicitly signals that the follow-up request is GET. Diagrams should document actual application behavior rather than assuming every framework returns the same code.

## Representing Error Branches and Optional Cases

Not every scenario follows the happy path. A useful sequence diagram illustrates branches that affect user behavior or system correctness.

| UML Fragment | Meaning | MVC Example |
|---|---|---|
| `alt` | Mutually exclusive conditional branches | Validation valid / invalid |
| `opt` | Block executed only when condition holds | Send notification email if user enabled preference |
| `loop` | Repeat block by condition or count | Process each item in a list |
| `par` | Blocks capable of running in parallel | Call two independent services to aggregate data |
| `break` | Stop remaining interaction when condition occurs | Reject early when unauthorized |

For example, if a user lacks permission to edit a task, the Controller or security layer can reject before invoking the update service. If the task is already completed and cannot be edited, the business service can return a state error. These two failures have different causes and usually warrant two distinct branches in the diagram.

```mermaid
sequenceDiagram
    actor User as User
    participant Controller
    participant Security as Authorization
    participant Service as TaskService
    participant Model as Task Model

    User->>Controller: PATCH /tasks/42
    Controller->>Security: Check edit permission
    alt Unauthorized
        Security-->>Controller: Access denied
        Controller-->>User: 403 Forbidden
    else Authorized
        Security-->>Controller: Allowed
        Controller->>Service: updateTask(42, command)
        Service->>Model: update(command)
        alt State allows editing
            Model-->>Service: Updated
            Service-->>Controller: Success
            Controller-->>User: 200 OK or redirect
        else State locked against edits
            Model-->>Service: Business rule error
            Service-->>Controller: Conflict
            Controller-->>User: 409 Conflict
        end
    end
```

There is no need to draw every technical exception or log line. Focus on branches that alter the use case outcome, API contract, data state, or user experience.

## From Requirements to Two Diagrams

A systematic approach starts from a concrete use case and produces both views:

1. **Choose the scenario:** e.g., view details, create, update, delete, or search. Identify actor, trigger, and expected outcome.
2. **Identify boundaries:** list external components, presentation layer, business layer, and storage layer.
3. **Draw the component diagram:** group components by responsibility; show primary interfaces and dependencies; label communication such as HTTP, command/query, repository contract, or render.
4. **Verify dependency direction:** Controller orchestrates services; services depend on business and storage contracts; infrastructure implements contracts. Avoid making Views or Controllers depend directly on the database.
5. **Draw the sequence diagram for the main flow:** include the actor and actual participants involved in the scenario; trace messages in order from request to response.
6. **Add key branches:** validation error, resource not found, unauthorized, business rule violation, and success.
7. **Cross-check both diagrams:** every message in the sequence diagram must correspond to a valid relationship in the component structure. If the sequence diagram invokes a service missing from the component diagram, decide whether that component belongs explicitly or the component diagram is at a higher level of abstraction.
8. **Verify against source code:** check actual routes, handler names, services, repositories, views, and responses. Update diagrams whenever architecture or flows change.

## Appropriate Level of Detail

An overly sketchy diagram fails to clarify boundaries; an overly detailed diagram quickly rots and becomes unreadable. Choose detail based on purpose:

- **Architecture discussions:** use module- or layer-level components showing only major dependencies.
- **Feature design:** show participating Controllers, application services, Models, repositories, and View renderers.
- **Debugging an issue:** focus on participants and branches related to the bug rather than drawing the entire system.
- **Security reviews:** include actors, authentication/authorization, validation, permission checkpoints, and where sensitive data is filtered.
- **Performance reviews:** highlight query counts, remote calls, parallel branches, and potential N+1 spots.

Do not cram every Java class into one component diagram. Do not build one giant sequence diagram covering every feature in the application. Splitting by use case or scenario keeps diagrams readable and verifiable.

## Common Diagramming Mistakes

- **Using a component diagram to show call ordering:** if you need to know who calls first and who returns next, use a sequence diagram.
- **Using a sequence diagram as a replacement for architecture:** one scenario shows only participants in that scenario, not all system dependencies.
- **Confusing classes with components:** a class may be an internal part of a component; split out a component only when a meaningful boundary or contract exists.
- **Unlabeled ambiguous arrows:** label arrows as dependency, service call, HTTP request, or return value.
- **Crowding high-level diagrams with framework internals:** include `DispatcherServlet`, data binders, or template engines only when they clarify responsibilities or flows under analysis.
- **Omitting error branches:** happy-path-only diagrams obscure where validation, permissions, and business rules are enforced.
- **Drawing repositories as if they were the Model:** repositories handle retrieval and storage; domain rules still belong inside the Model or domain services.
- **Letting diagrams drift from code:** outdated diagrams mislead readers into making decisions based on architecture that no longer exists. Keep diagrams near feature docs and update them alongside code changes.

## Using Diagrams to Inspect MVC Design Quality

These two diagrams serve not only for explanation—they also expose design flaws:

| Diagram Symptom | Potential Issue | Review Direction |
|---|---|---|
| Controller calls database directly | Controller coupled to persistence | Route queries through repository/service |
| View calls multiple repositories | Query logic pushed into presentation | Prepare ViewModel in application layer |
| Multiple Controllers repeat the same business steps | Scattered rules | Extract shared service or Model behavior |
| Model depends on templates or HTTP | Domain coupled to UI | Invert dependency, pass DTOs via Controller |
| One message calls service repeatedly in a loop | Potential redundant queries or N+1 | Review query API and data-loading strategy |
| Missing permission check branch | Possible missing access control | Locate server-side authentication and authorization |
| Two concurrent requests can pass the same check | Race condition risk | Guard updates via transactions, locks, or constraints |

When a diagram reveals a component with too many responsibilities or excessive dependencies, it signals a boundary review. When a sequence diagram has convoluted branches or a Controller orchestrates too many steps, consider moving coordination into an application service or splitting use cases.

## Checklist Before Sharing Diagrams

- Does the component diagram accurately show component boundaries and responsibilities?
- Are provided and required interfaces shown or labeled where needed?
- Is dependency direction consistent without unintended reverse dependencies?
- Does the sequence diagram clearly state the actor, trigger, and end result?
- Does message ordering match the real request flow?
- Are important validation, authorization, and business error branches included?
- Can participant and operation names be traced to source code?
- Does the level of detail match the audience and purpose?

Component diagrams help readers understand how an MVC application is divided into parts and which contracts link them. Sequence diagrams reveal how a concrete request traverses those parts, including outcomes and error branches. When both perspectives align with each other and with source code, they become practical tools for designing, reviewing, testing, and maintaining the application.
