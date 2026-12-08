# Managing Navigation and Outcomes After an Operation

In a web application, the Controller does not merely receive requests and invoke business logic. After processing, it also decides how the application responds: re-rendering the form, opening a detail page, redirecting to a list, returning JSON data, or reporting an error. These decisions shape the navigation flow the user experiences.

In the **Model–View–Controller (MVC)** pattern, the Controller is the entry point for external interactions and routes requests to the appropriate handler. The Controller turns use case outcomes into responses fitting the protocol and client type. In a Spring MVC web app, the response can be a template name, a redirect, JSON content, or a specific HTTP status.

This lesson uses a task management application as an example. Users create a new task, edit an existing task, or mark a task as completed. We will trace how the Controller receives requests, invokes business logic, handles results, and transitions the user to the next UI state.

## 1. The Controller Connects Requests to Responses

An HTTP request typically includes a method, URL, headers, and optionally query parameters or a body. The framework's router finds the matching handler based on method and path. In Spring MVC, `DispatcherServlet` receives the request and handler mapping components select the corresponding Controller method.

The Controller typically performs the following tasks:

- Declare or handle routes and HTTP methods.
- Bind data from path variables, query parameters, forms, or JSON into typed parameters.
- Validate structure and input validity at the communication boundary.
- Obtain user identity and coordinate permission checks.
- Invoke the corresponding Application Service or use case.
- Convert the outcome into a View, redirect, HTTP status, or response DTO.
- Translate errors into meaningful responses via local handlers or centralized error handling.

The Controller should preserve its orchestration role. Rules such as which tasks may be completed, who can edit a resource, and how data must change should be protected in the Model or business layer. The Controller should not hold SQL queries, build HTML strings, or duplicate business rules across endpoints.

```mermaid
flowchart LR
    B[Browser / API client] -->|HTTP request| R[Router / Handler Mapping]
    R --> C[Controller]
    C -->|Valid data| S[Application Service]
    S --> M[Model and Repository]
    M --> S
    S -->|Result or error| C
    C -->|View / Redirect / HTTP response| B
```

This flow is a common structure in layered MVC applications. Smaller applications may call the Model or Repository directly, yet still need a clear separation between receiving requests, executing business logic, and producing responses.

## 2. Routes and HTTP Methods Identify Actions

A route maps a combination of HTTP method and URL to a handler. The method expresses the operation's semantics at the protocol level; the URL identifies the resource or collection being accessed.

| HTTP method | Common usage | Example |
|---|---|---|
| `GET` | Read or display a resource; causes no business state changes | `GET /tasks/42` |
| `POST` | Submit data to create a resource or execute an operation | `POST /tasks` or `POST /tasks/42/complete` |
| `PUT` | Replace the full resource representation per API contract | `PUT /api/tasks/42` |
| `PATCH` | Partially update a resource | `PATCH /api/tasks/42` |
| `DELETE` | Request deletion of a resource | `DELETE /api/tasks/42` |

In HTTP, `GET` is defined as a safe method: clients do not request business state changes through this request. `PUT` and `DELETE` are defined as idempotent under HTTP semantics; repeating the same request has the same final effect as sending it once. `POST` is not idempotent by default. Choose methods matching the contract and how clients interact with the endpoint.

Example of route declarations in Spring MVC:

```java
@Controller
@RequestMapping("/tasks")
public class TaskController {

    @GetMapping
    public String list() {
        return "tasks/list";
    }

    @GetMapping("/{id}")
    public String detail(@PathVariable long id, Model model) {
        TaskDetailView task = taskQueryService.getDetail(id);
        model.addAttribute("task", task);
        return "tasks/detail";
    }

    @GetMapping("/new")
    public String newForm(Model model) {
        model.addAttribute("form", new CreateTaskForm());
        return "tasks/form";
    }
}
```

`@RequestMapping("/tasks")` sets a shared prefix. `@GetMapping` annotations declare routes accepting only `GET`. `@PathVariable` extracts the ID from the URL, while Spring MVC's `Model` carries data the Controller passes to the template. Template names like `tasks/detail` are used by the View resolver to locate the UI file.

For APIs, `@RestController` or `@ResponseBody` can return data directly instead of a template name. Avoid ambiguous endpoints that return both HTML and JSON without a clear content-negotiation contract.

## 3. Three Common Response Types: Render, Redirect, and Forward

After invoking business logic, the Controller needs to select the response style matching the request and client type.

### Render View

The Controller prepares data for the View and returns a template name or `ModelAndView`. Spring MVC renders the template into HTML and sends it to the browser.

```java
@GetMapping("/{id}")
public String detail(@PathVariable long id, Model model) {
    TaskDetailView task = taskQueryService.getDetail(id);
    model.addAttribute("task", task);
    return "tasks/detail";
}
```

Direct rendering fits read requests such as `GET /tasks/42`, or re-displaying a form with validation errors. The browser URL does not change because no new navigation request occurs.

### Redirect

A redirect instructs the browser to send a new request to another URL. The HTTP response carries a redirect status code and a `Location` header. The browser updates its URL and issues the subsequent request.

```java
@PostMapping("/{id}/complete")
public String complete(@PathVariable long id) {
    taskCommandService.complete(id);
    return "redirect:/tasks/" + id;
}
```

In Spring MVC, the `redirect:` prefix tells the framework to issue a redirect. The default is usually `302 Found`; another code can be configured if the contract requires explicit semantics. Redirects fit after a data-modifying operation finishes and the user should view the next page.

### Forward

A forward is an internal server-side transfer to another resource or handler within the same application. The browser receives no redirect, and the address bar URL typically stays unchanged. The current request is forwarded internally, so this is not a new client-initiated navigation.

In Spring MVC, `forward:/...` can be used when there is a specific reason to transfer internally. However, in standard web flows, directly rendering a View or redirecting after an operation is usually clearer. Do not treat forward as equivalent to redirect.

| Criterion | Render View | Redirect | Forward |
|---|---|---|---|
| New HTTP request from browser? | No | Yes | No |
| Browser URL changes? | No | Yes | No |
| Current request data | Used to render current response | Next request is a brand new request | Request is forwarded internally |
| Common use case | Displaying pages or error forms | After create, edit, delete, or action | Intentional internal transfer |

```mermaid
flowchart TD
    A[Controller handles request] --> B{Select response}
    B -->|Render| C[Render template]
    B -->|Redirect| D[HTTP 3xx + Location]
    D --> E[Browser sends new request]
    E --> F[Target handler]
    B -->|Forward| G[Internal transfer]
    G --> H[Internal resource / handler]
```

## 4. Post/Redirect/Get After State-Changing Operations

If a `POST` form is processed and the Controller returns HTML directly, refreshing the page may prompt the browser to ask whether to resubmit the form. The **Post/Redirect/Get (PRG)** pattern solves this by redirecting after the operation succeeds.

The PRG flow has three stages:

1. **POST:** the browser submits form data to create or update a resource.
2. **Redirect:** the server confirms success and returns a redirect to a `GET`-accessible URL.
3. **GET:** the browser sends a new request to fetch the result page.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant C as Controller
    participant S as Application Service
    participant D as Database

    U->>B: Submit create-task form
    B->>C: POST /tasks
    C->>S: create(command)
    S->>D: Save task
    D-->>S: Return task ID
    S-->>C: Creation succeeded
    C-->>B: 303 See Other + Location: /tasks/42
    B->>C: GET /tasks/42
    C->>S: getDetail(42)
    S->>D: Read task
    D-->>S: Latest data
    S-->>C: TaskDetailView
    C-->>B: 200 OK + HTML
    B-->>U: Display detail page
```

For `POST` requests, `303 See Other` explicitly indicates the browser should access the target URL using `GET`. Spring MVC can set the status explicitly using `RedirectView`:

```java
@PostMapping
public RedirectView create(
        @ModelAttribute("form") CreateTaskForm form,
        RedirectAttributes redirectAttributes) {

    long id = taskCommandService.create(form.toCommand());
    redirectAttributes.addFlashAttribute(
            "notice", "Task has been created.");

    RedirectView redirect = new RedirectView("/tasks/" + id, true);
    redirect.setStatusCode(HttpStatus.SEE_OTHER);
    return redirect;
}
```

The snippet above assumes input data has already been validated before calling the use case; validation handling and re-rendering the form on error are covered in the next section.

PRG reduces the risk of re-sending a `POST` when the user refreshes the result page. However, it does not prevent double clicks arriving near-simultaneously, client retries, or two requests reaching the server at once. For costly or non-repeatable operations, add safeguards in the business layer such as idempotency keys, state guards, unique constraints, or proper concurrency handling.

## 5. Validation and Navigation When a Form Is Invalid

When form data is invalid, users usually need to return to the form itself to make corrections. In this case, the Controller can re-render the template with the entered data and field-level errors. A redirect is generally unsuitable because the new request does not automatically retain `BindingResult` and form inputs.

Example form object:

```java
public class CreateTaskForm {
    @NotBlank(message = "Please enter a title.")
    @Size(max = 200, message = "Title must not exceed 200 characters.")
    private String title;

    @Size(max = 1000, message = "Description is too long.")
    private String description;

    // Getters and setters omitted.

    public CreateTaskCommand toCommand() {
        return new CreateTaskCommand(title, description);
    }
}
```

Controller handling both outcomes:

```java
@PostMapping
public String create(
        @Valid @ModelAttribute("form") CreateTaskForm form,
        BindingResult bindingResult,
        RedirectAttributes redirectAttributes) {

    if (bindingResult.hasErrors()) {
        return "tasks/form";
    }

    long id = taskCommandService.create(form.toCommand());
    redirectAttributes.addFlashAttribute(
            "notice", "Task has been created.");
    return "redirect:/tasks/" + id;
}
```

In Spring MVC, `BindingResult` must immediately follow the bound and validated parameter to capture its errors. When errors exist, the Controller returns the form template. Thymeleaf can read binding errors to display messages next to input fields.

```html
<form method="post" th:action="@{/tasks}" th:object="${form}">
    <label for="title">Title</label>
    <input id="title" type="text" th:field="*{title}"
           th:classappend="${#fields.hasErrors('title')} ? 'invalid'">
    <p th:if="${#fields.hasErrors('title')}"
       th:errors="*{title}" role="alert"></p>

    <label for="description">Description</label>
    <textarea id="description" th:field="*{description}"></textarea>

    <button type="submit">Create Task</button>
</form>
```

Browsers and JavaScript can validate data before submission to improve UX, but the server must re-validate. Clients can bypass any UI-side checks.

## 6. Flash Attributes and Post-Redirect Messages

After a redirect, the Controller may want to display a notice such as "Changes saved." If placed in the request model before redirecting, that data does not automatically survive into the next `GET` request.

Spring MVC provides `RedirectAttributes` to pass redirect data. There are two main categories:

- **Redirect attributes:** typically inserted into the URL as path or query parameters when handled as URI variables.
- **Flash attributes:** temporary data stored for the next request to receive and then consumed. Commonly used for post-redirect success or error messages.

Example:

```java
redirectAttributes.addFlashAttribute(
        "notice", "Changes have been saved.");
return "redirect:/tasks/" + id;
```

The target page reads `notice` and displays it:

```html
<div th:if="${notice}" role="status" class="notice">
    <p th:text="${notice}">Changes have been saved.</p>
</div>
```

Flash attributes suit short-lived messages tied to a single navigation step. Do not use them to store business data or long-lived data. Never place secrets, tokens, or sensitive information in redirect URLs.

## 7. Selecting Appropriate HTTP Status Codes and Responses

HTTP status codes tell the client whether a request succeeded, needs redirection, had an input error, or encountered a server problem. Choosing accurate status codes helps browsers, frontends, proxies, and monitoring tools interpret results uniformly.

| Status | Meaning | Common use case |
|---|---|---|
| `200 OK` | Request succeeded | Returning an HTML page or JSON data |
| `201 Created` | Resource created successfully | Task creation API, usually with `Location` header |
| `202 Accepted` | Accepted for unfinished processing | Background jobs or asynchronous processing |
| `204 No Content` | Succeeded, no response body | Update or delete API needing no returned body |
| `302 Found` | Temporary redirect | Browser navigation in many web flows |
| `303 See Other` | Direct next request via `GET` | PRG after `POST` |
| `400 Bad Request` | Invalid request | Malformed syntax or invalid request data |
| `401 Unauthorized` | Unauthenticated | Missing or expired credentials |
| `403 Forbidden` | Authenticated but not permitted | User lacks permission for the operation |
| `404 Not Found` | Resource not found | Task ID does not exist or may not be disclosed |
| `409 Conflict` | Conflicts with current state | Invalid state transition or concurrent update |
| `422 Unprocessable Content` | Payload understood but semantically unprocessable | APIs using this status for validation errors per contract |
| `500 Internal Server Error` | Unexpected server-side error | Unexpected failure without exposing internal details |

No single status fits every application. Choose based on the client contract, authentication scheme, and system API conventions. In particular, `401` and `403` have distinct meanings; `404` is sometimes used intentionally to avoid disclosing whether a resource exists.

## 8. Returning JSON for API Clients

When the client is a JavaScript frontend or another system, the Controller usually returns a DTO and HTTP status instead of a template name. `ResponseEntity` lets you set status, headers, and body explicitly.

```java
@RestController
@RequestMapping("/api/tasks")
public class TaskApiController {
    private final TaskCommandService taskCommandService;

    public TaskApiController(TaskCommandService taskCommandService) {
        this.taskCommandService = taskCommandService;
    }

    @PostMapping
    public ResponseEntity<TaskResponse> create(
            @Valid @RequestBody CreateTaskRequest request) {

        TaskResponse created = taskCommandService.create(request);
        URI location = URI.create("/api/tasks/" + created.id());

        return ResponseEntity.created(location).body(created);
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> delete(@PathVariable long id) {
        taskCommandService.delete(id);
        return ResponseEntity.noContent().build();
    }
}
```

A resource creation endpoint returns `201 Created` and `Location` so the client knows where the new resource lives. A delete endpoint returns `204 No Content` when no body is needed. `@RequestBody` binds JSON into the request DTO; `@Valid` triggers validation. Business rules and permissions are still enforced on the server side.

Response DTOs should be stable and expose only permitted fields. Do not return ORM entities directly if they hold internal relationships, sensitive data, or structures coupled to persistence.

## 9. Centralized Error Handling

If every Controller catches every exception and formats responses on its own, error-handling code gets duplicated. Spring MVC supports `@ControllerAdvice` to centralize mapping exceptions to error Views or API responses.

Example for an API:

```java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(TaskNotFoundException.class)
    public ResponseEntity<ProblemDetail> handleNotFound(
            TaskNotFoundException exception) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND,
                "The requested task was not found.");
        problem.setTitle("Resource not found");
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }

    @ExceptionHandler(InvalidTaskTransitionException.class)
    public ResponseEntity<ProblemDetail> handleConflict(
            InvalidTaskTransitionException exception) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT,
                exception.getMessage());
        problem.setTitle("Invalid task state");
        return ResponseEntity.status(HttpStatus.CONFLICT).body(problem);
    }
}
```

`ProblemDetail` is a structured error representation in modern Spring Framework. With older versions or custom API contracts, define an appropriate error DTO. For HTML-returning applications, `@ControllerAdvice` can return an error template name and display attributes.

Error handling principles:

- Convert known business errors into appropriate status codes and messages.
- Never return stack traces, SQL statements, internal paths, or configuration secrets to clients.
- Log enough info for diagnosis while avoiding logging tokens and sensitive data.
- Use error reference IDs to correlate user-facing messages with internal logs when needed.
- Keep API error structures consistent so clients can handle them without parsing free-form message strings.

## 10. Safe Navigation and Request Protection

Redirects and routes are part of the security surface. Controllers must ensure target URLs and permitted actions are controlled.

**Never trust client-supplied return URLs.** A parameter like `returnUrl` can be tampered with to point outside the system, creating an open redirect vulnerability. When returning to a previous page, accept only validated internal paths or use an explicit allowlist.

**Verify permissions per resource.** Do not infer permission from a user seeing a button or knowing a resource ID. Every state-changing request must verify identity and appropriate permissions on the server side.

**Protect state-changing requests from CSRF.** For applications using session cookies for login, enable and use proper CSRF protection. Never use `GET` for data-modifying operations.

**Control input data.** Use DTOs or form objects containing only fields clients are permitted to send. Do not blindly bind requests onto entities holding `ownerId`, `role`, `status`, or internal fields.

**Handle duplicates and concurrent updates.** PRG is not an absolute duplicate-submission defense. For critical operations, add uniqueness constraints, optimistic locking, idempotency keys, or appropriate business rules.

**Never build redirects from arbitrary strings.** Construct URLs from validated identifiers and known internal routes. When using `UriComponentsBuilder`, encode path variables properly rather than concatenating untrusted inputs.

## 11. Separating Controllers for HTML and APIs

A single business operation can serve both HTML pages and APIs, yet those two client types have different response needs. You can share the Application Service while designing separate Controllers and DTOs.

```mermaid
flowchart TB
    H[HTML form] --> HC[TaskPageController]
    J[JSON client] --> JC[TaskApiController]
    HC --> S[Task Application Service]
    JC --> S
    S --> M[Model / Repository]
    HC --> V[Template / Redirect]
    JC --> R[HTTP status + JSON DTO]
```

Page Controllers usually return templates or redirects, using flash attributes and binding errors. API Controllers usually return status codes, headers, and DTOs, with errors represented under a stable schema. Both can invoke the same Service so business rules are never duplicated.

Separating them avoids Controller methods branching heavily on the `Accept` header or optional parameters, which makes response contracts harder to understand. If you genuinely use content negotiation, declare supported media types clearly and test every response format.

## 12. Testing Navigation and Outcomes

Controller tests must verify not only that business logic was invoked, but also that responses and navigation behave accurately.

With Spring MVC, `MockMvc` can test endpoints without starting a real server. Cases to include:

1. `GET` detail page returns `200 OK`, selects the right template, and populates Model attributes.
2. Valid `POST` invokes the right use case, returns a redirect to the expected URL, and sets appropriate flash attributes.
3. Invalid `POST` re-renders the form, keeps entered values, and includes errors on the right fields.
4. Unauthorized request returns `403 Forbidden` or the response specified by security policy.
5. Nonexistent resource returns `404 Not Found`.
6. Business conflict returns `409 Conflict` or the contract-defined response.
7. Resource creation API returns `201 Created`, correct DTO body, and accurate `Location` header.

Example redirect test:

```java
mockMvc.perform(post("/tasks/42/complete")
        .with(csrf()))
    .andExpect(status().isSeeOther())
    .andExpect(header().string("Location", "/tasks/42"));
```

This example assumes the Controller explicitly returns `303 See Other` and Spring Security CSRF is enabled. If the app uses the default `302` redirect, expectations must match the actual contract. Tests should not force a specific status unless product requirements specify that status.

Beyond Controller tests, test the Application Service for business rules and run browser tests for real user flows such as refresh, back button, double clicks, session expiration, and notice display.

## 13. Common Design Mistakes

| Mistake | Consequence | How to improve |
|---|---|---|
| Using `GET` to update or delete data | Can be triggered unintentionally by prefetch, crawlers, or refreshes | Use proper state-changing methods like `POST`, `PUT`, `PATCH`, `DELETE` |
| Rendering directly after every successful `POST` | Refreshing can resubmit the form | Use PRG when the flow fits |
| Redirecting after validation error without preserving data | Users lose inputs and per-field errors | Re-render the form with `BindingResult` |
| Putting all business logic in the Controller | Hard to reuse and test | Move processing into Application Service and Model |
| Returning status `200` for every outcome | Clients struggle to tell success, errors, and conflicts apart | Pick status codes per HTTP semantics and contract |
| Using flash attributes for long-lived data | Data disappears or attaches to the wrong request | Use flash only for short-lived post-redirect notices |
| Trusting client-supplied return URLs | Open redirect risk | Validate internal paths or use an allowlist |
| Assuming PRG blocks all duplicate requests | Operation can still execute twice | Use idempotency or business constraints when needed |
| Catching generic exceptions and returning `200 OK` | Hides errors and skews monitoring | Map exceptions to proper status codes and responses |

## 14. Workflow for Choosing a Response After an Operation

When writing a handler, identify the desired outcome before picking a return type:

1. Is this a read request or a state-changing request?
2. Does the client expect an HTML page, a navigation redirect, or JSON data?
3. If the operation succeeds, where is the resulting resource or next page?
4. If validation fails, how should the user retain inputs and see errors in place?
5. If unauthorized, not found, or state conflicts, which status code and message apply?
6. If the request is retried, is the business operation safe and what idempotency measures are needed?
7. Do redirect URLs, flash data, or response DTOs contain sensitive info or depend on untrusted input?

The Controller manages navigation and outcomes by connecting requests to use cases and choosing appropriate responses. Rendering displays a page from the current request; redirecting initiates a fresh visit to the target URL; forwarding transfers internally on the server. PRG is a helpful choice after successful data changes, while validation and errors must be surfaced so clients can recover or handle them properly. When routes, status codes, response payloads, and security rules are well defined, the MVC flow becomes predictable for both end users and API callers.
