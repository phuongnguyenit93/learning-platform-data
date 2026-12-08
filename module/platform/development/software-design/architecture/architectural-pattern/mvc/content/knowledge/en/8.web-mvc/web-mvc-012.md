# HTTP Statelessness and Its Impact on MVC

HTTP is designed around a protocol-level stateless request–response model: every request must carry enough information for the server to understand and process the current call. The server does not need to rely on an open connection or an earlier request to interpret the next request. This property keeps the protocol simple, scalable, and well-suited to distributed systems.

However, web applications often need to remember whether a user is logged in, what is in a shopping cart, which step a multi-step form is on, or whether an earlier operation completed. That information is **application state**. Applications can store it in sessions, databases, caches, or send parts of it via cookies or tokens. Therefore, HTTP statelessness does not mean an MVC application cannot hold state.

In web MVC, each request typically triggers an independent Controller execution. The Controller must read required data from the request and explicitly managed state sources, invoke the Model or application services, and produce a response. Good design separates data that exists only for a single request from state that must persist across multiple requests.

## 1. What Does HTTP Statelessness Mean?

An HTTP request contains the information needed for the server to process the call, such as:

- HTTP method such as `GET`, `POST`, `PUT`, `PATCH`, or `DELETE`.
- Path and query parameters identifying the resource or query conditions.
- Headers describing data formats, authentication, caching, and other options.
- Body carrying submitted payload, if the method and endpoint contract use a body.
- Cookies or authentication credentials if the application needs to associate the request with a user or session.

The server receives the request, processes it, and returns a response. When the next request arrives, the protocol does not automatically carry over the execution context of the previous request. If the application needs to know that two requests belong to the same user or session, it must employ its own identification and state storage mechanism.

~~~mermaid
sequenceDiagram
    participant Browser as Browser
    participant Server as MVC Server
    participant Store as State Store
    Browser->>Server: Request 1: GET /cart
    Server->>Store: Read cart by session/user
    Store-->>Server: Cart data
    Server-->>Browser: Response 1: HTML/JSON
    Note over Browser,Server: Request 2 is a brand-new HTTP request
    Browser->>Server: Request 2: POST /cart/items
    Server->>Store: Update cart by session/user
    Store-->>Server: Update result
    Server-->>Browser: Response 2: redirect/JSON
~~~

The second request does not inherently know that the first request read the cart. The application identifies the user or session via a cookie, token, or other credentials, then retrieves state from the appropriate store.

### 1.1. Protocol Statelessness Differs from Application Statelessness

Three concepts must be distinguished:

| Concept | Meaning |
|---|---|
| **HTTP statelessness** | The protocol does not automatically retain business context between requests |
| **Per-request stateless application** | Each request can be handled independently without relying on temporary data stored in a specific instance's memory |
| **Stateful-session application** | The application links multiple requests via a session and stores session state in a managed store |

An application still uses stateless HTTP while storing server-side sessions. A session is an application-level mechanism built on top of HTTP, typically relying on a session identifier inside a cookie.

Conversely, an application using tokens does not mean the entire system has no state. Business data still lives in the database; tokens may still require permission lookups, revocation checks, or user detail retrieval.

**Key point:** HTTP does not automatically remember past requests, yet an application can intentionally persist and restore state between requests.

## 2. Impact of HTTP Statelessness on the MVC Flow

In a server-side MVC application, each request is typically routed to a Controller method. That method receives input data, invokes the Model or application service, and returns a View or response.

One request must never depend on another Controller method having run earlier on the same instance. Everything required to handle a request must be derived from request data, authenticated identity, and state retrieved from authoritative sources.

~~~mermaid
flowchart TD
    A["Independent HTTP request"] --> B["Controller"]
    B --> C["Read path/query/body/cookie/principal"]
    C --> D["Application Service / Model"]
    D --> E["Database / Session Store / Cache"]
    E --> D
    D --> F["Business result"]
    F --> G["ViewModel / Response DTO"]
    G --> H["HTTP response"]
~~~

This shapes how each component is designed:

- **Controller** does not hold per-user request data in fields of a shared object. It reads input on each invocation and passes required data into the use case.
- **Model** and application services retrieve business state from appropriate data sources while protecting rules when concurrent requests operate simultaneously.
- **View** displays data for the current response. If UI state must persist across page loads, the application must decide whether to store it in the URL, session, client storage, or server.
- **ViewModel/DTO** carries data for a specific response or request; it does not survive after the request ends.

### 2.1. Request Lifecycle Is Not User Lifecycle

One user can make many requests during a login session. Each request may hit a different Controller instance or a different application server, depending on deployment.

Therefore, never treat Controller fields as storage for user state. In Spring MVC, Controllers are usually singleton beans. Storing `currentUser`, `currentCart`, or form data in a mutable field allows concurrent requests to overwrite each other's data.

Unsafe example:

~~~java
@Controller
class TaskController {
    private String currentUserName;

    @GetMapping("/profile")
    String profile(
        @AuthenticationPrincipal AppPrincipal principal,
        org.springframework.ui.Model viewModel
    ) {
        currentUserName = principal.name();
        viewModel.addAttribute("userName", currentUserName);
        return "profile";
    }
}
~~~

The `currentUserName` field is shared across requests because Controllers are usually singletons. Two users accessing `/profile` nearly simultaneously can overwrite each other's value.

The proper approach is using local variables or per-request parameters:

~~~java
@Controller
class TaskController {

    @GetMapping("/profile")
    String profile(
        @AuthenticationPrincipal AppPrincipal principal,
        org.springframework.ui.Model viewModel
    ) {
        viewModel.addAttribute("userName", principal.name());
        return "profile";
    }
}
~~~

The `Model` object in this example is the data container for the View of the current request. It is not a long-term user state store.

## 3. Which State Belongs in Request, Session, and Database?

Not all data needs long-term persistence. Choose the storage location based on lifetime, sharing scope, and consistency requirements.

| State Type | Example | Appropriate Storage |
|---|---|---|
| Per-request data | Path variables, query params, bound form, validation errors | Controller parameters, request attributes, request `Model` |
| User session state | Temporary cart ID, wizard progress, login session info | Server-side session or shared session store |
| Durable business state | Orders, tasks, profiles, payments | Database or authoritative storage system |
| Browser presentation state | Active tab, unsaved filter, scroll position | URL, client state, session storage, or local storage as needed |
| Reconstructible temporary data | Query results, reference data | Cache with expiration and refresh policy |

### 3.1. Request Scope

Request scope suits data needed only within a single HTTP execution, such as:

- Authenticated current user info.
- Just-bound form data.
- List of validation errors.
- ViewModel used to render one page.
- Correlation ID for request tracing.

Once the response completes, request-scoped data must not be assumed to exist for the next request.

In Spring MVC, Controller method parameters, `BindingResult`, and `org.springframework.ui.Model` are natural ways to handle data for the current request.

### 3.2. Session Scope

Sessions link multiple requests belonging to the same session. For example, a user may add several items to a cart and then proceed to checkout. The application needs to know those requests operate on the same cart.

One implementation stores a session identifier in a browser cookie and stores session data on the server or in a shared session store. The browser sends the cookie on matching domain/path requests per cookie policy; the server uses the identifier to locate the session.

Avoid storing large business objects in the session by default. You can store only `cartId` or `wizardId` in the session while keeping cart items or drafts in the database. This shrinks session size and makes sharing state across application instances easier.

### 3.3. Durable Business State

Created orders, completed tasks, or payment transactions must not live solely in the session. Users can log out, sessions can expire, or users can switch devices. Data that must survive those events must be persisted with appropriate durability.

A session may hold a reference to the active resource, yet the database remains the authoritative data source. Every update operation must verify the user has permission to access that resource.

## 4. What Do Cookies, Sessions, and Tokens Solve?

Stateless HTTP provides no built-in concept of a logged-in user. Applications need a mechanism to identify requests.

### 4.1. Cookie

A cookie is data the server asks the browser to store and send back on matching requests. Cookies are commonly used to carry a session identifier or certain client-side preferences.

A session cookie should hold an unpredictable identifier rather than the entire sensitive session payload. Key attributes include:

- **Secure:** transmit cookie only over HTTPS connections.
- **HttpOnly:** prevents page JavaScript from reading the cookie via `document.cookie`.
- **SameSite:** controls when cookies are sent on cross-site requests; helps mitigate CSRF risks.
- **Path/Domain:** defines the scope of requests that include the cookie.
- **Max-Age/Expires:** defines cookie lifetime in the browser.

These attributes must be configured to match deployment and authentication flows. `HttpOnly` reduces JavaScript access to cookies but does not prevent XSS on its own; `SameSite` also does not replace comprehensive CSRF protection.

### 4.2. Server-Side Session

In the server-side session model:

1. The user logs in successfully.
2. The server creates a session and sends a session identifier via cookie.
3. The browser sends the cookie in subsequent in-scope requests.
4. The server queries the session store to restore session context.
5. On logout or expiration, the session is invalidated per policy.

The session store can be local memory, Redis, a database, or another distributed store. If the application runs multiple instances, storing sessions only in one instance's memory creates a dependency on that server. A shared session store or intentional sticky-session affinity can be used, though affinity does not eliminate the need for session lifecycle management and resilience.

### 4.3. Authentication Tokens

Some APIs use tokens in the `Authorization` header, such as Bearer tokens. Tokens allow clients to prove identity or access rights under an agreed authentication scheme.

A JWT can carry claims and have its signature verified without querying a session store on every request. However:

- Tokens still expire and must have issuer, audience, signature, expiry, and relevant claims verified.
- When user permissions change, an old token may still carry stale claims until it expires unless revocation or supplemental lookups exist.
- Leaked tokens can be abused until they expire or are invalidated.
- Tokens do not replace the business database or resource-level permission checks.

Thus, sessions and tokens are two ways to manage authentication context; the choice depends on client type, revocation needs, security, and deployment architecture.

## 5. How MVC Handles Forms Across Multiple Requests

An HTML form typically involves at least two requests: `GET` to display the form and `POST` to submit data. The two requests are independent under HTTP. A Controller cannot rely on local variables from the `GET` still existing when the `POST` arrives.

Common flow:

~~~mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Controller as Controller
    participant Model as Model / Service
    User->>Browser: Open create task page
    Browser->>Controller: GET /tasks/new
    Controller->>Model: Prepare reference data
    Model-->>Controller: Required data
    Controller-->>Browser: HTML + form
    User->>Browser: Enter title and submit
    Browser->>Controller: POST /tasks
    Controller->>Controller: Bind and validate
    Controller->>Model: Create task
    Model-->>Controller: Result
    Controller-->>Browser: Redirect
    Browser->>Controller: GET /tasks/{id}
    Controller-->>Browser: Detail page
~~~

### 5.1. Do Not Use Controller Fields to Retain Form State Between GET and POST

Forms must be resubmitted in the `POST` or saved in a session/draft if part of a multi-step workflow. Never assign a form to a Controller field after `GET` expecting the later `POST` to read it.

Spring MVC example:

~~~java
@PostMapping("/tasks")
String create(
    @Valid @ModelAttribute("form") CreateTaskForm form,
    BindingResult errors,
    RedirectAttributes redirectAttributes
) {
    if (errors.hasErrors()) {
        return "tasks/new";
    }

    TaskResult created = taskService.create(form.title());
    redirectAttributes.addFlashAttribute(
        "notice", "Task created successfully."
    );

    return "redirect:/tasks/" + created.id();
}
~~~

Form data is bound fresh from the `POST` request. If validation fails, the Controller returns the View along with the current request's errors. On success, the use case creates the resource and the Controller redirects.

### 5.2. Post–Redirect–Get (PRG)

Post–Redirect–Get is a common pattern for forms:

1. Browser sends `POST`.
2. Server processes and returns redirect.
3. Browser sends `GET` to target URL.
4. Result page is displayed via `GET`.

PRG ensures that when the user refreshes the result page, the browser reloads `GET` rather than prompting to resubmit the creation `POST`. It also provides a bookmarkable or shareable URL for the result page.

PRG does not guarantee an operation executes only once. Users can double-click, networks can retry, or requests can be re-sent before the redirect arrives. For critical operations, add idempotency or server-side deduplication checks.

### 5.3. Flash Attributes and Data Used Only After Redirect

After a successful `POST`, applications often want to show a notice on the subsequent `GET` page. In Spring MVC, `RedirectAttributes` can attach flash attributes. This data is temporarily held across the redirect and removed once consumed by the target request.

Flash attributes fit notices like "Saved successfully" or one-time business errors. Never use flash attributes as storage for long-lived business state.

## 6. Multi-Step Workflows and Temporary State

A registration or checkout wizard can span many requests: entering details, confirming, selecting payment, and finalizing. Because HTTP is stateless, the application must decide how to retain progress.

Options include:

- **Saving drafts in session:** suits temporary, short-lived data tied to a session.
- **Saving drafts in database:** suits workflows users may resume on another device, require auditing, or hold durable value.
- **Putting non-sensitive state in URLs:** suits filters, current page, or shareable/bookmarkable steps.
- **Using signed reference tokens or random identifiers:** only with clear design around verification, expiration, and access permissions.

Never send critical state via hidden inputs and trust that the data was not tampered with. Hidden inputs remain under client control. If the client sends `price=100` or `role=ADMIN`, the server must ignore them or verify against authoritative data.

With Spring MVC, `@SessionAttributes` can retain selected model attributes across requests within a Controller's scope. When the workflow finishes, call `SessionStatus.setComplete()` to clear managed state. Account for timeouts, concurrent tabs, and users opening two wizards simultaneously; a single session attribute can be overwritten by two concurrent flows.

## 7. Request Independence Affects Retries and Duplicate Operations

Networks do not guarantee clients always receive responses. The server may finish processing a `POST` before the connection drops and the browser never sees the result. The client does not know whether the operation succeeded and may retry.

HTTP defines method semantics so clients and servers can coordinate:

| Method | Common Semantics | Notes |
|---|---|---|
| `GET` | Read resource, considered safe | Must not be used to alter business state |
| `POST` | Submit data or request processing | Not idempotent by default; retries can cause duplicate effects |
| `PUT` | Create or replace representation at URI | Defined as idempotent in HTTP semantics |
| `PATCH` | Partially update resource | Idempotency depends on how the operation is defined |
| `DELETE` | Delete resource | Defined as idempotent in semantics; responses across calls may differ |

Idempotent means executing the same request multiple times yields the same final state effect as executing it once. It does not mean every call must return an identical response or have zero technical logs/side effects.

### 7.1. Idempotency Keys for Critical Creation Operations

For payments or order creation, idempotency keys can be used. The client sends a unique key representing one operation intent; the server stores the outcome linked to that key and returns the prior result if the same key arrives again under defined rules.

~~~http
POST /api/orders
Idempotency-Key: 8c1f...unique-operation-key
Content-Type: application/json
~~~

The server must scope keys to the user, endpoint, or operation type, persist processing state and outcomes, and handle two concurrent requests arriving with the same key. Adding the header without storing and checking it on the server does not achieve idempotency.

### 7.2. PRG and Idempotency Solve Two Different Problems

PRG reduces browser `POST` resubmissions when refreshing a result page. Idempotency protects operations against duplicate requests caused by double-clicks, retries, timeouts, or client replays. Operations with financial consequences or critical creation effects may require both.

## 8. Concurrent Requests and Lost Updates

Stateless HTTP allows many independent requests to execute concurrently. Two browser tabs or two users can read and then update the same resource simultaneously. Without controls, a later write can overwrite changes from an earlier write.

For example:

1. Request A reads task at version 4.
2. Request B also reads version 4.
3. A updates the title and saves as version 5.
4. B updates the status based on version 4 data and overwrites part of A's change.

Optimistic locking with a version number or timestamp can prevent this. On update, the server accepts the write only if the current version still matches the version the client read.

Example with JPA:

~~~java
@Entity
class Task {
    @Id
    private Long id;

    @Version
    private long version;

    private String title;
}
~~~

When two transactions concurrently update the same version, one transaction fails due to optimistic locking. The application must turn that failure into a conflict notice or prompt the user to reload data. Never blindly auto-retry every operation if reapplying it could change business meaning.

For APIs, `ETag` and `If-Match` can validate representation versions. The server performs the update only if the `ETag` still matches; otherwise, it returns a precondition or conflict error per API contract.

## 9. Caching and HTTP Statelessness

Because `GET` requests identify resources to read, HTTP supports caching in browsers, proxies, and CDNs. Caching reduces server load and speeds up responses, though it must be configured according to data visibility and volatility.

Common headers:

- **`Cache-Control`:** dictates whether a response may be cached, where, and for how long.
- **`ETag`:** identifier representing a representation version; clients can send `If-None-Match` to ask if content changed.
- **`Last-Modified` / `If-Modified-Since`:** uses modification timestamps to revalidate resources.
- **`Vary`:** specifies which request headers affect response construction, e.g., `Accept-Encoding`.

Public, rarely changing data can be cached longer. Personal or sensitive data requires conservative policies; use `Cache-Control: private` or `no-store` as required. Never allow a response containing one user's data to be served to another user from a shared cache.

Caches are also a source of temporary state. Cached data can expire or be evicted, so the Model must never treat a cache as the authoritative data source for durable data. Have an invalidation or cache refresh strategy when business state changes.

## 10. Session and Request Security

When using cookies or sessions to link requests, applications must protect both session identifiers and state-changing operations.

### 10.1. Session Fixation and Session Lifecycle

After successful authentication, applications should rotate the session identifier or use the framework's session fixation protection. Upon logout, the server-side session must be invalidated and corresponding cookies handled per configuration.

Session identifiers can be stolen via XSS, shared devices, or insecure channels. Therefore, enforce HTTPS, proper `Secure`/`HttpOnly`/`SameSite` cookie attributes, reasonable session timeouts, and access checks.

### 10.2. CSRF with Cookie-Based Authentication

Browsers automatically attach cookies on matching requests. This is convenient for session logins, yet it also means another site can attempt to trigger requests from the browser to an authenticated application. If state-changing requests are unprotected, CSRF vulnerabilities can arise.

Standard defenses include CSRF tokens, origin/referer validation per policy, and `SameSite` cookies. `SameSite` is an auxiliary defense, not a reason to skip overall CSRF design. Never use `GET` for state-changing operations.

### 10.3. Never Trust Client-Stored Data

Cookies, query parameters, hidden inputs, local storage, and request payloads can all be altered. Presentation state or references can reside on the client, but the server must verify everything governing permissions, transaction amounts, and business state.

If client-held data must be tamper-evident, use signatures or appropriate integrity verification; even with signatures, the server must still check expiration and authorization.

## 11. Scaling Across Multiple Application Instances

HTTP statelessness supports multi-server scaling because any instance with the right configuration and data access can process any request.

~~~mermaid
flowchart TD
    C["Client"] --> LB["Load Balancer"]
    LB --> A["MVC instance A"]
    LB --> B["MVC instance B"]
    LB --> D["MVC instance C"]
    A --> S["Database / Shared Session Store"]
    B --> S
    D --> S
~~~

If sessions reside only in instance A's RAM, a follow-up request routed to instance B will miss the session. Solutions include:

- Using a shared session store or distributed session mechanism.
- Storing business state in the database and keeping only necessary identifiers in the session.
- Using appropriate tokens when client and server can verify independently, accepting trade-offs around revocation and permission updates.
- Using sticky sessions when operationally justified, while still handling restarts, failovers, and timeouts.

Statelessness does not mean having no database, cache, or session store. It means an instance does not need to keep previous request context in local memory to handle future requests.

## 12. Testing MVC Under HTTP Statelessness

Tests should verify that every request works properly when given sufficient inputs and context.

| Scope | What to Verify |
|---|---|
| Controller | Binding, request parameters, cookies/sessions, responses, redirects, and status codes |
| Model / Use Case | Business rules independent of Controller call order |
| Session | Creation, reading, expiration, logout, and multi-request session handling |
| Integration | Requests handled on another instance still access shared state accurately |
| Security | CSRF, resource authorization, cookies, and session fixation |
| Concurrency | Concurrent updates do not silently overwrite data |
| Caching | Private responses are never shared improperly; `ETag`/`Cache-Control` match contracts |

Scenarios worth testing:

- Sending a `GET` directly without having called a prior Controller method.
- Submitting a `POST` after reloading a page and verifying data binds from the request.
- Refreshing after a redirect creates no duplicate resource.
- Resending the same idempotency key creates no second transaction.
- Expired sessions prompt re-authentication or restore flow per policy.
- Two requests updating the same version produce an explicitly handled conflict.
- Private responses are not publicly cached.
- Unauthorized requests are rejected even if the client alters hidden inputs or calls endpoints directly.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming HTTP statelessness forbids sessions | Unable to manage login state or multi-step workflows | Choose sessions, database, or tokens based on data lifetime |
| Storing user data in singleton Controller fields | Concurrent requests overwrite each other's data | Use local variables, request scope, or appropriate state stores |
| Putting all business state in session | Data easily lost, hard to sync, session bloats | Persist business data in database; keep needed references in session |
| Trusting client-sent hidden inputs or cookies | Users can tamper with roles, prices, or state | Verify server-side and rely on authoritative data |
| Thinking PRG guarantees zero duplicates | Double-clicks or retries can still create multiple records | Use idempotency keys or appropriate unique constraints |
| Keeping sessions only in single-instance RAM | Requests hitting another instance lose context | Use shared session stores or stateless design |
| Caching personal responses as public data | Data leaks between users | Configure `Cache-Control` and `Vary` properly |
| Not controlling concurrent updates | Lost updates and inconsistent state | Optimistic locking, versions, or proper synchronization |

## 14. Process for Designing a Multi-Request MVC Flow

When building a web feature that retains state, proceed in order:

1. Identify what each request needs in order to execute independently.
2. Classify data into request state, session state, client state, and durable business state.
3. Choose storage for each data category based on lifetime, access permissions, and consistency needs.
4. Define how users or sessions are identified: cookies, sessions, or tokens.
5. Design Controllers to bind requests, invoke use cases, and produce clear responses.
6. For `POST` forms, consider PRG; for critical operations, design idempotency.
7. Where multiple requests modify a resource concurrently, define version conflict detection.
8. Set caching policies according to response visibility and sensitivity.
9. Protect sessions, CSRF, access permissions, and client-submitted inputs.
10. Test independent requests, session expiration, retries, concurrency, and multi-instance deployments.

## 15. Key Takeaways

HTTP statelessness means each request is an independent unit of communication at the protocol level. The server does not automatically remember the business context of prior requests. MVC applications can still maintain state using sessions, cookies, tokens, databases, or caches, provided the right storage is chosen for each lifetime and consistency requirement.

Controllers should process every request from input data and authenticated context without holding user state in shared fields. Models and application services retrieve authoritative state and protect rules under concurrent requests; Views display the result of the current response.

PRG prevents `POST` resubmissions on result-page refreshes, though it does not replace idempotency. Sessions bridge multiple requests, yet require lifecycle and scalability management. Caching boosts performance, yet must safeguard private data. Cookies and tokens identify requests, yet never replace server-side authorization and validation.

When designing web MVC, treat every request as a fresh execution, identify explicitly which state must be restored, and ensure all critical business decisions are verified on the server side.
