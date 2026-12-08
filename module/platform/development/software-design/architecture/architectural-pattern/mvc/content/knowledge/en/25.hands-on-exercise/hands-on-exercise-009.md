# Comparing Two Design Alternatives and Explaining Trade-Offs

In a Model–View–Controller (MVC) application, the same business logic can be presented in multiple ways. A book management application can render HTML on the server using a Controller, Model, and template View; or expose a REST API returning JSON for a separate frontend to construct the UI. Both approaches can share the same application service, domain model, and persistence. The differences lie in communication boundaries, where UI rendering occurs, how state is managed, and operational costs.

This hands-on exercise asks learners to compare two alternatives for the same problem, make a requirements-driven decision, and explain the trade-offs. The goal is not to find one universally superior architecture, but to justify the choice best suited to a specific context.

## 1. Exercise Context

A library is building an internal application for staff to manage its book catalog. The initial release must support:

- Listing books, searching by title, author, or ISBN, and pagination.
- Viewing details of a single book.
- Creating new books and editing book information.
- Displaying clear validation errors and preserving entered input.
- Allowing only staff with catalog management permissions to create or edit books.
- Recording who created a record and when it was updated.

The development team is experienced in Java and Spring. The initial release serves staff on desktop browsers. The team wants an early release with a small squad. In the future, the library may need a mobile app or integration with partner systems for catalog lookup.

Assumptions used in this exercise:

1. Business logic and book data are managed by the Spring backend.
2. Staff must log in; write operations must be authorized on the server.
3. There is no mandatory requirement to support multiple frontends in the first release.
4. Book data may grow over time, so listing requires backend search and pagination.
5. No decision has been made yet on when a mobile app will be launched.

These assumptions serve as inputs for reasoning. Changing an assumption may change the architectural conclusion.

## 2. The Two Alternatives to Compare

### Alternative A: Server-Side Rendered MVC

The Spring MVC backend receives requests, calls the application service, puts data into the Spring UI Model, and returns a logical View name. A View engine such as Thymeleaf renders HTML on the server and sends the complete page to the browser.

Typical flow:

~~~mermaid
sequenceDiagram
    actor Staff as Staff
    participant Browser as Browser
    participant C as BookController
    participant A as Application Service
    participant R as Repository
    participant V as Thymeleaf View

    Staff->>Browser: Open /books
    Browser->>C: GET /books
    C->>A: search(criteria)
    A->>R: Search books and paginate
    R-->>A: Page<BookListItem>
    A-->>C: List data
    C->>V: View name + Model
    V-->>Browser: Rendered HTML
    Browser-->>Staff: Display list
~~~

Example Controller:

~~~java
@Controller
@RequestMapping("/books")
public class BookPageController {
    private final BookQueryService queryService;

    public BookPageController(BookQueryService queryService) {
        this.queryService = queryService;
    }

    @GetMapping
    public String list(
            @RequestParam(required = false) String q,
            Pageable pageable,
            Model model
    ) {
        model.addAttribute("page", queryService.search(q, pageable));
        model.addAttribute("keyword", q);
        return "books/list";
    }
}
~~~

In this example, Model is a key/value container for the request's presentation data. It is not the Book Domain Model. The View name books/list is a logical name for the ViewResolver to locate the corresponding template.

When creating a book, the Controller receives a form DTO, re-renders the form on validation error, and redirects to the detail page on success following the POST-Redirect-GET pattern. The browser receives HTML and navigates pages via links or forms.

### Alternative B: REST API and Separate Frontend

The backend exposes HTTP endpoints with a JSON contract. A separate frontend—such as a JavaScript application—calls the API, manages UI state, and constructs HTML in the browser.

Typical flow:

~~~mermaid
sequenceDiagram
    actor Staff as Staff
    participant Browser as Browser
    participant UI as Frontend Application
    participant C as BookApiController
    participant A as Application Service
    participant R as Repository

    Staff->>Browser: Open application
    Browser->>UI: Load frontend
    UI->>C: GET /api/books
    C->>A: search(criteria)
    A->>R: Search books and paginate
    R-->>A: Page<BookListItem>
    A-->>C: List data
    C-->>UI: JSON response
    UI-->>Browser: Render UI
    Browser-->>Staff: Display list
~~~

Example REST Controller:

~~~java
@RestController
@RequestMapping("/api/books")
public class BookApiController {
    private final BookQueryService queryService;

    public BookApiController(BookQueryService queryService) {
        this.queryService = queryService;
    }

    @GetMapping
    public Page<BookListResponse> list(
            @RequestParam(required = false) String q,
            Pageable pageable
    ) {
        return queryService.search(q, pageable)
                .map(BookListResponse::from);
    }
}
~~~

Here, the DTO is serialized to JSON via HttpMessageConverter. ViewResolver does not look up a template for the response body. The frontend receives JSON and decides how to display the list, loading states, errors, and navigation.

Both alternatives can call the same BookQueryService and BookCommandService. Choosing a REST API does not require moving business rules into the frontend; the frontend is simply a presentation and interaction adapter.

## 3. Shared Functional Contract

To compare fairly, both alternatives must satisfy the same business behaviors:

| Action | Server-Side Rendered MVC | REST API + Frontend |
|---|---|---|
| List | GET /books, render HTML | GET /api/books, return JSON |
| Detail | GET /books/{id}, render HTML | GET /api/books/{id}, return JSON |
| Open create form | GET /books/new, render form | Frontend opens form screen |
| Create book | POST /books, redirect on success | POST /api/books, return JSON result |
| Open edit form | GET /books/{id}/edit, render form | Frontend fetches data then opens form |
| Update | POST /books/{id}, redirect on success | PUT /api/books/{id}, return JSON result |

The URLs are illustrative. What matters is that each alternative supports the same use cases, validation rules, authorization, and data.

## 4. Practice Tasks

Work in small groups or individually. State your assumptions before selecting an architecture; do not change requirements between alternatives to make one appear better.

### Task 1: Define Decision Criteria

Read the context and select up to five most critical criteria for the initial release. Consider:

- Time to release.
- Frontend and backend workload.
- Backend reusability for a mobile app.
- Experience for searching, filtering, and partial page updates.
- Deployment, configuration, and operational complexity.
- Session security, CSRF, CORS, and token management.
- Testability and maintainability.
- Accessibility, page load performance, and behavior when JavaScript is disabled or fails.

Do not assume all criteria carry equal weight. Explain why certain criteria matter more in this library context.

### Task 2: Diagram Both Request Flows

For each alternative, diagram the flow for two actions:

1. A staff member opens the list and searches for books by keyword.
2. A staff member submits the create-book form with a blank title.

Each diagram must clearly indicate:

- Which component receives the request.
- Which component calls the application service.
- In what form data travels across layers.
- How validation errors are returned and displayed.
- Which component produces the final HTML.

If a diagram fails to show who renders the UI or maps errors, complete it before comparing.

### Task 3: Compare Contracts and Error Handling

Write examples for creating a book in both alternatives.

For server-side rendered MVC, show:

- Form DTO and validation.
- Model attributes containing errors or entered data.
- The View re-rendered when the form is invalid.
- The redirect after saving successfully.

For REST API, show:

- Request DTO and validation.
- JSON response on success.
- Error response containing an error code and field-level errors on failure.
- How the frontend attaches errors to the form.

Answer: which errors belong to input validation, which are business rules, and which are system errors?

### Task 4: Build a Trade-Off Matrix

Fill in the matrix below. Every cell must provide context-based reasoning rather than vague labels like "good", "bad", or "fast".

| Criterion | Server-Side Rendered MVC | REST API + Separate Frontend |
|---|---|---|
| Time to build initial release |  |  |
| Number of deployable units and releases |  |  |
| UI state management |  |  |
| Search and partial updates |  |  |
| Reuse for mobile/partners |  |  |
| Validation and error display |  |  |
| Session and write-request security |  |  |
| Frontend/backend testing |  |  |
| SEO and public page sharing |  |  |
| Operations and error observability |  |  |

### Task 5: Make a Conditional Decision

Write a short architecture decision containing:

1. The chosen alternative for the initial release.
2. The three most important reasons.
3. Two trade-offs the team accepts.
4. One post-release risk to monitor.
5. Specific conditions that would trigger reconsidering the other alternative.

Avoid generic claims like "REST is more modern", "MVC is older", or "a separate frontend always scales better". Every statement must tie back to requirements, team skills, deployment approach, or product roadmap.

## 5. Reference Create-Book Contracts for Comparison

### 5.1. HTML Form in Server-Side Rendered MVC

The form submits data via application/x-www-form-urlencoded or multipart when files are present. The Controller binds to a form DTO:

~~~java
public record CreateBookForm(
        @NotBlank @Size(max = 200) String title,
        @NotBlank @Size(max = 300) String author,
        @Size(max = 17) String isbn
) {}

@PostMapping("/books")
public String create(
        @Valid @ModelAttribute("form") CreateBookForm form,
        BindingResult errors,
        Model model,
        RedirectAttributes redirect
) {
    if (errors.hasErrors()) {
        return "books/create";
    }

    UUID id = createBookService.execute(
            new CreateBookCommand(
                    form.title(),
                    form.author(),
                    form.isbn()
            )
    );
    redirect.addFlashAttribute("notice", "Book created.");
    return "redirect:/books/" + id;
}
~~~

BindingResult immediately follows the validated parameter. When errors occur, the Controller returns the View along with the form and errors. On success, redirecting makes the browser issue a fresh GET and avoids resubmitting POST on refresh.

### 5.2. JSON in a REST API

The API accepts JSON and returns clear status codes and representations:

~~~java
public record CreateBookRequest(
        @NotBlank @Size(max = 200) String title,
        @NotBlank @Size(max = 300) String author,
        @Size(max = 17) String isbn
) {}

public record CreateBookResponse(UUID id) {}

@PostMapping
public ResponseEntity<CreateBookResponse> create(
        @Valid @RequestBody CreateBookRequest request
) {
    UUID id = createBookService.execute(
            new CreateBookCommand(
                    request.title(),
                    request.author(),
                    request.isbn()
            )
    );
    URI location = URI.create("/api/books/" + id);
    return ResponseEntity.created(location)
            .body(new CreateBookResponse(id));
}
~~~

The frontend must translate validation errors from the response into per-field notices. The API should define a stable error contract, such as Problem Details with an error code, general message, and list of field errors. Never send stack traces or SQL details to clients.

These two examples illustrate only the HTTP boundary. Both must share the same business rules in the application/domain layer; never treat browser validation as a data protection layer.

## 6. Trade-Offs to Analyze

### 6.1. Time to Release and System Complexity

Server-side rendered MVC typically lets a small Java team build Controllers, services, repositories, and templates within one application. The team does not have to build and ship a separate frontend upfront.

REST API + separate frontend introduces an API contract, client application, build configuration, authentication integration, and separate release workflow. Initial cost is higher, though it can pay off when the frontend needs independent development or multiple real clients exist.

Do not just count repositories or projects. Factor in pipelines, environment configuration, logging, error tracking, API versioning, and coordination between frontend and backend teams.

### 6.2. UI Experience and Client State

Server-side rendered MVC fits page navigation, data-entry forms, and traditional CRUD operations well. The server prepares the Model and the View renders HTML. JavaScript can be added selectively for necessary interactions without turning the entire UI into an SPA.

A separate frontend shines when the UI involves rich interactive state, partial updates, continuous interactions, or components shared across many screens. In return, the frontend must manage loading states, empty states, network failures, caching, data synchronization, and client-side routing.

### 6.3. Reuse Across Multiple Clients

A REST API establishes a data contract usable by web, mobile, or partners. However, an API is only valuable when a second client or clear integration need exists. Building a generic API prematurely can lock you into versioning and backward compatibility before the product needs them.

Server-side rendered MVC can still add an API later. If application services and the domain do not depend on Views, the team can add a REST Controller as a new adapter without rewriting use cases.

### 6.4. Security

Neither approach is automatically more secure. Both must authenticate, authorize on the server, validate input, and escape/protect output.

- With session-cookie authentication, POST forms require CSRF protection. Cookies should carry appropriate attributes such as HttpOnly, Secure, and SameSite per the deployment model.
- A REST API using cookies still needs CSRF consideration. Using bearer tokens shifts the CSRF model but introduces requirements for secure token storage, expiration, revocation, and transmission.
- A cross-origin frontend may require CORS configuration. CORS never replaces authentication or authorization.
- Hiding an edit button in the UI does not protect the endpoint; the backend must check permissions for every operation.

Comparisons must cite the specific authentication model rather than attributing security properties to an architecture's name.

### 6.5. Testing and Diagnostics

With server-side rendered MVC, MockMvc can verify routes, models, View names, validation, and redirects; template rendering tests can be added where needed.

With a REST API, MockMvc or WebTestClient can verify statuses, headers, JSON schemas, and error contracts. The frontend needs component, state, routing, and API integration tests. When failures happen, the team must trace requests from browser through frontend to backend.

### 6.6. Performance and Accessibility

Server-rendered HTML can display initial content quickly and reduce the amount of JavaScript downloaded. However, each page navigation typically requires a round trip for new HTML.

A separate frontend can perform partial updates and leverage client-side caching. Yet initial load may require downloading bundles, bootstrapping the app, and then calling APIs. Actual performance depends on payload size, caching, network, queries, and implementation.

Both alternatives can achieve strong accessibility. Server-side rendering does not automatically guarantee accessible HTML; a separate frontend is not inherently inaccessible either. Semantic HTML, labels, focus management, keyboard navigation, and error announcements must all be verified.

## 7. Weighted Evaluation Matrix

To make the decision auditable, assign weights to criteria. Total weights must equal 100. Score each alternative from 1 to 5:

- 1: poorly satisfies in this context.
- 2: requires significant workarounds or carries substantial risk.
- 3: satisfies at reasonable cost.
- 4: fits well.
- 5: strongly fits stated requirements.

Table template:

| Criterion | Weight | SSR MVC (1–5) | REST + Frontend (1–5) | Rationale / Weighting |
|---|---:|---:|---:|---|
| Early release |  |  |  |  |
| Current team skills |  |  |  |  |
| UI interactivity |  |  |  |  |
| Multiple future clients |  |  |  |  |
| Operations |  |  |  |  |
| Security per login model |  |  |  |  |
| **Total** | **100** |  |  |  |

The weighted total is calculated as the sum of each criterion's weight multiplied by its score. If weights are entered as percentages, the two alternatives can be compared directly. Scores only aid discussion; they do not replace qualitative reasoning or mandatory constraints.

Do not assign a heavy weight to "future mobile app" merely because it is a possibility. Distinguish committed requirements, probability, timeline, and the cost of change if the need actually materializes.

## 8. Architecture Decision Template

After completing the matrix, write a short decision document using this template:

~~~text
Decision:
Choose [Alternative A or B] for the initial release.

Context:
State requirements, users, team skills, timeline, and client plans.

Reasons:
1. ...
2. ...
3. ...

Accepted Trade-Offs:
1. ...
2. ...

Risks and Monitoring:
...

Triggers to Revisit:
...

Implementation Consequences:
...
~~~

A good decision states both benefits and costs. If choosing SSR MVC, state clearly that a mobile API is not built yet and an adapter will be added when needed. If choosing REST + frontend, explain why the benefits of an independent frontend outweigh the extra build, release, authentication, and testing overhead.

## 9. Suggested Conclusion for the Problem Context

Given the current assumptions, server-side rendered MVC is a sensible choice for the initial release: the app is primarily internal CRUD in a browser, the team has Java/Spring skills, early release is needed, and there is no mobile commitment yet. Spring MVC with Thymeleaf handles lists, details, and forms well; application services keep use cases independent so a REST API can be added later.

The accepted trade-offs are a predominantly page-based request/response navigation model and backend HTML rendering. If the UI later demands dense interactivity, continuous partial screen updates, or mobile/partner clients become committed requirements, the team can add a REST adapter. At that point, separated domain and application layers limit the scope of changes.

REST API + separate frontend would make more sense if multi-client requirements were already confirmed, the team had matching frontend capacity, the UI required rich interactivity, or frontend and backend needed independent release cycles. Do not pick this option solely on a vague prediction that a mobile app might be needed someday.

This is a conditional conclusion drawn from the exercise assumptions, not a universal rule for all MVC applications.

## 10. Grading Rubric

Instructors may use a 100-point scale:

| Category | Points | Required Evidence |
|---|---:|---|
| Accurate understanding of both flows | 20 | Diagrams accurately reflect Controller, service, View/API, and client responsibilities |
| Requirements-based comparison | 25 | Matrix includes reasoning tied to context |
| Contract and error analysis | 15 | Form/JSON examples, validation, and error mapping |
| Security and operations | 15 | Analysis of session/CSRF or token/CORS, deployment, and testing |
| Decision and trade-offs | 20 | Reasons, accepted costs, risks, and triggers to revisit |
| Clarity of presentation | 5 | Consistent terminology, readable diagrams, explicit assumptions |

A submission that only lists generic pros and cons without tying them to library requirements falls short of true analysis. A strong submission identifies which criteria drive the decision, which are secondary, and what would cause the decision to change.

## 11. Self-Check Questions

1. In SSR MVC, is the Model passed to the View the Domain Model? Explain the difference.
2. When a method in @RestController returns a DTO, which component writes JSON to the response?
3. Why doesn't having a REST API automatically give good mobile support without a stable API contract?
4. With session cookies, why must POST forms consider CSRF regardless of whether the backend uses MVC or REST?
5. When form validation fails, through what steps do SSR MVC and REST API + frontend deliver errors to the user?
6. If the team chooses SSR MVC first, which boundaries must be preserved to add a REST adapter later?
7. When does the cost of a separate frontend become worthwhile?
8. Why can't a weighted total score replace the team's decision and explanation?

## 12. Completion Checklist

- [ ] Stated assumptions and requirements for the initial release clearly.
- [ ] Described both alternatives with the same use cases and business rules.
- [ ] Diagrammed the list flow and form-error flow for both alternatives.
- [ ] Distinguished Spring UI Model, Domain Model, and JSON response DTO.
- [ ] Described validation, error contracts, and error display.
- [ ] Compared security under a concrete authentication model.
- [ ] Evaluated deployment, testing, operations, and extensibility.
- [ ] Selected criteria and weights with clear justification.
- [ ] Stated the decision, trade-offs, risks, and triggers to revisit.
- [ ] Avoided absolute claims like "SPA is always better" or "SSR is always simpler".

## Conclusion

Comparing two design alternatives is only meaningful when both solve the same problem and are evaluated against the same criteria. Server-side rendered MVC centralizes HTML rendering on the server and often suits internal CRUD applications needing early delivery. A REST API paired with a separate frontend establishes a clear client/server boundary and supports multiple clients, while adding costs for API contracts, frontend engineering, authentication, testing, and operations. In both alternatives, the Controller remains an adapter; the application service and domain model keep business rules independent of presentation. A sound decision explains why the benefits fit the context, which costs are accepted, and what conditions will trigger a re-evaluation.
