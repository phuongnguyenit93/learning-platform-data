# Distinguishing MVC, Three-Tier Architecture, and REST

When designing a web application, the terms **MVC**, **three-tier architecture**, and **REST** often appear together. They are easily mistaken for three mutually exclusive alternatives, yet in reality they describe different aspects of a system.

- **MVC (Model–View–Controller)** is a pattern for organizing presentation and interaction: separating state/model, display rendering, and control handling.
- **Three-tier architecture** is a way of dividing an application's major responsibilities into a presentation tier, a business tier, and a data access tier.
- **REST (Representational State Transfer)** is an architectural style for distributed systems, organizing communication around resources and the constraints of a uniform interface.

An application can use all three: MVC in the presentation layer, three-tier architecture to structure the whole system, and REST to provide an API for browsers or mobile apps. To choose the right organization, you first need to know which question each concept answers.

## 1. Three Concepts Answering Three Different Questions

Consider a task management application. Users open a task list, create a new task, and mark a task completed. The application has an HTML UI, a JSON API, and a database.

| Concept | Primary Question | Focus | Example in the Task Application |
|---|---|---|---|
| MVC | Who receives interactions and who decides how to present them? | Separating Model, View, and Controller | `TaskController`, `TaskListView`, `Task` or `TaskListViewModel` data |
| Three-tier | Into which major parts are application responsibilities divided? | Presentation, Business, Data Access | Web layer, application/domain layer, repository/database layer |
| REST | Over what contract do clients and servers communicate? | Resources, representations, methods, state, and communication constraints | `GET /api/tasks/42`, `PATCH /api/tasks/42` |

The three concepts do not lie on the same axis. MVC structures one part of an application; three-tier structures responsibilities across the application; REST shapes how independent components communicate over the network.

## 2. MVC: Separating Model, Display, and Control

MVC separates three roles in an interaction flow:

- **Model:** represents state and rules related to the data the application operates on. Depending on design, the Model may include domain models, application models, query data, or view models. The Model is not synonymous with a database table.
- **View:** presents information to the user or client. In server-rendered applications, the View is typically an HTML template. In some variants, the View can be a client-side UI component.
- **Controller:** receives actions or requests, passes input data to the appropriate handler, and selects the presentation result.

Basic flow of an HTML page:

```mermaid
flowchart LR
    U[User] --> V[View / Form]
    V -->|Request| C[Controller]
    C -->|Invoke use case| M[Model / Application]
    M -->|Result data| C
    C -->|View data| V2[View render]
    V2 --> U
```

Example with Spring MVC:

```java
@Controller
@RequestMapping("/tasks")
public class TaskPageController {
    private final TaskQueryService taskQueryService;

    public TaskPageController(TaskQueryService taskQueryService) {
        this.taskQueryService = taskQueryService;
    }

    @GetMapping
    public String list(Model model) {
        model.addAttribute("tasks", taskQueryService.getTaskList());
        return "tasks/list";
    }
}
```

The Controller receives `GET /tasks`, fetches the data to display, and returns the template name `tasks/list`. The view engine renders HTML. Here `org.springframework.ui.Model` is an attribute container for the View; it is neither a domain model nor a persistence entity.

MVC does not require every application to render HTML on the server. A controller can return JSON instead of a View name. Spring's `@RestController` still uses Spring MVC's request-dispatching infrastructure, while the response body is converted via `HttpMessageConverter`.

## 3. Three-Tier Architecture: Dividing Whole-Application Responsibilities

Three-tier architecture typically divides an application into:

1. **Presentation tier:** receives interactions, validates transport-level input, and presents results.
2. **Business tier:** executes use cases, business rules, and Model coordination.
3. **Data access tier:** accesses, queries, and persists data through repositories or data access components.

```mermaid
flowchart TD
    subgraph P[Presentation tier]
        V[View / REST endpoint]
        C[Controller]
    end
    subgraph B[Business tier]
        A[Application Service]
        D[Domain Model]
    end
    subgraph T[Data access tier]
        R[Repository]
        DB[(Database)]
    end
    V --> C
    C --> A
    A --> D
    A --> R
    R --> DB
    DB --> R
    R --> A
    A --> C
    C --> V
```

Example package structure:

```text
com.example.tasks
  web/
    TaskPageController.java
    TaskApiController.java
    form/
    response/
  application/
    TaskCommandService.java
    TaskQueryService.java
  domain/
    Task.java
    TaskStatus.java
    TaskPolicy.java
  infrastructure/
    persistence/
      TaskEntity.java
      SpringDataTaskRepository.java
```

This is an illustrative layout. Projects can organize by feature or bounded context while maintaining similar responsibility boundaries.

Presentation should not contain critical business rules; the business tier should not depend directly on the Servlet API or template engine; data access should not dictate UI messages. Clear boundaries allow changing the UI, database, or communication mechanism without forcing the entire application to change.

### Layer and Tier Can Be Used with Different Meanings

In practice, the terms *layer* and *tier* are sometimes used interchangeably in documentation. A useful distinction is:

- **Layer** usually refers to logical and responsibility boundaries inside source code.
- **Tier**, in a strict deployment sense, refers to a part deployed or operated separately, potentially on a different process or server.

For instance, presentation, business, and data access can be three layers inside a single Spring Boot application running in one process. They are not necessarily three physical tiers. When the web server, application server, and database are deployed separately, we can speak of three deployment tiers. When reading architecture docs, check whether the author means logical layering or deployment topology.

## 4. REST: An Architectural Style for Network Communication

REST was described by Roy Fielding as an architectural style for distributed systems. REST focuses on resources and how clients manipulate resource representations through a uniform interface.

Example resources in a task application:

- Task collection: `/api/tasks`
- A single task: `/api/tasks/42`
- Task comments: `/api/tasks/42/comments`

Clients do not need to know how many Java classes, which repositories, or which database the server uses. Clients interact through a published communication contract.

REST defines key architectural constraints:

1. **Client–server:** separates client UI concerns from server-side storage and processing.
2. **Stateless:** each request carries enough information for the server to understand and process it; the server does not rely on hidden session state to interpret subsequent requests. This does not mean the application stores no business data or has no user accounts.
3. **Cacheable:** responses explicitly state whether they may be cached and within what scope.
4. **Uniform interface:** client and server communicate via a uniform interface comprising resource identification, manipulation through representations, self-descriptive messages, and hypermedia as the engine of application state.
5. **Layered system:** the client does not need to know whether it connects directly to the origin server or through gateways, proxies, or intermediary layers.
6. **Code-on-demand (optional):** the server may supply executable code to the client, such as scripts; this constraint is optional.

An API using JSON over HTTP is commonly called a REST API, yet using JSON and HTTP alone does not automatically satisfy every REST constraint. In particular, hypermedia and uniform interface constraints are often simplified in real-world APIs. When designing, describe compliance accurately rather than relying solely on the label.

REST is an architectural style, not the name of a specific protocol. HTTP is a common implementation because it already provides methods, statuses, headers, caching, and URI-based resource identification. A representation can provide links so clients discover next actions instead of manually constructing URLs from private conventions:

```json
{
  "id": 42,
  "title": "Prepare report",
  "status": "OPEN",
  "_links": {
    "self": { "href": "/api/tasks/42" },
    "project": { "href": "/api/projects/7" },
    "complete": { "href": "/api/tasks/42/complete", "method": "POST" }
  }
}
```

This is an example representation with hypermedia-style links; the `method` field is an illustrative convention in this example, not a universal mandatory field across all formats. As resource state changes, the server can expose the set of links matching currently permitted actions.

## 5. REST Uses HTTP Methods and Resource Representations

A REST-style API typically names URLs after resources and uses methods to express the type of operation.

| Request | Common Meaning | Example |
|---|---|---|
| `GET /api/tasks` | Read task list | Returns collection or paginated results |
| `GET /api/tasks/42` | Read one task | Returns representation of task 42 |
| `POST /api/tasks` | Create resource or process a collection command | Returns `201 Created` and `Location` on creation |
| `PUT /api/tasks/42` | Replace an editable representation of the resource | Client sends full representation state per contract |
| `PATCH /api/tasks/42` | Partially update the resource | Sends only changed fields per defined patch semantics |
| `DELETE /api/tasks/42` | Request resource deletion | Returns status matching deletion outcome |

Example creation response:

```http
POST /api/tasks
Content-Type: application/json

{
  "title": "Prepare report",
  "description": "Summarize monthly metrics"
}
```

```http
HTTP/1.1 201 Created
Location: /api/tasks/42
Content-Type: application/json

{
  "id": 42,
  "title": "Prepare report",
  "description": "Summarize monthly metrics",
  "status": "OPEN"
}
```

A response is a representation of the resource, not necessarily a copy of a database entity. It can omit internal fields, rename properties, aggregate data, or include links the client is allowed to follow.

### Do Not Conflate REST with RPC

An RPC-style API typically names endpoints after actions, for example:

```http
POST /api/completeTask
```

Resource-oriented design can express status updates via `PATCH /api/tasks/42` with an appropriate representation, or use an explicitly modeled status/action sub-resource. In practice, an action endpoint like `/api/tasks/42/complete` can still be a pragmatic choice when an action carries dedicated rules; what matters is that the contract and semantics are explicitly defined. Do not merely rename URLs to nouns and declare the API RESTful.

## 6. Combining MVC and REST in the Same Application

Spring MVC enables the same application to serve HTML pages to browsers and JSON APIs to SPAs or mobile apps. Both can share the same application services and domain model.

```mermaid
flowchart TD
    H[Browser requests HTML] --> PC[TaskPageController]
    J[Mobile / SPA requests JSON] --> AC[TaskApiController]
    PC --> S[TaskQueryService / TaskCommandService]
    AC --> S
    S --> D[Domain Model]
    S --> R[TaskRepository]
    R --> DB[(Database)]
    DB --> R
    R --> S
    S --> PC
    S --> AC
    PC --> V[Template View]
    AC --> DTO[Response DTO]
    V --> HTML[HTML response]
    DTO --> JSON[JSON representation]
```

Example HTML Controller:

```java
@Controller
@RequestMapping("/tasks")
public class TaskPageController {
    private final TaskQueryService queryService;

    public TaskPageController(TaskQueryService queryService) {
        this.queryService = queryService;
    }

    @GetMapping("/{id}")
    public String detail(@PathVariable long id, Model model) {
        model.addAttribute("task", queryService.getDetail(id));
        return "tasks/detail";
    }
}
```

Example REST API Controller:

```java
@RestController
@RequestMapping("/api/tasks")
public class TaskApiController {
    private final TaskQueryService queryService;

    public TaskApiController(TaskQueryService queryService) {
        this.queryService = queryService;
    }

    @GetMapping("/{id}")
    public TaskResponse detail(@PathVariable long id) {
        return queryService.getResponse(id);
    }
}
```

The two Controllers differ in how they receive input and present responses. The Service can be shared because business rules should not depend on whether the client receives HTML or JSON.

## 7. `@Controller` and `@RestController` Differ in Presentation Output

In Spring MVC:

- `@Controller` typically returns a View name or `ModelAndView`; the framework uses `ViewResolver` to locate a template and render the response.
- `@RestController` is equivalent to `@Controller` combined with `@ResponseBody` at the class level; the return value is written directly to the response body via `HttpMessageConverter`.

Example:

```java
@Controller
class TaskPageController {
    @GetMapping("/tasks")
    String list(Model model) {
        model.addAttribute("tasks", taskQueryService.getTaskList());
        return "tasks/list";
    }
}
```

```java
@RestController
class TaskApiController {
    @GetMapping("/api/tasks")
    List<TaskResponse> list() {
        return taskQueryService.getTaskResponses();
    }
}
```

Both still flow through `DispatcherServlet`, `HandlerMapping`, `HandlerAdapter`, and Spring MVC argument-resolution mechanisms. The difference lies in how the framework interprets the return value and builds the response.

REST does not require Spring MVC. You can implement a REST API using other frameworks or technologies. Conversely, Spring MVC can serve HTML pages, RPC-style APIs, or internal endpoints not intended to be strictly RESTful.

## 8. Where Does MVC Fit Inside Three Tiers?

In a three-tier application, MVC usually sits primarily in the presentation tier:

| Component | Typical Tier/Layer | Role |
|---|---|---|
| HTML template / frontend view | Presentation | Displays data and receives interactions |
| Spring MVC Controller | Presentation | Receives HTTP requests and selects responses |
| Request DTO / Form object | Presentation boundary | Defines input data contract |
| Application Service | Business | Coordinates use cases |
| Domain Model | Business | Protects business rules and state |
| Repository interface/implementation | Data access or domain boundary depending on organization | Reads and writes data |
| Database | Data tier | Durable storage |

Specific boundaries vary by architecture. For example, in Hexagonal Architecture, the repository interface may live in the core/application domain while the implementation sits in infrastructure. The table above describes a common three-tier split, not a mandatory packaging rule.

### Model in MVC Is Not Synonymous with the Business Tier

This is a frequent point of confusion. The word "Model" in MVC has flexible scope: it can be data consumed by the View, a domain model, or a set of collaborating objects. The Business tier is a broad area of responsibility, usually encompassing application services, domain models, policies, and other business components.

Therefore, do not assume the entire Business tier is a single `Model` class, or that every object named `Model` contains business rules.

### Controller Is Not the Entire Business Tier

A Controller should coordinate requests and responses at the web boundary. If a Controller computes fees, checks state-transition rules, queries multiple repositories, and sends emails itself, it is taking over Business-tier responsibilities. Move use cases into Services/Models so they can be invoked from HTML Controllers, REST Controllers, background jobs, or message consumers.

## 9. Distinguishing All Three Concepts Through the Same Action

Suppose a user wants to complete task 42.

**From the MVC perspective:** The Controller receives the action, invokes the use case, and selects the detail page or response to present the updated state.

**From the three-tier perspective:** The request enters the presentation tier; the business tier checks whether the task is allowed to complete; the data access tier persists the new state.

**From the REST perspective:** The client sends a request according to the resource contract, for example:

```http
PATCH /api/tasks/42
Content-Type: application/merge-patch+json

{"status":"COMPLETED"}
```

Or the API can define an explicit command:

```http
POST /api/tasks/42/complete
```

The server checks permissions and state-transition rules before updating. The client is not permitted to bypass rules simply by sending an arbitrary status value.

All three perspectives can describe the exact same request without contradiction: MVC describes web components; three-tier describes where responsibilities execute; REST describes the communication contract between client and server.

## 10. Common Architectural Combinations

| Combination | Example | When Appropriate |
|---|---|---|
| MVC + three-tier, no REST API | Server-rendered app using forms and templates | Internal tools or websites primarily serving HTML |
| MVC + three-tier + REST API | Spring Boot with HTML Controllers and REST Controllers sharing Services | Need web, mobile, or partner integrations |
| REST + three-tier, without an MVC framework | API built with simple handlers/routers | Backend API not needing a specific MVC pattern |
| MVC in presentation of a multi-tier system | Web tier calling separate application tier and data tier | Large systems needing independent scaling or isolation |
| Frontend MVC and backend REST | SPA with client-side components/views/controllers calling a REST API | Rich interactive UIs and independent backend |

MVC does not require three tiers. Three tiers do not require MVC. Nor does REST require three-tier architecture, even though many systems use them together.

## 11. REST Client–Server Does Not Equal a Three-Tier Deployment

A client calling a REST API typically communicates with a server over the network. That does not automatically make the backend a three-tier architecture.

For example, a REST server may be a monolith with controllers, services, and repositories in the same process. Conversely, a three-tier system may use protocols other than REST between tiers, such as messaging, RPC, or database protocols.

The differences:

- REST describes communication constraints and how resources are manipulated.
- Three-tier describes the separation of responsibilities and, in the deployment sense, independently running zones.
- Client–server is one constraint within REST, not proof that the server is split into three tiers.

Do not call an application microservices merely because it exposes REST endpoints. Microservices concern service boundaries, data ownership, independent deployment, and operations; REST is just one possible communication style between them.

## 12. Choosing Suitable API Contracts and DTOs

REST representations should not be ORM entities returned directly to clients. Entities can carry lazy relationships, internal fields, storage versions, or unpublished data. DTOs define representations independent of persistence structures.

Example:

```java
public record TaskResponse(
        long id,
        String title,
        String status,
        String assigneeName) {
}
```

Request DTOs should also describe the data clients are allowed to send for each action:

```java
public record CreateTaskRequest(
        @NotBlank @Size(max = 200) String title,
        @Size(max = 1000) String description) {
}
```

The Controller receives the DTO, validates data at the web boundary, and translates it into a command/query for the Application Service. Services should not depend on `HttpServletRequest`, `Model`, `ResponseEntity`, or Spring MVC annotations.

```java
@PostMapping
public ResponseEntity<TaskResponse> create(
        @Valid @RequestBody CreateTaskRequest request,
        @AuthenticationPrincipal AppUserPrincipal actor) {

    TaskResponse created = taskCommandService.create(
            new CreateTaskCommand(
                    request.title(),
                    request.description(),
                    actor.userId()));

    URI location = URI.create("/api/tasks/" + created.id());
    return ResponseEntity.created(location).body(created);
}
```

This example combines REST semantics (`201 Created`, `Location`), an MVC Controller, and a business service in a three-tier architecture.

## 13. Testing Reflects the Three Perspectives Too

Each concept suggests a distinct set of tests:

| Perspective | What to Test | Example |
|---|---|---|
| MVC | Mapping, binding, validation, View selection, or response body | `MockMvc` verifies `GET /tasks` returns the expected template |
| Three-tier | Responsibility boundaries, use cases, persistence, and transactions | Unit tests for Service/Model; integration tests for Repository and database |
| REST | Methods, statuses, headers, representations, caching, and request semantics | Verify `POST` returns `201` and `Location`; `GET` does not mutate data |

A single integration test can cover all three perspectives. For example, `MockMvc` sends `POST /api/tasks`, the request passes through the REST Controller, Service, and Repository, and the test verifies both the `201 Created` response and the persisted record.

Browser E2E tests verify actual HTML journeys. They do not replace REST contract tests; if an application serves mobile clients or integration partners, the API needs dedicated tests to protect its contract.

## 14. Common Misconceptions and Design Mistakes

| Misconception or Mistake | Why It Is Inaccurate or Harmful | Proper Understanding / Remedy |
|---|---|---|
| MVC, three-tier, and REST are mutually exclusive choices | They address different dimensions | All three can be combined in one application |
| REST simply means JSON over HTTP | Misses full REST constraints | Consider resources, uniform interface, statelessness, caching, and hypermedia |
| Every Spring MVC Controller must return an HTML View | Spring MVC also supports response bodies | Use `@RestController` when returning API representations |
| Spring's `Model` is the domain model | `org.springframework.ui.Model` is only View attributes | Distinguish View model from domain model |
| Model in MVC is the entire Business tier | Model is an MVC role; the business tier has many parts | Organize Services and domain logic by responsibility |
| Controllers may handle all business logic | Controllers grow large and hard to reuse | Move use cases into Services/Models |
| Three-tier requires running on three servers | Logical layers are not physical tiers | Distinguish code structure from deployment topology |
| REST API equals microservices | REST is merely a communication style | Microservices require service boundaries and independent operations |
| Returning ORM entities directly as JSON | Can leak fields, trigger lazy loading, or cause cycles | Use response DTOs/representations |
| Every operation must force endpoints into one rigid template | Domains and contracts may have distinct actions | Prefer resource semantics, but define explicit commands when needed |

## 15. How to Decide Which Concept Applies

Start from the concrete need:

**If the question is how to organize UI handling:** use MVC or an appropriate presentation pattern. Clarify who receives input, who prepares data, and who renders output.

**If the question is responsibility boundaries inside the application:** consider three-tier architecture or another layered organization. Keep business rules independent of UI and storage.

**If the question is how clients and servers communicate:** design a REST-style API when a resource-oriented interface fits. Specify methods, URIs, representations, statuses, caching, authentication, and retry semantics.

**If there are multiple clients:** expose a REST API sharing the same Services while HTML Controllers continue serving the website. Do not duplicate business rules per client.

**If the system requires independent deployment:** evaluate physical tiers, service boundaries, network latency, inter-zone security, and operational cost. Do not split processes merely to make a diagram look three-tiered.

## 16. Design Checklist for Combining MVC, Three-Tier, and REST

Before implementing a feature, ask:

1. Do requests come from HTML pages, an SPA, mobile clients, or integration systems?
2. Are Controller responsibilities for binding, input validation, and response selection clear?
3. Do use cases and business rules live in Services/Models rather than Controllers?
4. Do Repositories isolate storage details from presentation?
5. Are View models, request DTOs, and response DTOs separated where needed?
6. For REST APIs, do resources and HTTP methods have clear semantics?
7. Do responses have appropriate statuses, headers, representations, and error contracts?
8. Do clients need caching, pagination, conditional requests, or idempotency?
9. Are layers purely logical boundaries or deployed as separate tiers? Is the reason for splitting clear?
10. Do tests independently verify MVC contracts, business rules, persistence, and API semantics?

MVC, three-tier architecture, and REST are not three names for the same architecture. MVC organizes how an application receives and presents interactions; three-tier architecture divides presentation, business, and data-access responsibilities; REST shapes resource-oriented communication across the network. By distinguishing these three perspectives, you can combine them intentionally: Controllers sit in the presentation tier, Services and Models handle business logic, Repositories access data, and REST APIs deliver stable representations to clients. The result is a system that is easier to understand, test, and evolve piece by piece without tangling responsibility boundaries.
