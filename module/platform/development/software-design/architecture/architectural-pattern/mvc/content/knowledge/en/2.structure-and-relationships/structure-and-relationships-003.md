# Data Flow, Control Flow, and Dependency Direction in MVC

In the **MODEL_VIEW_CONTROLLER** module, learners need to understand how a web application organizes state and business logic, presents data, receives interactions, and processes requests across components. This topic belongs to the **Structure and Relationships** chapter: it explains three relationships that are often confused in MVC—where data goes, who receives control, and which components source code is allowed to depend on.

MVC (Model–View–Controller) separates responsibilities into Model, View, and Controller. However, simply dividing classes under those three names is not enough to produce a clear architecture. We must also define data contracts between components, boundaries for handling forms and errors, locations for security checks, and how each part is tested.

## 1. Three Concepts to Distinguish

**Data flow** describes how data is created, read, transformed, and handed off. For example: data from an HTTP form is converted into a create-book command, used to update the Model, and then the result is converted into display data.

**Control flow** describes which component invokes which, at what time, and under what condition. For example: the router dispatches a request to the Controller; the Controller invokes a use case; once the use case completes, the Controller selects the response result.

**Dependency direction** describes which component's contracts another component's source code must know or reference. This is a design-time and compile-time relationship. It does not necessarily match the function-call direction at runtime.

| Perspective | Key question | Example in MVC |
|---|---|---|
| Data flow | Where does data travel from and to? | Form request → request DTO → command → Model → view model |
| Control flow | Who hands off the next processing step? | Router → Controller → application service → repository |
| Dependency direction | Which contract does source code depend on? | Controller depends on the application service interface |

These three perspectives are related but not interchangeable. A call can go from Controller into Model at runtime, while the Controller depends only on an interface defined in the application layer. Result data can travel back through return values without reversing the source-code dependency direction.

## 2. Roles of Model, View, and Controller

| Component | Primary responsibility | Should not take on |
|---|---|---|
| **Model** | Represent application state and business rules; provide operations to read, mutate, and preserve data validity | Knowing HTTP routes, building HTML, or handling UI details |
| **View** | Present data to the user or consumer; display statuses and errors according to the provided contract | Deciding business rules, access permissions, or arbitrarily querying the database |
| **Controller** | Receive interactions/requests, turn input data into appropriate calls, coordinate processing, and choose response results | Holding all business logic, managing complex queries directly, or becoming a place for long-lived state |

### 2.1. Model Is Not Synonymous with the Database

The Model is the part that describes data and behavior meaningful to the application. Depending on organization, the Model can include domain objects, business rules, domain services, data access contracts, and read models.

The database is merely a storage mechanism. SQL tables, ORM entities, or query result rows do not automatically represent the full Model. For instance, the rule "a published book cannot be deleted while an open loan transaction exists" is a business rule; it needs to be protected in the domain or use case, rather than relying solely on hiding the Delete button in the UI.

In a small application, the Model can be implemented with simple classes alongside DAOs or repositories. As the application grows, use cases and data access ports should be separated so business logic is not tightly coupled to a framework or database management system.

### 2.2. View Presents According to a Contract

A View can be a server-side HTML page, a browser-side UI, a desktop screen, or a JSON response serializer. What they share is that the View receives prepared data according to a contract tailored for presentation.

In web MVC, the Controller usually provides a view model or response DTO. The View can format dates, arrange how labels are displayed, and present messages; it should not perform rules such as calculating valid sale prices or deciding whether the user has permission to edit a record.

### 2.3. Controller Coordinates Requests

The Controller is the entry point for interactions. For web applications, the framework usually handles mapping URLs and HTTP methods to Controller actions, binding request data, invoking input validators, and applying appropriate filters.

The Controller should keep its coordination concise: extract inputs, call the right use case, and convert the result into a response. Business rules should live in the Model or use case invoked by the Controller. This organization allows the same business logic to be invoked from an HTTP API, a background job, or another interface without duplicating logic.

## 3. Data Flow Through a Web Request

Consider a book management feature. The user opens the book list, and then submits a form to create a new book.

### 3.1. Reading Data

A read request typically passes through the following steps:

1. The browser sends a request, for example **GET /books?page=2**.
2. The router identifies the corresponding Controller and action.
3. The Controller reads bound parameters, checks access permissions, and calls the list-query use case.
4. The use case fetches data through a repository or query port.
5. The result is mapped into a read DTO or view model.
6. The Controller returns the view/result; the framework renders HTML or serializes JSON.
7. The browser displays the result.

Data typically travels from storage toward the View. Control flow, however, follows calls from the Router to the Controller, and then to the use case and repository. This is why you should not use the word "flow" without specifying whether you mean data or control.

### 3.2. Writing Data from a Form

For write requests, input data must be treated as untrusted, even when the UI already performs JavaScript validation.

1. The View sends **POST /books** with the form fields.
2. The framework binds the request into a request DTO. Malformed data or missing required fields can be rejected at this step.
3. The Controller checks authentication status, execution permissions, and input-level validity.
4. The Controller turns the data into a command expressing business intent, such as **CreateBookCommand**.
5. The use case enforces business rules, creates or mutates domain objects, and requests persistence via a repository.
6. The repository adapter executes the database operation within an appropriate transaction scope.
7. The use case returns a result; the Controller decides on a success response, redirect, or error response.
8. The View displays the updated list or the form along with error messages.

For HTML forms, the **Post/Redirect/Get (PRG)** pattern is often suitable: after a successful POST, the server returns a redirect to a GET page. This reduces the risk of users reloading the page and resubmitting the same form. For APIs, the response might be **201 Created** along with the location of the newly created resource. The exact shape depends on the application's HTTP contract.

### 3.3. Data Diagram

The diagram below depicts data moving through the main steps. Arrows indicate the direction of data transfer or transformation, not source-code dependency rules.

~~~mermaid
flowchart LR
    U["User"] --> V["View / Form"]
    V --> R["HTTP Request"]
    R --> C["Controller"]
    C --> I["Request DTO / Command"]
    I --> A["Application Service"]
    A --> M["Model / Domain"]
    A --> P["Repository"]
    P --> DB[("Database")]
    DB --> P
    P --> A
    A --> O["Result / Read DTO"]
    O --> C
    C --> VM["View Model / Response DTO"]
    VM --> V2["View / Serializer"]
    V2 --> U
~~~

In practice, data does not have to pass through every single object type above. A simple query can return a read DTO directly; a small application might not need a separate application service yet. What matters is that each contract has a clear purpose and does not expose unnecessary internal details.

## 4. Control Flow and Decision Points

Control flow is usually initiated by an event: an HTTP request, a UI interaction, or a message from another system. In synchronous web MVC, the common sequence is:

~~~mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant Browser as Browser / View
    participant Router as Router
    participant C as Controller
    participant A as Application Service
    participant D as Model / Domain
    participant Repo as Repository Port
    participant DB as Database

    User->>Browser: Submit create-book form
    Browser->>Router: POST /books
    Router->>C: Dispatch request to action
    C->>C: Bind, validate input, and check permissions
    C->>A: create(CreateBookCommand)
    A->>Repo: Check required data
    Repo->>DB: Query
    DB-->>Repo: Result
    Repo-->>A: Domain data
    A->>D: Enforce business rules
    D-->>A: Valid state or business error
    A->>Repo: Save changes
    Repo->>DB: Write in transaction
    DB-->>Repo: Save result
    Repo-->>A: Done
    A-->>C: Use case result
    C-->>Browser: Redirect or HTTP response
    Browser-->>User: Display result
~~~

Important decision points in this sequence include:

- **Is the route valid?** If no matching route exists, the request ends with a not-found response.
- **Is the sender authenticated?** If not, the application may require login.
- **Does the sender have permission to act on this specific resource?** Permissions must be checked against the user and the resource, not merely based on whether the UI displays an action button.
- **Is the input data structurally valid?** Binding or validation errors are returned according to the form/API contract.
- **Are business rules satisfied?** The Model or use case may reject the operation even when the request is well-formed.
- **Did persistence succeed?** Infrastructure errors need to be handled at the appropriate boundary and translated into safe responses.

Not every request runs through the exact same branch. Middleware, filters, interceptors, or exception handlers can run before, after, or around an action. These mechanisms are commonly used for authentication, logging, timing, transaction management, or error mapping. They complement MVC rather than replacing the responsibilities of Model, View, and Controller.

### 4.1. Distinguishing Synchronous Calls and Asynchronous Events

In the example above, the Controller calls the use case and waits for the result. Some applications use events or queues for long-running work, such as sending an email after creating an order. In that case, the use case can persist the data and publish an event; a worker processes the email afterward.

Asynchronous events change completion timing and how errors are reported. The HTTP response may only confirm that the request has been accepted while background work is still running. Processing states, retries, and idempotency must be designed clearly; the View should not be led to assume that all background tasks have completed as soon as a response arrives.

## 5. Dependency Direction Between Components

Runtime control flow does not automatically dictate source-code dependency direction. For example, the framework invokes the Controller through routing and object instantiation. The Controller can call an application-layer interface; at runtime, dependency injection provides a concrete implementation class. Thus, the caller at runtime and the component referenced in source code are not necessarily the same.

In a layered MVC web application, dependency relationships can be organized as follows:

~~~mermaid
flowchart TB
    subgraph Presentation["Presentation Layer"]
        Router["Framework / Router"] --> Controller["Controller"]
        Controller --> AppContract["Application Service Interface"]
        Controller --> VM["View Model"]
        View["View / Template"] --> VM
    end

    subgraph Application["Application and Domain Layer"]
        AppService["Application Service"] --> Domain["Domain Model"]
        AppService --> RepoPort["Repository Interface"]
        AppService -. "implements" .-> AppContract
    end

    subgraph Infrastructure["Infrastructure Layer"]
        RepoAdapter["Repository Adapter"] -. "implements" .-> RepoPort
        RepoAdapter --> Database[("Database")]
    end
~~~

In this diagram, solid arrows represent source code referencing a contract or component; dashed arrows represent interface implementation relationships. This is a common organization, not a mandatory structure for every MVC variant.

### 5.1. Useful Dependency Rules

- The Controller can depend on a use case or application service contract to request executing an action.
- The View depends on a presentation data contract, such as a view model. The View does not need to know which table or repository the data came from.
- A use case can depend on the Model and repository interfaces. Concrete adapters are responsible for communicating with the database or external services.
- The domain Model should not import Controllers, Views, HTTP routes, or UI classes. Business rules must remain viable even if the web UI is replaced with another interface.
- Framework details should stay at the integration boundary. If a domain object must extend a Controller class or use HTTP request types to enforce business rules, the boundaries have been inverted.

In classic MVC, the View may read the Model directly or subscribe to notifications when the Model changes. In some web frameworks, the Controller prepares data and passes it to a template. These variants differ in runtime coordination, but should still preserve the principle: business logic does not depend on presentation.

### 5.2. Do Not Confuse Dependency Direction with Return Data Direction

Suppose the Controller calls **books.findAll()** on the **BookApplicationService** interface. The list result is returned from the application layer to the Controller and then passed to the View. Data travels in the return direction of the call.

However, the Controller's source code only needs to know the **BookApplicationService** interface. If this interface belongs to the application layer and the implementation class is registered via dependency injection, the Controller does not need to reference the repository adapter or database driver directly. The return direction of data does not make the Controller depend back on infrastructure.

Similarly, a repository adapter can depend on the repository interface in order to implement it. The application layer invokes the interface; at runtime, the injected object is the concrete adapter. This is how business policies stay stable when storage technologies change.

## 6. Designing Data Contracts

Each boundary should have data types suited to its purpose. In a book management application, we can distinguish:

| Contract | Role | Example fields |
|---|---|---|
| Request DTO | Receives data from HTTP; reflects external input structure | **title**, **author** |
| Command | Expresses the business intent to execute | **title**, **author** |
| Domain object | Holds state and protects business invariants | **Book**, **BookId**, publication status |
| Read DTO | Returns data optimized for a query | **id**, **title**, **author** |
| View model | Supplies data and state a View needs to present | **books**, **pageTitle**, **message** |
| Response DTO | Formats public data for an API | **id**, **title**, **links** |

These types may share some fields, but should not be merged merely because their current shapes look alike. A Request DTO is data coming from outside; a domain object must protect rules; a view model may carry presentation info; a response DTO is a public API commitment. When requirements change, each contract can evolve for its own reasons.

### 6.1. Illustrative Java Example

The following code illustrates a thin Controller. Response types and application classes are simplified to focus on data boundaries; imports and framework integration details are omitted.

~~~java
public record CreateBookRequest(String title, String author) {}

public record CreateBookCommand(String title, String author) {}

public record BookRow(long id, String title, String author) {}

public record BookListView(List<BookRow> books, String message) {}

public interface BookApplicationService {
    List<BookRow> findAll();

    void create(CreateBookCommand command);
}

public final class BookController {
    private final BookApplicationService books;

    public BookController(BookApplicationService books) {
        this.books = books;
    }

    public BookListView index() {
        return new BookListView(books.findAll(), null);
    }

    public RedirectResult create(CreateBookRequest request) {
        var command = new CreateBookCommand(
            request.title(),
            request.author()
        );

        books.create(command);
        return RedirectResult.to("/books");
    }
}
~~~

In this example:

- The framework receives the HTTP request and binds the data into **CreateBookRequest**.
- The Controller converts the request DTO into **CreateBookCommand**, then calls the **BookApplicationService** interface.
- The application service enforces business rules and works with the Model/repository.
- **BookRow** is read data meant for the list; it does not need to be an ORM entity.
- **BookListView** is the contract the View uses to display the page.

In real code, invalid requests, access permissions, business errors, and infrastructure errors must be handled. Bean Validation can be used at the HTTP boundary, yet the use case must still protect business rules because it can be invoked from multiple entry points. Never assume every call arrives through an already validated form.

### 6.2. Choosing Just Enough Conversion

Converting between request DTO, command, domain object, and view model keeps boundaries clear, but every mapping layer also has a cost. There is no need to create a new type for every step if two contracts genuinely share the same lifecycle and meaning.

Separate data types when there is at least one meaningful difference: trust level, ownership, validation rules, rate of change, public visibility, or presentation purpose. Avoid both extremes: using a single ORM entity across all layers, or creating multiple identical DTOs without a reason.

## 7. Forms, Errors, and Security at the Right Boundary

The request flow must handle invalid data and unauthorized access consistently.

### 7.1. Multi-Level Data Checks

- **Binding and input validation:** check types, formats, required fields, length limits, and request structure. For example, the create-book page requires a non-empty title.
- **Business rules:** check conditions that depend on domain state. For example, disallow creating an ISBN that already exists if business rules require uniqueness.
- **Storage constraints:** the database can enforce uniqueness, foreign keys, and concurrency constraints. This is the last line of defense for data integrity, not a replacement for validation and domain rules.

When data is invalid, the response should indicate the rejected field or condition in a way the user can act on. Do not return stack traces, SQL statements, or sensitive information to the View.

### 7.2. Authentication and Authorization Checks

Authentication answers "who is sending the request?". Authorization answers "is this person allowed to perform this action on this resource?". Permission checks must rely on verified identity and the actual resource. Hiding an edit or delete button in the View only improves UX; users can still send HTTP requests directly.

For state-changing operations via session cookies, apply framework-appropriate CSRF protection. When displaying user-entered data, the View must escape output contextually to mitigate XSS. Do not put secrets, tokens, or unnecessary personal data into view models or logs.

### 7.3. Transactions and Errors

A data-writing use case is usually the right boundary for defining a transaction: either all necessary changes are saved successfully, or the state is rolled back according to policy. Do not open overly broad transactions and hold them open while waiting for users or calling slow external services.

Errors should be mapped at the appropriate boundary. Input errors can return to the form with messages; not-found errors can become HTTP 404; business conflicts can be represented by HTTP 409 or domain error codes per the API contract. System errors should be logged with a correlation ID for investigation, while public responses only provide safe information.

## 8. State and Data Lifecycle

Not all data shares the same lifecycle. Clearly distinguishing kinds of state helps avoid data leaks between users and concurrency bugs.

- **Persistent domain state:** business data that must be stored, such as books and publication status.
- **Per-request state:** data needed only during a single processing cycle, such as request DTOs, validation results, and view models.
- **Session or user state:** data tied to a login session or user, such as language preference; requires lifetime and access control.
- **UI state:** temporary data such as the active tab or unsaved draft content, which can live in the browser.

Do not store request-specific data in shared mutable fields of a Controller or singleton service. In a concurrent server, multiple requests may share the same instance; unisolated shared state can mix data across users. When long-lived state is needed, choose storage and synchronization matching the data's lifecycle.

## 9. Common Design Mistakes

| Sign | Consequence | Remedy |
|---|---|---|
| Controller contains long queries and business rules | Hard to test, hard to reuse business logic | Move behavior into the appropriate use case or Model |
| View accesses the database directly | Mixes presentation with data access, easily causes uncontrolled queries | Provide a read DTO or view model from the processing layer |
| Model imports HTTP types or UI classes | Business logic is locked to one presentation mechanism | Keep HTTP types at the boundary; use domain types or application contracts |
| Returning ORM entities directly to API/View | Exposes storage structure, may leak sensitive fields or trigger unintended data loading | Use intentional response DTOs or view models |
| Using one DTO for every layer | API changes can impact domain and UI | Separate contracts when meaning or lifecycles differ |
| Checking permissions only by hiding buttons in the View | Direct requests can bypass the UI | Enforce permissions on the server side for each resource and action |
| Storing request state in shared fields | Concurrent requests can overwrite each other's data | Use local variables, request-scoped objects, or controlled state stores |
| Controller calls multiple concrete adapters directly | Infrastructure dependencies leak into presentation layer | Group operations by use case and depend on appropriate interfaces |

A sign worth examining is a **fat controller**: an action with many business branches, coordinating multiple repositories, managing transactions, and formatting results all at once. Start by identifying which parts are HTTP protocol checks, which are business rules, which are data access, and which are presentation; then place each responsibility behind the right boundary.

## 10. Testing by Flow and by Dependency Direction

MVC can be tested at multiple levels, each verifying one kind of contract:

1. **Unit tests for Model/domain:** verify invariants and business rules without needing HTTP or a real database.
2. **Tests for application service:** verify a use case calls the required ports and handles results and errors; fake repositories can be used to control data.
3. **Tests for Controller:** verify request binding, validation and permission enforcement, proper command creation, and appropriate HTTP result or view selection.
4. **Tests for View:** verify data is presented properly, error messages appear, and user input is escaped.
5. **Integration tests:** send requests through the router/framework to a test storage layer to confirm contracts work together.

Beyond behavioral tests, dependency rules can be checked with architecture analysis tools or package checks. For example, the domain package must not import controller, template, or specific database adapter packages. This kind of check prevents a small change from accidentally inverting dependency direction.

When investigating a bug, trace three separate questions: at which step did the data become wrong, which branch did control flow take, and which component directly depends on the detail causing the bug. This analysis pinpoints the exact boundary to fix instead of merely adding another condition to the current action.

## 11. Checklist When Designing an MVC Flow

- [ ] Every request has a clear route and responsible Controller/action.
- [ ] Input data has its own contract and is validated at the boundary.
- [ ] Business rules are protected in the Model or use case, even when there are multiple entry points.
- [ ] The Controller coordinates and selects responses; it does not hoard all business logic.
- [ ] The View receives intentional presentation data and does not access storage directly.
- [ ] Source-code dependency direction points toward stable contracts; the domain does not depend on UI or web frameworks.
- [ ] Authorization is checked on the server side against the specific resource.
- [ ] Transactions, errors, and state are scoped properly to the use case lifecycle.
- [ ] Tests exist for domain rules, Controllers, Views, and at least key integration flows.

When these three concepts are separated, MVC becomes an explainable and verifiable structure: data flow shows how information is transformed, control flow shows how requests are coordinated, and dependency direction shows which components can change without dragging others along.
