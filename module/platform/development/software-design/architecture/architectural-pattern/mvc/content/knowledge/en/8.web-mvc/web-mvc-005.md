# Page Controller Pattern and Scope of Applicability

Page Controller is a pattern for organizing request handling in a web application: each logical page or group of related pages is assigned to a dedicated Controller. The Controller receives requests meant for that page, reads parameters, invokes the necessary business logic, prepares presentation data, and selects an appropriate response. In MVC, the Page Controller handles the Controller role at the web boundary; the Model still holds state and business rules, while the View is responsible for presentation.

For example, a task management application might have `TaskListController` for the list page, `TaskDetailsController` for the detail page, and `TaskFormController` for displaying/submitting the form. Each Controller understands requests related to its own UI area. When an application has many pages with distinct workflows, this organization helps locate where a request is handled and limits the scope of changes.

Page Controller fits well when pages have relatively independent behavior and the application primarily renders UI per request. As the number of pages, shared rules, or business workflows grows, shared parts should be organized into services and a common dispatch point considered to avoid code duplication.

## What Is a Page Controller?

In a web application, each request starts from a URL and an HTTP method, such as `GET /tasks`, `GET /tasks/42`, or `POST /tasks`. A Page Controller is an object or handler responsible for processing requests for a specific logical page.

"Page" here refers to a UI unit or a closely related group of actions, not necessarily a single HTML file. A Page Controller can provide multiple handlers for the same area, such as displaying a form and receiving form submissions. Conversely, a page may involve multiple distinct requests yet still share one Controller if they belong to the same feature and share context.

A Page Controller typically performs the following tasks:

- receives requests mapped by the router to the page or feature it owns;
- reads path variables, query parameters, headers, or form data;
- converts and validates data at the HTTP boundary;
- retrieves identity and security context from the application's authentication mechanism;
- invokes an application service or Model to read/modify data;
- transforms results into data suited for the View;
- chooses a template, redirect, or other response;
- translates input errors and business errors into appropriate responses.

A Page Controller is where a single request is orchestrated. It should not become the place containing all business rules, SQL queries, or HTML generation code. Those responsibilities belong to the Model, business services, repositories, and Views respectively.

## Page Controller Structure in Web MVC

A typical web MVC flow involves the browser sending a request, a router/dispatcher selecting a Page Controller, the Controller invoking business logic, and then returning a View or response. Page Controllers can be instantiated and managed by the framework; developers typically only write the Controller class and declare routes.

```mermaid
flowchart TD
    A[Browser sends HTTP request] --> B[Router / Dispatcher]
    B --> C{Which page or feature?}
    C -->|List| D[TaskListController]
    C -->|Details| E[TaskDetailsController]
    C -->|Form| F[TaskFormController]
    D --> G[Application Service / Model]
    E --> G
    F --> G
    G --> H[View Model / Business result]
    H --> I[View / Response]
    I --> J[Browser]
```

The diagram shows each logical page having a dedicated Controller. Controllers can still share the same business service, repository, or authentication component. Splitting Controllers by page does not mean each Controller must have its own copy of the Model or its own database connection.

### Page Controller and Front Controller

These two patterns often appear together and solve two different problems:

| Criterion | Page Controller | Front Controller |
|---|---|---|
| Role | Processes requests for a specific page or group of pages | Centrally receives requests for the application or a subsystem |
| Scope | Per page/feature | Per shared entry point |
| Primary job | Orchestrates page-specific behavior | Orchestrates shared processing such as routing, authentication filters, logging, or handler selection |
| Example | `TaskDetailsController` | `DispatcherServlet` or an application gateway/dispatcher |
| Relationship | Can be invoked by a Front Controller | Can route to many Page Controllers |

Front Controller does not replace Page Controller. In many frameworks, a shared servlet or dispatcher receives requests and routes them to dedicated Controllers. For instance, Spring MVC's `DispatcherServlet` is the centralized entry point at the framework layer; classes annotated with `@Controller` or `@RestController` act as handlers for specific routes.

### Page Controller and Application Controller

A Page Controller focuses on requests for one page. An Application Controller typically orchestrates the flow of an application or a complex use case, deciding the next step and navigating between screens. A simple application may only need Page Controllers; multi-step workflows like registration, checkout, or approvals may need a dedicated orchestration service or workflow. Do not put a large workflow inside one Page Controller just because it touches a few pages.

## Example: Splitting Controllers by Task Management Pages

Suppose an application has three logical pages:

- The list page `/tasks` supporting search and pagination.
- The detail page `/tasks/{id}` displaying one task.
- The form page `/tasks/new` and `POST /tasks` request creating a task.

These can be organized into three Page Controllers. Each Controller focuses on one group of requests and calls shared business services.

### Controller for the List Page

```java
@Controller
@RequestMapping("/tasks")
public class TaskListController {
    private final TaskQueryService taskQueryService;

    public TaskListController(TaskQueryService taskQueryService) {
        this.taskQueryService = taskQueryService;
    }

    @GetMapping
    public String list(
            @RequestParam(defaultValue = "") String q,
            @RequestParam(defaultValue = "1") int page,
            Principal principal,
            Model model) {

        TaskListView result = taskQueryService.findVisibleTasks(
                principal.getName(), q, page);
        model.addAttribute("tasks", result);
        return "tasks/list";
    }
}
```

`TaskListController` receives search and pagination parameters, retrieves identity from `Principal`, calls the query service, and selects the `tasks/list` template. In a real application, `page` should be bounds-checked and result counts capped; the service must ensure it only returns tasks the user is allowed to view.

### Controller for the Detail Page

```java
@Controller
@RequestMapping("/tasks")
public class TaskDetailsController {
    private final TaskQueryService taskQueryService;

    public TaskDetailsController(TaskQueryService taskQueryService) {
        this.taskQueryService = taskQueryService;
    }

    @GetMapping("/{id}")
    public String details(
            @PathVariable long id,
            Principal principal,
            Model model) {

        TaskDetailsView task = taskQueryService.getDetails(
                id, principal.getName());
        model.addAttribute("task", task);
        return "tasks/details";
    }
}
```

This Controller handles only the detail page. If the task is not found or the user lacks permission to view it, the service can return a typed result or exception; the shared error handling mechanism maps that outcome to 404 or 403 per application policy.

### Controller for the Create Form

```java
@Controller
@RequestMapping("/tasks")
public class TaskFormController {
    private final TaskService taskService;

    public TaskFormController(TaskService taskService) {
        this.taskService = taskService;
    }

    @GetMapping("/new")
    public String showForm(Model model) {
        model.addAttribute("form", new CreateTaskForm());
        return "tasks/new";
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("form") CreateTaskForm form,
            BindingResult errors,
            Principal principal) {

        if (errors.hasErrors()) {
            return "tasks/new";
        }

        taskService.create(
                new CreateTaskCommand(form.getTitle(), form.getDueDate()),
                principal.getName());
        return "redirect:/tasks";
    }
}
```

This Controller handles both requests of the same form flow: `GET` to display the form and `POST` to accept submitted data. The form object restricts input fields; `@Valid` validates constraints; `BindingResult` enables returning the page with errors. On success, the Controller redirects to the list following the Post/Redirect/Get pattern.

These code snippets are illustrative examples and require corresponding DTOs, services, views, and Spring configuration. In a project, you could choose a single `TaskController` class holding all three handlers if they belong to a small feature group. Splitting them into three classes here demonstrates how to organize Page Controllers when each page has distinct responsibilities.

## Scope of Applicability

Page Controller generally fits well in the following situations:

### Server-Side Rendered Web Applications

When each request returns a full HTML page or a page fragment, Page Controller is an intuitive organization. Each page can have its own query, form, and navigation rules. The Controller prepares data and selects the corresponding View.

### Pages with Distinct Behavior

A list page has search and pagination; a detail page has view permissions; an edit page has validation; a confirmation page has state-changing actions. Splitting Controllers by page group keeps page-specific logic from piling into one large class.

### Small to Medium Applications with Recognizable Use Cases

When the number of pages and workflows remains manageable, Page Controller makes code easy to locate, eases onboarding, and simplifies request-level testing. There is no need to add a complex orchestration layer if each page only performs a few clear steps.

### Development Teams Divided by Feature Area

Teams can own specific areas such as accounts, projects, or tasks. Area-based Page Controllers keep code boundaries clear, provided shared services and Models have explicit contracts.

## When to Consider a Different Organization

Page Controller does not solve every orchestration and reuse problem on its own. Consider alternative organizations or adding shared layers when:

- **Many requests need shared processing before reaching the Controller:** authentication, logging, locale, rate limiting, and error handling can live in middleware, filters, or a Front Controller.
- **Multiple pages duplicate the same business sequence:** move that sequence into a shared application service or use case instead of copying it across Page Controllers.
- **A workflow spans many steps and pages:** consider an Application Controller, workflow service, or state machine to coordinate workflow state.
- **APIs primarily return resource-oriented JSON:** a Resource Controller or Controllers grouped by resource/aggregate can express API contracts more clearly than treating each endpoint like an HTML page.
- **One Controller has too many routes and branches:** split by action group or use case, while keeping the number of classes proportional to actual complexity.
- **Operations require asynchronous responses or partial UI updates:** Page Controllers can still serve endpoints, while browser-side Views can use API endpoints and response DTOs instead of full-page renders.

There is no fixed page count threshold for switching patterns. Look at duplication levels, number of responsibilities, divergence between flows, and coordination cost. If a Controller remains short, readable, and focused on one purpose, do not split it just to increase class count.

## Page Controllers Are Not for Business Logic

A common mistake is letting a Page Controller handle HTTP data, business rules, and persistence altogether. For example, a `create()` method might read the form, check permissions inline, calculate quotas, execute SQL, mutate state, and assemble HTML. That gives the Controller multiple reasons to change and prevents reusing the business logic from an API or background job.

Responsibilities should be divided as follows:

| Responsibility | Appropriate Location |
|---|---|
| Reading path/query/form values and type conversion | Page Controller and binding mechanism |
| Checking request structure, format, and limits | Validation at the web boundary |
| Identifying user and checking permissions | Security layer and business policy where needed |
| State rules of an object | Model/entity |
| Coordinating multiple objects and repositories | Application service / domain service |
| Querying and saving data | Repository / infrastructure layer |
| Selecting templates and passing presentation data | Page Controller and View renderer |
| Formatting HTML and on-page messages | View |

A Controller may check a simple condition tied directly to the request, but business decisions must be enforced at the business layer so every invocation channel follows the same rules.

## Relationship with Routing and URLs

A Page Controller is connected to requests through a routing mechanism. A route typically defines at least:

- the HTTP method such as `GET`, `POST`, `PUT`, `PATCH`, or `DELETE`;
- the path such as `/tasks/{id}`;
- the handler responsible for processing;
- how path variables and query parameters are converted;
- the type of response or View returned.

Do not rely solely on page names to determine actions. The same URL can use different HTTP methods for reading and modifying data. `GET` should be safe with respect to state, while state-modifying actions should use appropriate methods and apply CSRF protection if the application uses cookies/sessions.

For example:

| Route | Page Controller/Handler | Result |
|---|---|---|
| `GET /tasks` | `TaskListController.list` | List View |
| `GET /tasks/{id}` | `TaskDetailsController.details` | Detail View |
| `GET /tasks/new` | `TaskFormController.showForm` | Form View |
| `POST /tasks` | `TaskFormController.create` | Form errors or redirect |

Routes must avoid ambiguity and maintain consistent parameter naming. Changing a URL or HTTP method changes the contract between the browser/client and the Page Controller; related links, forms, tests, and documentation must be updated accordingly.

## Error Handling and Security

Because a Page Controller sits at the web boundary, it must coordinate error handling and security:

- **Binding and validation errors:** return the form with field-bound errors or a `400` response for APIs.
- **Not found:** map missing resources to `404` or a not-found page.
- **Unauthenticated:** redirect to the login page or return `401` depending on application type.
- **Unauthorized:** return `403` or an appropriate response per resource protection policy.
- **Business conflict:** display a message or return `409` when current state disallows the operation.
- **Unexpected errors:** handle via a shared error mechanism, log necessary details, and never expose stack traces or internal details.

Hiding a link or button in the View is not an authorization check. Users can send requests directly to the URL. The Page Controller or security layer must ensure requests are authenticated and authorized on the server; business services continue enforcing state-dependent rules.

Do not bind the entire request directly into an entity containing sensitive fields. Use a form object or DTO containing only the fields the page is permitted to submit, derive identity from the authenticated context, and encode output data when rendering HTML.

## Testing Page Controllers

Because a Page Controller handles a specific group of requests, tests can focus on routes and behavior:

1. **Routing tests:** URL and HTTP method map to the right handler.
2. **Input data tests:** path variables, query parameters, and forms bind correctly; invalid data is rejected.
3. **Orchestration tests:** the Controller invokes the right service with the proper command/query.
4. **Response tests:** the right View, redirect, status code, and presentation data are chosen.
5. **Authorization tests:** unauthenticated or unauthorized users cannot invoke restricted actions.
6. **Error tests:** missing resources, validation failures, and business errors are mapped consistently.

For example, with Spring `MockMvc`, a test can verify that a valid task creation request redirects to the list and a request with a blank title returns the form with errors. Business services should have separate tests verifying state rules, quotas, and permissions. There is no need to re-test all Model logic in every Page Controller test.

## Signs of Poor Page Controller Design

- **One Controller for the entire application:** the class has too many routes, dependencies, and handling branches. Split by meaningful page area or use case.
- **One class per URL despite no difference in responsibility:** creates too many thin classes and duplicated configuration. Related handlers can be grouped into one Page Controller.
- **Duplicated business logic across Page Controllers:** move shared rules into the Model or business services.
- **Controllers accessing the database directly:** move queries behind repositories/services to avoid coupling HTTP with persistence.
- **Controllers building HTML via string concatenation:** use appropriate Views/templates or response serializers.
- **Controllers depending on UI state:** never store per-user request state in Controller fields shared across requests; pass data via parameters or controlled session mechanisms.
- **Mixing API endpoints and page rendering without a convention:** separate response models and error handling according to each client's contract.

In web frameworks, Controllers are typically singletons or managed under a framework-defined lifecycle. Therefore, do not hold per-request data in instance variables that may be shared by concurrent requests. Request data belongs in local variables, handler parameters, or appropriately request-scoped objects.

## How to Decide Whether to Use Page Controller

When choosing a Controller organization, consider:

1. Do pages have clearly distinct behavior and input data?
2. Can routes be grouped into understandable UI areas or use cases?
3. Are shared business rules already placed in Models/services so Controllers can share them?
4. Does the framework already provide a Front Controller or shared router to handle cross-cutting concerns?
5. Does a workflow span multiple pages and require dedicated state coordination?
6. Do clients primarily need page-based HTML or resource-based APIs?
7. Does the current granularity make code easier to locate and test?

Page Controller is a straightforward choice for web MVC applications when each logical page has its own request and response flow. It bounds responsibilities at the communication layer and creates a clear starting point when reading code. The value of this pattern depends on keeping Controllers lean, sharing business logic through appropriate services, and letting Views and Models do their own jobs.
