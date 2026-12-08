# The Big Picture from User Action to UI Response

In a web application, a small action such as clicking the **Complete Task** button may pass through several components before the user sees the result. The browser initiates a request, the application routes the request to a controller, business logic validates and updates state, and then the application produces a response for the browser to display.

The **Model–View–Controller (MVC)** pattern helps organize this flow into three roles with clear responsibilities: the **Model** manages state and business rules, the **View** presents information, and the **Controller** receives interactions and coordinates processing. Thanks to this separation, the application is easier to read, easier to change UI for, easier to test, and easier to pinpoint which step contains a bug.

## 1. Three Roles in an Interaction Flow

| Component | Primary Responsibility | Question the Component Answers |
|---|---|---|
| **Model** | Represents business domain data and state; enforces or protects business rules. | What is the current data? Is this operation valid according to business rules? |
| **View** | Displays data, provides interactive controls, and reflects results to the user. | What does the user need to see and what actions can they take? |
| **Controller** | Receives input, translates input into a processing request, invokes appropriate business logic, and chooses the response. | What did the user just request and how should the application respond? |

The three roles collaborate with one another but should not take over each other's responsibilities:

- The View can render a complete button, but does not itself decide whether a task is eligible to be completed.
- The Controller can receive the task ID and user identity, but should not hold all state-transition rules or write database queries directly.
- The Model protects state correctness, but should not depend on details such as HTML, route names, or form structure.

In a layered web application, the Controller typically calls an **Application Service** to orchestrate the use case. The Service loads the Model, checks permissions, executes business logic, and saves changes via a Repository. Service and Repository classes are common organizational structures when implementing MVC in larger applications; they add structure to the processing flow rather than replacing the three MVC roles.

```mermaid
flowchart LR
    U[User] --> V[View: UI]
    V -->|Action / Input data| C[Controller]
    C -->|Use case request| S[Application Service]
    S --> M[Model: state and rules]
    M <--> R[(Repository / Database)]
    S -->|Processing result| C
    C -->|Display data or navigation| V
    V -->|New response| U
```

The diagram shows the typical collaboration direction in a web application. Implementation details may vary: a small application may not need separate Service or Repository classes, whereas a large application often separates them to better manage business logic and persistence.

## 2. Flow from User Action to UI Update

Consider a task detail page currently showing the **In Progress** status. The user clicks **Complete**. For a server-rendered HTML web application, the typical flow consists of the following steps.

1. **The View displays the current state.** The server has fetched the task data and rendered the HTML page. The page shows the task name, status, and Complete button.
2. **The user triggers an interaction.** The browser captures the button click event. If the action submits a form, the browser collects the form fields and sends an HTTP request according to the form's `method` and `action`.
3. **The application routes the request.** The router matches the HTTP method and URL, such as `POST /tasks/42/complete`, and dispatches the request to the corresponding handler in the Controller.
4. **The Controller receives and validates input.** Path values, query strings, or request body values are converted to appropriate data types. The application validates formatting, required fields, login state, and permission to perform the action.
5. **The Controller invokes business processing.** The Controller passes the required data to the Service. It should not decide all task-completion rules itself.
6. **The Model checks and changes state.** The Service loads the task, checks whether the user has permission to update it, and asks the Model to transition state. The Model enforces invariants, for example a canceled task cannot transition to completed.
7. **The application persists the result.** If business rules succeed, changes are saved within an appropriate transaction. If an error occurs, the transaction can roll back and the application turns the error into a meaningful response.
8. **The Controller builds the response.** For state-changing actions from HTML forms, the application typically redirects to the detail page using the Post/Redirect/Get pattern. For display queries, the Controller fetches needed data and asks the View to render HTML.
9. **The browser displays the response.** The browser follows any redirect, receives HTML or JSON data, updates the document, and shows the user the new state or error message.

```mermaid
sequenceDiagram
    actor U as User
    participant V as View / Browser
    participant R as Router
    participant C as Controller
    participant S as Application Service
    participant M as Model
    participant DB as Repository / DB

    U->>V: Click Complete button
    V->>R: POST /tasks/42/complete
    R->>C: Invoke handler complete(42)
    C->>C: Bind data, authenticate, and check permissions
    C->>S: complete(taskId, actorId)
    S->>DB: Find task
    DB-->>S: Return task
    S->>M: Request state transition
    M-->>S: New state or business error
    S->>DB: Save changes in transaction
    DB-->>S: Confirm save
    S-->>C: Done
    C-->>V: 303 See Other /tasks/42
    V->>R: GET /tasks/42
    R->>C: Invoke handler detail(42)
    C->>S: getDetail(42)
    S->>DB: Read task data
    DB-->>S: Latest data
    S-->>C: TaskDetail
    C-->>V: View renders HTML
    V-->>U: Display Completed status
```

The diagram uses two requests to illustrate Post/Redirect/Get: the `POST` request modifies data, while the `GET` request retrieves the new state for display. Router, Service, and Repository are infrastructure or application-layer components that commonly accompany MVC; they are not the three core components of the MVC pattern.

## 3. Example: Completing a Task

Suppose a task management application has the page `/tasks/42`. A user is allowed to complete a task if they have update permission and the task has not been canceled.

### 3.1. View Sends a Request with Clear Intent

The View provides a form for the complete action:

```html
<form method="post" action="/tasks/42/complete">
    <!-- CSRF token is added per the application's protection mechanism. -->
    <button type="submit">Complete</button>
</form>
```

`POST` signifies a state-changing request. The ID `42` identifies the resource to act upon. In a real application, the URL may be generated by a template engine rather than hardcoded; a CSRF token must be included per the server's configured protection mechanism.

The View only describes how the user sends the request. Hiding the button when the task is already completed can improve UX, but does not replace server-side business and permission checks. Users can still craft requests using other tools.

### 3.2. Controller Translates the Request into a Business Call

The example below uses Spring MVC. The types `CurrentUser`, `TaskDetail`, and `TaskService` represent application types; imports are omitted to focus on the processing flow.

```java
@Controller
@RequestMapping("/tasks")
public class TaskController {
    private final TaskService taskService;

    public TaskController(TaskService taskService) {
        this.taskService = taskService;
    }

    @PostMapping("/{id}/complete")
    public String complete(
            @PathVariable long id,
            @AuthenticationPrincipal CurrentUser currentUser,
            RedirectAttributes redirectAttributes) {

        taskService.complete(id, currentUser.id());
        redirectAttributes.addFlashAttribute(
                "notice", "Task has been completed.");
        return "redirect:/tasks/" + id;
    }

    @GetMapping("/{id}")
    public String detail(@PathVariable long id, Model viewModel) {
        TaskDetail task = taskService.getDetail(id);
        viewModel.addAttribute("task", task);
        return "tasks/detail";
    }
}
```

The Controller here does three main things: receives the task ID and logged-in user, calls the Service, and chooses the response. The `complete` method does not update the database itself. The `detail` method places data to display into Spring MVC's `Model` and returns the template name.

### 3.3. Service Coordinates Business Logic, Model Protects Rules

The Service can implement the use case as follows:

```java
@Transactional
public void complete(long taskId, long actorId) {
    Task task = taskRepository.findById(taskId)
            .orElseThrow(() -> new TaskNotFoundException(taskId));

    permissionPolicy.requireCanUpdate(actorId, task);
    task.complete();
}
```

State-transition rules belong to the Model:

```java
public void complete() {
    if (status == TaskStatus.CANCELLED) {
        throw new InvalidTaskTransitionException(
                "Cannot complete a canceled task.");
    }

    status = TaskStatus.COMPLETED;
}
```

`@Transactional` illustrates the transaction boundary of the use case. The Repository is responsible for reading and writing data; the Service coordinates permissions and business logic; the Model protects state rules. Depending on the design, saving changes may occur automatically when the transaction ends or through an explicit repository call.

### 3.4. View Displays New Data

The `detail` handler fetches a presentation object `TaskDetail`, puts it into Spring's `Model`, and selects the `tasks/detail` template. The template reads attributes to display, such as task name and status. When the browser sends `GET /tasks/42`, data is retrieved from persistence so the UI reflects the accepted result.

In Spring MVC, the parameter of type `org.springframework.ui.Model` is an attribute container passed from the Controller to the View. It is not synonymous with the **Domain Model** of the MVC pattern. You must distinguish these two uses of the word "Model" when reading source code.

## 4. Data Contracts Between Steps

Each boundary in the flow should have a clear contract. Contracts help the Controller know what to accept, the Service know what to process, and the View know what it can display.

| Boundary | Data Crossing | What Needs to Be Defined |
|---|---|---|
| View → Controller | HTTP method, URL, path variable, query parameter, form field, or JSON body | Field names, data types, required fields, and input bounds |
| Controller → Service | Use-case parameters and caller identity | Pass only necessary data; do not pass request objects deep into business logic |
| Service → Model / Repository | Domain objects, business requests, and persistence operations | Validity rules, permissions, transactions, and consistency |
| Controller → View | View model, messages, field errors, or navigation directives | Provide only data needed for presentation; avoid exposing sensitive internal entities to the UI |
| Controller → API Client | HTTP status and response DTO or structured error | Stable format, error codes, and meaning of each field |

Database entity objects should not be used directly as contracts for every layer. A **Request DTO** describes data the client is allowed to submit; a **Response DTO** or **ViewModel** describes data allowed to be returned. This separation limits the chance of clients submitting sensitive fields such as `ownerId`, `role`, or `isAdmin` to attempt unauthorized changes.

Client-side validation is helpful so users can fix errors early, but the server must always re-validate. Data sent over HTTP can be modified before reaching the Controller.

## 5. Two Ways to Return Results: Page Rendering and APIs

MVC can be used in server-rendered HTML applications or in backends providing APIs for browser-side UIs.

### Server-Side HTML Rendering

The Controller fetches data, puts it into a ViewModel, and selects a template. The server renders HTML and returns it to the browser. For data-modifying forms, Post/Redirect/Get generally prevents page reloads from resubmitting the `POST` request just executed.

```text
POST /tasks/42/complete
        ↓
  Controller + business logic
        ↓
303 Location: /tasks/42
        ↓
GET /tasks/42
        ↓
  Controller + View
        ↓
      New HTML
```

### Backend Returning JSON for Interactive UIs

For UIs built with JavaScript or a client-side framework, the Controller can return JSON instead of a template name:

```java
@RestController
@RequestMapping("/api/tasks")
public class TaskApiController {
    private final TaskService taskService;

    @PostMapping("/{id}/complete")
    public TaskResponse complete(
            @PathVariable long id,
            @AuthenticationPrincipal CurrentUser currentUser) {

        return taskService.completeAndGetResult(id, currentUser.id());
    }
}
```

The client receives the response, updates UI state, and re-renders the parts that need updating. In this approach, the View on the client side handles presentation; the Controller on the backend still receives requests and coordinates business logic. Response DTOs, HTTP codes, and error representations must be clearly agreed upon so the frontend does not have to guess outcomes.

Both approaches can coexist in a single system. Choosing between them depends on interactivity requirements, accessibility, SEO, frontend architecture, and how the team wants to deploy the application.

## 6. When Processing Fails

An MVC flow does not only handle success cases. Each error needs to be translated into an appropriate response so users understand what happened without leaking internal information.

| Situation | Example | Common Response |
|---|---|---|
| Malformed input or missing field | Invalid task ID, blank name | `400 Bad Request` or return the form with per-field errors |
| Unauthenticated | Login session expired | `401 Unauthorized` or redirect to login page per application policy |
| Unauthorized | User does not own the task | `403 Forbidden`; some systems use `404` to avoid revealing resource existence |
| Data not found | Task ID does not exist | `404 Not Found` |
| State conflict | Task was already canceled or modified concurrently | `409 Conflict` or suitably mapped business error |
| Unexpected error | Database unreachable | `500 Internal Server Error` with a reference ID for log lookup |

A Controller or centralized error handler turns exceptions into error pages or API responses. User-facing messages should be concise and actionable; internal logs can record stack traces and appropriate diagnostic details. Never return stack traces, SQL queries, or configuration secrets to the browser.

Some principles for protecting the request flow:

- Authenticate users before processing identity-requiring actions; check permissions per resource on the server side.
- Protect state-changing requests against CSRF when using session cookies.
- Validate data on the server side and bind only fields the client is allowed to change.
- Encode data when rendering HTML to avoid turning user data into executable code.
- Use transactions for changes requiring integrity; define how to handle concurrent updates to the same resource.
- Avoid sending personal data or unnecessary internal fields in ViewModels and response DTOs.

## 7. Defining Responsibilities for Maintainable Flows

| Task | Appropriate Location | Reason |
|---|---|---|
| Receiving URL, HTTP method, and request parameters | Router / Controller | These are HTTP communication details |
| Converting and validating input structure | Binding, validation at Controller boundary | Detect bad data before running business logic |
| Checking action permissions on resources | Security layer or Service per policy | Permissions must be checked server-side and tied to the use case |
| Deciding whether state can transition | Model / Domain Service | Business rules must be consistent across all callers |
| Reading and saving data | Repository / persistence layer | Isolates storage details from UI and HTTP |
| Selecting template, redirect, or response DTO | Controller | Translates use-case outcome into a communication response |
| Layout, labels, formatting, and display controls | View | Focuses on presentation for the user |

These boundaries do not mean every application must create one class per row in the table. In a small application, several responsibilities can live in the same module or class. What matters is maintaining sensible dependency direction and keeping the UI from deciding business rules or the Controller from holding the entire application.

## 8. Common Design Mistakes

**Too much business logic in the Controller.** A handler that reads requests, checks multiple rules, runs SQL, mutates state, and builds HTML will be hard to test. Move the use case into a Service and place invariants close to the Model.

**View deciding business rules.** Hiding buttons or disabling fields only assists UX. The server must still validate permissions and state because requests can be sent bypassing that UI.

**Model depending on HTTP or templates.** If domain objects have to know URLs, sessions, or template names, business logic will be hard to reuse in APIs, background jobs, or isolated tests.

**Using the same data structure across all boundaries.** Exposing entities directly to the client or binding the entire request into an entity can leak internal fields and open unintended update vulnerabilities. Use DTOs suited to each data direction.

**Updating only the UI without confirming server results.** The UI may show optimistic state while waiting, but must handle failure responses and restore or synchronize state when the server rejects the action.

**Confusing a redirect with a successful save.** A redirect is merely a navigation directive. The application must ensure the business operation and transaction have completed before returning a success redirect.

## 9. Testing Along Each Boundary

Because the flow is divided into responsibilities, individual parts as well as the full integrated flow can be tested:

1. **Model / Domain:** verify valid state transitions, forbidden states, and object invariants.
2. **Service:** verify Repository coordination, permissions, transactions, and use-case results.
3. **Controller:** verify routes, binding, validation, HTTP codes, redirects, response DTOs, and error handling.
4. **View:** verify key data and messages are displayed properly; forms submit the right method, action, and required fields.
5. **Integration or end-to-end:** simulate user actions from a browser, confirming data is updated and the UI reflects the new state.

For example, tests for the task-completion flow should cover success, already-canceled task, unauthorized user, and nonexistent task. These cases confirm that UI responses accurately reflect business outcomes.

## 10. How to Read an MVC Flow in Source Code

When approaching a feature for the first time, trace a specific request instead of reading disconnected classes:

1. Find the form or event in the View to see what method, URL, and data the user submits.
2. Find the route and handler in the Controller to see where the request is received.
3. Follow the Service call to find the actual use case being executed.
4. Identify the Model and Repository involved in validating, changing, and saving state.
5. Return to the Controller to see whether the application returns a template, redirect, or JSON.
6. Check how the View or client code receives the response and updates the UI.

When a bug occurs, the discrepancy usually lies at one of the boundaries: submitted data does not match the contract, Controller binds incorrectly, business logic rejects the operation, data is not persisted, or the View fails to read the response data properly.

MVC provides a map for understanding the path from interaction to response. The Model keeps state and business rules consistent, the View enables users to observe and initiate interactions, and the Controller connects both sides through requests and responses with clear contracts. When each part performs its proper responsibility, the entire flow becomes easier to trace, test, and extend.
