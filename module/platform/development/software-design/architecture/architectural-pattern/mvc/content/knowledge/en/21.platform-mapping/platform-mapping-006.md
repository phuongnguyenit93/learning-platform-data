# Template Rendering in Spring MVC Applications

In a server-rendered web application, the user sends a request, the Controller processes the input, and then returns an HTML page. The Controller does not normally assemble HTML tags into strings by hand. Instead, it prepares data for the View and returns a template name. Spring MVC selects the appropriate `View` through `ViewResolver`, and the template engine renders HTML to send back to the browser.

Understanding this flow clarifies the responsibilities of Controller, Model, View, and template engine. The Controller decides which page to display and supplies data; the template focuses on presenting data; `ViewResolver` finds the corresponding rendering mechanism. With Spring Boot, Thymeleaf is a popular choice, though Spring MVC also supports JSP and many other View types.

## 1. Where Does Template Rendering Fit in MVC?

Consider a task list page. The user sends `GET /tasks`. Spring MVC locates the Controller handling that URL, the Controller calls a Service to retrieve data, and returns the View name `tasks/list`. ViewResolver locates the corresponding template; the template engine inserts the data into HTML and sends the response.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant D as DispatcherServlet
    participant C as TaskController
    participant S as TaskQueryService
    participant VR as ViewResolver
    participant T as Thymeleaf template

    U->>B: Open /tasks
    B->>D: GET /tasks
    D->>C: Invoke matching handler
    C->>S: getTaskList()
    S-->>C: List of TaskListItem
    C-->>D: Model + view name tasks/list
    D->>VR: resolveViewName("tasks/list")
    VR-->>D: ThymeleafView
    D->>T: Render with Model
    T-->>D: HTML
    D-->>B: HTTP 200 + HTML
    B-->>U: Display list
```

Components have distinct responsibilities:

| Component | Responsibility |
|---|---|
| `DispatcherServlet` | Front Controller receiving requests and coordinating MVC processing |
| Controller | Receives requests, calls use cases, prepares model, and chooses result |
| `Model` | Holds attributes to pass to the View for the current request |
| `ViewResolver` | Maps a View name to a renderable View object |
| `View` / template engine | Renders data into response content, typically HTML |
| Browser | Receives HTML and renders the UI |

`Model` in Spring MVC is typically `org.springframework.ui.Model`. It is a presentation data container, not a domain model or ORM entity. Business data is retrieved from a Service and converted into a suitable ViewModel or DTO before being placed into the Model.

## 2. Controller Returns a View Name Instead of Building HTML Manually

With `@Controller`, a method can return a `String` to specify a View name:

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

In this example:

- `taskQueryService.getTaskList()` retrieves data for the screen.
- `model.addAttribute("tasks", ...)` places data into the Model under the name `tasks`.
- `return "tasks/list"` specifies the logical view name.

The Controller does not need to know which directory holds the template file or whether it is rendered with Thymeleaf or JSP. ViewResolver configuration handles mapping the View name.

### Common Return Value Types

| Return Value | Meaning in `@Controller` |
|---|---|
| `String` | Logical view name, e.g., `tasks/list` |
| `ModelAndView` | Combines Model and View name in one object |
| `View` | Directly returns a View object |
| `RedirectView` | Explicitly specifies a redirect |
| `void` | May indicate the response was written directly or a default view is inferred depending on signature and configuration; avoid ambiguity |

`ModelAndView` can be used when you want to combine model and view:

```java
@GetMapping("/{id}")
public ModelAndView detail(@PathVariable long id) {
    TaskDetailView task = taskQueryService.getDetail(id);

    ModelAndView result = new ModelAndView("tasks/detail");
    result.addObject("task", task);
    return result;
}
```

For simple handlers, `String` combined with a `Model` parameter is often easier to read. Pick one approach consistently within the same codebase.

### Distinguishing View Names from Response Bodies

In `@Controller`, a returned string is usually interpreted as a View name. When `@ResponseBody` is used, the returned value is written to the HTTP response body via `HttpMessageConverter`.

```java
@Controller
class TaskPageController {
    @GetMapping("/tasks")
    String page(Model model) {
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

`@RestController` is equivalent to `@Controller` combined with `@ResponseBody` at the class level. API methods do not go through ViewResolver to locate templates; returned objects are converted into JSON or an appropriate format according to content negotiation.

## 3. How Does ViewResolver Map Logical View Names?

The Controller returns a logical name, such as `tasks/list`. ViewResolver figures out how to turn that name into a concrete View.

With Thymeleaf in Spring Boot, the starter usually auto-configures `ThymeleafViewResolver` and the template engine. Under common default settings:

- Template directory: `classpath:/templates/`
- File extension: `.html`
- View name `tasks/list` is looked up at `templates/tasks/list.html`.

Configuration can be adjusted in `application.yml`:

```yaml
spring:
  thymeleaf:
    prefix: classpath:/templates/
    suffix: .html
    mode: HTML
    encoding: UTF-8
    cache: true
```

In development environments, template caching can be disabled so HTML edits take effect faster:

```yaml
spring:
  thymeleaf:
    cache: false
```

In production, enabling caching is usually preferable to avoid re-reading and re-parsing templates on every request. Spring Boot provides sensible defaults for these values, so only declare properties you need to customize.

### When Multiple ViewResolvers Exist

An application may use multiple View types, such as Thymeleaf for HTML and another ViewResolver for PDF or JSP. Spring evaluates ViewResolvers in configured order. If one resolver matches View names too broadly, it can intercept names meant for a subsequent resolver.

When configuring multiple resolvers:

- Set explicit ordering deliberately.
- Restrict the name patterns or View scope each resolver handles where possible.
- Verify the actual selected View in integration tests.
- Avoid manually declaring beans that duplicate or override Spring Boot auto-configuration unintentionally.

For applications using only Thymeleaf, the starter's default configuration is usually sufficient; there is no need to create a custom ViewResolver without special requirements.

## 4. Creating Your First Thymeleaf Template

Suppose the Controller places a list of `TaskListItem` into the Model. Create the file:

```text
src/main/resources/
  templates/
    tasks/
      list.html
```

Template content:

```html
<!DOCTYPE html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Task List</title>
    <link rel="stylesheet" th:href="@{/css/app.css}">
</head>
<body>
    <main>
        <h1>Task List</h1>

        <p th:if="${#lists.isEmpty(tasks)}">
            No tasks yet.
        </p>

        <table th:unless="${#lists.isEmpty(tasks)}">
            <thead>
                <tr>
                    <th>Title</th>
                    <th>Assignee</th>
                    <th>Status</th>
                </tr>
            </thead>
            <tbody>
                <tr th:each="task : ${tasks}">
                    <td>
                        <a th:href="@{/tasks/{id}(id=${task.id})}"
                           th:text="${task.title}">Sample title</a>
                    </td>
                    <td th:text="${task.assigneeName}">Assignee</td>
                    <td th:text="${task.status}">OPEN</td>
                </tr>
            </tbody>
        </table>

        <a th:href="@{/tasks/new}">Create task</a>
    </main>
</body>
</html>
```

The `th:*` attributes are Thymeleaf directives:

- `th:each` iterates over a collection.
- `th:if` and `th:unless` conditionally control elements.
- `th:text` replaces the element's text content.
- `th:href` builds a URL accounting for the application's context path.
- `${...}` expressions read attributes from the template context.

The template remains valid HTML. Placeholder values such as `Sample title` appear when opening the file directly, whereas when rendered by Thymeleaf, the content is replaced by Model data.

## 5. Passing Data from Controller to Template

The Controller places attributes into the Model by name and value:

```java
model.addAttribute("tasks", taskQueryService.getTaskList());
model.addAttribute("pageTitle", "My Tasks");
```

The template accesses them via `${tasks}` and `${pageTitle}`:

```html
<h1 th:text="${pageTitle}">Tasks Page</h1>
<tr th:each="task : ${tasks}">
    <td th:text="${task.title}">Title</td>
</tr>
```

Attribute names are part of the contract between Controller and View. Use meaningful, consistent names; avoid creating too many fragmented variables or dumping an entire large object graph into the Model.

### Using a ViewModel Instead of Passing ORM Entities into the View

A list page typically needs only a few fields. Define a DTO for the screen:

```java
public record TaskListItem(
        long id,
        String title,
        String assigneeName,
        String status) {
}
```

The service returns prepared data:

```java
@Transactional(readOnly = true)
public List<TaskListItem> getTaskList() {
    return taskRepository.findTaskListItems();
}
```

Passing entities directly into templates can cause templates to accidentally access lazy relationships, triggering N+1 queries or `LazyInitializationException`. A DTO/ViewModel clarifies what data the screen is permitted to display and avoids coupling to storage structure.

### Model Is Request-Scoped

Attributes added to Model are normally used to render the current response. Do not use Model as a state store across multiple requests. If data must survive a redirect, use `RedirectAttributes` and flash attributes; if persistent state is needed, store it appropriately in a database or session as intended.

## 6. Binding Form Data with `th:object` and `th:field`

For forms, Spring MVC can bind request parameters into a form object. Thymeleaf supports linking HTML fields to that object.

Form object:

```java
public class CreateTaskForm {
    @NotBlank(message = "Title must not be blank.")
    @Size(max = 200, message = "Title must be at most 200 characters.")
    private String title;

    @Size(max = 1000, message = "Description must be at most 1000 characters.")
    private String description;

    public String getTitle() { return title; }
    public void setTitle(String title) { this.title = title; }
    public String getDescription() { return description; }
    public void setDescription(String description) { this.description = description; }
}
```

Controller:

```java
@GetMapping("/new")
public String newForm(Model model) {
    model.addAttribute("form", new CreateTaskForm());
    return "tasks/form";
}

@PostMapping
public String create(
        @Valid @ModelAttribute("form") CreateTaskForm form,
        BindingResult bindingResult,
        RedirectAttributes redirectAttributes) {

    if (bindingResult.hasErrors()) {
        return "tasks/form";
    }

    long id = taskCommandService.create(new CreateTaskCommand(
            form.getTitle(), form.getDescription()));
    redirectAttributes.addFlashAttribute("notice", "Task created.");
    return "redirect:/tasks/" + id;
}
```

`CreateTaskCommand` is the use case's data type, for example:

```java
public record CreateTaskCommand(String title, String description) {
}
```

The Controller converts the form object into a command so the business layer does not depend on Spring MVC's binding structure. Real applications can add the actor from the authentication context and fields validated per the contract.

`BindingResult` must be placed immediately after the bound and validated parameter to receive the corresponding errors. When errors occur, the Controller returns the same template and Spring retains binding information so Thymeleaf displays entered values along with field errors.

Template `tasks/form.html`:

```html
<form th:action="@{/tasks}" th:object="${form}" method="post">
    <div>
        <label for="title">Title</label>
        <input id="title" type="text" th:field="*{title}">
        <p th:if="${#fields.hasErrors('title')}"
           th:errors="*{title}">Title error</p>
    </div>

    <div>
        <label for="description">Description</label>
        <textarea id="description" th:field="*{description}"></textarea>
        <p th:if="${#fields.hasErrors('description')}"
           th:errors="*{description}">Description error</p>
    </div>

    <button type="submit">Save</button>
</form>
```

`th:object` selects the form object as the root object. `th:field` binds the input to the object's property and generates the appropriate `name`, `id`, and `value` attributes. `*{...}` is a selection expression relative to the current object.

### CSRF Token for Forms

If the application enables Spring Security CSRF and does not use automatic integration for it, POST forms need to submit the token. A hidden field can be added:

```html
<input type="hidden"
       th:name="${_csrf.parameterName}"
       th:value="${_csrf.token}">
```

Check your Spring Security and Thymeleaf configuration to avoid missing tokens or duplicate hidden fields. Never disable CSRF merely to make tests or forms pass.

## 7. Displaying Data Safely: `th:text` vs. `th:utext`

Templates may display user-entered data. Inserting that content into HTML without escaping lets attackers inject markup or scripts (cross-site scripting, XSS).

Thymeleaf `th:text` writes content as text and escapes special HTML characters:

```html
<p th:text="${task.description}">Task description</p>
```

If a user submits the string:

```text
<script>alert('xss')</script>
```

then `th:text` displays it as plain text rather than executing it as a script.

`th:utext` renders unescaped content:

```html
<div th:utext="${task.description}"></div>
```

Only use `th:utext` when HTML content has been cleaned by a trusted sanitizer and there is a clear business requirement. Never use it for arbitrary user-submitted content. Switching `th:text` to `th:utext` just to preserve formatting can introduce an XSS vulnerability.

The same rule applies to URLs, inline JavaScript, CSS, and HTML attributes. Never interpolate untrusted data into script execution contexts or navigation URLs without context-appropriate validation.

## 8. Reusing Templates with Fragments

An application often shares headers, navigation, footers, or table rows. Thymeleaf fragments help extract reusable HTML pieces.

File `templates/fragments/layout.html`:

```html
<header th:fragment="siteHeader">
    <a th:href="@{/}">Home</a>
    <nav>
        <a th:href="@{/tasks}">Tasks</a>
    </nav>
</header>
```

File `templates/fragments/task-row.html`:

```html
<tr th:fragment="taskRow(task)">
    <td th:text="${task.title}">Title</td>
    <td th:text="${task.assigneeName}">Assignee</td>
    <td th:text="${task.status}">OPEN</td>
</tr>
```

Using fragments in `tasks/list.html`:

```html
<body>
    <div th:replace="~{fragments/layout :: siteHeader}"></div>
    <table>
        <tbody>
            <th:block th:each="task : ${tasks}">
                <th:block th:replace="~{fragments/task-row :: taskRow(${task})}"></th:block>
            </th:block>
        </tbody>
    </table>
</body>
```

`th:replace` replaces the current element with the fragment; `th:insert` keeps the outer element and inserts the fragment inside it. Choose based on the desired HTML structure, especially when fragments are elements like `tr`, `li`, or `section` that must sit in the right DOM position.

Fragments should accept explicit data and only handle presentation. Do not put database queries or business rules into fragments.

## 9. Navigation and Post/Redirect/Get

After handling a POST successfully, server-rendered applications typically use the Post/Redirect/Get (PRG) pattern:

1. The browser sends `POST /tasks`.
2. The Controller calls the Service to create the task.
3. The Controller returns a redirect to `GET /tasks/{id}`.
4. The browser sends GET and receives the result page.

In Spring MVC, you can return a string starting with `redirect:`:

```java
return "redirect:/tasks/" + id;
```

Or use `RedirectAttributes` to pass a temporary notice:

```java
redirectAttributes.addFlashAttribute("notice", "Task saved.");
return "redirect:/tasks/" + id;
```

Flash attributes survive across the next redirect and are then consumed. They fit short-lived success or error notices, not business data storage.

`redirect:` tells Spring to issue a redirect response. In many Spring MVC configurations, redirects after POST use status 302 by default; if the contract explicitly requires 303, you can return `RedirectView` with a configured status or build an appropriate `ResponseEntity`. Do not assume every redirect shares the same status if tests depend on the exact HTTP code.

`forward:` internally forwards to a server-side resource within the same request; it differs from redirect because the browser does not send a new request and the address bar URL does not change. Only use it when there is a clear reason; for successful form POSTs, PRG is usually more predictable.

## 10. Generating URLs and Serving Static Resources

Templates should use Thymeleaf URL expressions to generate paths accounting for context path:

```html
<link rel="stylesheet" th:href="@{/css/app.css}">
<script th:src="@{/js/tasks.js}" defer></script>
<a th:href="@{/tasks/{id}(id=${task.id})}">Details</a>
```

Static resources are typically placed in:

```text
src/main/resources/static/
  css/app.css
  js/tasks.js
  images/logo.svg
```

Spring Boot by default serves content from standard static resource directories on the classpath. When customization is needed, use `WebMvcConfigurer#addResourceHandlers`. Do not create separate Controllers for individual CSS or image files.

In production, you can set cache headers for static assets and use fingerprinted filenames so browsers cache them long-term while still receiving updates when content changes. Do not arbitrarily cache HTML containing private or session-dependent data.

If using Spring Boot, avoid adding `@EnableWebMvc` just to customize a few resource handlers. That annotation hands MVC configuration control back to the application and can disable part of Boot's auto-configuration. Usually you only need to implement `WebMvcConfigurer` to add configuration.

## 11. Localizing Template Content

Do not hardcode all UI labels in templates if the application needs multiple languages. Spring `MessageSource` and Thymeleaf allow resolving messages by locale.

File `messages_vi.properties`:

```properties
tasks.title=Danh sách công việc
tasks.create=Tạo công việc
tasks.empty=Chưa có công việc nào.
```

File `messages_en.properties`:

```properties
tasks.title=Task list
tasks.create=Create task
tasks.empty=There are no tasks yet.
```

Template:

```html
<h1 th:text="#{tasks.title}">Task list</h1>
<p th:text="#{tasks.empty}">There are no tasks yet.</p>
<a th:href="@{/tasks/new}" th:text="#{tasks.create}">Create task</a>
```

`#{...}` is a message expression. The locale can be determined from locale resolver configuration, cookies, sessions, or headers depending on application policy. Business error codes should remain stable, while display messages can be translated at the presentation layer.

## 12. Error Handling and Error Pages in Templates

Form validation errors are typically returned to the template itself with `BindingResult`. Request-level or business errors can be mapped to error pages using `@ControllerAdvice`.

Example:

```java
@ControllerAdvice(basePackages = "com.example.web.page")
public class PageErrorHandler {

    @ExceptionHandler(TaskNotFoundException.class)
    public ModelAndView handleNotFound() {
        ModelAndView view = new ModelAndView("errors/not-found");
        view.setStatus(HttpStatus.NOT_FOUND);
        view.addObject("message", "Task not found.");
        return view;
    }
}
```

Template `templates/errors/not-found.html`:

```html
<!DOCTYPE html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <title>Not Found</title>
</head>
<body>
    <main>
        <h1>Resource Not Found</h1>
        <p th:text="${message}">Content not found.</p>
        <a th:href="@{/tasks}">Back to list</a>
    </main>
</body>
</html>
```

Error pages still need the proper HTTP status. Do not return `200 OK` for a missing resource just because the error template rendered successfully. For JSON APIs, use separate advice or scoped advice to avoid returning HTML to API clients.

## 13. Keeping Templates Focused on Presentation

Templates can contain simple conditionals, list iteration, and display formatting. However, do not turn templates into a place for business orchestration.

Avoid:

- Calling repositories or Services from templates.
- Deciding whether a user has permission to perform an action solely by hiding/showing buttons.
- Computing pricing rules, state transitions, or complex policies in template expressions.
- Traversing deep entity graphs that cause the ORM to emit unexpected queries.
- Exposing tokens, authentication data, or internal fields unnecessarily in HTML.

Prefer:

- Preparing clear ViewModels in the Service/query layer.
- Putting needed display flags into the Model, such as `canEdit` after being computed on the server.
- Using fragments for repeated HTML sections.
- Escaping untrusted data.
- Enforcing permissions on the server for every request, even when the View has hidden the button.

ViewModel example:

```java
public record TaskDetailView(
        long id,
        String title,
        String description,
        String statusLabel,
        boolean canEdit,
        boolean canComplete) {
}
```

The template only uses attributes to decide presentation:

```html
<h1 th:text="${task.title}">Task</h1>
<p th:text="${task.statusLabel}">Open</p>
<a th:if="${task.canEdit}"
   th:href="@{/tasks/{id}/edit(id=${task.id})}">Edit</a>
```

`canEdit` supports the UI experience; the Controller/Service must still verify permissions when receiving an edit request.

## 14. Testing Template Rendering

MockMvc can verify that the Controller chooses the right View and places the right data into the Model:

```java
@WebMvcTest(TaskPageController.class)
class TaskPageControllerTest {
    @Autowired
    MockMvc mockMvc;

    @MockBean
    TaskQueryService taskQueryService;

    @Test
    void rendersTaskListView() throws Exception {
        given(taskQueryService.getTaskList()).willReturn(List.of(
                new TaskListItem(42L, "Prepare report", "An", "OPEN")
        ));

        mockMvc.perform(get("/tasks"))
                .andExpect(status().isOk())
                .andExpect(view().name("tasks/list"))
                .andExpect(model().attributeExists("tasks"))
                .andExpect(content().string(containsString("Prepare report")));
    }
}
```

The test slice needs the corresponding ViewResolver/template engine configuration if you want to verify rendered HTML. If you only assert `view().name(...)` and Model, the test verifies MVC orchestration outcome; it does not prove the actual template has no syntax errors. You can add integration tests with Thymeleaf configured in the Spring context to check the HTML response.

### What Should Be Tested

- Controller returns the expected logical view name.
- Model contains the attributes the template needs.
- Template renders data and empty states properly.
- Forms have the right `name`, `id`, values, and validation errors.
- URLs are generated properly when running under a context path.
- User data is escaped; untrusted content does not become executable HTML.
- Error pages return appropriate statuses.
- Static CSS/JavaScript assets are served properly.

For JavaScript flows or real browser interactions, add browser E2E tests. MockMvc does not execute JavaScript or browser layout.

## 15. Common Template Rendering Errors

| Error | Common Cause | Resolution |
|---|---|---|
| Browser shows template not found error | View name does not match template location or prefix/suffix | Check logical view name, directory, and resolver config |
| Page displays literal `${task.title}` | Template was not rendered or expression syntax is wrong | Check ViewResolver and Thymeleaf syntax |
| Controller returns View name but response is a plain string | Method has `@ResponseBody` or class uses `@RestController` | Use `@Controller` when rendering templates |
| Model has no data | Wrong attribute name or Controller forgot to add attribute | Match `addAttribute` with `${...}` |
| Form does not bind values | Mismatched `th:object`, `th:field`, or form object name | Check Model attribute name and form properties |
| Validation fails but errors do not appear | Misplaced `BindingResult` or template does not read field errors | Place immediately after form object and use `th:errors` |
| Lazy loading error during render | View accesses relationships after transaction closes | Use DTO/ViewModel and prepare data in Service |
| N+1 queries during template loop | Template accesses lazy relationship per row | Use projection or proper fetch plan |
| XSS via user content | Using `th:utext` on untrusted data | Use `th:text` or a verified sanitizer |
| CSS/JS fails to load under context path | Hardcoded absolute paths | Use `@{/...}` and configure static resources |
| Error page returns wrong status | Rendering template without setting status | Use `ResponseEntity`, `ModelAndView#setStatus`, or proper handler |

## 16. Process for Building a Spring MVC Page

When adding a new page, proceed in this order:

1. Identify the request and user action: GET list, GET form, POST create, or GET detail.
2. Design the ViewModel/Form object containing only data needed for the screen.
3. Create the Controller to receive requests, call the Service, and choose the logical view name.
4. Create the template in the right location per ViewResolver's prefix/suffix.
5. Use Thymeleaf expressions to display, iterate, build URLs, and bind forms.
6. Add validation, error messages, and CSRF per security configuration.
7. Extract fragments for repeated UI sections and use message bundles for multi-language content if needed.
8. Check escaping, access permissions, lazy queries, and static assets.
9. Write MockMvc tests for view name, Model, binding, and responses; add integration/browser tests as needed.
10. Verify template caching and static resource configuration before production deployment.

Template rendering in Spring MVC is the step that converts a logical view name and Model data into an HTML response. The Controller prepares data and selects the View; ViewResolver locates the template; Thymeleaf or another View engine performs rendering. When ViewModels are clear, form binding includes validation, data is escaped, and templates focus strictly on presentation, an MVC application becomes easier to test, safer, and less coupled to persistence details.
