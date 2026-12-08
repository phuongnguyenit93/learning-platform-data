# Mapping Operations or Requests to Actions

In the **MODEL_VIEW_CONTROLLER** module, the Controller is the entry point for user interactions or requests from a client, and it translates those requests into appropriate application actions. In web MVC, this mapping is usually based on the URL, HTTP method, parameters, content type, and endpoint constraints. A clean mapping routes requests to the right action, interprets data according to a clear contract, and returns consistent results.

This lesson belongs to the **Controller** chapter. The focus is on how to determine the action for an operation, how routes connect requests to Controller methods, how to extract data from path/query/body/form, and how to handle unmatched or invalid requests. We will also examine security, mapping errors, and testing to ensure every operation reaches the right destination.

## 1. From User Operation to Action

A UI operation typically begins with an event: a user opens a detail page, performs a search, submits a form, selects a filter, or requests a state change. The View translates that operation into a request or call appropriate for the protocol used by the application.

The Controller receives the request and selects the action to execute. In web MVC, an action is usually a public method on the Controller registered by the framework through route configuration or annotations. The action receives input data, calls an application service, and returns a result such as a View, redirect, or HTTP response.

Example in a book management application:

| Operation | Example request | Selected action | Expected outcome |
|---|---|---|---|
| View list | GET /books | list or search | List page or JSON |
| View a book | GET /books/42 | detail | Detail page or JSON |
| Search by keyword | GET /books?q=java | search | Matching list |
| Open create form | GET /books/new | newForm | Empty form |
| Submit create form | POST /books | create | Create book, then redirect or return 201 |
| Rename book | PATCH /books/42 | update | Update and return result |
| Delete book | DELETE /books/42 | delete | Delete or return appropriate result |
| Publish book | POST /books/42/publish | publish | Perform state transition |

A single business operation may involve several distinct requests. For example, "create a book" includes a GET request to open the form and a POST request to submit the data. They serve the same user goal but require two actions because their roles and input data differ.

It is also important to distinguish an action from a business rule. An action is the entry and orchestration point; whether a book is allowed to be published must be decided by the Model or use case. The Controller should not turn routes into the home for all policy logic.

## 2. Steps to Map a Request

A web request usually passes through multiple steps before the action method is invoked. Depending on the framework, exact names and ordering may vary, but the common conceptual flow is:

1. The client sends a request containing method, URL, headers, and optionally a body.
2. The server or middleware handles cross-cutting steps such as request decoding, logging, CORS, authentication, and rate limiting.
3. The router matches the path and HTTP method against registered routes.
4. The framework checks additional endpoint conditions such as route constraints, content type, or supported media types.
5. Model binding converts values from route, query, headers, or body into action parameters.
6. Validation checks structure and input constraints at the boundary.
7. The framework invokes the action if the request passes the required steps.
8. The action invokes the application service and converts the result into a View or HTTP response.
9. Middleware and the server finalize the response sent back to the client.

~~~mermaid
flowchart TD
    A["Client sends request"] --> B["Middleware / common filters"]
    B --> C["Router matches path"]
    C --> D{"HTTP method matches?"}
    D -- "No" --> E["405 Method Not Allowed or 404 per configuration"]
    D -- "Yes" --> F["Check endpoint conditions"]
    F --> G["Model binding"]
    G --> H["Input validation"]
    H --> I{"Valid?"}
    I -- "No" --> J["Return validation error"]
    I -- "Yes" --> K["Invoke Controller action"]
    K --> L["Application service / Model"]
    L --> M["View, redirect, or HTTP response"]
    M --> N["Client receives response"]
~~~

The diagram shows the conceptual sequence. Some frameworks run authorization filters before model binding; others organize middleware, filters, and exception handlers in their own pipelines. When you need the exact order, rely on the pipeline of the framework you are using.

### 2.1. Router identifies the endpoint

The router compares the request against route patterns. A route typically includes:

- **Path template:** a path pattern, such as `/books/{bookId}`.
- **HTTP method:** GET, POST, PUT, PATCH, or DELETE.
- **Route values:** values extracted from the path, such as `bookId`.
- **Constraints:** conditions on route parameters, such as `bookId` must be a UUID or integer.
- **Metadata:** route name, authorization policies, API version, or other framework-specific conditions.

Routes can be declared centrally by convention or placed directly on the action. Convention-based routing is often useful when the application has a uniform URL structure. Attribute/annotation routing is useful when each endpoint needs to show its path and method explicitly right on the method.

### 2.2. HTTP method helps select the action

A URL alone is not enough to identify the action. The same path can represent different operations depending on the HTTP method:

| Method | Common meaning | Example |
|---|---|---|
| GET | Read resource or query | GET /books/42 |
| POST | Create resource or perform an operation | POST /books |
| PUT | Replace full resource representation per contract | PUT /books/42 |
| PATCH | Partially modify resource | PATCH /books/42 |
| DELETE | Request deletion of resource | DELETE /books/42 |

GET is designed for reading and must be safe according to HTTP semantics: simply calling GET must not produce unintended business side effects. GET should also be idempotent, meaning repeating the same request does not multiply business effects.

PUT and DELETE are also defined as idempotent under HTTP semantics. POST is typically not idempotent; if clients might retry due to timeouts, the application should consider idempotency keys or duplicate-creation safeguards. PATCH may or may not be idempotent depending on how the operation is designed.

Do not use GET for deletion, payment, or state transitions simply because it is convenient for creating links. Browsers, crawlers, proxies, or prefetch tools can trigger GET requests automatically.

### 2.3. Additional endpoint conditions

Besides path and method, frameworks can distinguish endpoints based on:

- Request `Content-Type`, such as `application/json` or `application/x-www-form-urlencoded`.
- `Accept` header, indicating the response representation the client wants.
- API version or custom headers.
- Route constraints, such as accepting only UUIDs.
- Authentication and authorization policies.

For example, two actions both accepting `POST /books` may be invalid if there is no distinguishing condition. If one action only accepts JSON and the other only accepts URL-encoded forms, the framework can use `consumes` or content-type conditions to disambiguate. However, keep routes predictable and avoid competing endpoints that confuse clients.

## 3. Path, Query, Body, and Form Provide Different Data

Once the route selects an action, the framework needs to map request data into method parameters. This process is **model binding**. Common data sources include path, query string, headers, body, and forms.

| Source | Used to represent | Example |
|---|---|---|
| Path variable | Resource identifier or hierarchy | /books/42 |
| Query parameter | Filters, search, sorting, pagination | /books?q=java&page=2 |
| Header | Protocol or client metadata | If-Match, Accept-Language |
| Request body | Creation/update payload per contract | JSON containing title and author |
| Form field | User-submitted data from HTML form | title=Clean Code |
| Cookie/session | Session information per configured mechanism | Session identifier cookie |

### 3.1. Path variable identifies resources

Paths typically carry identifiers or parent-child relationships. For example:

- `GET /books/42`: read book with ID 42.
- `GET /members/7/loans`: read loans of member 7.
- `DELETE /books/42`: request deletion of book 42.

Path parameters are usually required. If a value has an invalid format, the request may fail to match a route constraint or fail model binding. If it has a valid format but no matching resource exists, the action or application layer returns a not-found result.

Do not take an ID from the path and assume the user has permission to access that resource. An identifier only identifies the target; authorization must verify whether the current identity has permission to act on that specific resource.

### 3.2. Query parameters control querying

The query string fits reading criteria such as search, filtering, pagination, and sorting:

~~~text
GET /books?q=java&category=programming&page=2&size=20
~~~

The action can receive these parameters:

~~~java
@GetMapping
public BookPageResponse search(
    @RequestParam(required = false) String q,
    @RequestParam(required = false) String category,
    @RequestParam(defaultValue = "0") int page,
    @RequestParam(defaultValue = "20") int size
) {
    return books.search(new SearchBooksQuery(q, category, page, size));
}
~~~

Query values come from the client and should be bounds-checked. For instance, `page` should not be negative; `size` needs a maximum limit; sort fields must belong to an allowlist. Never concatenate sort or filter values directly into SQL.

Query parameters often appear in URLs, browser history, and logs. Do not send passwords, secret tokens, or sensitive data in the query string.

### 3.3. Request body carries create or update payloads

For JSON APIs, the body is deserialized into a request DTO. For example:

~~~http
POST /api/books
Content-Type: application/json
Accept: application/json

{
  "title": "Clean Code",
  "author": "Robert C. Martin",
  "isbn": "9780132350884"
}
~~~

The Controller can accept the DTO:

~~~java
@PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
public ResponseEntity<BookResponse> create(
    @Valid @RequestBody CreateBookRequest request
) {
    var result = books.create(
        new CreateBookCommand(request.title(), request.author(), request.isbn())
    );
    return ResponseEntity.status(HttpStatus.CREATED).body(result);
}
~~~

The request DTO should contain only fields the client is allowed to send. Do not deserialize directly into domain objects or persistence entities if doing so lets clients modify fields like `ownerId`, `status`, `createdAt`, or `role` unexpectedly. This is a key defense against mass assignment risks.

### 3.4. Form binding in HTML MVC applications

In server-rendered MVC, HTML forms submit named fields. The Controller receives data through model binding:

~~~html
<form method="post" action="/books">
  <label for="title">Book Title</label>
  <input id="title" name="title" required />

  <label for="author">Author</label>
  <input id="author" name="author" required />

  <button type="submit">Save Book</button>
</form>
~~~

A Spring MVC Controller can use `@ModelAttribute`:

~~~java
@PostMapping("/books")
public String create(
    @Valid @ModelAttribute("form") CreateBookForm form,
    BindingResult errors,
    RedirectAttributes redirect
) {
    if (errors.hasErrors()) {
        return "books/new";
    }

    books.create(new CreateBookCommand(form.title(), form.author(), form.isbn()));
    redirect.addFlashAttribute("message", "Book created");
    return "redirect:/books";
}
~~~

In Spring MVC, `BindingResult` must immediately follow the validated object so the action can receive binding/validation errors as expected. Form binding only checks data against declared constraints; the use case and Model must still protect business rules.

## 4. Declaring Routes and Actions in a Controller

There are several ways to organize routes. With attribute routing, each action declares the path and method it handles directly. This lets readers see the HTTP contract right at the orchestration point.

### 4.1. Example Controller for an API

~~~java
@RestController
@RequestMapping("/api/books")
public class BookController {
    private final BookApplicationService books;

    public BookController(BookApplicationService books) {
        this.books = books;
    }

    @GetMapping
    public BookPageResponse list(
        @RequestParam(defaultValue = "0") int page,
        @RequestParam(defaultValue = "20") int size
    ) {
        return books.list(page, size);
    }

    @GetMapping("/{bookId}")
    public BookResponse detail(@PathVariable UUID bookId) {
        return books.get(bookId);
    }

    @PostMapping
    public ResponseEntity<BookResponse> create(
        @Valid @RequestBody CreateBookRequest request,
        UriComponentsBuilder uriBuilder
    ) {
        var created = books.create(
            new CreateBookCommand(request.title(), request.author(), request.isbn())
        );

        var location = uriBuilder
            .path("/api/books/{id}")
            .buildAndExpand(created.id())
            .toUri();

        return ResponseEntity.created(location).body(created);
    }

    @PatchMapping("/{bookId}")
    public BookResponse update(
        @PathVariable UUID bookId,
        @Valid @RequestBody UpdateBookRequest request
    ) {
        return books.update(bookId, request);
    }

    @DeleteMapping("/{bookId}")
    public ResponseEntity<Void> delete(@PathVariable UUID bookId) {
        books.delete(bookId);
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/{bookId}/publish")
    public ResponseEntity<Void> publish(@PathVariable UUID bookId) {
        books.publish(bookId);
        return ResponseEntity.noContent().build();
    }
}
~~~

This example demonstrates several practices:

- Class-level `@RequestMapping` establishes the common `/api/books` prefix.
- `@GetMapping`, `@PostMapping`, `@PatchMapping`, and `@DeleteMapping` bind actions to specific HTTP methods.
- `@PathVariable` extracts identifiers from the path.
- `@RequestParam` extracts filters or pagination from the query string.
- `@RequestBody` reads the JSON representation from the body.
- `@Valid` triggers boundary validation.
- `ResponseEntity` allows the action to control status codes and headers like `Location`.

The implementations of `BookPageResponse`, `BookResponse`, request DTOs, and `BookApplicationService` are omitted. In a real application, the action needs to map business errors and not-found errors into appropriate responses, typically via a centralized exception handler.

### 4.2. Actions for HTML pages

For Controllers that return Views, actions usually return a template name or `ModelAndView`:

~~~java
@Controller
@RequestMapping("/books")
public class BookPageController {
    private final BookApplicationService books;

    public BookPageController(BookApplicationService books) {
        this.books = books;
    }

    @GetMapping
    public String list(Model model) {
        model.addAttribute("books", books.listAll());
        return "books/list";
    }

    @GetMapping("/new")
    public String newForm(Model model) {
        model.addAttribute("form", new CreateBookForm());
        return "books/new";
    }

    @PostMapping
    public String create(
        @Valid @ModelAttribute("form") CreateBookForm form,
        BindingResult errors,
        RedirectAttributes redirect
    ) {
        if (errors.hasErrors()) {
            return "books/new";
        }

        var id = books.create(
            new CreateBookCommand(form.title(), form.author(), form.isbn())
        );
        redirect.addFlashAttribute("message", "Book created " + id);
        return "redirect:/books";
    }
}
~~~

Here, `GET /books/new` only prepares the form. `POST /books` executes the creation command. When validation fails, the action returns the template with errors. When it succeeds, the action redirects so the browser issues a subsequent GET.

### 4.3. Route and action naming conventions

Action method names can be `list`, `detail`, `create`, or `publish`; those names help readers understand the intent. However, Java method names do not automatically become URLs if the framework uses annotation routing. Public URLs must be treated as a contract with clients.

When designing routes:

- Use nouns for resources and meaningful hierarchical structures, e.g., `/books/{bookId}/loans`.
- Use HTTP methods to distinguish reading, creating, updating, and deleting.
- Use intentional action endpoints for domain operations not well expressed as CRUD, e.g., `POST /books/{bookId}/publish`.
- Keep naming consistent across similar resources.
- Avoid ambiguous routes or excessive aliases for the same operation unless compatibility requires them.
- Place specific routes before general routes when the framework uses registration order for resolution.

Do not force every business operation into CRUD. An action like `approve`, `cancel`, or `publish` can be a dedicated command because it represents a state transition with its own rules.

## 5. Binding, Validation, and Action Selection Are Three Separate Concerns

Common bugs arise when mixing endpoint selection with data conversion and checking.

**Routing** answers: which endpoint/action does this request belong to?

**Binding** answers: how are values from the request converted into parameters or DTOs?

**Validation** answers: does the bound data satisfy input constraints?

For example, `PUT /books/abc` may fail to match a route if `bookId` requires a UUID. `PUT /books/{uuid}` may match the route, but malformed JSON in the body causes deserialization to fail. The body might deserialize into a DTO, yet an empty `title` causes validation to fail. All three occur before or during action invocation, but their nature and responses differ.

| Situation | Stage | Common response |
|---|---|---|
| No path matches | Routing | 404 Not Found |
| Path exists but method unsupported | Method matching | 405 Method Not Allowed |
| Route value wrong type or unparseable body | Constraint / binding | 400 Bad Request or 404 depending on framework |
| Missing field or validation violation | Validation | 400 with error details or re-render form |
| Not logged in | Authentication | 401 or redirect to login page |
| Logged in but unauthorized | Authorization | 403 Forbidden |
| Resource not found | Use case / Model | 404 Not Found |
| Rule violation or state conflict | Use case / Model | 409 Conflict or domain error code |
| Unexpected error | Exception handling | 500 Internal Server Error |

Exact status codes depend on application type, API contract, and framework configuration. In HTML MVC, authentication errors often redirect; in APIs, they usually return a status code and error body.

### 5.1. Boundary validation does not replace business rules

Validation in the Controller fits structural checks: is a string required, is a date formatted properly, is a quantity within request limits. These checks give clients early feedback.

Business rules can depend on current system state: a loaned book cannot be deleted; a delivered order cannot be cancelled. These rules must be enforced in the Model or use case, because actions can be invoked from different adapters.

### 5.2. Avoid unrestricted binding to full objects

If the framework automatically binds every field of an Entity, a client can send extra fields that the form does not display. For instance, a request might inject `ownerId`, `approved`, `role`, or `price`. This is the mass assignment risk.

Create a request DTO containing only editable fields. The Application Service receives a clear command and the Model checks state. If there are server-managed fields, assign them from a trusted server-side identity or context.

## 6. Handling Duplicate or Ambiguous Routes

As endpoints grow, routes can overlap. For example:

- `/books/new`
- `/books/{bookId}`

If the general route accepts any string, `new` might be interpreted as `bookId`. You can solve this with route constraints requiring a UUID or integer, or with clearer route structure. Do not rely on accidental ordering or implicit framework behavior.

Other sources of ambiguity:

- Two actions sharing the same path and method without distinguishing conditions.
- Route templates written differently that match the same request after normalization.
- Catch-all routes capturing too many paths.
- Inconsistently configured route versioning or content negotiation.
- An old endpoint and a new endpoint both accepting the request without a clear precedence policy.

When a route does not match, distinguish `404` from `405`. `404` means no endpoint or resource was found as currently handled. `405` means the path was recognized, but the method is unsupported; the response should typically include an `Allow` header listing permitted methods. Some frameworks or security configurations hide endpoints and return `404`, so understand your application's actual policy.

## 7. Action Mapping and Security

Routes are the public surface of the application. Any client can craft requests manually, bypassing UI buttons or JavaScript. Therefore, action mapping must be combined with access control and data protection.

### 7.1. Authentication and authorization

- **Authentication** establishes the identity of the requester.
- **Authorization** decides whether that identity has permission to perform the action on the specific resource.

Policies can be applied at the route or Controller level, but for data-dependent permissions, you must also check the loaded resource. For example, a user may edit books in their own library but not books in another library. Checking a general role alone may not be enough.

### 7.2. CSRF and cookie sessions

If the application uses cookie-based sessions for authentication, the browser sends cookies automatically with requests. A malicious page could try to trick the user's browser into sending a state-changing request. POST forms need anti-CSRF tokens or equivalent framework protection. Never use GET for data-modifying actions.

### 7.3. Ownership checks and IDOR

Never treat an unpredictable ID as an authorization mechanism. If a user changes `/books/42` to `/books/43` and can read someone else's resource, the application suffers from Insecure Direct Object Reference (IDOR/BOLA). Every action that reads or modifies a resource must verify permissions for that specific object.

### 7.4. Data limits and anti-abuse

Search, export, upload, and resource-creation actions need appropriate size and rate limits. Pagination must cap page size; uploads must check file type, size, and storage location; expensive actions need rate limiting or quotas when necessary. Never let client-supplied query parameters directly control table names, column names, or system commands.

## 8. Responses After Action Completion

After calling the application service, the Controller needs to choose a response fitting the client type and endpoint contract.

| Outcome | HTML MVC | API |
|---|---|---|
| Read succeeded | Render View | 200 OK with representation |
| Create succeeded | Redirect to detail/list page | 201 Created, usually with Location |
| Update succeeded | Redirect or render result | 200 OK or 204 No Content |
| Delete succeeded | Redirect to list | 204 No Content or per contract |
| Invalid data | Re-render form with errors | 400 Bad Request or 422 per API convention |
| Unauthenticated | Redirect to login | 401 Unauthorized |
| Forbidden | 403 page | 403 Forbidden |
| Not found | 404 page | 404 Not Found |

### 8.1. Post/Redirect/Get

For HTML forms, after a successful POST, the Controller usually redirects to a GET. This is the Post/Redirect/Get (PRG) pattern. It prevents refreshing the result page from resubmitting the POST form.

Short-lived messages can be stored in flash attributes/session for display on the next GET request. Do not use the query string to pass sensitive data or stuff the entire form state into the URL.

### 8.2. Location and status codes on resource creation

APIs that create resources typically return `201 Created` and a `Location` header pointing to the new resource. Clients can use that URL to fetch the newly created resource. If the operation only accepts an asynchronous job, `202 Accepted` may be appropriate; the response should provide a way to track status if the contract requires it.

### 8.3. Content negotiation

The `Accept` header indicates what format the client wants; `Content-Type` indicates the format of the uploaded body. An endpoint might support only JSON or multiple representations. Publish supported formats clearly. If a request sends an unsupported media type, the server can return `415 Unsupported Media Type`; if the response cannot be produced matching the requested `Accept`, it can return `406 Not Acceptable`.

## 9. Common Design Mistakes

| Symptom | Consequence | How to improve |
|---|---|---|
| One action handles multiple unrelated operations via a query flag | Hard-to-understand routes, many test branches, hard-to-control permissions | Split endpoints/actions by intent and method |
| Using GET to change state | Crawlers, prefetch, or refreshes can trigger unintended changes | Use POST/PATCH/DELETE appropriately |
| Controller binds directly to persistence entity | Clients can modify unintended fields | Use request DTOs and commands |
| Action manually reads headers, parses body, and converts every field | Duplicated logic, bypassing standard binding/validation | Use controlled model binding and DTOs |
| General route shadows specific route | URLs like `/new` get interpreted as an ID | Use route constraints or clearer route structure |
| Relying on hiding buttons in View to protect action | Clients can call the endpoint directly | Enforce authorization on the server |
| One Controller has too many actions across many resources | Unclear responsibilities and hard to maintain | Split Controllers by resource or use case group |
| Returning different errors per action for the same kind of situation | Hard for clients to handle and inconsistent UI | Standardize exception handlers and error responses |
| Allowing unlimited page size or filters | Increased load and potential resource exhaustion | Validate, cap, and rate limit |
| Routes tested only on happy paths | Duplicate endpoints, wrong methods, or binding bugs go unnoticed | Write route tests and negative tests |

An action should express one clear intent. If a method has branches like "if `mode=delete` then delete, if `mode=update` then update, otherwise create", consider splitting it into separate actions with corresponding routes and methods.

## 10. Testing Route and Action Mapping

Controller tests should not only verify returned content. They must confirm valid requests reach the right action and invalid requests are rejected according to contract.

Useful test categories:

1. **Route matching:** the right path and method invoke the expected action.
2. **Route constraints:** malformed IDs are not routed by mistake to another action.
3. **Model binding:** path, query, header, and body map to the right parameters.
4. **Validation:** invalid data does not invoke write use cases.
5. **Authorization:** unauthorized users cannot read or modify resources.
6. **Response contract:** status codes, headers, redirects, `Location`, and body match commitments.
7. **Error mapping:** not-found errors, business conflicts, and unexpected errors are mapped consistently.
8. **Content negotiation:** unsupported content types are rejected properly.

Example test cases for a create-book endpoint:

| Request | Result to verify |
|---|---|
| POST /api/books with valid JSON | `create` action is called; returns 201 and `Location` |
| POST /api/books with empty title | Returns validation error; does not call application service |
| POST /api/books with malformed JSON body | Returns request error; does not call business action |
| GET /api/books/valid-UUID | Calls `detail` action with correct ID |
| GET /api/books/non-UUID | Route constraint or binding rejects |
| DELETE /api/books/{id} without permission | Returns 403 or policy response; does not delete |
| GET /api/books/{id} nonexistent | Returns 404 |

`MockMvc` in Spring can test routes, binding, validation, and responses without starting the entire system. Integration tests can supplement this to verify security filters, serialization, and real configuration. Application service tests remain necessary separately to verify use case rules.

## 11. Checklist When Designing Action Mapping

- [ ] Each operation has a route and HTTP method expressing its exact meaning.
- [ ] Paths identify resources; queries express read criteria; body/forms contain contract data.
- [ ] Route constraints reject malformed values and reduce ambiguity risk.
- [ ] Actions have clear orchestration responsibilities and call appropriate application services.
- [ ] Request DTOs contain only fields the client is allowed to send.
- [ ] Binding and validation are checked before calling write use cases.
- [ ] Business rules remain protected in the Model or application service.
- [ ] Authentication and authorization are applied per action and per resource.
- [ ] Response status, headers, redirects, and error bodies are consistent with the contract.
- [ ] Route tests cover valid cases, wrong methods, invalid IDs, invalid data, and unauthorized access.

When routes, methods, input data, and actions are clearly defined, the Controller becomes an easy-to-read orchestration boundary: every request has a single entry point, every operation calls the right use case, and results are returned under a contract clients can predict.
