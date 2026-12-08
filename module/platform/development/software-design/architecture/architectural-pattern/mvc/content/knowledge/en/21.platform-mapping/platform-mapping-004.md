# Mapping Front Controller in Spring MVC

## Objectives

Front Controller is an architectural pattern that places a centralized entry point in front of a web application's handlers. This entry point receives requests, applies shared processing steps, locates the appropriate handler, coordinates execution, and turns the result into a response. In Spring MVC, that role is fulfilled by DispatcherServlet.

By understanding DispatcherServlet, developers can trace a request through the servlet container, filters, Spring Security, HandlerMapping, HandlerAdapter, Controllers, data converters, exception handlers, and ViewResolver. These components collaborate so the Controller focuses on endpoint behavior while common tasks are performed at the right boundaries.

This lesson explains the Front Controller pattern and how Spring MVC maps requests to handlers. Examples use Spring Boot and Spring MVC on the Servlet stack.

After completing this lesson, learners will be able to:

- Explain the purpose of Front Controller and the role of DispatcherServlet.
- Distinguish the servlet container, Filter, DispatcherServlet, and Controller.
- Describe the request processing lifecycle in Spring MVC.
- Explain the roles of HandlerMapping and HandlerAdapter.
- Identify how Spring resolves parameters, reads request bodies, and handles return types.
- Distinguish View rendering from returning a response body for REST APIs.
- Explain Interceptor, HandlerExceptionResolver, and ViewResolver.
- Understand async request flow and how to extend MVC configuration.
- Test request mapping using MockMvc and integration tests.

## 1. What Is Front Controller?

Front Controller is a design pattern in which requests enter the application through a central coordination point. This point receives the request, applies common processing steps, and forwards the request to a component specialized in handling the business operation or endpoint.

Without a shared coordination point, each handler might have to repeat tasks such as determining the request type, checking certain common rules, selecting a handler, handling errors, and building a response. That leads to inconsistent policy enforcement.

Front Controller centralizes common communication responsibilities such as:

- Receiving requests and determining the processing flow.
- Connecting requests with the appropriate handler.
- Coordinating components that run before and after the handler.
- Translating exceptions into appropriate responses.
- Supporting View rendering or writing response bodies.
- Providing a unified place to extend and observe the HTTP flow.

Front Controller should not contain business rules specific to individual features. It dispatches requests; the Controller specializes in handling the endpoint; application services and domain models execute use cases and business rules.

### An Overview Flow

    Browser / API Client
             |
             | HTTP request
             v
       Front Controller
             |
             | find handler and dispatch
             v
       Specific Controller
             |
             v
       Application Service
             |
             v
       Domain / Repository
             |
             v
       Result
             |
             v
       Front Controller
             |
             | render / write response
             v
       HTTP response

In Spring MVC, DispatcherServlet is the Front Controller. A Controller is typically a class whose methods are mapped using annotations such as RequestMapping, GetMapping, or PostMapping.

## 2. Why Does Spring MVC Use DispatcherServlet?

A web application has many endpoints yet still needs consistent handling. For example:

- GET /courses displays the course list.
- GET /courses/42 displays details.
- POST /courses creates a course.
- PATCH /courses/42 updates it.
- GET /api/courses/42 returns JSON data.

Each endpoint has its own handler, yet they still need shared mechanisms such as routing, content negotiation, binding, validation, error handling, and support for multiple response types.

DispatcherServlet provides a single coordination point for MVC components. It does not need to know the business details of courses or profiles; it knows how to locate and invoke the right handler through Spring MVC strategies.

### Benefits

**Centralized request flow:** Common coordination steps have a single place of execution, keeping behavior consistent across endpoints.

**Separating routing from business logic:** DispatcherServlet locates handlers; Controllers handle endpoints; services/domains handle business logic.

**Strategy-based extensibility:** Spring MVC allows replacing or adding HandlerMapping, HandlerAdapter, argument resolvers, message converters, exception resolvers, and ViewResolver.

**Support for multiple response types:** The same dispatch mechanism can serve HTML, JSON, XML, or other representations depending on configuration.

**Easy to test:** Mappings and responses can be tested with MockMvc without opening a real HTTP port for most MVC tests.

### Costs and Limitations

A central coordination point adds a layer of indirection. When misconfigured, errors may lie in a filter, mapping, adapter, converter, resolver, or Controller. Therefore, developers need to understand the execution order and know how to inspect each step.

Nor does DispatcherServlet automatically make an application secure or well-structured. Authentication, authorization, validation, transactions, and business rules still must be placed in the appropriate components.

## 3. DispatcherServlet's Position in the Servlet Stack

Spring MVC runs on the Servlet API. A servlet container such as Tomcat, Jetty, or Undertow accepts HTTP connections, creates servlet request/response objects, and invokes filters and servlets according to configuration.

A request typically passes through the following layers:

    HTTP Client
        |
        v
    Servlet Container
        |
        v
    Servlet Filter Chain
        |
        +---- Encoding / Logging / Correlation
        |
        +---- Spring Security Filter Chain
        |
        v
    DispatcherServlet
        |
        v
    Spring MVC Infrastructure
        |
        v
    Controller / View / Response Body
        |
        v
    Servlet Container
        |
        v
    HTTP Response

The servlet container is responsible for servlet lifecycle and HTTP connections. Filters can process requests/responses before and after the servlet. DispatcherServlet is Spring MVC's servlet, dispatching requests to handlers. The Controller is the specific handler for an endpoint.

### Where Does Spring Security Sit?

In a typical Servlet application, Spring Security is integrated via DelegatingFilterProxy and FilterChainProxy. Therefore, the security filter chain usually runs before DispatcherServlet.

Overview flow:

1. The request enters the servlet container.
2. The filter chain is invoked.
3. Spring Security authenticates the request and enforces protection rules in the filter chain.
4. If the request is allowed to proceed, DispatcherServlet receives it.
5. Spring MVC locates the handler and invokes the Controller.

A request rejected by Spring Security may terminate before the Controller runs. Therefore, not every 401 or 403 response originates from a Controller or MVC's HandlerExceptionResolver.

### Filter vs. Interceptor

| Component | Position | Typical Scope |
|---|---|---|
| Servlet Filter | Before/after the servlet in the filter chain | Requests to a servlet or mapped URL group |
| Spring HandlerInterceptor | Around Spring MVC handler execution | Requests already mapped by DispatcherServlet to a handler |
| Controller | Specific handler | An endpoint or group of endpoints |
| Application Service | Application layer | A use case |

Filters can apply to requests that do not pass through Spring MVC if the URL is mapped to the filter. Interceptors operate within Spring MVC's handler mechanism and typically have information about the selected handler.

Do not use Interceptors instead of Spring Security to protect resources. The security filter chain is the proper security boundary for authentication and web access rules; resource-level authorization still needs to be enforced in the application/domain layer.

## 4. DispatcherServlet and Spring MVC Strategies

DispatcherServlet coordinates requests through strategy components. These components are typically registered automatically by Spring MVC configuration.

| Component | Responsibility |
|---|---|
| HandlerMapping | Finds the handler matching the request |
| HandlerAdapter | Invokes the located handler |
| HandlerInterceptor | Executes processing before/after the handler |
| HandlerMethodArgumentResolver | Builds values for Controller method parameters |
| HttpMessageConverter | Reads request bodies or writes response bodies |
| HandlerMethodReturnValueHandler | Processes the return value from the Controller |
| HandlerExceptionResolver | Translates exceptions into a handled result |
| ViewResolver | Resolves a View from a logical View name |
| MultipartResolver | Supports parsing multipart requests if configured |
| LocaleResolver | Determines the locale for the request |
| FlashMapManager | Manages flash attributes across redirects |

Not every request uses all of these components. For example, a REST endpoint returning ResponseEntity typically uses a message converter to write JSON and does not need ViewResolver. A request for a static file may be handled by ResourceHttpRequestHandler instead of a business Controller.

## 5. Request Lifecycle in DispatcherServlet

A typical MVC request can be described by the following sequence:

    Servlet Container
          |
          v
    Filter Chain
          |
          v
    DispatcherServlet
          |
          v
    Check multipart request
          |
          v
    HandlerMapping
          |
          v
    HandlerExecutionChain
          |
          v
    Interceptor preHandle
          |
          v
    HandlerAdapter
          |
          v
    Controller method
          |
          v
    Return value handling
          |
          +---- response body
          |
          +---- Model + View
          |
          v
    Interceptor postHandle
          |
          v
    Render View / complete response
          |
          v
    Interceptor afterCompletion
          |
          v
    HTTP Response

This is the general flow. When an exception occurs, DispatcherServlet switches to the error handling mechanism. When a request switches to asynchronous processing, the initial servlet thread may finish before the final response completes.

### Key Steps

1. The servlet container invokes DispatcherServlet after the filter chain.
2. DispatcherServlet prepares the request context and checks for a multipart request if applicable.
3. DispatcherServlet asks HandlerMapping to find a handler.
4. HandlerMapping returns the handler along with associated interceptors, typically as a HandlerExecutionChain.
5. Interceptors may run preHandle.
6. HandlerAdapter invokes the appropriate handler.
7. The Controller executes processing and returns a value.
8. Return-value handler processes the returned value; it may write a response body or prepare a ModelAndView.
9. If a View is needed, ViewResolver locates the View and the View renders the response.
10. Interceptors execute appropriate callbacks; once complete, the response is returned to the container.

### HandlerExecutionChain

HandlerExecutionChain combines the selected handler with the list of interceptors applicable to that request. DispatcherServlet uses this chain to run pre-, post-, and completion callbacks.

If an interceptor returns false in preHandle, handler invocation stops. That interceptor must complete the response or redirect according to policy. Interceptors that already ran earlier receive appropriate completion callbacks according to framework rules.

## 6. HandlerMapping: Mapping Requests to Handlers

HandlerMapping is responsible for determining which handler matches the current request. It can rely on path, HTTP method, headers, parameters, content type, request conditions, or handler type.

In common annotation-based applications, RequestMappingHandlerMapping detects Controller methods annotated with RequestMapping and variants such as GetMapping, PostMapping, PutMapping, PatchMapping, and DeleteMapping.

Example:

    @Controller
    @RequestMapping("/courses")
    public class CourseController {

        @GetMapping
        public String list(Model model) {
            model.addAttribute("courses", courseQuery.list());
            return "courses/list";
        }

        @GetMapping("/{courseId}")
        public String detail(
                @PathVariable UUID courseId,
                Model model) {
            model.addAttribute(
                    "course",
                    courseQuery.getDetails(courseId));
            return "courses/detail";
        }

        @PostMapping
        public String create(
                @Valid @ModelAttribute CourseForm form,
                BindingResult errors) {
            if (errors.hasErrors()) {
                return "courses/new";
            }

            courseCommand.create(form);
            return "redirect:/courses";
        }
    }

Annotations define mapping conditions. A GET /courses/42 request can match the detail method if the value can be converted to UUID. A POST /courses request can match the create method.

### Multiple Mapping Conditions

Endpoints can be constrained by:

- Path: /courses/{courseId}.
- Method: GET, POST, PATCH, or DELETE.
- Params: requiring or excluding request parameters.
- Headers: requiring specific headers.
- Consumes: accepted request body media types.
- Produces: producible response media types.

Example:

    @PostMapping(
            path = "/api/courses",
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE)
    @ResponseBody
    public CourseResponse createApi(
            @RequestBody @Valid CreateCourseRequest request) {
        return courseService.create(request);
    }

If a request fails to match mapping conditions, Spring may return errors such as 404 or 405 depending on the case and configuration. If the path matches but Content-Type is unsupported, the result may be 415 Unsupported Media Type. If Accept is incompatible with the provided representation, 406 Not Acceptable may occur.

### Path Variables and Query Parameters

Path variables typically identify a resource:

    GET /courses/42

Query parameters typically add query criteria:

    GET /courses?page=2&size=20&status=OPEN

The Controller can declare:

    @GetMapping
    public String search(
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size,
            @RequestParam(required = false) String status,
            Model model) {
        model.addAttribute(
                "result",
                courseQuery.search(page, size, status));
        return "courses/list";
    }

Do not use query parameters or path variables as proof of authentication or ownership. Client-sent values must be validated and authorized against trusted data.

### Conflicting Mappings

Two methods with identical mapping conditions can prevent the application from starting or cause ambiguous mapping errors. Design paths and methods clearly, avoiding two handlers matching the same request under equivalent conditions.

## 7. HandlerAdapter: Invoking Handlers Uniformly

HandlerMapping locates a handler but does not directly decide how to invoke every handler type. HandlerAdapter provides the mechanism to invoke handlers of types the adapter supports.

In modern Spring MVC, RequestMappingHandlerAdapter invokes annotation-mapped Controller methods. It coordinates:

- Building method arguments from the request.
- Binding and validation.
- Invoking the Controller method.
- Handling the return value.
- Routing errors raised during processing to the appropriate mechanism.

Separating HandlerMapping and HandlerAdapter keeps DispatcherServlet from needing to know how each handler type is invoked.

### Example of the Adapter Role

HandlerMapping may return a HandlerMethod representing a method in CourseController. DispatcherServlet finds a HandlerAdapter supporting that HandlerMethod, typically RequestMappingHandlerAdapter. The adapter resolves parameters, calls the method, and handles the result.

In legacy applications or special configurations, other handler and adapter types may exist. Most Spring Boot applications do not need custom HandlerAdapters.

## 8. HandlerMethodArgumentResolver: Building Controller Parameters

Controller methods can accept many parameter types. Spring MVC uses argument resolvers to produce corresponding values from the request or context.

Example:

    @GetMapping("/courses/{courseId}")
    public String detail(
            @PathVariable UUID courseId,
            @RequestParam(required = false) String tab,
            @RequestHeader("Accept-Language") Locale locale,
            Principal principal,
            Model model) {
        // handle request
        return "courses/detail";
    }

Common parameter sources:

| Annotation / Type | Data Source |
|---|---|
| PathVariable | Variable in the URI template |
| RequestParam | Query parameter or form parameter |
| RequestHeader | HTTP request header |
| CookieValue | Cookie |
| ModelAttribute | Request parameters bound into an object |
| RequestBody | HTTP request body via a message converter |
| RequestPart | A part of a multipart request |
| Principal | Authenticated identity if present |
| AuthenticationPrincipal | Principal provided by Spring Security via integration |
| Model | Model used to pass data to the View |
| HttpServletRequest | Current servlet request |

Spring also supports custom HandlerMethodArgumentResolvers when an application has a specialized parameter type. Only create a resolver when it represents a shared resolution rule; do not use resolvers to hide complex business calls.

### Binding and Validation

With ModelAttribute, Spring can bind request parameters into an object. Valid or Validated annotations trigger validation according to configuration.

Example:

    public record CourseForm(
            @NotBlank
            @Size(max = 120)
            String title,

            @Min(1)
            @Max(100)
            int capacity) {
    }

    @PostMapping("/courses")
    public String create(
            @Valid @ModelAttribute("form") CourseForm form,
            BindingResult errors) {

        if (errors.hasErrors()) {
            return "courses/new";
        }

        courseCommand.create(form);
        return "redirect:/courses";
    }

BindingResult must immediately follow the validated parameter for the Controller to receive binding/validation errors normally. Do not treat bound data as trustworthy; structural validation does not replace authorization or domain rule checks.

### Custom Argument Resolvers

You can create custom annotations to extract an actor or tenant from an authenticated context. However, ensure that data source is trustworthy and do not let clients self-declare identity or tenant and have the resolver accept it.

## 9. HttpMessageConverter: Reading and Writing HTTP Bodies

HttpMessageConverter converts between HTTP message bodies and Java objects. It is typically used when a Controller accepts RequestBody or returns ResponseBody.

JSON request example:

    @PostMapping(
            path = "/api/courses",
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<CourseResponse> create(
            @RequestBody @Valid CreateCourseRequest request) {

        CourseResponse result = courseCommand.create(request);
        return ResponseEntity.status(HttpStatus.CREATED).body(result);
    }

A JSON converter such as MappingJackson2HttpMessageConverter can read JSON into CreateCourseRequest and write CourseResponse as JSON. The exact converter depends on dependencies and application configuration.

### Content-Type and Accept

- Content-Type describes the body format the client sends.
- Accept describes the response format the client can accept.

If a client sends JSON to an endpoint that does not accept that media type, it may receive 415. If a client only accepts a response type the server cannot produce, it may receive 406.

### Converter vs. ViewResolver

HttpMessageConverter reads or writes message bodies. ViewResolver finds Views to render templates. REST endpoints using ResponseBody typically do not need ViewResolver; server-rendered Controllers returning template names typically go through ViewResolver.

### Custom Converters

Only add a converter when the application needs a media type or format not adequately supported. Converter ordering and media types can affect which converter is selected. Arbitrary converter configuration can cause JSON or String values to be handled unexpectedly.

## 10. HandlerMethodReturnValueHandler: Processing Controller Results

After a Controller finishes running, Spring must determine how to interpret the return value. HandlerMethodReturnValueHandler processes different result types.

Common types:

| Return Type | Typical Meaning |
|---|---|
| String in a server-side Controller | Logical View name or redirect |
| ModelAndView | View along with Model |
| Model / Map | Data added to Model, depending on method style |
| ResponseEntity | HTTP status, headers, and body |
| Object with ResponseBody | Write object as response body |
| void | May have written response directly or depends on configuration |
| Callable / DeferredResult | Asynchronous request handling |
| Streaming response | Write data as a stream |

### Returning a View Name

    @GetMapping("/courses")
    public String list(Model model) {
        model.addAttribute("courses", courseQuery.list());
        return "courses/list";
    }

The string courses/list is a logical View name. Spring passes it through ViewResolver to locate the matching template.

### Returning ResponseEntity

    @GetMapping("/api/courses/{id}")
    public ResponseEntity<CourseResponse> detail(
            @PathVariable UUID id) {

        return ResponseEntity.ok(courseQuery.getDetails(id));
    }

ResponseEntity allows specifying status, headers, and body. When the body is an object and the endpoint uses the response-body mechanism, a message converter writes the data to the HTTP response.

### Avoid Confusing View Names with Response Content

In a server-side Controller, String is usually a View name, not text sent directly to the browser. If you want to return a string as the body, use ResponseBody or ResponseEntity<String> according to the endpoint contract.

## 11. ViewResolver: Locating Templates to Render HTML

When a Controller returns a logical View name, DispatcherServlet coordinates with ViewResolver to find a matching View. The View is responsible for rendering the Model into a response, typically HTML.

Example Controller return:

    return "courses/detail";

With Thymeleaf, Spring Boot can configure a template resolver to find the corresponding file in the templates directory by application convention. Exact names and locations depend on prefix/suffix configuration.

### Model and View

The Model holds presentation data, for instance:

    model.addAttribute("course", courseDetails);
    model.addAttribute("canEdit", accessPolicy.canEdit(actor, course));

The template uses the provided attributes to render HTML. The View should not access repositories or execute business mutations directly.

### Redirect and Forward

A Controller can return a redirect so the browser sends a new request:

    return "redirect:/courses";

Redirects are commonly useful after a POST to apply Post/Redirect/Get, reducing the risk of form resubmission on refresh.

Forward internally transfers the request to another resource on the server without causing a new HTTP request from the browser. The two mechanisms have different semantics for URLs, request lifecycle, and how the browser observes the response.

### Not Every Controller Uses ViewResolver

REST controllers typically return a response body. In that case, return-value handlers and message converters process the body; ViewResolver does not need to participate.

## 12. HandlerExceptionResolver: Centralized Exception Handling

Exceptions can occur during binding, invoking a Controller, executing a use case, or rendering a View. Spring MVC uses HandlerExceptionResolver to attempt translating exceptions into a ModelAndView or a handled response.

Common resolvers in MVC configuration include:

- ExceptionHandlerExceptionResolver: handles methods annotated with ExceptionHandler and ControllerAdvice.
- ResponseStatusExceptionResolver: handles certain exceptions with status metadata or ResponseStatus.
- DefaultHandlerExceptionResolver: maps standard MVC exceptions to HTTP statuses.

Exact ordering and configuration may vary by version or custom setup.

### Centralized Handling with ControllerAdvice

    @ControllerAdvice
    public class WebExceptionHandler {

        @ExceptionHandler(CourseNotFoundException.class)
        public String handleNotFound(
                CourseNotFoundException exception,
                Model model) {

            model.addAttribute(
                    "message",
                    "Requested course was not found.");
            return "errors/not-found";
        }
    }

For APIs, RestControllerAdvice can return an error DTO or Problem Details. Public messages must be controlled; never return stack traces, SQL queries, or raw exception messages.

### Exceptions in Filters and Outside MVC

Exceptions thrown before DispatcherServlet is called—for instance, in a security filter—do not necessarily pass through HandlerExceptionResolver. Likewise, errors in the servlet container or while writing the response may sit outside normal Controller exception handling.

Therefore, configure error handling at the right layer: filter/security entry point, MVC advice, servlet error handling, or operational layer depending on where the error occurs.

## 13. HandlerInterceptor: Processing Around Handlers

HandlerInterceptor lets logic run before and after the selected handler. An interceptor typically has three callbacks:

- preHandle: runs before the handler is invoked; returning false stops the flow.
- postHandle: runs after the handler finishes but before View rendering in a normal synchronous flow.
- afterCompletion: runs after request processing completes in DispatcherServlet.

Example recording processing duration:

    public class RequestTimingInterceptor
            implements HandlerInterceptor {

        private static final String START =
                RequestTimingInterceptor.class.getName() + ".START";

        @Override
        public boolean preHandle(
                HttpServletRequest request,
                HttpServletResponse response,
                Object handler) {

            request.setAttribute(START, System.nanoTime());
            return true;
        }

        @Override
        public void afterCompletion(
                HttpServletRequest request,
                HttpServletResponse response,
                Object handler,
                Exception exception) {

            Long start = (Long) request.getAttribute(START);
            if (start != null) {
                long durationNanos = System.nanoTime() - start;
                // record metric or log according to policy
            }
        }
    }

Registering the interceptor:

    @Configuration
    public class WebConfig implements WebMvcConfigurer {

        @Override
        public void addInterceptors(InterceptorRegistry registry) {
            registry.addInterceptor(new RequestTimingInterceptor())
                    .addPathPatterns("/**")
                    .excludePathPatterns("/assets/**");
        }
    }

In real applications, interceptors should be managed as beans if they require dependency injection or complex configuration.

### When to Use Filter vs. Interceptor?

Use a Filter when logic must apply at the servlet boundary before Spring MVC selects a handler—such as encoding handling, correlation IDs, or filter-chain security integration.

Use an Interceptor when logic needs to know which handler was selected or needs to attach to MVC endpoints—such as metadata, per-handler timing, or certain UI policies.

Do not put all authentication/authorization in interceptors. Interceptors can be useful for supplementary checks, but they do not replace the Spring Security filter chain and application-layer authorization checks.

### Async Interceptor Callbacks

For async requests, postHandle and afterCompletion may not occur on the initial thread's timeline. AsyncHandlerInterceptor provides the afterConcurrentHandlingStarted callback to handle when a request enters concurrent mode. When the container redispatches the request to finish, interceptors may be invoked again according to the request lifecycle.

Do not assume an async request passes through an interceptor only once.

## 14. MultipartResolver and File Uploads

When an endpoint receives file uploads via multipart/form-data, Spring MVC must parse the multipart request. MultipartResolver or the Servlet container's multipart support helps convert the request into parts accessible in the Controller.

Example:

    @PostMapping(
            path = "/documents",
            consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public String upload(
            @RequestParam("file") MultipartFile file) {

        documentService.store(file);
        return "redirect:/documents";
    }

File uploads require additional checks:

- Limit request and file sizes.
- Validate content type using actual data when necessary, not merely trusting the client-sent filename or Content-Type.
- Rename files using server-generated IDs.
- Store files outside web-executable directories when appropriate.
- Prevent path traversal and execution of uploaded content.
- Check upload permissions and file access permissions.
- Handle temporary files and clean up when requests fail.

DispatcherServlet can coordinate the multipart resolver, but file security policies remain the responsibility of the application and storage infrastructure.

## 15. LocaleResolver, FlashMap, and Supporting Components

Spring MVC includes supporting components for the request–response experience.

### LocaleResolver

LocaleResolver determines the request's locale so the application can pick appropriate language and formatting. It can rely on headers, cookies, session, or other configuration mechanisms.

Controllers and Views can use the locale to render appropriate messages. Client-sent locales should not be treated as data that affects permissions or business logic.

### Flash Attributes

Flash attributes are short-lived data preserved across a single redirect. For example, after creating a course successfully, a Controller can place a notice in RedirectAttributes to display on the next request.

    @PostMapping("/courses")
    public String create(
            @Valid @ModelAttribute CourseForm form,
            BindingResult errors,
            RedirectAttributes redirect) {

        if (errors.hasErrors()) {
            return "courses/new";
        }

        courseCommand.create(form);
        redirect.addFlashAttribute(
                "notice",
                "Course created successfully.");

        return "redirect:/courses";
    }

FlashMapManager coordinates storing and retrieving flash attributes across redirects. Do not use flash attributes to store sensitive data or long-lived business state.

## 16. Asynchronous Request Handling

Some endpoints must wait on time-consuming tasks or external service calls. Spring MVC supports async requests so the initial servlet thread can be released while the result is being processed.

Example with Callable:

    @GetMapping("/reports/monthly")
    public Callable<ReportViewModel> monthlyReport() {
        return reportService::generateMonthlyReport;
    }

Example with DeferredResult:

    @GetMapping("/reports/status")
    public DeferredResult<ResponseEntity<ReportStatus>> status() {
        DeferredResult<ResponseEntity<ReportStatus>> result =
                new DeferredResult<>(10_000L);

        reportService.loadStatusAsync()
                .whenComplete((value, error) -> {
                    if (error != null) {
                        result.setErrorResult(error);
                    } else {
                        result.setResult(ResponseEntity.ok(value));
                    }
                });

        return result;
    }

In real applications, these examples require appropriate executor and timeout policies.

### General Async Flow

1. DispatcherServlet receives the request and invokes the Controller.
2. The Controller returns an async return type or starts async processing.
3. The servlet request enters async mode; the initial thread is released.
4. Work completes on an executor or callback.
5. The result is placed into the async context.
6. The servlet container redispatches the request to complete the response through Spring MVC.

Do not hold database transactions open across a long async operation unnecessarily. Transactions should normally wrap specific persistence units of work.

### ThreadLocal and SecurityContext

Async requests may continue on another thread. Do not assume ThreadLocal, MDC, or context propagates automatically across every executor. If work requires actor or trace context, pass necessary data explicitly or use configured context propagation mechanisms.

## 17. Static Resources and DefaultServletHttpRequestHandler

Not every request requires a business Controller. CSS, JavaScript, images, and fonts are typically served via resource handlers.

Spring MVC can map static resources using ResourceHttpRequestHandler. Configuration example:

    @Configuration
    public class StaticResourceConfig implements WebMvcConfigurer {

        @Override
        public void addResourceHandlers(
                ResourceHandlerRegistry registry) {

            registry.addResourceHandler("/assets/**")
                    .addResourceLocations("classpath:/static/assets/");
        }
    }

When a request matches /assets/**, Spring MVC can select the resource handler instead of a normal Controller. Depending on configuration, DefaultServletHttpRequestHandler may forward requests not handled by MVC to the container's default servlet.

Avoid overly broad Controller mappings that shadow static resources. Use a clear URL namespace such as /assets/** for static resources and test cache/headers for served assets.

## 18. Configuring Spring MVC in Spring Boot

Spring Boot auto-configures many MVC components when appropriate dependencies are present. Applications usually only need to declare Controllers, template engines, and necessary customizations.

Extensions can be made via WebMvcConfigurer:

    @Configuration
    public class MvcConfig implements WebMvcConfigurer {

        @Override
        public void addInterceptors(InterceptorRegistry registry) {
            registry.addInterceptor(new RequestTimingInterceptor())
                    .addPathPatterns("/**");
        }

        @Override
        public void addFormatters(FormatterRegistry registry) {
            registry.addFormatter(new CourseCodeFormatter());
        }
    }

In Spring Boot, implementing WebMvcConfigurer typically lets you add configuration while keeping auto-configuration intact. Adding @EnableWebMvc changes how Boot configures MVC and generally shifts the application to more developer-controlled MVC setup. Only use it when actively intending to alter auto-configuration behavior; do not add this annotation merely to register an interceptor or formatter.

### When Custom Strategies Are Needed

You can extend:

- Interceptors.
- Formatters and Converters.
- HandlerMethodArgumentResolver.
- HttpMessageConverter.
- ResourceHandlers.
- ViewResolvers.
- CORS mappings.

Before replacing a default strategy, verify whether WebMvcConfigurer or targeted configuration is already sufficient. Replacing an entire converter or resolver list can accidentally remove default framework support.

## 19. Testing Front Controller and Request Mapping

MockMvc allows sending simulated requests through the Spring MVC infrastructure and checking status, headers, model, or response body. It is useful for Controller tests without opening a real HTTP server.

### Checking Mapping and Response

    @WebMvcTest(CourseController.class)
    class CourseControllerTest {

        @Autowired
        MockMvc mockMvc;

        @MockBean
        CourseQuery courseQuery;

        @Test
        void returnsCourseDetails() throws Exception {
            when(courseQuery.getDetails(any()))
                    .thenReturn(new CourseDetails(
                            UUID.fromString(
                                    "00000000-0000-0000-0000-000000000042"),
                            "Spring MVC"));

            mockMvc.perform(get("/courses/00000000-0000-0000-0000-000000000042"))
                    .andExpect(status().isOk())
                    .andExpect(view().name("courses/detail"))
                    .andExpect(model().attributeExists("course"));
        }
    }

This is a server-rendered example. For REST endpoints, you can assert content type and JSON body:

    mockMvc.perform(get("/api/courses/42")
                    .accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaType.APPLICATION_JSON));

### Mapping Cases to Test

- Valid path and valid HTTP method.
- Non-existent path returns an appropriate 404 result.
- Unsupported method produces an appropriate 405 result.
- Invalid request Content-Type produces 415.
- Unsupported Accept produces 406 when applicable.
- Unconvertible path variable is handled properly.
- Missing or wrongly typed request parameter produces appropriate binding errors.
- Validation errors return the form or proper error response.
- Controller returns the expected logical View or body.
- Interceptors match the right patterns and exclude the right URLs.
- Exceptions are mapped via ControllerAdvice.
- Security filters reject requests before the Controller when required.

### Slice Tests vs. Full Integration Tests

@WebMvcTest focuses on the MVC slice, typically suitable for verifying mappings, binding, converters, controller advice, and part of security depending on test configuration.

@SpringBootTest combined with @AutoConfigureMockMvc tests more of the application configuration, including actual beans and filter chains loaded in the test context.

If you need to verify servlet container behavior, async dispatch, multipart limits, or container-level cookie/session behavior, add integration tests running with an embedded server rather than relying solely on MockMvc.

## 20. Observing Requests Through the Front Controller

DispatcherServlet is a convenient vantage point for observing MVC requests, though logs, metrics, and traces should be combined across layers.

A request can be tagged with:

- Request ID or trace ID.
- HTTP method and route template.
- Selected handler class/method.
- Application version and instance ID.
- Response status and processing duration.
- Exception category if any.
- Response type: View render, JSON, file, or async.

Do not log full request bodies by default, as they may contain passwords, tokens, or personal data. Do not place high-cardinality IDs in metric labels if doing so blows up time-series counts.

### Distinguishing Pre- and Post-DispatcherServlet Errors

If a request is rejected in a security filter, the Controller does not run. If a mapping error happens in DispatcherServlet, the handler may never have been invoked. If an error occurs in an application service, the Controller already began executing. If an error occurs during template rendering, the use case may have completed while the HTML response failed.

Logs should record enough context to distinguish these stages. A request ID helps correlate logs across filters, MVC, and application services.

## 21. Common Mistakes

### Confusing DispatcherServlet with Controller

DispatcherServlet is the Front Controller dispatching requests. A Controller is a specific handler for an endpoint. Putting business logic into DispatcherServlet or trying to build a single Controller handling every request destroys responsibility boundaries.

### Assuming Every Request Goes Through an Annotated Controller

Static resources may be served by resource handlers. Security filters may reject requests before MVC. Some requests may be forwarded or handled asynchronously. Always identify the actual handler selected.

### Using Interceptors Instead of Security Filters

Interceptors run in the MVC flow after handler mapping. They do not cover every request at the servlet layer and do not replace the security filter chain. Use Spring Security for authentication and authorization at the web boundary.

### Assuming Every String Return Value Is a Response Body

In a server-side Controller, String is usually a View name. Use ResponseBody or ResponseEntity if you intend to return a text body.

### Reconfiguring All of MVC Unnecessarily

Adding @EnableWebMvc or replacing the converter list can disable auto-configuration. Only customize the strategies you genuinely need and test critical default behavior.

### Putting Business Logic into HandlerInterceptor

Interceptors suit cross-cutting behavior around handlers, not use case orchestration or domain rules. Place business logic in the application service/domain layer.

### Not Testing Content Negotiation

An endpoint may work in browsers yet fail for API clients because Accept or Content-Type differs. Test all media types in the endpoint contract.

### Assuming Async Runs on the Same Thread

Async requests can switch threads and redispatch. Do not rely on ThreadLocal unless context propagation is configured.

## 22. Procedure for Tracing a Request When Debugging

When an endpoint does not behave as expected, trace through these questions:

1. Did the request reach the servlet container with the right context path?
2. Which filters processed or rejected the request?
3. Did Spring Security allow the request to proceed?
4. Which DispatcherServlet received the request?
5. Did HandlerMapping locate a handler?
6. Which interceptors are in the HandlerExecutionChain?
7. Which HandlerAdapter supports the handler?
8. Did argument resolvers bind path, query, header, and body properly?
9. Was the Controller invoked?
10. Did the application service/domain/repository complete?
11. Did the return-value handler choose a body or a View?
12. If a View, did ViewResolver locate the template?
13. Which exception resolver or error handler handled errors?
14. Does the final response have the expected status, content type, and body?

This trace helps pinpoint errors at the right layer instead of editing a Controller when the request never reached it.

## 23. Checklist for Mapping Front Controller in Spring MVC

- DispatcherServlet is registered and receives the intended URL mappings.
- Servlet filter chain and Spring Security are configured in the intended order.
- HandlerMapping maps paths, methods, and media types unambiguously.
- No conflicting mappings exist.
- HandlerAdapter supports the handler types in use.
- Controller methods have appropriate parameters and bindings.
- Validation runs before the use case mutates data.
- HttpMessageConverter supports the API's media types.
- Return-value handlers process Views, ResponseEntity, or async results properly.
- ViewResolver locates logical templates.
- HandlerExceptionResolver and ControllerAdvice return safe errors.
- Filters and Interceptors are applied within their proper scopes.
- Static resources are not shadowed by business mappings.
- Async context and timeouts have clear policies.
- MockMvc and integration tests cover critical request flows.
- Logs/traces include request IDs and handler info without leaking sensitive data.

## Conclusion

Front Controller provides a shared point for receiving and dispatching requests. In Spring MVC, DispatcherServlet performs this role by coordinating HandlerMapping, HandlerAdapter, interceptors, argument resolvers, message converters, return-value handlers, exception resolvers, and ViewResolver.

Controllers remain responsible for specific endpoints; application services and domain models execute use cases; Views or message converters produce the returned representation. Filters and Spring Security handle servlet-boundary concerns before requests reach MVC. Understanding the exact order and responsibility of each component enables developers to trace requests, extend configuration deliberately, and test MVC behavior accurately.
