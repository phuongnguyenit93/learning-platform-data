# Server-Side Rendering, SPAs, and the UI–API Boundary

An MVC application can present its interface using HTML generated on the server, a JavaScript application running in the browser, or a combination of both. Whichever approach is chosen, the architecture must still clearly distinguish where business logic executes, where UI state resides, and the data exchange contract between the UI and the server.

With Server-Side Rendering (SSR), the browser sends a request, the Controller invokes a use case, and a View engine generates HTML to return. With a Single-Page Application (SPA), the server typically delivers initial HTML/JavaScript; the browser loads data via APIs and updates the UI without reloading the entire document on every navigation. Hybrid apps may render initial HTML on the server and hydrate with JavaScript, or use SSR for some pages and an SPA for highly interactive areas.

No single option fits every product. SSR is typically straightforward for forms and content pages, leveraging HTTP and HTML's built-in accessibility. SPAs are valuable when the UI has continuous interaction, rich local state, or needs a desktop-like experience. Both require clear APIs/contracts when the UI and business logic are separated into independent components.

## Three Common UI Organization Approaches

### Server-Side Rendering (Traditional SSR)

In traditional SSR, the Controller handles requests and puts presentation data into a View Model. A template engine such as Thymeleaf, FreeMarker, or JSP generates HTML on the server. The browser receives a populated document and can then submit forms or follow links for subsequent requests.

```mermaid
flowchart TD
    A[Browser] -->|GET /tasks| B[Spring Security / Web Filters]
    B --> C[DispatcherServlet]
    C --> D[TaskController]
    D --> E[Application Service]
    E --> F[Domain Model / Repository]
    F --> G[(Database)]
    E --> D
    D --> H[View Model]
    H --> I[Template Engine]
    I -->|HTML document| A
```

In this model, the View is rendered per request. A task creation action can use POST, save data, and redirect back to the list page following the Post/Redirect/Get (PRG) pattern. The browser does not need to call APIs itself to reconstruct the whole screen.

### Single-Page Application (SPA)

An SPA typically loads an HTML shell along with JavaScript/CSS bundles. A browser-side router handles internal navigation; components call APIs to fetch data or send commands. The server still authenticates, authorizes, executes use cases, and accesses data. Component rendering happens in the browser.

```mermaid
flowchart TD
    A[Browser] --> B[HTML shell + JavaScript app]
    B --> C[Client Router]
    C --> D[Page / UI Components]
    D -->|HTTP JSON request| E[API Controller]
    E --> F[Application Service]
    F --> G[Domain Model / Repository]
    G --> H[(Database)]
    F --> E
    E -->|JSON response| D
    D --> I[Update DOM]
```

An SPA does not mean business logic runs in the browser. The client may validate inputs for fast feedback, yet every rule concerning security or data integrity must be re-verified on the server. Never trust roles, prices, owner IDs, or statuses sent by JavaScript.

### Hybrid Model

Hybrid applications combine techniques by page or lifecycle phase. For example:

- Landing pages and documentation use SSR so content appears immediately and is easily indexed;
- Admin pages with rich filters, drag-and-drop, and continuous updates use an SPA;
- Detail pages render initial HTML on the server, then hydrate components to add interactivity;
- A Spring MVC application renders HTML for browsers while simultaneously serving a REST API for mobile clients.

Hybrid setups can improve experience but increase the number of data paths and state-management modes. You must clearly define which pages are server-rendered, which are client-rendered, which APIs are used, and who owns each piece of state.

## Comparing SSR and SPA

| Criterion | Traditional SSR | SPA |
|---|---|---|
| Initial HTML | Server returns populated HTML | Usually starts from an HTML shell; JavaScript builds content unless SSR/hydration is used |
| Navigation | Usually loads a new document or redirects | Client router updates the view without reloading the whole document |
| Form handling | HTML forms, binding, and validation on server | Components manage forms and send API requests |
| UI state | Mostly reconstructed from URL, request, and session | Adds state inside browser components/stores |
| Data contract | Can pass View Models directly to templates | Typically uses explicit DTO/JSON APIs |
| SEO and public content | Advantageous because HTML already contains content | Requires SSR/prerendering or a suitable crawler strategy |
| Complex interactivity | May require extra JavaScript and step-by-step requests | Well-suited to continuous interaction and local updates |
| Distribution | Can be deployed together with the web application | Static assets can be deployed separately from the API |
| Security | Server controls sessions and rendering; still needs CSRF/XSS protection | Same server-side authorization needs; must decide credential storage and CORS/CSRF |
| Testing | Controllers, templates, and browser flows | APIs, components, routers, and browser flows |

SSR is not automatically faster than an SPA in every case; nor does an SPA automatically provide a better experience. Performance depends on HTML/JavaScript size, payload volume, network, caching, queries, rendering, and client devices. Measure critical flows on devices and networks representative of real users.

## The UI–API Boundary

When the UI and server communicate over HTTP, a stable data contract is essential. This contract specifies:

- Endpoints, HTTP methods, and use case purpose;
- Request DTOs, data types, required fields, and validation rules;
- Response DTOs, error codes, and error structures;
- Pagination, filtering, sorting, and size limits;
- Authentication, authorization, and how user context is passed;
- Retry handling, idempotency, and concurrent updates;
- Compatibility rules when the API evolves.

Never let the UI depend directly on JPA entities or database table structures. Entities may contain lazy relationships, internal fields, or persistence state unsuitable for exposure. APIs should return DTOs designed for client needs.

### DTOs Are Contracts, Not Entity Copies

Example create-task request:

```java
public record CreateTaskRequest(
        @NotBlank @Size(max = 120) String title,
        LocalDate dueDate) {
}
```

Response for the UI:

```java
public record TaskResponse(
        long id,
        String title,
        String status,
        LocalDate dueDate,
        String assigneeName) {
}
```

`CreateTaskRequest` includes only the data the client is permitted to supply. `TaskResponse` exposes only the data needed for display. Do not add `ownerId`, `createdBy`, `role`, `price`, or sensitive states to requests when the server must determine those values. When returning data, never serialize ORM entities directly just to save a mapping layer.

### API Controller Calling Use Cases

```java
@RestController
@RequestMapping("/api/tasks")
public class TaskApiController {
    private final CreateTaskUseCase createTask;
    private final GetTaskDetailsQuery getTaskDetails;

    public TaskApiController(
            CreateTaskUseCase createTask,
            GetTaskDetailsQuery getTaskDetails) {
        this.createTask = createTask;
        this.getTaskDetails = getTaskDetails;
    }

    @PostMapping
    public ResponseEntity<TaskResponse> create(
            @Valid @RequestBody CreateTaskRequest request,
            @AuthenticationPrincipal AppPrincipal principal) {

        TaskId id = createTask.handle(new CreateTaskCommand(
                request.title(), request.dueDate(), principal.userId()));

        TaskDetails details = getTaskDetails.handle(id, principal.userId());
        return ResponseEntity.created(URI.create("/api/tasks/" + id.value()))
                .body(toResponse(details));
    }
}
```

This is a structural example; commands, queries, principal, and mappers must be defined in the application. The Controller gets the actor from the authenticated principal, never from the request body. The application service still checks permissions and resource rules. In real use cases, needed data can be returned directly from the command handler to avoid re-reading; separating the query here simply illustrates the boundary.

## SSR with Spring MVC and Templates

In traditional SSR, Controllers can return template names and place data into Spring MVC's `Model`:

```java
@Controller
@RequestMapping("/tasks")
public class TaskPageController {
    private final ListTasksQuery listTasks;

    public TaskPageController(ListTasksQuery listTasks) {
        this.listTasks = listTasks;
    }

    @GetMapping
    public String list(
            @AuthenticationPrincipal AppPrincipal principal,
            Model model) {

        model.addAttribute(
                "tasks", listTasks.handle(principal.userId()));
        return "tasks/list";
    }
}
```

In templates, data is rendered using the template engine's default escaping. Never use raw HTML output syntax for user-supplied content unless contextually sanitized. View Models should contain prepared presentation data; templates should never invoke repositories or decide business rules.

### Form POST and Post/Redirect/Get

```java
@PostMapping
public String create(
        @Valid @ModelAttribute("form") CreateTaskForm form,
        BindingResult errors,
        @AuthenticationPrincipal AppPrincipal principal,
        RedirectAttributes redirectAttributes) {

    if (errors.hasErrors()) {
        return "tasks/new";
    }

    TaskId id = createTask.handle(new CreateTaskCommand(
            form.getTitle(), form.getDueDate(), principal.userId()));
    redirectAttributes.addFlashAttribute("message", "Task created");
    return "redirect:/tasks/" + id.value();
}
```

PRG prevents refreshing the result page from resubmitting POST requests in many form flows. When validation fails, the Controller returns the template along with form data and field errors. On success, it redirects to a GET URL. For forms using session cookies, CSRF tokens are required per Spring Security configuration.

### Progressive Enhancement

SSR can work even before JavaScript loads or when JavaScript is disabled, provided core actions use standard links and HTML forms. JavaScript then layers on instant search, previews, or partial page updates. This approach is called Progressive Enhancement.

Progressive Enhancement is helpful for content pages, critical forms, and experiences needing broad device support. However, not every complex UI needs full functionality without JavaScript; define core functionality and required fallbacks clearly.

## SPAs Calling APIs and Updating the UI

In an SPA, components display UI state and call APIs through a client/service layer. Do not let every component assemble URLs, handle tokens, and interpret error shapes inconsistently. A shared API client layer can standardize base URLs, headers, timeouts, serialization, correlation IDs, and protocol error mapping.

JavaScript `fetch` example:

```javascript
async function createTask(request, csrfToken) {
  const response = await fetch("/api/tasks", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "Accept": "application/json",
      "X-CSRF-TOKEN": csrfToken
    },
    body: JSON.stringify(request)
  });

  if (!response.ok) {
    const problem = await response.json().catch(() => null);
    throw new ApiError(response.status, problem);
  }

  return response.status === 204 ? null : response.json();
}
```

This example assumes the SPA uses cookies/sessions with a server-provided CSRF token. The CSRF header name must match the application's security configuration. If bearer tokens are used, obtaining, storing, and sending tokens works differently; do not copy this snippet blindly without matching your actual authentication model. `fetch` does not reject on 4xx/5xx responses, so the client must check `response.ok`.

### UI States to Represent

A component calling an API typically needs to manage these states:

- **Idle:** no request sent yet;
- **Loading:** request in flight;
- **Success:** data received;
- **Empty:** request succeeded with no items;
- **Validation error:** form data invalid;
- **Business rejection:** action rejected by rules;
- **Unauthorized/forbidden:** login required or lacking permissions;
- **Technical error:** server or dependency failed to process;
- **Retrying/offline:** retry mechanism active or network disrupted.

Avoid showing the same generic "Something went wrong" message for all cases. Validation errors should pinpoint fields; business rejections should explain why the action is disallowed; technical errors should offer retry guidance where appropriate without exposing internal details.

## Separating UI State, Server State, and URL State

A common source of bugs is storing the same data in multiple places without establishing which is the source of truth.

| State Type | Examples | Appropriate Location |
|---|---|---|
| Durable domain state | Task status, order, balance | Server-side Database/Domain Model |
| Client-cached server state | Task list, profile details | Query cache or data store with stale/refetch policy |
| Transient UI state | Open modal, active tab, unsaved input | Component or UI store |
| Navigation/shareable state | Current page, filters, sort, page size | URL path/query parameters |
| Auth context | Session or principal | Server-side security mechanism; client holds credentials per policy |

Never store a copy of domain state and treat it as the final truth. The client may display stale state because another user updated it; the server must re-verify on receiving commands. For concurrently updated data, APIs can use versions, ETag/`If-Match`, or optimistic locking to detect conflicts.

### Putting Filters and Pagination in the URL

Example URL:

```text
/tasks?status=IN_PROGRESS&sort=dueDate&page=2&size=20
```

Keeping filters and pages in the URL lets users bookmark, share, and use Back/Forward buttons. The API can accept matching query parameters, cap maximum `size`, and allow only allowlisted sort fields. Never concatenate SQL column names directly from a `sort` parameter.

### Caching Server Data on the Client

An SPA can use a query cache to reduce redundant requests, provided it defines:

- How long data is considered fresh;
- When to invalidate after mutations;
- When to refetch on window focus or reconnect;
- How cached data is isolated by user/tenant;
- How cached data is cleared on logout or account switch;
- How optimistic updates are handled if the server rejects.

Never store sensitive data in persistent browser storage purely for caching convenience. Browser caches are not security boundaries; users can inspect any data the application downloads.

## Protecting the UI–API Boundary

### Client Validation Does Not Replace Server Validation

Client validation improves UX through immediate feedback. Because requests can be crafted with other tools or modified directly, the server must re-check:

- Data types, lengths, and formats;
- Values belonging to allowlists;
- Access permissions on resources;
- Tenant/owner derived from trusted context;
- Business invariants and state transitions;
- Sizes, quantities, and rate limits.

For example, an SPA might disable the "Complete" button when a task is `CANCELLED`, yet the API must still check status in the Model. Hiding or disabling controls is UI behavior, not authorization.

### Authentication and Authorization

With traditional SSR, session cookies are common. Browsers automatically attach cookies within domain/path scope, so state-changing requests require CSRF protection. With SPAs, session cookies or OAuth2/OIDC bearer tokens may be used depending on architecture. Bearer tokens must be protected from XSS and should not be stored casually in `localStorage`; `HttpOnly` cookies reduce JavaScript's ability to read credentials but require proper CSRF design.

Every API must verify identity and permissions server-side. Never trust client-supplied `role`, `userId`, `ownerId`, `tenantId`, or `isAdmin`. When clients select a tenant, the server must check the user's membership and permissions for that tenant.

### CORS and CSRF Solve Different Problems

CORS controls whether browsers let JavaScript on one origin read responses from another origin. CORS does not authenticate users and does not replace authorization. CSRF protects requests that browsers send automatically with ambient credentials such as cookies. If the SPA and API share the same origin, CORS configuration may not be needed; if cross-origin, allow only explicit origins, methods, and headers, and avoid wildcards with credentials.

Do not disable CSRF just because an API returns JSON. If browsers send cookies/sessions, requests can still suffer CSRF. If using bearer tokens in the Authorization header without automatic cookies for the API, the CSRF strategy differs; base it on how credentials are actually transmitted.

### XSS and Untrusted Content

SSR templates must escape output appropriately for HTML, attribute, URL, or JavaScript contexts. SPAs must likewise avoid inserting untrusted strings via raw-HTML APIs. When rich text is required, use a proven sanitizer and allowlist elements/attributes. Content Security Policy is an additional defense-in-depth layer, not a replacement for escaping and sanitization.

## Designing an API Error Contract

APIs should return stable error structures so both SSR Controllers and SPAs can interpret them consistently. You can use `ProblemDetail` per RFC 9457 or an equivalent schema.

Example:

```json
{
  "type": "about:blank",
  "title": "Action cannot be performed",
  "status": 409,
  "detail": "The task has been cancelled and cannot be completed.",
  "code": "TASK_STATE_INVALID",
  "category": "business",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Never return stack traces, SQL queries, internal class names, or secrets. `code` should be a stable identifier for client message mapping; `detail` is curated public text. For validation errors, field-level lists can be included without echoing raw sensitive input.

Example validation error payload:

```json
{
  "type": "about:blank",
  "title": "Invalid input",
  "status": 400,
  "code": "VALIDATION_FAILED",
  "errors": [
    { "field": "title", "code": "NotBlank", "message": "Title is required." }
  ]
}
```

Clients should branch on status and `code`, not by parsing `detail` strings. Display prose can be localized or updated without breaking client code.

## Pagination, Filtering, and Response Sizes

List APIs should enforce clear bounds:

- Page/offset and size, or cursor;
- Maximum page size;
- Allowed sort fields;
- Supported filters and combination rules;
- Next-page metadata or total count if needed.

Example response:

```json
{
  "items": [
    { "id": 42, "title": "Write documentation", "status": "IN_PROGRESS" }
  ],
  "page": 0,
  "size": 20,
  "hasNext": true
}
```

Returning total record counts is not mandatory when counting is expensive or unnecessary for the UI. For rapidly changing datasets, cursor pagination can be more stable than offset pagination. Clients should not download the entire dataset and paginate in memory when datasets can grow large.

## Versioning and API Compatibility

UIs and APIs can be deployed at different times. If the server changes schemas before new clients roll out, older clients may still hit the API. Prefer backward-compatible changes:

- Add optional fields instead of changing existing field meanings;
- Do not change data types or remove fields clients rely on without a transition plan;
- Adding enum values can break older clients; clients should include an unknown/fallback branch;
- Do not silently change status/error codes;
- Announce deprecation timelines and sunset schedules;
- Use versioned paths/headers when breaking changes are unavoidable.

Not every API needs a new version for minor tweaks. Versioning is a tool for managing breaking changes; clear contracts and compatibility testing often matter more than constantly bumping version numbers.

## Backend for Frontend (BFF)

When a product has diverse clients—such as a web SPA, mobile app, and admin UI—a single general-purpose API may over-fetch data or force clients into multiple round trips. A Backend for Frontend (BFF) is an API layer tailored to the needs of a specific UI type.

```mermaid
flowchart TD
    A[Web SPA] --> B[Web BFF]
    C[Mobile App] --> D[Mobile BFF]
    E[Admin UI] --> F[Admin BFF]
    B --> G[Application Services]
    D --> G
    F --> G
    G --> H[Domain Model / Repositories]
    H --> I[(Database)]
```

A BFF can aggregate data across multiple use cases, adapt responses for a client, manage sessions, or hide internal topology. It should not duplicate business rules or bypass application services. Core rules remain in the Model/application layer and must be shared across adapters.

A BFF helps when client data needs or auth models diverge sharply. With a single client and simple API, adding a BFF increases deployment complexity, latency, and failure points without matching benefit.

## Performance and Asset Delivery

### SSR

SSR processes templates on the server per request, so watch:

- Query times and data volume loaded into View Models;
- Avoiding N+1 queries when templates touch lazy relationships;
- Caching templates and public data where appropriate;
- Never caching private pages under keys shared across users;
- Bounding HTML size and component count;
- Using CDNs for static assets with versioned/hashed cache headers.

### SPA

SPAs reduce navigation overhead after initial load, yet initial bundles can be large. Consider:

- Route-based code splitting;
- Lazy loading components not needed immediately;
- Caching static assets with content hashes;
- Compressing and optimizing images/fonts;
- Avoiding redundant fetches for data already in query cache;
- Cancelling stale requests when users change filters rapidly;
- Avoiding unnecessary component re-renders;
- Measuring Core Web Vitals and interaction latency on real devices.

### Caching and Personal Data

Public HTML or JSON can be cached on CDNs when headers and policies allow. Responses depending on sessions, cookies, authorization, or personal data need private caching or no caching. `Vary`, `Cache-Control`, and cache keys must reflect every factor that alters the response.

Never use a shared cache for user-specific responses unless the cache key distinguishes identity. On logout or tenant switch, clear or invalidate relevant client caches.

## SEO, Accessibility, and Page Load Experience

SSR is typically favorable for public content because initial HTML contains content, titles, and metadata. SPAs may need prerendering/SSR or other solutions for crawlers to index key pages. For SEO-sensitive pages, verify actual crawler output as well as canonical tags, titles, descriptions, and structured data.

Whether SSR or SPA, UIs should use semantic HTML, labeled inputs, proper heading hierarchy, keyboard navigation, focus management, and error notices readable by assistive technology. SPAs must manage focus across route transitions, announce loading/error updates via appropriate live regions, and preserve working Back/Forward behavior.

SSR can render initial content early yet still feel slow if server rendering or database queries lag. SPAs can navigate quickly after first load yet leave a blank screen if bundles are huge or JavaScript fails. Measure real user experience instead of inferring it from architecture diagrams.

## Deployment and Routing

### Same Origin

A simple deployment serves frontend and API under the same origin:

```text
https://app.example.com/          -> HTML / SPA assets
https://app.example.com/api/...   -> API Controller
```

Same-origin simplifies cookies and avoids CORS configuration for same-origin browser calls. A reverse proxy can route `/api` to the backend application and remaining paths to static hosting. Configure SPA fallback carefully so client routes like `/tasks/42` return the HTML shell while `/api/tasks/42` reaches the API and API errors are not rewritten into HTML.

### Cross Origin

Frontend and API can also be deployed separately:

```text
https://ui.example.com       -> SPA
https://api.example.com      -> API
```

In this setup, configure CORS accurately when browsers call the API directly. If using cross-site cookies, account for `SameSite=None; Secure`, CSRF, and browser policies; if using bearer tokens, protect tokens and verify CORS/authorization separately. Never enable `Access-Control-Allow-Origin: *` alongside credentials.

SPA static assets can deploy via CDN while the API ships independently. This enables independent scaling, but requires managing versioning, cache invalidation, base URLs, CSP, build-time config, and client/server compatibility.

## Testing by UI Model

Do not rely on one test type to replace all others:

| Test Level | SSR | SPA / Hybrid |
|---|---|---|
| Unit tests | Application services, mappers, View Model assemblers | Component logic, state reducers, API clients |
| Controller/API tests | Routes, binding, validation, View names, redirects, statuses | API contracts, auth, DTOs, error responses |
| Template/component tests | Template rendering, escaping, conditional display | Component rendering, loading/error/empty states |
| Contract tests | Form/request-response contracts if APIs exist | Schema and API compatibility between frontend/backend |
| Browser E2E | Form submits, PRG, validation, navigation | Router, API interaction, sessions, state updates |
| Accessibility tests | Semantic HTML, keyboard, and labels | Focus, live regions, keyboard, route transitions |

### Testing SSR

With Spring `MockMvc`, verify GET returns the expected View and model attributes; invalid POST returns the form; successful POST redirects to the expected URL; CSRF is enforced with session configuration. Template tests should verify critical content renders and untrusted data is escaped.

### Testing API Contracts

Verify request DTOs, response DTOs, status codes, error codes, pagination, and validation rules. Contract tests can use OpenAPI schemas or contract-testing tools to keep frontend and backend from drifting silently. Pay special attention to new enum values, nullable fields, and date/time/timezone formats.

### Testing SPAs

Component tests should cover loading, success, empty, validation error, business rejection, unauthorized, and technical error states. API client tests should verify headers, credentials, CSRF/token handling, error parsing, and timeouts. Browser E2E tests verify routes, refreshes, Back/Forward, logout, data updates, and that direct requests cannot bypass authorization.

### Testing Hybrid

For SSR + hydration, verify server HTML and post-hydration DOM match in data and semantics. Avoid mismatches caused by timestamps, randomness, locales, or data changing between server render and client hydration. If JavaScript fails to load, verify which core features remain functional.

## Warning Signs of a Blurry UI–API Boundary

- Controllers return ORM entities directly and the frontend depends on persistence field names.
- Clients send `ownerId`, `role`, `price`, or status without server verification.
- The same business rule is implemented separately in the SPA and SSR Controllers.
- Components build URLs and handle authentication inconsistently.
- APIs return exception messages or stack traces to clients.
- API field or enum changes break older clients with no deprecation/versioning.
- The SPA stores a copy of domain state and treats it as the source of truth.
- SSR templates invoke repositories or lazy relations during rendering.
- CORS is overly permissive or CSRF is disabled without matching the credential model.
- Client caches retain user data after logout or tenant switches.
- SPA routes are misrouted by reverse proxies into the API or vice versa.

When these signs appear, clarify data contracts, establish the source of truth for state, move rules back into the Model/application layer, and keep UI adapters limited to communication and presentation.

## Process for Choosing SSR, SPA, or Hybrid

When starting a new feature or product, answer in order:

1. **Experience type:** read-heavy content, CRUD forms, dashboards, or continuous interactive UI?
2. **Initial load requirements:** how critical are immediate content visibility, SEO, or low-end device support?
3. **Interaction complexity:** do you need rich local state, real-time updates, or drag-and-drop?
4. **Client channels:** browser only, or mobile/desktop clients sharing the same use cases?
5. **Data contract:** can you define stable request/response DTOs and coded errors?
6. **Authentication:** session cookies or bearer tokens; how are CSRF/CORS handled?
7. **State:** which state belongs on the server, URL, query cache, and components?
8. **Operations:** are frontend and API deployed together or separately; how are caching, CDN, and fallback routes configured?
9. **Testing:** are there contract, browser flow, accessibility, and security tests?
10. **Measurement:** how will you track request/API latency, bundle size, Core Web Vitals, and client errors?

An application can begin with SSR for forms and content pages, then add JavaScript for targeted interactions. Switch to an SPA only when experience or client-organization benefits are clear. Conversely, SPAs can adopt SSR/prerendering for public routes. Choose based on the characteristics of each flow rather than forcing one technology across the whole system.

## Self-Assessment Questions

1. How do traditional SSR and SPAs differ in where HTML is generated and how navigation works?
2. Why does an SPA not mean business logic or authorization moves to the browser?
3. Which models can hybrid rendering combine?
4. Why should APIs return DTOs instead of JPA entities?
5. Which data should come from the principal instead of the request body?
6. Which state belongs in the URL, components, query cache, or database?
7. Why does client validation not replace server validation?
8. What distinct problems do CORS and CSRF solve?
9. When is a BFF useful, and when does it only add complexity?
10. What should be tested to keep frontend and backend compatible as APIs evolve?

SSR, SPA, and Hybrid are ways of organizing the UI portion of an MVC application. Whether HTML is generated on the server or components render in the browser, business logic and authoritative data remain on the server. The UI–API boundary needs clear DTOs, error codes, auth rules, pagination, and compatibility policies. When state lives in the right place, clients do not decide security rules, and adapters share application services, the application can change presentation without coupling business logic to any single UI technology.
