# Designing Small, Focused, and Testable Controllers

## Objectives

The Controller is the entry point for external interactions and routes requests to the right handler. In an MVC web application, Controllers typically work with HTTP: accepting routes, reading path/query/form/body data, coordinating authentication and authorization, invoking use cases, and selecting a response format.

A Controller becomes hard to maintain if it simultaneously holds business rules, database queries, calculations, complex data transformations, and every kind of error handling. A good Controller stays at the communication boundary: understanding what the interface requests, translating it into a structured call, and converting the result into an appropriate response.

After studying this lesson, learners can:

- Identify appropriate Controller responsibilities in MVC.
- Design clear endpoints and request/response contracts.
- Separate input validation from business rules.
- Orchestrate application services without putting business logic in Controllers.
- Return responses, redirects, and errors with proper HTTP semantics.
- Place security checks at the right boundaries.
- Test Controllers independently from the database and core business logic.

## 1. The Controller as the Boundary Between Protocol and Application

In a web application, a browser or client sends an HTTP request. The request may contain:

- An HTTP method such as GET, POST, PUT, PATCH, or DELETE.
- A path and path variables.
- Query parameters.
- Headers, cookies, and authentication credentials.
- Form data or a request body.
- Current user context.

The Controller receives this information and converts it into a call to the part of the application responsible for executing the use case.

A typical flow:

    Client
      |
      | HTTP request
      v
    Router / Dispatcher
      |
      v
    Controller
      |
      | validate input at boundary, build command/query
      v
    Application Service
      |
      | invoke domain model and required ports
      v
    Domain / Repository / External Adapter
      |
      | result
      v
    Application Service
      |
      v
    Controller
      |
      | select status, headers, redirect, or view
      v
    HTTP response

The Controller does not need to know whether the database is queried via SQL, an ORM, or a remote service. Nor should it decide a rule such as whether an order can be cancelled. The Controller forwards the request to the component owning the rule and translates the result back into the protocol the client understands.

### Appropriate responsibilities

A Controller typically has the following responsibilities:

1. Map routes and HTTP methods to the appropriate action.
2. Receive data from path, query, headers, forms, or body.
3. Validate input structure and constraints at the boundary.
4. Obtain user identity from the security context and coordinate permission checks.
5. Construct commands/queries or invoke application services.
6. Transform outcomes into View Models, response DTOs, redirects, or status codes.
7. Map known errors into appropriate responses per application conventions.

All of these concern communication between the client and the application. Once a Controller performs internal business or infrastructure work, boundaries begin to blur.

## 2. Keeping Controllers Small by Separating Responsibilities Properly

A small Controller does not necessarily mean just a few lines of code. What matters is that each endpoint method clearly expresses a single action and does not implement rules belonging to other layers.

### Controllers should not hold business rules

The following example takes on too many responsibilities:

    @PostMapping("/{id}/cancel")
    public String cancel(@PathVariable UUID id, Principal principal) {
        Order order = orderRepository.findById(id).orElseThrow();

        if (order.getStatus() == OrderStatus.PAID) {
            throw new IllegalStateException("Cannot cancel");
        }

        if (!order.getCustomerEmail().equals(principal.getName())) {
            throw new AccessDeniedException("Unauthorized");
        }

        order.setStatus(OrderStatus.CANCELLED);
        orderRepository.save(order);

        emailService.sendCancellationEmail(order);

        return "redirect:/orders";
    }

This method loads data itself, checks permissions, enforces state transition rules, mutates the entity, persists changes, and sends an email. It is hard to test in isolation and risks missing rules when another flow also cancels orders.

Let the Controller invoke a use case:

    @PostMapping("/{id}/cancel")
    public String cancel(@PathVariable UUID id) {
        cancelOrder.execute(id);
        return "redirect:/orders";
    }

In practice, the use case also needs user identity or context if cancellation depends on ownership:

    @PostMapping("/{id}/cancel")
    public String cancel(
            @PathVariable UUID id,
            @AuthenticationPrincipal AppPrincipal principal) {

        cancelOrder.execute(id, principal.userId());
        return "redirect:/orders";
    }

The application service checks permissions and orchestrates the operation. The domain model guards state transitions. Repositories and adapters handle storage or integrations. The Controller merely connects the request to the use case and selects the response.

### Controllers should not access repositories directly for use cases

A simple read query can sometimes be served via a query service. Making a Controller depend on repositories and join tables itself often leaks storage details into the communication layer.

Instead, use a query service returning data tailored to the screen or API:

    @GetMapping("/{id}")
    public String detail(@PathVariable UUID id, Model model) {
        OrderDetailsPage page = orderQueryService.getDetailsPage(id);
        model.addAttribute("page", page);
        return "orders/detail";
    }

The query service is responsible for fetching and preparing data. The Controller simply puts the result into the View's model.

### Controllers should not perform complex data formatting

Simple value formatting can belong in the presentation layer, yet Controllers should not contain piles of calculations for money, taxes, dates, or policies. Return structured data suited for the View or a dedicated response mapper.

## 3. Designing Endpoints Around Actions and HTTP Semantics

A clean Controller starts with an understandable HTTP contract.

| Intent | Common HTTP method | Example route | Common outcome |
|---|---|---|---|
| Read list | GET | /orders | 200 OK |
| Read detail | GET | /orders/{id} | 200 OK or 404 Not Found |
| Create resource | POST | /orders | 201 Created or redirect after creation |
| Full replacement | PUT | /orders/{id} | 200 OK or 204 No Content |
| Partial update | PATCH | /orders/{id} | 200 OK or 204 No Content |
| Delete resource | DELETE | /orders/{id} | 204 No Content or 404 Not Found |

These are common conventions, not rigid formulas for every API. Choose methods and statuses based on the real semantics of the operation.

### GET is for reading

GET should be safe in the sense that it does not mutate business state. Never use a GET link to cancel an order, process a payment, or delete data. Browsers, crawlers, proxies, or prefetch tools can visit GET URLs without user intent.

### POST, PUT, PATCH, and DELETE represent changes

Data-modifying operations should use appropriate methods. For applications using sessions/cookies, configure framework CSRF protection on state-changing requests.

### Avoid ambiguous routes

Route names should express resources and relationships consistently. For example:

- `GET /courses/{courseId}/registrations` reads registrations for a course.
- `POST /courses/{courseId}/registrations` creates a new registration.
- `DELETE /registrations/{registrationId}` cancels or deletes a registration per API policy.

When an operation is a specific state transition, a route like `/orders/{id}/cancel` can be clear. What matters is keeping methods, names, and behavior consistent.

## 4. Designing Request and Response Contracts

The Controller is a communication boundary, so clients should not depend directly on entities or internal storage structures.

### Use request DTOs for input data

Suppose a learner enrolls in a course. The request may only need the course ID:

    public record CreateRegistrationRequest(
            @NotBlank String courseId) {
    }

For server-side forms, you can define a dedicated form object. For JSON APIs, a request DTO represents the JSON payload the client sends.

Do not accept JPA entities directly as request bodies. Binding an entity lets clients send internal fields like `status`, `ownerId`, `createdAt`, or relationships they are not allowed to modify. DTOs constrain the input contract and keep data control explicit.

### Use response DTOs for APIs

A response DTO exposes only data permitted to be public:

    public record RegistrationResponse(
            UUID id,
            String courseId,
            String status,
            Instant createdAt) {
    }

Do not return entities verbatim. Returning entities can leak internal fields, trigger serialization cycles across bidirectional relationships, trigger unintended data loading, or couple database schema changes directly to clients.

### Keep contracts stable

Field names, data types, null semantics, date-time formats, and error representations are all part of the API contract. Changing them can break active clients.

In server-rendered web apps, a View Model can be tailored to screen needs. In APIs, response DTOs should reflect the endpoint's public contract. The two may share some structures, though they do not have to be the exact same class.

## 5. Distinguishing Binding, Validation, and Business Rules

These three steps are often confused, yet serve distinct purposes.

| Category | Question | Example | Where handled |
|---|---|---|---|
| Binding / parsing | Can request data convert into the desired types? | Valid UUID format, quantity parses as integer | Framework and Controller boundary |
| Input validation | Does data meet structural constraints? | `courseId` non-blank, `quantity` greater than 0 | DTO/form validation |
| Business rules | Is the action valid in the current state? | Course has seats left, learner not yet enrolled | Domain/application service |

For instance, `@NotBlank` confirms `courseId` is not blank. It cannot prove the course exists, is open for enrollment, or that the learner is eligible. Those conditions must be checked when executing the use case.

### Spring MVC form-handling Controller example

    public record RegistrationForm(
            @NotBlank String courseId) {
    }

    @Controller
    @RequestMapping("/registrations")
    public class RegistrationController {
        private final RegisterForCourse registerForCourse;

        public RegistrationController(RegisterForCourse registerForCourse) {
            this.registerForCourse = registerForCourse;
        }

        @GetMapping("/new")
        public String newForm(Model model) {
            model.addAttribute("form", new RegistrationForm(""));
            return "registrations/new";
        }

        @PostMapping
        public String create(
                @AuthenticationPrincipal AppPrincipal principal,
                @Valid @ModelAttribute("form") RegistrationForm form,
                BindingResult errors,
                RedirectAttributes redirectAttributes) {

            if (errors.hasErrors()) {
                return "registrations/new";
            }

            registerForCourse.execute(
                    new RegisterForCourseCommand(
                            principal.userId(),
                            form.courseId()));

            redirectAttributes.addFlashAttribute(
                    "message", "Course registration succeeded");

            return "redirect:/registrations";
        }
    }

In this example:

- `GET /registrations/new` creates the form for display.
- `POST /registrations` receives form data and checks validation.
- `BindingResult` immediately follows the `@Valid` parameter so the Controller can read binding/validation errors.
- The learner's identity comes from the authenticated principal, not from an arbitrary `studentId` in the form.
- The Controller invokes the `RegisterForCourse` use case.
- On success, the Controller redirects to the list page with a temporary flash message.

If data is invalid, the Controller returns the form with errors for correction. If data is structurally valid yet violates business rules, the use case can return a domain business error mapped to an appropriate message.

### REST API Controller example

    @RestController
    @RequestMapping("/api/registrations")
    public class RegistrationApiController {
        private final RegisterForCourse registerForCourse;

        public RegistrationApiController(RegisterForCourse registerForCourse) {
            this.registerForCourse = registerForCourse;
        }

        @PostMapping
        public ResponseEntity<RegistrationResponse> create(
                @AuthenticationPrincipal AppPrincipal principal,
                @Valid @RequestBody CreateRegistrationRequest request) {

            RegistrationResult result = registerForCourse.execute(
                    new RegisterForCourseCommand(
                            principal.userId(),
                            request.courseId()));

            RegistrationResponse response = new RegistrationResponse(
                    result.id(),
                    result.courseId(),
                    result.status().name(),
                    result.createdAt());

            URI location = URI.create("/api/registrations/" + result.id());

            return ResponseEntity.created(location).body(response);
        }
    }

This is an illustrative example. In real projects, principal, command, and result types depend on application structure. What matters is that the Controller translates between the HTTP contract and the use case contract; it does not execute registration business logic itself.

## 6. Consistent Error Handling

A Controller should not contain similar `try/catch` blocks in every endpoint. If every method formats errors into responses on its own, HTTP conventions drift and control logic scatters.

Identify common error categories:

- Binding or validation errors: malformed request or violated input constraints.
- Resource not found: ID does not exist or resource cannot be disclosed.
- Unauthorized / forbidden: user is authenticated yet lacks permission to act.
- Business conflict: current state disallows the action, or data conflicts.
- Unexpected errors: infrastructure outages or programming bugs.

For REST APIs, you can use a unified error structure:

    public record ApiError(
            String code,
            String message,
            Map<String, String> fieldErrors) {
    }

A centralized error handler can map exceptions to statuses and bodies:

    @RestControllerAdvice
    public class ApiExceptionHandler {

        @ExceptionHandler(CourseNotFoundException.class)
        ResponseEntity<ApiError> courseNotFound(
                CourseNotFoundException exception) {

            ApiError error = new ApiError(
                    "COURSE_NOT_FOUND",
                    "Course not found",
                    Map.of());

            return ResponseEntity.status(HttpStatus.NOT_FOUND).body(error);
        }

        @ExceptionHandler(RegistrationConflictException.class)
        ResponseEntity<ApiError> registrationConflict(
                RegistrationConflictException exception) {

            ApiError error = new ApiError(
                    "REGISTRATION_CONFLICT",
                    "Cannot register for course in current state",
                    Map.of());

            return ResponseEntity.status(HttpStatus.CONFLICT).body(error);
        }
    }

In this example, internal exception details are not exposed directly to the client. The application can log with a correlation ID for operations teams to inspect, while the response provides only safe, helpful information.

Request body validation errors can be handled by the framework as `400 Bad Request`. If a uniform error format is required, add handlers for the validation exceptions used by your Spring version.

For View-rendering apps, validation errors typically return the form so errors display beside fields. Not-found errors can render a `404` page. Authorization errors can render `403` or redirect to login depending on authentication policy.

Never catch all exceptions and return `200 OK` or a fake success message. Status codes must reflect actual outcomes.

## 7. Choosing Responses Matching the Application Type

The Controller must choose responses according to the client's contract.

### Server-side rendering

For HTML forms, after a successful POST, the Post/Redirect/Get (PRG) pattern has the browser load the result page with GET. This limits form resubmissions when the user refreshes.

Typical flow:

    Browser
      |
      | POST /registrations
      v
    RegistrationController
      |
      | invoke use case and save successfully
      v
    3xx redirect (can use 303 See Other)
      |
      | GET /registrations
      v
    HTML response

For validation errors, return the same View and preserve entered fields so the user can edit them. On success, use flash attributes for messages surviving only to the next redirect.

### REST API

Common status codes:

- `200 OK`: request succeeded with a response body.
- `201 Created`: resource created; typically includes `Location` pointing to the new resource.
- `202 Accepted`: accepted for asynchronous processing; final result not yet complete.
- `204 No Content`: operation succeeded, no body needed.
- `400 Bad Request`: invalid request.
- `401 Unauthorized`: missing or invalid credentials.
- `403 Forbidden`: authenticated but lacks permission.
- `404 Not Found`: resource not found.
- `409 Conflict`: conflicts with current state or business rules.
- `422 Unprocessable Content`: request syntax valid yet payload cannot be processed semantically per API contract, if the contract uses this code.

Use status codes consistently and document them in API specs. Not every project needs every status code.

### Avoid returning internal data

Never include stack traces, SQL queries, internal file paths, tokens, passwords, or configuration details in responses. Errors must carry enough info for clients to handle without revealing system secrets.

## 8. Security at the Controller Boundary

The Controller sits at the boundary where untrusted data enters the application. Therefore, security must be enforced consistently.

### Authentication and authorization

Authentication answers "who is the caller?" Authorization answers "is the caller allowed to perform this action on this resource?"

Never take `userId` or `role` from a client-submitted request field and trust it as real identity. Use the principal or security context provided by server-side authentication.

For example, a user may view certain orders yet only cancel orders they own. Resource-level permission checks must run on the server, typically via method security or an application service with full context. Hiding buttons in the View is not access control.

### Validation does not replace security

Data valid in type and length can still hold malicious payloads or unauthorized actions. Combine:

- Type, length, format, and range constraints on input.
- Access control checks on resources.
- Parameterized queries or safe ORM usage for data access.
- Context-aware output encoding.
- CSRF protection when using cookies/sessions for state-changing requests.
- Request size limits and rate limiting on appropriate endpoints.

### Never bind entities directly

Clients should never be allowed to edit internal fields just because the framework can bind them. Request DTOs should include only fields the specific operation allows. For instance, a shipping-address update form must not expose `status`, `paidAt`, or `customerId`.

## 9. Designing Controllers to Be Easy to Test

Controllers are easy to test when they depend on small contracts, take clear inputs, and return deterministic responses. You should not need a real database just to verify whether a route accepts the right request.

Tests can be divided into layers:

| Test type | Scope | What to verify |
|---|---|---|
| Application service unit test | Use case rules and orchestration | Valid outcomes, business errors, authorization, and transactions |
| Controller test | Binding, validation, status, redirect, response body | HTTP contract and calls to use case |
| MVC slice test | Controller and related web components | Routing, serialization, validation, exception advice |
| Integration test | Real connections to persistence or integrated systems | Mapping, transactions, and queries |

### Testing the HTTP contract

In Spring MVC, `MockMvc` can send requests without starting a real server. Use `@WebMvcTest` to load only the web layer and mock the application service, or `standaloneSetup` to test the Controller with minimal setup.

Example with standalone `MockMvc`:

    @ExtendWith(MockitoExtension.class)
    class RegistrationApiControllerTest {

        @Mock
        RegisterForCourse registerForCourse;

        private MockMvc mvc;

        @BeforeEach
        void setUp() {
            RegistrationApiController controller =
                    new RegistrationApiController(registerForCourse);

            mvc = MockMvcBuilders
                    .standaloneSetup(controller)
                    .build();
        }

        @Test
        void rejectsBlankCourseId() throws Exception {
            mvc.perform(post("/api/registrations")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("{\"courseId\":\" \"}"))
                .andExpect(status().isBadRequest());

            verifyNoInteractions(registerForCourse);
        }
    }

The example needs a suitable validator registered in standalone setup or the project's web-slice test setup to verify Bean Validation actually triggers. When using `@WebMvcTest`, check that validators and required configurations are loaded.

Cases worth testing:

- Valid requests invoke the right application service and return the expected status.
- Missing or malformed requests are rejected before calling the use case.
- Nonexistent IDs map to `404`.
- Business conflicts map to `409` per contract.
- Unauthenticated or unauthorized users are rejected.
- Invalid HTML forms re-render with errors.
- Successful POSTs redirect to the right target.
- Responses contain no internal fields or sensitive info.

### Testing at the right layer

Do not rewrite all business rules inside Controller tests. Verify that the Controller invokes the right use case and responds properly to its outcome. Test business rules in domain/application service tests. Test persistence queries and mappings in integration tests.

This division ensures a failing test points straight to the broken area.

## 10. Signs a Controller Is Bloating

Consider refactoring if a Controller shows these signs:

- One endpoint contains many `if/else` branches deciding business policies.
- The Controller calls multiple repositories and joins data itself.
- Multiple setters on entities are called directly from the Controller.
- Multiple endpoints duplicate the same permission check or error conversion block.
- The Controller sends emails, calls payment gateways, or publishes messages directly.
- Methods take too many loose parameters or accept full entities from requests.
- Testing an endpoint requires booting a database and multiple external systems.
- Changing one business rule forces edits across multiple Controllers.

A practical refactoring workflow:

1. Identify which use case the endpoint serves.
2. Extract request DTOs and response/view models if the contract uses entities.
3. Move business rules into domain models or domain services.
4. Move data loading/saving and orchestration into an application service.
5. Move duplicated error handling into exception handlers or a centralized mechanism.
6. Keep the Controller at receiving requests, calling the use case, and building responses.
7. Write or update tests for the HTTP contract and corresponding use case.

Do not measure Controller quality by line count alone. A slightly longer method handling binding, validation, and response construction can still be clean. Evaluate whether it contains multiple unrelated reasons to change.

## 11. Controller Design Checklist

Before finishing an endpoint, verify:

- Routes and HTTP methods accurately express operation semantics.
- Request DTOs contain only data clients are allowed to send.
- Structural validation occurs at the boundary.
- Business rules are enforced in the domain/application layer.
- Identity comes from the security context, not client-declared identity fields.
- Resource-level permissions are checked on the server side.
- The Controller calls a clear use case without manipulating repositories arbitrarily.
- Response DTOs or View Models do not leak entities or internal data.
- Status codes, redirects, and errors match the contract.
- Critical endpoints have HTTP contract tests.
- State-changing operations are guarded by appropriate security mechanisms such as CSRF when using sessions/cookies.

## Conclusion

The Controller is a translator between external protocols and application use cases. It receives requests, checks input structure, coordinates security, invokes application services, and builds appropriate responses or Views.

A maintainable Controller makes clear what an endpoint does, uses bounded data contracts, and does not own business rules or storage details. When Controllers are small with clear boundaries, teams can test HTTP contracts independently, test business logic in the proper layer, and evolve the UI with minimal impact on the application core.
