# Dispatcher, Handler Mapping, and Action Invocation Mechanism

When a browser sends a request to a web MVC application, the request does not find and invoke a Controller method on its own. The framework needs a component to receive the request, identify the matching handler, prepare arguments, invoke the handler, and convert the result into an HTTP response. In Spring MVC, these roles are coordinated by **DispatcherServlet**, **HandlerMapping**, **HandlerAdapter**, along with components for data processing and response handling.

Understanding the dispatch chain explains which method a URL reaches, why a parameter is extracted from a path or request body, why a return value becomes HTML or JSON, and where errors are handled. It is also the foundation for designing lean Controllers, clear routing, and properly scoped tests in Model–View–Controller (MVC) applications.

This lesson uses Spring MVC as a concrete example. Concepts like **Front Controller**, request mapping, handler invocation, and response conversion also appear in many other web frameworks, even though class names and implementation details may differ.

## 1. From HTTP Request to Controller Action

Suppose a user opens a task detail page via `GET /tasks/42`. The application must find the handler that displays task ID `42`, retrieve data, and return HTML. If the user submits `POST /tasks/42/complete`, the application must find the handler that performs task completion, validate input and permissions, invoke business logic, and return a redirect or API response.

A web MVC application typically has to answer these questions:

- Which component receives all incoming HTTP requests to the application?
- Which combination of method, URL, headers, and conditions identifies a handler?
- What knows how to invoke the mapped object type?
- How are parameters such as `id`, form objects, JSON bodies, or user identity created?
- Is the return value a View name, a redirect, or response content?
- If no handler is found or a handler throws an exception, who handles it?

Spring MVC separates these duties into components with distinct contracts. A Controller only needs to declare routes and handler methods; the framework performs most of the orchestration surrounding those methods.

## 2. Front Controller and DispatcherServlet

**Front Controller** is a design pattern in which many requests pass through a single shared entry point. The central component can apply shared mechanisms such as dispatching, data conversion, error handling, and response selection before forwarding the request to a specialized handler.

In Spring MVC, `DispatcherServlet` is the Front Controller. It is a Servlet registered inside a Servlet container such as Tomcat. When a matching request enters the application, the container routes it to `DispatcherServlet`, which coordinates with MVC components to process it.

```mermaid
flowchart TD
    C[Browser / API client] --> T[Servlet container]
    T --> F[Filter chain]
    F --> D[DispatcherServlet]
    D --> H[HandlerMapping]
    H --> A[HandlerAdapter]
    A --> M[Controller method]
    M --> R[Convert result to response]
    R --> D
    D --> C
```

Key responsibilities of `DispatcherServlet` include:

- Receiving requests that have passed through the Servlet filter chain.
- Asking `HandlerMapping` to locate the matching handler.
- Selecting a `HandlerAdapter` capable of invoking that handler.
- Coordinating `HandlerInterceptor` instances across the processing lifecycle.
- Routing exceptions through appropriate `HandlerExceptionResolver` instances.
- Completing the response by rendering a View or writing an HTTP body.

In typical Spring Boot applications, the framework automatically configures and registers `DispatcherServlet`. You rarely need to instantiate this servlet manually. When building Controllers, you only declare annotations and required dependencies; Spring MVC configures the dispatch mechanics.

## 3. HandlerMapping: Finding the Matching Handler for a Request

`HandlerMapping` is responsible for mapping a request to a handler. For annotation-driven Controllers using `@Controller` and `@RequestMapping`, the commonly used implementation is `RequestMappingHandlerMapping`.

Handler mapping inspects conditions declared on the Controller class or method, such as:

- Path: `/tasks/{id}`.
- HTTP method: `GET`, `POST`, `PUT`, `PATCH`, `DELETE`.
- Query parameters or parameter conditions.
- Request headers.
- Incoming media type via `Content-Type` (`consumes`).
- Outgoing media type the handler can produce (`produces`).

For example:

```java
@Controller
@RequestMapping("/tasks")
public class TaskPageController {

    @GetMapping("/{id}")
    public String detail(@PathVariable long id, Model model) {
        // Fetch data and prepare ViewModel.
        return "tasks/detail";
    }

    @PostMapping("/{id}/complete")
    public String complete(@PathVariable long id) {
        // Invoke task completion use case.
        return "redirect:/tasks/" + id;
    }
}
```

`@RequestMapping("/tasks")` sets a class-level prefix. `@GetMapping` and `@PostMapping` bind the HTTP method and path segment at the method level. When a request is `GET /tasks/42`, mapping selects `detail`; when a request is `POST /tasks/42/complete` with an appropriate media type, mapping selects `complete`.

With annotation-based Controllers, the mapped result is typically a `HandlerMethod`, containing metadata about the Controller bean and the method to invoke. `HandlerMapping` can also return a `HandlerExecutionChain`, consisting of the handler plus the list of interceptors applicable to the request.

### When No Handler or Multiple Handlers Match

Request mapping must be unambiguous. Common scenarios include:

| Scenario | Typical Result |
|---|---|
| No handler matches the path | `404 Not Found` |
| Path exists but does not support the sent HTTP method | `405 Method Not Allowed` |
| Handler has a `consumes` condition but request sends another media type | `415 Unsupported Media Type` |
| Handler only `produces` a type the client does not accept | `406 Not Acceptable` |
| Multiple mappings match equally and cannot be disambiguated | Ambiguous mapping error, typically `IllegalStateException` in annotation configuration |

Exact messages and status codes may vary with framework configuration and exception resolvers. When designing routes, avoid declaring methods with identical conditions that prevent the framework from selecting a unique handler.

## 4. HandlerAdapter: Invoking the Handler Appropriately

`HandlerMapping` locates the handler, but it does not directly invoke every kind of handler. In Spring MVC, `HandlerAdapter` provides the mechanism to invoke a handler. `DispatcherServlet` picks an adapter that supports the found handler and asks the adapter to execute it.

For annotation-based Controllers, the adapter typically used is `RequestMappingHandlerAdapter`. This adapter knows how to invoke a `HandlerMethod`, resolve arguments, apply data binding and validation, and process return values.

This separation has clear roles:

- `HandlerMapping` answers: **Which handler owns this request?**
- `HandlerAdapter` answers: **How should that handler be invoked?**
- The handler/Controller method answers: **What action should the application perform?**

Thanks to adapters, `DispatcherServlet` does not need to know how to invoke each specific handler type. Different handler types can be supported through corresponding adapters.

```mermaid
sequenceDiagram
    participant D as DispatcherServlet
    participant HM as HandlerMapping
    participant HA as HandlerAdapter
    participant C as Controller
    D->>HM: getHandler(request)
    HM-->>D: HandlerExecutionChain
    D->>HA: supports(handler)?
    HA-->>D: Supported
    D->>D: Interceptor preHandle
    D->>HA: handle(request, response, handler)
    HA->>C: Invoke handler method
    C-->>HA: Return value
    HA-->>D: ModelAndView or handled response
```

This is a high-level diagram. In annotation-driven execution, the adapter also coordinates numerous resolvers and processors to turn HTTP data into Java arguments and then interpret the return value.

## 5. Handler Argument Resolution Mechanism

A Controller method can accept many types of parameters:

```java
@PostMapping("/{id}/assign")
public String assign(
        @PathVariable long id,
        @RequestParam long userId,
        @Valid @ModelAttribute("form") AssignTaskForm form,
        BindingResult bindingResult,
        Principal principal) {
    // Handle assignment request.
    return "redirect:/tasks/" + id;
}
```

The framework does not pass the raw request into every parameter. `RequestMappingHandlerAdapter` uses `HandlerMethodArgumentResolver` implementations to determine how to produce the value for each parameter.

| Parameter | Data Source or Resolution Mechanism |
|---|---|
| `@PathVariable long id` | Named path segment in the route, e.g., `/{id}` |
| `@RequestParam long userId` | Query parameter or form parameter named `userId` |
| `@ModelAttribute AssignTaskForm` | Data binding from request parameters into a form object |
| `@RequestBody CreateTaskRequest` | Reads request body and deserializes JSON/XML via a matching `HttpMessageConverter` |
| `Principal` | Identity supplied for the request by the authentication mechanism |
| `BindingResult` | Binding and validation results for the immediately preceding bound object |
| `Model` | Container of attributes passed to the View in Spring MVC |

Specific annotations and parameter types are handled by specialized resolvers. Resolvers can read path variables, request parameters, headers, cookies, session attributes, principals, or Spring MVC-specific objects.

### Data Binding, Conversion, and Validation

With `@ModelAttribute`, Spring MVC uses data binding to assign request data onto properties of a form object. `ConversionService` and converters handle type conversion, such as turning the string `"42"` into `Long`, or a date string into the corresponding date type. `WebDataBinder` can apply validators to inspect the data.

Example:

```java
public class CreateTaskForm {
    @NotBlank
    @Size(max = 200)
    private String title;

    @Size(max = 1000)
    private String description;

    // Getters and setters.
}
```

Controller receiving the form and validation errors:

```java
@PostMapping
public String create(
        @Valid @ModelAttribute("form") CreateTaskForm form,
        BindingResult bindingResult,
        RedirectAttributes redirectAttributes) {

    if (bindingResult.hasErrors()) {
        return "tasks/form";
    }

    long id = taskService.create(form);
    redirectAttributes.addFlashAttribute("notice", "Task created.");
    return "redirect:/tasks/" + id;
}
```

`BindingResult` must immediately follow the bound and validated parameter in order to capture its errors. When errors exist, the handler can return the template along with the entered data. When valid, the Controller invokes the Service and chooses a post-action response.

For client-supplied data, bind only into form objects or request DTOs containing permitted fields. Never bind the entire request into an entity containing internal attributes such as `ownerId`, `role`, or administrative privileges. Binding and validation do not replace authorization checks or business rules.

## 6. Action Invocation Mechanism: From HandlerMethod to Use Case

In Spring MVC, the mapped method is the entry point of an action at the web communication layer. This method is commonly referred to as a **handler method**, or an action in the general terminology of some frameworks.

A handler method should focus on these steps:

1. Receive parameters resolved by the framework.
2. Identify the caller and gather data required for the use case.
3. Invoke the Application Service or command/query service.
4. Transform the result into presentation data or a response DTO.
5. Return a result type suited to the client.

HTML page example:

```java
@Controller
@RequestMapping("/tasks")
public class TaskPageController {
    private final TaskQueryService taskQueryService;

    public TaskPageController(TaskQueryService taskQueryService) {
        this.taskQueryService = taskQueryService;
    }

    @GetMapping("/{id}")
    public String detail(@PathVariable long id, Model model) {
        TaskDetailView view = taskQueryService.getDetail(id);
        model.addAttribute("task", view);
        return "tasks/detail";
    }
}
```

API example:

```java
@RestController
@RequestMapping("/api/tasks")
public class TaskApiController {
    private final TaskQueryService taskQueryService;

    public TaskApiController(TaskQueryService taskQueryService) {
        this.taskQueryService = taskQueryService;
    }

    @GetMapping("/{id}")
    public ResponseEntity<TaskResponse> detail(@PathVariable long id) {
        TaskResponse response = taskQueryService.getResponse(id);
        return ResponseEntity.ok(response);
    }
}
```

Both handlers can share the same business logic or query service, yet return results under two different contracts. The HTML handler returns a template name and `Model`; the API handler returns a `ResponseEntity` with a DTO body.

A Controller should not perform everything itself—such as executing SQL queries, checking every rule, mutating multiple entities, and generating HTML. Those belong to Services, Models, Repositories, or Views respectively. Clear separation lets the same use case be invoked from the web, an API, or background jobs.

## 7. Return Value Handling Mechanism

After a handler method finishes executing, the framework must interpret its return value. Inside `RequestMappingHandlerAdapter`, `HandlerMethodReturnValueHandler` implementations process different result types.

| Return Value | Common Meaning |
|---|---|
| `String` in `@Controller` | Logical View name or navigation string such as `redirect:` / `forward:` |
| `ModelAndView` | Combines a View name and Model data |
| `Model` or `Map` | Attributes added to the Model for View rendering, depending on handler signature |
| `@ResponseBody` | Writes the return value to the response body via a message converter |
| `ResponseEntity<T>` | Specifies response status, headers, and body |
| `void` | Handling depends on handler signature, whether the response was already written, or default View conventions |

A common point of confusion: a `String` in a regular `@Controller` can be a template name, whereas a `String` in a `@RestController` is typically the response body content. Semantics depend on annotations and return value handlers, not just the Java type.

### ViewResolver and HTML Rendering Process

When a handler returns a View name like `tasks/detail`, Spring MVC uses a `ViewResolver` to locate the matching `View` object. The View then renders HTML using the Model and writes the content to the response.

```mermaid
flowchart LR
    H[Handler method] -->|View name + Model| VR[ViewResolver]
    VR --> V[View / Template engine]
    V --> HTML[HTML response]
    HTML --> B[Browser]
```

With Thymeleaf, for instance, the name `tasks/detail` is typically combined with configured prefix and suffix values to locate the corresponding template file in the templates directory. The Controller never needs to read HTML files manually or concatenate markup strings.

### HttpMessageConverter and Response Body

When a handler uses `@ResponseBody`, `@RestController`, or returns a `ResponseEntity` with a body, Spring MVC usually uses an `HttpMessageConverter` to serialize the Java object into response content. The converter is chosen based on the data type and writable media types.

For example, a Jackson converter can serialize `TaskResponse` to JSON:

```java
@GetMapping(value = "/{id}", produces = MediaType.APPLICATION_JSON_VALUE)
public TaskResponse detail(@PathVariable long id) {
    return taskQueryService.getResponse(id);
}
```

If the client requests JSON via `Accept: application/json`, mapping and content negotiation must locate a compatible handler/representation. If no supported response type exists, the application may return `406 Not Acceptable`. If the request body has an unsupported media type, it may return `415 Unsupported Media Type`.

### Redirects and HTTP Responses

With `redirect:/tasks/42`, the framework creates a redirect response with a `Location` header. With `ResponseEntity`, the Controller can explicitly choose status and headers:

```java
@PostMapping
public ResponseEntity<TaskResponse> create(
        @Valid @RequestBody CreateTaskRequest request) {

    TaskResponse created = taskCommandService.create(request);
    URI location = URI.create("/api/tasks/" + created.id());
    return ResponseEntity.created(location).body(created);
}
```

The result is `201 Created`, a `Location` header, and a JSON body. Body generation is handled by the message converter; the handler does not need to serialize JSON manually.

## 8. HandlerInterceptor in the Processing Lifecycle

`HandlerInterceptor` allows executing logic before and after a handler runs. `HandlerMapping` can attach interceptors to a `HandlerExecutionChain` so `DispatcherServlet` invokes them in the proper order.

Three common callbacks:

- `preHandle`: runs before the handler is invoked; can allow the request to proceed or halt the chain.
- `postHandle`: runs after the handler finishes but before the View is rendered.
- `afterCompletion`: runs after the request has finished and the View has rendered, even if an exception occurred and was handled along the corresponding flow.

Example interceptor measuring execution time:

```java
public class RequestTimingInterceptor implements HandlerInterceptor {
    private static final String START_TIME = "requestStartTime";

    @Override
    public boolean preHandle(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler) {

        request.setAttribute(START_TIME, System.nanoTime());
        return true;
    }

    @Override
    public void afterCompletion(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler,
            Exception exception) {

        Long start = (Long) request.getAttribute(START_TIME);
        if (start != null) {
            long elapsedNanos = System.nanoTime() - start;
            // Send elapsedNanos to appropriate metrics/logging system.
        }
    }
}
```

Registering the interceptor with `InterceptorRegistry`:

```java
@Configuration
public class WebMvcConfiguration implements WebMvcConfigurer {
    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        registry.addInterceptor(new RequestTimingInterceptor())
                .addPathPatterns("/tasks/**", "/api/tasks/**");
    }
}
```

Interceptors are suitable for logic tied to MVC handlers such as timing, adding presentation attributes, or checking common communication conditions. Do not use interceptors to replace the business layer or comprehensive security mechanisms.

## 9. Where Do Filters, Interceptors, and AOP Differ?

All three mechanisms can execute logic surrounding an action, but they sit at different boundaries.

| Mechanism | Position | Commonly Used For |
|---|---|---|
| Servlet Filter | Servlet container, before or after the Servlet | Encoding, CORS, HTTP logging, security filter chain, servlet-level request/response processing |
| Spring MVC Interceptor | Inside the `DispatcherServlet` flow, bound to a handler | Pre/post handler logic, route-level metrics, UI attributes |
| Spring AOP | Wraps bean/method calls via proxies or weaving | Transactions, auditing, tracing, service-layer method checks |

A Filter can run even when a request is not mapped to an MVC Controller, such as requests for static resources or other servlet endpoints. An Interceptor is tied to handlers found by Spring MVC. AOP targets bean method invocations rather than the full HTTP request lifecycle.

With Spring Security, web protection is primarily integrated through the filter chain. Method security can be combined at the service layer to protect sensitive actions. Do not rely solely on hiding buttons or a custom interceptor for authorization.

## 10. Exception Handling in the Dispatch Chain

Exceptions can occur during parameter binding, validation, Controller invocation, business execution, or View rendering. Spring MVC uses `HandlerExceptionResolver` instances to determine how to convert exceptions into responses.

Common mechanisms include:

- `@ExceptionHandler` inside a Controller for local error handling.
- `@ControllerAdvice` or `@RestControllerAdvice` to share error handling across multiple Controllers.
- Spring MVC's default `HandlerExceptionResolver`s to handle common exceptions such as unsupported methods, media types, or binding errors.
- Error handling at the Servlet container or Spring Boot level when an error is not handled by MVC.

Example of centralized API error handling:

```java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(TaskNotFoundException.class)
    public ResponseEntity<ProblemDetail> notFound(
            TaskNotFoundException exception) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND,
                "Requested task was not found.");
        problem.setTitle("Resource not found");
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }
}
```

For HTML applications, advice can return an error template name and display data. For APIs, return a stable error structure and appropriate status code. Never expose stack traces, SQL queries, tokens, or internal configuration details to clients.

Not every error passes through `HandlerExceptionResolver`. Errors occurring before `DispatcherServlet` receives the request, errors inside filters, or errors after the response has been committed may need handling at their respective layers. When diagnosing issues, determine at which stage the failure occurred.

## 11. Asynchronous Requests and Static Resources

### Asynchronous Processing

For handlers returning `Callable`, `DeferredResult`, or `CompletionStage`/`CompletableFuture` as supported by Spring, Spring MVC can initiate Servlet async processing so the request does not tie up a worker thread while waiting. When the result is ready, the request is dispatched again to complete the response.

```java
@GetMapping("/reports/{id}")
public CompletableFuture<ResponseEntity<ReportResponse>> report(
        @PathVariable long id) {

    return reportService.generateAsync(id)
            .thenApply(ResponseEntity::ok);
}
```

This snippet illustrates a handler returning an asynchronous result; actual execution depends on async configuration, executors, timeouts, and how the service is implemented. Asynchronous processing at the MVC layer does not automatically turn a blocking task into a non-blocking one. Executors, timeouts, errors, and cancellation must be managed appropriately.

### Static Resources

Not every request reaches a Controller method. Spring MVC can map static resources such as CSS, JavaScript, images, or fonts through `ResourceHttpRequestHandler`. `HandlerMapping` still participates in choosing the handler, and a matching adapter invokes the resource-serving handler.

This explains why a general MVC diagram can include handlers that are not `@Controller` classes. `DispatcherServlet` dispatches all handler types supported by the configured `HandlerMapping`s and `HandlerAdapter`s.

## 12. Tracing a Request from Start to Finish

Consider `GET /tasks/42` in a Spring MVC application using Thymeleaf:

1. The browser sends the request to the server.
2. The Servlet container receives the request and runs the Filter chain, which may include encoding, logging, and Spring Security.
3. The request reaches `DispatcherServlet`.
4. `DispatcherServlet` queries `HandlerMapping`s in order to find a matching handler.
5. `RequestMappingHandlerMapping` finds the `detail` method of `TaskPageController` and creates a `HandlerExecutionChain`.
6. `DispatcherServlet` selects `RequestMappingHandlerAdapter`, which supports that handler.
7. Interceptors in the chain execute `preHandle`; if all allow proceeding, the adapter invokes the handler.
8. Argument resolvers extract `id` from the path, convert it to `long`, and supply `Model` to the method.
9. The handler calls the query service, puts `TaskDetailView` into the Model, and returns the View name `tasks/detail`.
10. The return value handler interprets the string as a View name; `ViewResolver` locates the corresponding template.
11. Interceptors execute `postHandle` before View rendering; the template engine then renders HTML.
12. Interceptors execute `afterCompletion`; the response completes and returns through the Servlet container to the browser.

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as Filter chain
    participant D as DispatcherServlet
    participant HM as HandlerMapping
    participant HA as HandlerAdapter
    participant C as Controller
    participant S as Query Service
    participant VR as ViewResolver / View

    B->>F: GET /tasks/42
    F->>D: Forward request
    D->>HM: Find handler
    HM-->>D: HandlerExecutionChain
    D->>HA: Select matching adapter
    D->>D: Interceptor preHandle
    D->>HA: handle(request, response, handler)
    HA->>C: detail(42, model)
    C->>S: getDetail(42)
    S-->>C: TaskDetailView
    C-->>HA: "tasks/detail" + Model
    HA-->>D: ModelAndView
    D->>D: Interceptor postHandle
    D->>VR: Resolve and render View
    VR-->>D: HTML
    D->>D: Interceptor afterCompletion
    D-->>F: HTTP response
    F-->>B: 200 OK + HTML
```

This is the high-level flow for a synchronous request rendering HTML. APIs returning JSON pass through `HttpMessageConverter` instead of `ViewResolver` and a template engine.

## 13. Testing Routes, Handlers, and Responses

The dispatch flow can be tested at multiple levels without manually testing the internals of `DispatcherServlet`.

### Testing with MockMvc

`MockMvc` simulates Spring MVC requests and responses, verifying routes, parameters, status codes, headers, Views, and bodies.

```java
@WebMvcTest(TaskPageController.class)
class TaskPageControllerTest {
    @Autowired
    private MockMvc mockMvc;

    @MockBean
    private TaskQueryService taskQueryService;

    @Test
    void mapsTaskDetailRequestToControllerAndView() throws Exception {
        given(taskQueryService.getDetail(42L))
                .willReturn(new TaskDetailView(42L, "Write documentation"));

        mockMvc.perform(get("/tasks/42"))
                .andExpect(status().isOk())
                .andExpect(view().name("tasks/detail"))
                .andExpect(model().attributeExists("task"));
    }
}
```

This example assumes `TaskDetailView` has a matching constructor and the test slice is configured for your Spring Boot version. Depending on version, the mock annotation may be `@MockBean` or its corresponding replacement API.

### Scenarios to Test

- Routes with valid methods and paths map to the right handler.
- Path variables and request parameters bind to the right types.
- Request bodies deserialize accurately according to `Content-Type`.
- Validation failures return the form or API error structure per contract.
- `Accept` and `produces` lead to the right representation.
- Handlers return the expected View, redirect, status, headers, and body.
- Business exceptions map to appropriate responses.
- Interceptors run only on configured paths and do not cause unintended side effects.

Unit tests for Services remain necessary to verify business rules; `MockMvc` focuses on the MVC and HTTP boundary. End-to-end tests can verify that templates, static resources, security, and browser interactions work together in the running application.

## 14. Common Configuration Errors and How to Diagnose Them

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Endpoint returns `404` | Wrong path, Controller not component-scanned, missing mapping | Package scan, `@RequestMapping`, startup mapping logs |
| Endpoint returns `405` | Correct path but wrong HTTP method | `@GetMapping`, `@PostMapping`, and the method sent by the client |
| Cannot bind path variable | Variable name or data type mismatch | Placeholder in route, `@PathVariable`, converters |
| Cannot read request body | Mismatched `Content-Type` or missing converter | Headers, DTO, Jackson/message converters, and MVC config |
| Returns `406` | No representation matches `Accept` | `produces`, content negotiation, and writable converters |
| Returns `415` | Request sends a media type not accepted by the handler | `consumes`, `Content-Type`, and readable converters |
| Controller returns a string but browser receives raw string | Handler uses `@ResponseBody` or `@RestController` | Class/method annotations and return value handlers |
| Template not found | Wrong View name or `ViewResolver` configuration | Return value, prefix/suffix, template location |
| Interceptor does not run | Path pattern mismatch or request bypasses corresponding MVC handler | `InterceptorRegistry` config, `HandlerMapping`, and request type |
| Failure occurs before entering Controller | Filter, security chain, binding, or routing | Stage-by-stage logs, status code, and root exception |

When diagnosing issues, trace the request in order: did the request reach the servlet, did mapping find a handler, could the adapter invoke the handler, did arguments bind properly, did business logic complete, and was the response handled by a View or message converter? This method pinpoints failures at the exact boundary.

## 15. Design Principles for a Maintainable Dispatch Flow

**Declare routes clearly.** Use paths and HTTP methods that reflect actions. Avoid overly broad mappings or multiple handlers with overlapping conditions.

**Keep handler methods thin.** Handlers accept data, invoke use cases, and convert results into responses. Let Services and Models protect business logic.

**Use DTOs at the HTTP boundary.** Request DTOs and form objects define which fields clients may send; response DTOs define which fields are exposed. Never let ORM structures dictate HTTP contracts.

**Choose the right response type.** HTML uses Views/redirects; APIs use status codes, headers, and response bodies. Do not mix two contracts in the same endpoint without explicit content negotiation.

**Place shared logic in the right layer.** Filters handle Servlet-level concerns; interceptors handle MVC handler-level concerns; AOP handles bean method calls. Security should be enforced in the filter chain and/or business layer as required.

**Standardize error handling.** Use meaningful exceptions, advice, and stable error responses. Never turn errors into fake success responses.

**Test at the boundaries.** Test Services for business logic, `MockMvc` for routes and responses, and E2E tests for whole-application behavior.

## 16. Questions When Tracing a Request in Spring MVC

When tracing an endpoint, ask yourself:

1. Which filters does the request pass through before reaching `DispatcherServlet`?
2. Which `HandlerMapping` can match the request and what are the mapping conditions?
3. Which Controller method is mapped as the handler?
4. Which `HandlerAdapter` supports that handler?
5. Where do argument resolvers obtain each parameter?
6. Where do binding and validation happen, and which object holds errors?
7. Which use case does the handler call and what data type does it return?
8. Does the return value handler choose a View, redirect, or response body?
9. If a View, which template does `ViewResolver` locate; if a body, which converter writes the data?
10. At which stages are exceptions, interceptors, and security handled?

In web MVC, `DispatcherServlet` acts as the central coordinator; `HandlerMapping` locates the matching handler; `HandlerAdapter` invokes the handler; resolvers and converters prepare arguments and transform results into responses. Understanding the responsibilities and coordination order of these components lets you trace request paths, design Controllers with clear contracts, and debug routing or response issues systematically.
