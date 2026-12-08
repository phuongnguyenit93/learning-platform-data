# Duplicating Validation and Mapping Logic Across Multiple Controllers

## Objectives

In an MVC application, the Controller is the boundary that receives HTTP requests and translates input data into use case invocations. When multiple Controllers re-implement the same set of operations—such as validating data, verifying permissions, looking up resources, converting DTOs, catching exceptions, or building responses—the codebase quickly becomes hard to maintain. A small change may require editing many places; if one Controller is missed, endpoints handle the same situation inconsistently.

However, not every similar-looking piece of code needs to be merged into one shared function. Two use cases can look alike while carrying different business rules. Misplaced reuse can produce confusing abstractions, obscure policies, or force Controllers to depend on an overly generic helper.

This lesson analyzes the causes and consequences of duplicated logic in Controllers, how to identify what is genuinely shared, and how to divide responsibilities among Controllers, application services, policies, validators, mappers, and exception handlers. Examples use Java and Spring MVC.

After studying this lesson, you will be able to:

- Recognize duplicated validation and mapping logic across multiple Controllers.
- Distinguish reusable duplication from rules specific to individual use cases.
- Move orchestration and business logic out of Controllers into the right layers.
- Use application services, access policies, validators, and mappers with clear boundaries.
- Centralize exception handling and error responses while preserving appropriate context.
- Avoid `BaseController`, utility classes, or overly generic abstractions.
- Refactor incrementally without unintentionally changing HTTP contracts.
- Write tests to ensure consistent behavior across endpoints.

## 1. What Is Duplicated Logic in Controllers?

Duplication appears when multiple Controllers or Controller methods re-implement the same responsibility. For example, every endpoint manually:

- Checks whether the request has all required fields.
- Looks up the current user from `SecurityContext`.
- Loads a resource by ID and checks ownership.
- Converts a request DTO into a command.
- Converts a domain object into a response DTO.
- Catches the same exceptions and builds the same messages.
- Builds pagination metadata using the same convention.
- Logs or attaches a request ID in the same way.

Example of two Controllers looking up an order and checking ownership:

    @GetMapping("/orders/{id}")
    public OrderResponse detail(
            @PathVariable UUID id,
            Principal principal) {

        Order order = orderRepository.findById(id)
                .orElseThrow(() -> new NotFoundException("Order not found"));

        if (!order.getOwnerUsername().equals(principal.getName())) {
            throw new AccessDeniedException("Not allowed");
        }

        return OrderResponse.from(order);
    }

    @GetMapping("/invoices/{id}/order")
    public OrderResponse orderForInvoice(
            @PathVariable UUID id,
            Principal principal) {

        Order order = orderRepository.findByInvoiceId(id)
                .orElseThrow(() -> new NotFoundException("Order not found"));

        if (!order.getOwnerUsername().equals(principal.getName())) {
            throw new AccessDeniedException("Not allowed");
        }

        return OrderResponse.from(order);
    }

Both methods follow the exact same sequence: find order, verify owner, and map response. When the access policy changes, both places must be updated. If one place forgets the check, the application can introduce an authorization vulnerability.

### Common Symptoms

- Multiple Controllers have nearly identical `if`/`else` blocks.
- The same exception is caught and mapped into inconsistent responses.
- A DTO is constructed manually in the same way across multiple endpoints.
- Controllers access repositories directly to execute the same workflow.
- Changing one rule requires searching and editing many files.
- Tests must repeat the same setup across multiple endpoints.
- Endpoints with the same meaning return different status codes, error codes, or formats.

Do not rely solely on matching line counts. Examine the purpose, inputs, conditions, and outcomes of each snippet.

## 2. Why Does Duplicated Logic Appear?

### Controllers Gradually Become Business Logic Containers

When Controllers read requests, look up data, check permissions, execute domain rules, write to the database, and construct responses, methods easily copy one another. New Controllers are often created by copying an old Controller and changing the path or DTO names.

### Lack of Clear Use Case Boundaries

If an application lacks application services or concrete use cases, Controllers must orchestrate the steps themselves. Those steps get repeated at every endpoint needing the same behavior.

### Data Contracts Are Not Standardized

Each Controller converts entities into response DTOs, names fields, and decides error representations on its own. As a result, the same concept can be represented differently across endpoints.

### Shared Policies Are Misplaced

Resource access rules get copied into Controllers because there is no access policy. Exception handling gets rewritten because there is no `ControllerAdvice`. Validation rules get duplicated because it has not been decided whether validation belongs to the request boundary or the domain.

### Copy-and-Paste Is the Fastest Short-Term Option

Under tight deadlines, copying a method seems to save time. The cost arrives later: editing multiple places, testing multiple variants, and struggling to determine which behavior is canonical.

## 3. Consequences of Duplicated Logic

| Consequence | Symptom | Risk |
|---|---|---|
| Inconsistency | Same error returns different status/message across endpoints | Hard for clients to handle, uneven user experience |
| Security bugs | One Controller omits owner or tenant check | IDOR/BOLA, unauthorized access |
| High change cost | One policy requires edits across many files | Missing places that needed updating |
| Duplicate tests | Many tests manually check the same rule | Long, hard-to-maintain tests |
| Poor readability | Controllers filled with plumbing code | Hard to see the main use case |
| Poor observability | Logging and error mapping vary everywhere | Harder incident investigation |
| Tight coupling | Controllers know repositories, entities, and infrastructure details | Persistence changes break many endpoints |

Duplication is especially dangerous when it involves authorization, tenant isolation, business validation, and transactions. A tiny divergence between two copies can produce subtle, hard-to-detect bugs.

## 4. Not Every Similar Snippet Is Duplication to Eliminate

Two snippets can look syntactically alike yet differ in meaning. For example, checking "the creator can cancel an order within 15 minutes" and "an administrator can cancel an order at any time" may both involve time or role conditions, yet they are two distinct business policies.

Before extracting, ask:

1. Do the two snippets share the same business purpose?
2. Do they share the same conditions and error handling?
3. When the policy changes, must both places change together?
4. Do inputs and outputs share the same contract?
5. Does the shared component have a clear domain-meaningful name?
6. Will sharing make one use case depend on unrelated details?

### Three Cases to Distinguish

**True duplication:** The exact same rule is copied across multiple places, and every place must obey one single policy. Place the rule in one authoritative location.

**Similar structure, different meaning:** Two use cases happen to share a few lines of code yet can evolve independently. Keep them separate or extract only a small technical helper if it clarifies responsibility.

**Unstable abstraction:** Two snippets currently look similar, yet it is unclear whether they share the same reason to change. Wait for another concrete case before creating an abstraction.

The goal is reducing how many places maintain the same rule, not driving identical lines of code down to zero.

## 5. Proper Division of Responsibilities in MVC

An MVC flow can be organized as follows:

    HTTP Request
         |
         v
    Filter / Security
         |
         v
    Controller
    - bind input
    - request validation
    - HTTP mapping
         |
         v
    Application Service / Use Case
    - business orchestration
    - transaction boundary
         |
         +------> Access Policy
         |
         +------> Domain Model
         |
         +------> Repository / Gateway
         |
         v
    Application Result
         |
         v
    Response Mapper / View Model
         |
         v
    Controller / Response Handler
         |
         v
    HTTP Response / View

Each component has one primary responsibility:

| Component | Primary Responsibility |
|---|---|
| Filter / Spring Security | Authenticate and protect requests at the web boundary |
| Controller | Binding, endpoint coordination, selecting HTTP response or View |
| Request DTO / Validator | Validate structure and input constraints |
| Application Service | Orchestrate a single use case |
| Access Policy | Evaluate permissions over actor, resource, and context |
| Domain Model | Protect invariants and business behavior |
| Repository / Gateway | Access persistence or external systems |
| Mapper / Assembler | Convert between representations |
| ControllerAdvice | Map exceptions into appropriate error responses |

You do not need to create a separate class for every line of logic. Choose boundaries based on responsibility and reasons to change.

## 6. Moving Business Workflows Out of Controllers

A Controller should clearly express which use case a request invokes. It should not load multiple entities, check multiple domain conditions, and coordinate data writes itself.

### Before Refactoring

    @PostMapping("/orders/{id}/cancel")
    public ResponseEntity<?> cancel(
            @PathVariable UUID id,
            Principal principal) {

        Order order = orderRepository.findById(id)
                .orElseThrow(() -> new NotFoundException("Order not found"));

        if (!order.getOwnerUsername().equals(principal.getName())) {
            throw new AccessDeniedException("Not allowed");
        }

        if (!order.canBeCancelled()) {
            throw new ConflictException("Order cannot be cancelled");
        }

        order.cancel();
        orderRepository.save(order);

        return ResponseEntity.ok(OrderResponse.from(order));
    }

If another endpoint also cancels orders, loading data, checking permissions, checking state, and saving may get duplicated.

### After Refactoring

    @PostMapping("/orders/{id}/cancel")
    public ResponseEntity<OrderResponse> cancel(
            @PathVariable UUID id,
            @AuthenticationPrincipal AppPrincipal principal) {

        OrderResult result = cancelOrder.execute(
                new CancelOrderCommand(principal.userId(), id));

        return ResponseEntity.ok(orderMapper.toResponse(result));
    }

The use case orchestrates the workflow:

    @Service
    public class CancelOrder {
        private final OrderRepository orders;
        private final OrderAccessPolicy accessPolicy;

        public CancelOrder(
                OrderRepository orders,
                OrderAccessPolicy accessPolicy) {
            this.orders = orders;
            this.accessPolicy = accessPolicy;
        }

        @Transactional
        public OrderResult execute(CancelOrderCommand command) {
            Order order = orders.findById(command.orderId())
                    .orElseThrow(OrderNotFoundException::new);

            accessPolicy.checkCanCancel(command.actorId(), order);
            order.cancel();

            return OrderResult.from(orders.save(order));
        }
    }

Two endpoints can call the same use case or the same policy if they genuinely require the same behavior. The Controller keeps HTTP handling; the use case keeps business flow and transactions.

### Do Not Turn Application Services into Another Controller

An application service should not accept `HttpServletRequest`, `HttpSession`, `ResponseEntity`, or `Model`. It should accept strongly typed commands/queries and return results or raise application/domain exceptions. That way, the use case can be invoked from MVC, REST APIs, jobs, or message handlers.

## 7. Centralizing Validation at the Right Layer

Validation often gets duplicated because each Controller checks the same fields or copies the same conditions.

Distinguish three kinds:

### Request Structure Validation

Checks whether input data matches basic formatting and constraints:

- Required fields.
- String lengths.
- Email formats.
- Numeric ranges.
- Data types and request structure.

Jakarta Bean Validation can be used:

    public record CreateCourseRequest(
            @NotBlank
            @Size(max = 120)
            String title,

            @Min(1)
            @Max(100)
            int capacity) {
    }

    @PostMapping("/courses")
    public ResponseEntity<CourseResponse> create(
            @Valid @RequestBody CreateCourseRequest request) {
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(courseMapper.toResponse(
                        createCourse.execute(
                                new CreateCourseCommand(
                                        request.title(),
                                        request.capacity()))));
    }

Controllers do not need to rewrite blank-title or out-of-range capacity checks across every endpoint when the same DTO or validator is used.

### Cross-Field or Request-Context Validation

For example, start date must precede end date, or at least one of two fields must be populated. You can use class-level constraints or dedicated validators if that is a rule of the request contract.

If two forms have different structures, do not force them into one DTO just to reuse annotations. Use separate DTOs and share genuinely common constraints or validators.

### Business Rules

Conditions such as "cannot cancel a delivered order", "cannot enroll when the course is full", or "only the owner can update billing info" belong in use cases/domain policies. They must be verified on the server in the application/domain layer, not solely in forms or JavaScript.

Do not use Bean Validation to replace domain invariants. A structurally valid request can still violate current business state.

## 8. Avoiding Duplicated Access Control Checks

Permission checks often get copied into each Controller:

    if (!resource.getOwnerId().equals(currentUser.id())) {
        throw new AccessDeniedException("Forbidden");
    }

When a resource is accessed from multiple endpoints, there is a risk one endpoint forgets the check. Extract an access policy:

    @Component
    public class DocumentAccessPolicy {

        public void checkCanRead(AppPrincipal actor, Document document) {
            if (!document.getOwnerId().equals(actor.userId())
                    && !actor.hasAuthority("document:read:any")) {
                throw new AccessDeniedException("Access denied");
            }
        }

        public void checkCanEdit(AppPrincipal actor, Document document) {
            if (!document.getOwnerId().equals(actor.userId())
                    && !actor.hasAuthority("document:edit:any")) {
                throw new AccessDeniedException("Access denied");
            }
        }
    }

A policy makes actor, resource, and action explicit. It can be invoked from the application service so all adapters obey the same rules.

### Choosing Where to Check Permissions

- URL-level authorization suits general rules per route or endpoint group.
- Method security suits permission to invoke a method or use case.
- Object-level policies require the specific resource, owner, tenant, and state.
- Domain invariants protect business preconditions even when the actor is authorized to call the use case.

Multiple layers can be used, but avoid repeating the same policy with diverging copies. Checking only in the Controller is insufficient if the use case is also invoked by jobs or other adapters.

### Scoping Queries by Permissions

For some use cases, repositories can load data by both ID and owner/tenant:

    Optional<Document> findByIdAndOwnerId(
            UUID documentId,
            UUID ownerId);

This reduces the chance of loading unauthorized resources. Still, 403 vs. 404 semantics must be decided per security policy. Never treat a client-supplied ID as proof of ownership.

## 9. Separating DTO Mapping from Individual Controllers

Controllers often duplicate code converting entities or application results into response DTOs—for instance, multiple endpoints calling the response constructor and picking the same fields.

### Manual Mapping Can Become Inconsistent

    return new CourseResponse(
            course.getId(),
            course.getTitle(),
            course.getStatus().name(),
            course.getInstructor().getDisplayName());

In another Controller, the author might omit the instructor field or represent status differently.

### Using Purpose-Built Mappers

    @Component
    public class CourseMapper {

        public CourseResponse toResponse(CourseDetails course) {
            return new CourseResponse(
                    course.id(),
                    course.title(),
                    course.status().name(),
                    course.instructorName());
        }
    }

Controller uses the mapper:

    @GetMapping("/courses/{id}")
    public CourseResponse detail(@PathVariable UUID id) {
        return courseMapper.toResponse(
                courseQuery.getDetails(id));
    }

Mappers centralize representation conversion rules. MapStruct can be used when mappings are large and stable; manual mapping still fits when there are few fields or custom logic is clearer.

### Do Not Map Entire Entities Directly to the API

Response DTOs must control what data is exposed. Never return persistence entities directly just to avoid writing a mapper. Entities can contain password hashes, internal flags, lazy relationships, or fields not meant to be public.

### Request Mappers and Response Mappers Serve Different Purposes

- Request DTO → Command: converts HTTP input into use case intent.
- Domain/Application Result → Response DTO: converts business output into API representation.
- Domain/Application Result → View Model: builds data tailored for templates.

Do not use a single DTO as database entity, request body, JSON response, and View. Those contracts change for different reasons.

## 10. Centralizing Exception Handling and Error Responses

If multiple Controllers catch the same exceptions and return identical error structures, `ControllerAdvice` or `RestControllerAdvice` can be used.

### Before Centralizing

    @GetMapping("/courses/{id}")
    public ResponseEntity<?> detail(@PathVariable UUID id) {
        try {
            return ResponseEntity.ok(courseService.get(id));
        } catch (CourseNotFoundException ex) {
            return ResponseEntity.status(404)
                    .body(Map.of("message", "Course not found"));
        }
    }

Another Controller might return 400 for the same exception or use a different key such as `errorMessage`. Clients end up having to parse multiple formats.

### After Centralizing

    public record ApiError(
            String code,
            String message,
            String requestId) {
    }

    @RestControllerAdvice
    public class ApiExceptionHandler {

        @ExceptionHandler(CourseNotFoundException.class)
        ResponseEntity<ApiError> handleNotFound(
                CourseNotFoundException exception,
                HttpServletRequest request) {

            String requestId =
                    String.valueOf(request.getAttribute("requestId"));

            return ResponseEntity.status(HttpStatus.NOT_FOUND)
                    .body(new ApiError(
                            "COURSE_NOT_FOUND",
                            "Course not found.",
                            requestId));
        }
    }

API endpoints share the same error contract. HTML controllers can use a separate `ControllerAdvice` or appropriate handler to render error Views.

### Do Not Collapse Every Error into One Generic Message

`ControllerAdvice` should map categorized exceptions. Validation errors may need per-field error lists; conflicts may need reload instructions; unexpected errors need a generic message and request ID.

Never return stack traces, SQL, or raw exception messages to clients. Diagnostic information should be logged at the appropriate boundary.

### When to Keep Handling Local?

If an endpoint can recover in a specialized way—such as a form needing to re-render with user-entered values and inline field errors—local handling may fit. Centralize common rules; keep endpoint- or View-specific recovery local when needed.

## 11. Reusing Mapping and Validation Logic via Components, Not Copy-Paste

A shared component should have a name reflecting its purpose:

- `CourseMapper`.
- `DocumentAccessPolicy`.
- `CreateCourseValidator`.
- `PageRequestNormalizer`.
- `ApiExceptionHandler`.
- `CurrentActorProvider` when standardizing principal extraction.

Names like `CommonUtil`, `GeneralHelper`, or `BaseManager` rarely indicate what the component is responsible for.

### Components Should Take Explicit Inputs

Good:

    pageNormalizer.normalize(page, size)

Unclear:

    commonUtil.prepareEverything(request, response, session)

The first function states its purpose and the data it operates on. The second hides multiple dependencies and turns the component into a dumping ground for unrelated logic.

### Prefer Composition

Controllers or application services can receive components via constructor injection:

    @RestController
    public class CourseController {
        private final CourseQuery courseQuery;
        private final CourseMapper mapper;

        public CourseController(
                CourseQuery courseQuery,
                CourseMapper mapper) {
            this.courseQuery = courseQuery;
            this.mapper = mapper;
        }
    }

Composition lets each Controller depend only on the capabilities it needs. There is no need to extend a `BaseController` just to use a mapper or helper.

## 12. Why a Generic BaseController Is Often a Trap

A common reaction to duplication is building a `BaseController` stuffed with helpers:

    public abstract class BaseController {
        protected User currentUser() { ... }
        protected PageRequest pageRequest() { ... }
        protected <T> ResponseEntity<?> success(T value) { ... }
        protected void checkOwner(Object resource) { ... }
        protected ModelAndView renderError(Exception ex) { ... }
    }

Over time, `BaseController` accumulates unrelated logic. Child Controllers depend on `protected` methods and inherited state invisible in constructors.

Common issues:

- Every Controller is tied to one parent class.
- A helper changes for one use case and impacts many subclasses.
- Generic method names obscure concrete policies.
- Hard to test in isolation and hard to swap individual behaviors.
- `protected` mutable state may creep in.
- Child Controllers gain access to many capabilities they do not need.

### When Can a Base Class Make Sense?

A small base class can be helpful when the framework or app has a genuinely shared lifecycle and an inheritance relationship makes sense. However, do not create a base class just because two Controllers share a few lines.

Usually, a mapper, policy, or service injected via constructor is easier to understand and test.

## 13. Avoid Utility Classes Becoming a "Junk Drawer"

A `CommonUtils` class holding validation, date conversion, authorization, pagination, exception mapping, and logging has no clear single responsibility.

When all logic moves into a utility class:

- Controllers look thinner, yet complexity has merely been relocated.
- Functions may implicitly depend on static context.
- Unit tests struggle to substitute dependencies.
- Changing one function can affect unrelated features.
- Function names and parameters struggle to express business policies.

Split by reason to change:

| Logic | Appropriate Component |
|---|---|
| Parse and normalize page/size | Pagination argument resolver or dedicated helper |
| Check request format | Bean Validation / request validator |
| Check owner and action permissions | Access policy |
| Check domain state | Domain model / domain service |
| Convert objects to DTOs | Mapper/assembler |
| Map exceptions to HTTP errors | `ControllerAdvice` |
| Orchestrate multi-step use cases | Application service |
| Authenticate requests | Spring Security/filter chain |

You do not need a new class for every tiny function. Group functions when they belong to the same concept and share the same reason to change.

## 14. Do Not Duplicate Validation, Yet Do Not Drop Server Checks Either

Another mistake is deleting Controller validation after adding frontend checks. Frontend validation only improves user experience; requests can be sent directly or payloads modified.

Sensible division:

- Frontend: fast feedback for the user.
- Controller/request boundary: structure and data-type validation.
- Application/domain: business rules and current-state checks.
- Database: constraints protecting ultimate data integrity.

Different layers may check the same attribute because they guard different boundaries. For instance, the UI checks a required field to guide the user; the server rechecks it to ensure request validity; the database enforces `NOT NULL` to preserve data integrity.

This is not bad duplication when each layer has its own defensive reason. Bad duplication is copying the same rule across multiple Controllers with no single authoritative definition.

## 15. Standardizing Pagination and Query Parameters

Many Controllers repeat code checking `page`, `size`, `sort`, and `direction`. You can use Spring Data's `Pageable` or a unified request abstraction.

Example:

    @GetMapping("/courses")
    public Page<CourseResponse> list(
            @PageableDefault(size = 20, sort = "createdAt",
                    direction = Sort.Direction.DESC)
            Pageable pageable) {

        return courseQuery.list(pageable)
                .map(courseMapper::toResponse);
    }

If the application needs a maximum page size or custom sort conventions, place them in configuration or a dedicated component. Do not copy the same `Math.max` and `Math.min` snippet into every Controller.

However, permitted sort fields may differ by endpoint. Avoid a global sort whitelist when queries have different semantics. Keep whitelists per use case or query service.

## 16. Standardizing Current Actor and Tenant Context

Controllers may repeat extracting the principal and converting it into an actor ID. One approach is using `@AuthenticationPrincipal` directly; another is creating an abstraction like `CurrentActorProvider` when many classes need the current actor.

Example:

    public interface CurrentActorProvider {
        ActorId currentActorId();
    }

    @Component
    public class SecurityCurrentActorProvider
            implements CurrentActorProvider {

        @Override
        public ActorId currentActorId() {
            Authentication authentication =
                    SecurityContextHolder.getContext().getAuthentication();

            if (authentication == null
                    || !authentication.isAuthenticated()) {
                throw new UnauthenticatedException();
            }

            AppPrincipal principal =
                    (AppPrincipal) authentication.getPrincipal();

            return new ActorId(principal.userId());
        }
    }

This helps when many use cases genuinely need the current actor and you want to avoid threading the principal through multiple layers. Still, do not hide the actor source if passing the actor explicitly makes the business flow clearer.

Especially for background jobs or message handlers, there is no HTTP request or current `SecurityContext`. In those contexts, actor/tenant must be passed in the command or message by explicit contract rather than relying on a thread-bound principal provider.

## 17. Testing After Eliminating Duplication

Refactoring can change internal structure while preserving public behavior, unless an intentional contract change is desired.

### Testing Shared Components

- Mappers convert the right fields and do not expose internal data.
- Access policies allow valid actors and deny unauthorized actors.
- Validators handle boundaries and messages properly.
- Exception handlers return the right status codes, error codes, and formats.
- Pagination helpers clamp values according to policy.

### Testing Individual Controllers

Each Controller still needs tests for mapping, binding, responses, and invoking the right use case. Sharing a policy does not mean skipping endpoint tests.

### Integration Testing

Verify that multiple endpoints sharing a component behave consistently. For authorization, use at least two users and resources belonging to different owners/tenants. Verify rejected requests cause no side effects.

### Example Policy Test

    @Test
    void deniesEditingAnotherUsersDocument() {
        AppPrincipal alice = principal("alice");
        Document document = documentOwnedBy("bob");

        assertThrows(
                AccessDeniedException.class,
                () -> policy.checkCanEdit(alice, document));
    }

### Example Mapper Test

    @Test
    void doesNotExposeInternalFields() {
        Document document = documentWithInternalNotes("private note");

        DocumentResponse response = mapper.toResponse(document);

        assertEquals(document.getId(), response.id());
        assertFalse(response.toString().contains("private note"));
    }

Mapper tests should verify the response contract, especially sensitive fields. They do not necessarily need to test implementation details or every single getter.

## 18. Safe Step-by-Step Refactoring

You do not need to rewrite every Controller at once. Refactor following this process:

1. Search for duplicated code blocks and compare behavior, not just syntax.
2. Document existing contracts: status codes, response bodies, error codes, redirects, and side effects.
3. Identify parts that genuinely share the same reason to change.
4. Pick an abstraction by responsibility: policy, mapper, validator, application service, or advice.
5. Write unit tests for the new component.
6. Migrate one endpoint first and run relevant MVC/integration tests.
7. Migrate remaining endpoints to the shared component.
8. Find old copies and delete them once no callers remain.
9. Run security tests and confirm data is not modified unexpectedly.
10. Review class names, dependencies, and abstraction scope.

### Refactoring Example: Owner Check

Before:

    if (!document.getOwnerId().equals(actorId)) {
        throw new AccessDeniedException("Forbidden");
    }

This snippet appeared in three Controllers.

After:

    documentAccessPolicy.checkCanEdit(actorId, document);

The key point is that the policy is called from the use case or the appropriate resource-protection layer. If you only build a helper and call it from three Controllers, other adapters like jobs or new APIs can still bypass the check.

### Refactoring Example: Response Mapping

Before:

    return new DocumentResponse(
            document.getId(),
            document.getTitle(),
            document.getCreatedAt());

After:

    return documentMapper.toResponse(document);

After migrating, verify the mapper does not accidentally add internal fields or change timezones/formats in the response.

## 19. Common Reuse Pitfalls

### Putting All Logic into BaseController

`BaseController` becomes an oversized parent class and tightly couples Controllers. Use composition and components with clear responsibilities.

### Creating CommonUtil for Everything

Utility classes only disguise duplication. Split by concept and reason to change.

### Using One DTO for Every Endpoint

Requests, responses, and View Models have different contracts. Share DTOs only when structure and semantics genuinely match.

### Using One Validator for Every Use Case

Two use cases can have different rules even on the same entity. Share common constraints while keeping business rules per use case.

### Moving Code to a Helper Without Defining the Authoritative Source

If Controller A calls the policy while Controller B still runs its own check, duplication has not been eliminated. Establish where the rule must be enforced.

### Repeating Authorization Inconsistently Across Places

One endpoint checks roles, another checks owner, and a third omits tenant checks. You need one policy expressing actor, resource, and action; web layers can still add route-level rules.

### Over-Centralizing Exceptions

One generic handler returning the same message for every error can lose field validation details or HTML form context. Centralize common formatting while preserving mapping per error/client type.

### Premature Optimization

Do not build a generic framework when there is only one use case. Wait for a stable pattern or a rule at risk of diverging across callers.

### Deleting Validation Because Frontend Checks Exist

Clients are untrusted. The server must still validate inputs and domain rules.

## 20. Comprehensive Example: Two Endpoints Sharing Policy and Mapper

Suppose the application has two ways to access a document:

- `GET /documents/{id}` renders a detail page.
- `GET /api/documents/{id}` returns JSON.

Both must verify the user is allowed to view the document and use the same response representation for the API. You can organize it as:

    @Service
    public class GetDocument {
        private final DocumentRepository documents;
        private final DocumentAccessPolicy accessPolicy;

        public GetDocument(
                DocumentRepository documents,
                DocumentAccessPolicy accessPolicy) {
            this.documents = documents;
            this.accessPolicy = accessPolicy;
        }

        public DocumentDetails execute(
                ActorId actorId,
                UUID documentId) {

            Document document = documents.findById(documentId)
                    .orElseThrow(DocumentNotFoundException::new);

            accessPolicy.checkCanRead(actorId, document);

            return DocumentDetails.from(document);
        }
    }

HTML Controller:

    @Controller
    @RequestMapping("/documents")
    public class DocumentPageController {
        private final GetDocument getDocument;

        @GetMapping("/{id}")
        public String detail(
                @PathVariable UUID id,
                @AuthenticationPrincipal AppPrincipal principal,
                Model model) {

            model.addAttribute(
                    "document",
                    getDocument.execute(
                            new ActorId(principal.userId()),
                            id));

            return "documents/detail";
        }
    }

API Controller:

    @RestController
    @RequestMapping("/api/documents")
    public class DocumentApiController {
        private final GetDocument getDocument;
        private final DocumentMapper mapper;

        @GetMapping("/{id}")
        public DocumentResponse detail(
                @PathVariable UUID id,
                @AuthenticationPrincipal AppPrincipal principal) {

            return mapper.toResponse(
                    getDocument.execute(
                            new ActorId(principal.userId()),
                            id));
        }
    }

Both adapters invoke the same use case, so neither can accidentally bypass the document read policy. The HTML Controller builds the Model for the View; the API Controller maps the result into a DTO. If the two clients have different contracts, they can use separate mappers or View Models while still sharing the use case.

## 21. Checklist for Identifying and Refactoring Duplicated Logic

- Do Controllers repeat the same business rules or permission checks?
- Is the same error being mapped into different responses?
- Is DTO mapping copied with fields omitted?
- Are Controllers accessing repositories to repeat the same use case workflow?
- Is validation placed properly at the request vs. domain boundary?
- Do owner/tenant rules have a single authoritative enforcement point?
- Do mappers control which fields are exposed?
- Do shared components have specific names and responsibilities?
- Are oversized `BaseController` or `CommonUtil` classes avoided?
- Are business differences between use cases preserved?
- Do positive and negative tests cover endpoints sharing a policy?
- Does refactoring preserve status codes, error contracts, redirects, and side effects?
- Have old copies been deleted after migrating callers?

## Conclusion

Duplicating validation and mapping logic across multiple Controllers increases the risk of inconsistency, security vulnerabilities, and change costs. The solution is identifying which rules genuinely share the same meaning and placing them in the component with the right responsibility: application services orchestrate use cases, access policies verify permissions, validators check inputs, mappers convert representations, and `ControllerAdvice` standardizes errors.

After refactoring, Controllers should clearly show which use case a request invokes and how the result is returned as HTTP or a View. Reuse is valuable when it clarifies responsibilities and creates a single consistent point of enforcement; it becomes a burden when unrelated behaviors are forced into a generic abstraction. Refactoring incrementally, preserving endpoint contracts, and testing both allowed and denied paths keeps an MVC architecture adaptable and safe.
