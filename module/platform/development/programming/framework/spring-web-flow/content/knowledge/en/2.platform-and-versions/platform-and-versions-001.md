# Essential Knowledge of Spring IoC, MVC, Servlet, and HTTP Session

Spring Web Flow (SWF) helps organize multi-step web journeys such as account registration, booking, checkout, or information entry. To understand why a `view-state` can render a form, a `transition` receives an event from the browser, and a `flowScope` holds data across steps, you need to understand four foundations: **Spring IoC**, **Spring MVC**, **Servlet**, and **HTTP session**.

Running example: a user opens a booking page, enters details, reviews them, and then confirms. If there is only a single screen, a standard MVC controller is usually sufficient. When the journey involves multiple screens, back navigation, confirmation, and cancellation, Web Flow can manage this sequence using states and events. Regardless of which approach you choose, requests still travel through the HTTP, Servlet, and Spring infrastructure.

## 1. Objectives and Overall Model

After this lesson, you should be able to:

1. Explain how the Spring container creates, wires, and manages beans; and why controllers should not hold per-user data themselves.
2. Trace an HTTP request from the browser through the servlet container, filters, `DispatcherServlet`, controller, and on to the view or response.
3. Distinguish between request parameters, the MVC model, `HttpSession` attributes, and Web Flow–specific scopes.
4. Understand how session cookies, redirects, binding, and validation affect multi-step journeys.
5. Identify common pitfalls: lost sessions, data mixing between users, double submissions, expired flows, and mismatched `javax`/`jakarta` library generations.

~~~mermaid
flowchart LR
    A["Browser"] -->|"HTTP request"| B["Servlet container"]
    B --> C["Filter chain"]
    C --> D["DispatcherServlet"]
    D --> E["HandlerMapping / HandlerAdapter"]
    E --> F["MVC Controller or FlowHandlerAdapter"]
    F --> G["Service bean / FlowExecutor"]
    G --> H["Model, View or response"]
    H -->|"HTTP response"| A
~~~

The diagram shows a high-level path, not a fixed call sequence for every component: for example, `ViewResolver` participates when a handler returns a view name; a REST endpoint may write JSON directly without rendering a template. With SWF, `FlowHandlerAdapter` connects MVC requests to the flow executor.

## 2. HTTP: The Foundation of Every Step Transition

HTTP is a **request–response** protocol: the browser sends a request, and the server processes it and sends back a response. The protocol does not inherently remember that today's request and the previous request belong to the same person; session mechanisms and identifying data must be added at the application/infrastructure layer.

| Concept | Meaning | Relation to multi-step journeys |
| --- | --- | --- |
| `GET` | Reads a resource or displays a page; should not cause business side effects | Opening the input page, review page |
| `POST` | Submits a form or requests an action | Clicking "Continue", "Confirm", "Cancel" |
| URL and query string | Identifies the resource and navigation parameters | May carry the flow execution identifier, depending on configuration |
| Request body | Carries form data or JSON | Values of fields entered by the user |
| `Cookie` header | Browser sends stored cookies back to the server | Usually sends the cookie identifying the HTTP session |
| `Set-Cookie` header | Server instructs the browser to store/update a cookie | May establish the session cookie |
| `302` / `303` and `Location` | Instructs the browser to navigate to another URL | Implements redirect after POST |
| `4xx` / `5xx` status | Distinguishes client request errors from server errors | Needs handling when a flow is no longer valid or the application encounters an error |

A request carrying flow data might look like this. This is an illustrative example: parameter names and execution key formats depend on how Web Flow is integrated.

~~~http
POST /booking?execution=e1s1 HTTP/1.1
Host: example.test
Cookie: JSESSIONID=opaque-session-id
Content-Type: application/x-www-form-urlencoded

_eventId=next&customerName=Lan
~~~

The three pieces of information in the example serve **different** roles:

- `JSESSIONID` (a common default name) is a cookie that helps the server look up the HTTP session. The cookie value does **not** contain the entire booking details.
- `execution` is the identifier Web Flow uses to look up and resume a flow execution, depending on URL and repository configuration.
- `_eventId=next` indicates the event emitted by the user; Web Flow checks whether the current state has a matching transition. An event name sent by the client must not be treated as authorization to perform an action: permissions must be checked on the server.

**POST is not inherently safe to repeat.** If the confirmation action creates an order or deducts money, a user double-clicking or refreshing can cause duplicate operations. Place controls in the business layer using idempotency keys, data constraints, or appropriate mechanisms; redirecting after POST alone is not enough to guarantee no duplicates.

## 3. Servlet and the Lifecycle of an HTTP Request

**Servlet** is the Java contract for handling HTTP requests inside a servlet container such as Tomcat or Jetty. The container accepts connections, parses requests, runs the filter chain, selects a servlet, and manages `HttpServletRequest`, `HttpServletResponse`, and `HttpSession` objects.

In a typical Spring MVC application, the central servlet is **`DispatcherServlet`**. Most controllers written with `@Controller` do not extend `HttpServlet` directly; they are located and invoked by `DispatcherServlet` via MVC components.

A web page request passes through layers in this general sequence:

1. **The container** receives the HTTP request and maps it to the appropriate servlet.
2. **Servlet Filters** can handle security, logging, encoding, or CORS before/after the servlet. Spring Security typically operates through the filter chain.
3. **`DispatcherServlet`** asks `HandlerMapping` to find a handler, then asks `HandlerAdapter` to execute that handler.
4. **The handler** invokes business beans, reads/writes the model, or processes Web Flow.
5. If a view name is returned, **view resolution/rendering** produces HTML; for REST, a message converter may produce JSON.
6. The container returns the HTTP response. The request itself and `requestScope` attributes do not survive past that request cycle.

### 3.1. Servlet Request vs. HTTP Session

`HttpServletRequest` lives for the duration of a single request processing cycle. `HttpSession` can live across multiple requests in the same session, provided it has not expired or been invalidated.

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SessionProbeController {
    @GetMapping("/debug/session-present")
    public String sessionPresent(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        return session == null ? "No HTTP session yet" : "HTTP session exists";
    }
}
~~~

`getSession(false)` **does not create a new session**. Conversely, `getSession()` or `getSession(true)` can create a session if one does not exist. The example uses the `jakarta.servlet` API, suitable for the Spring Framework 6 generation; in the Spring Framework 5 ecosystem you commonly encounter the `javax.servlet` namespace. Do not mix these import styles within the same library configuration.

### 3.2. Filters and Interceptors Are Not the Same

| Component | Where it runs | When to use |
| --- | --- | --- |
| Servlet `Filter` | In the Servlet processing chain, before MVC selects a handler | HTTP-level security, request logging, headers, encoding |
| Spring MVC `HandlerInterceptor` | Around invocation of an MVC-mapped handler | Handler-dependent checks/logic, measuring processing time |
| `@Controller` / `@RestController` | Endpoint handler | Request coordination, binding, validation, calling services |
| Web Flow `FlowHandlerAdapter` | A type of MVC handler adapter | Translates a request mapped to a flow into operations on `FlowExecutor` |

When you need to protect an endpoint, prefer server-side security mechanisms (such as Spring Security) rather than only checking events or hiding buttons in the UI.

## 4. Spring IoC: Where Components Are Created and Wired

**IoC (Inversion of Control)** means that responsibility for creating and coordinating objects is handed over to the Spring container instead of each object calling `new` for all its dependencies. **Dependency Injection (DI)** is the common way the container provides dependencies to a bean.

Booking architecture example:

~~~java
import org.springframework.stereotype.Service;

@Service
public class BookingService {
    public void submit(String customerName) {
        // In a real application: validate conditions and persist via a repository.
    }
}
~~~

~~~java
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.RequestMapping;

@Controller
@RequestMapping("/booking")
public class BookingController {
    private final BookingService bookingService;

    public BookingController(BookingService bookingService) {
        this.bookingService = bookingService;
    }

    // GET/POST handler methods are added in the MVC section.
}
~~~

Spring discovers classes via component scanning or bean configuration, creates a `BookingService` instance, and passes it into the `BookingController` constructor. This mechanism makes it easy to swap implementations, test with mocked dependencies, and reduce coupling between classes.

Annotations to recognize:

| Annotation / Concept | Purpose |
| --- | --- |
| `@Component` | Marks a component managed by Spring |
| `@Service` | Indicates a bean responsible for business logic |
| `@Repository` | Marks a data-access component; can participate in exception translation |
| `@Controller` / `@RestController` | Web request-handling component |
| `@Configuration` and `@Bean` | Defines beans using Java configuration |
| Constructor injection | Receives dependencies when creating the object; suitable for required dependencies |
| `singleton` bean scope | Default of one bean instance per Spring container, capable of serving many requests/users |

### 4.1. A Particularly Dangerous Trap: User Data in a Singleton

**Incorrect** example:

~~~java
@Controller
class UnsafeBookingController {
    private String currentCustomer; // WRONG: shared state across multiple requests
}
~~~

If two people book at the same time, they can overwrite each other's data. Spring controllers and services are normally singletons, so **never store per-user form data in a mutable bean field**. Use request-local variables, business data stores, or the appropriate Web Flow scope instead. If you need a shorter-lived bean scope such as `request` or `session`, you must understand how injection/proxying and their lifecycles work.

This is the first bridge to Web Flow: `FlowExecutor`, integration controllers, and services can be shared Spring beans, whereas **per-journey data** is managed through the flow execution and its corresponding scopes.

## 5. Spring MVC: From URL to Form, Model, and View

Spring MVC places `DispatcherServlet` at the center:

- **Controller**: receives the request, selects business logic, and determines the response.
- **Model**: data used to render the view during the current processing turn; it does not automatically become session data.
- **View**: an HTML template (e.g., Thymeleaf/JSP) or corresponding renderer. REST endpoints may return the body directly.

Single-screen booking form example. The data class has a no-arg constructor and getters/setters so MVC can bind form values:

~~~java
import jakarta.validation.constraints.NotBlank;

public class BookingForm {
    @NotBlank
    private String customerName;

    public BookingForm() {}

    public String getCustomerName() {
        return customerName;
    }

    public void setCustomerName(String customerName) {
        this.customerName = customerName;
    }
}
~~~

~~~java
import jakarta.validation.Valid;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.validation.BindingResult;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.ModelAttribute;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.servlet.mvc.support.RedirectAttributes;

@Controller
@RequestMapping("/booking")
public class BookingController {
    private final BookingService bookingService;

    public BookingController(BookingService bookingService) {
        this.bookingService = bookingService;
    }

    @GetMapping("/new")
    public String newForm(Model model) {
        model.addAttribute("booking", new BookingForm());
        return "booking/new";
    }

    @PostMapping("/new")
    public String submit(
            @Valid @ModelAttribute("booking") BookingForm booking,
            BindingResult errors,
            RedirectAttributes redirectAttributes) {
        if (errors.hasErrors()) {
            return "booking/new";
        }

        bookingService.submit(booking.getCustomerName());
        redirectAttributes.addFlashAttribute("notice", "Booking request received");
        return "redirect:/booking/done";
    }
}
~~~

These are illustrative snippets placed in their respective Java files, assuming a `booking/new` template, a `/booking/done` route, required MVC/validation dependencies, and real persistence in the service. They demonstrate the API flow, not a complete application.

Points to observe:

1. `@GetMapping` and `@PostMapping` map a URL + HTTP method to a method.
2. `@ModelAttribute("booking")` receives form data into `BookingForm`; only editable fields should be bound.
3. `@Valid` requests Bean Validation to run. A validation implementation must be configured, such as the validation starter dependency in a Spring Boot application.
4. `BindingResult` is placed **immediately after** the validated parameter so the handler can read binding/validation errors. On error, re-render the view to display messages.
5. `redirect:` performs a redirect after POST (the **Post/Redirect/Get** pattern), preventing the browser from resubmitting the form simply when refreshing the result page.
6. `RedirectAttributes.addFlashAttribute` passes a notice to the post-redirect request; this is **MVC flash attributes**, which is not identical to Web Flow's `flashScope`.

**Binding is not validation, and validation is not authorization.** Binding maps request values into an object; validation checks data validity; the service must still enforce business rules and verify access permissions.

### 5.1. Single-Request MVC vs. Multi-Request Journeys

For a single form, a controller typically has a GET/POST pair. When there are steps like "enter details → review → confirm", a plain controller has to manually manage the current screen, valid branches, temporary data, and back navigation. Web Flow puts those relationships into a state/transition model, while still relying on Spring's request handling, binding, validation, views, and services.

## 6. HTTP Session: Remembering the User Across Requests

An **HTTP session** is a server-side state area associated with requests from one client session. Typically:

1. The server creates a session when needed and issues a hard-to-guess session ID.
2. The browser keeps the session ID in a cookie, commonly named `JSESSIONID`.
3. On subsequent requests, the browser sends the matching cookie; the server looks up the corresponding session.
4. A session can expire, be invalidated via `invalidate()`, be lost due to storage infrastructure changes, or be inaccessible on another node.

Low-level Servlet API example:

~~~java
import jakarta.servlet.http.HttpSession;

// Example inside a handler that has received HttpSession from Spring MVC:
session.setAttribute("draftId", "draft-123");
String draftId = (String) session.getAttribute("draftId");
session.removeAttribute("draftId");
// When explicitly ending the entire session:
// session.invalidate();
~~~

`HttpSession` fits data that truly belongs to the whole session, but should not be treated as a durable database. Consider memory, object size, serialization, concurrent users, timeouts, and multi-instance deployment. When running multiple nodes, you need a consistent session strategy such as sticky sessions or a shared session store; Spring Session is one option depending on the architecture.

### 6.1. Separating Six Commonly Confused Types of State

| Where state is held | Primary lifecycle | Suitable for |
| --- | --- | --- |
| Request parameter / `requestScope` | A single request | Submitted input, temporary calculations |
| MVC `Model` | Data for the handler to render the view in the current request | Displaying form errors, query results |
| MVC flash attributes | Across one redirect, consumed in the target request | Confirmation notice after saving |
| Servlet `HttpSession` | Across multiple requests until timeout/invalidation | Controlled session-level information |
| Database | Persistent according to retention policy | Confirmed orders, appointments |
| Web Flow scope | Per request/view/flow/conversation managed by Web Flow | Data and context specific to the journey |

Spring MVC's `@SessionAttributes` lets a controller store **certain model attributes** across requests; calling `SessionStatus.setComplete()` ends retention of those controller attributes. This annotation is neither equivalent to the entire `HttpSession` nor a replacement for `flowScope`.

### 6.2. Precautions When Using Sessions

- **Do not assume a session always exists.** Stale tabs or post-timeout requests may lack data; display a message and let the user restart safely.
- **Do not store arbitrary objects without limits.** Large drafts, uploaded files, or sensitive data need dedicated storage strategies and clear lifecycles.
- **Do not treat the session as a synchronization lock.** Two tabs or two concurrent requests can modify the same data; read–modify–write operations are not automatically atomic.
- **Do not treat a session ID or execution key as access permission.** Verify authentication, authorization, and data ownership on the server.
- **Protect cookies and forms.** Use HTTPS, appropriate cookie attributes (`HttpOnly`, `Secure`, `SameSite`), CSRF protection for state-changing operations, and session ID rotation on authentication according to proper security configuration.

## 7. How Do Spring Web Flow Scopes Relate to HTTP Session?

Spring Web Flow defines scopes tied to the lifecycle of a **flow execution**. Understanding them avoids dumping everything into `HttpSession` and having to clean it up manually.

| Web Flow scope | Practical meaning | Example |
| --- | --- | --- |
| `requestScope` | Data for the currently executing request | Parameters / temporary calculations |
| `flashScope` | Short-lived data serving the next transition and render in the Web Flow lifecycle | Notice that an action just completed |
| `viewScope` | Data tied to the currently active view-state | Display state for a single step |
| `flowScope` | Data for one flow execution, across multiple states within that flow | Booking draft |
| `conversationScope` | Data in the root flow's conversation, shareable with subflows in that conversation | Shared context across the journey and sub-branches |
| `sessionScope` | Belongs to the HTTP session, accessible across multiple flows in the session | Session-wide shared information when truly needed |

Note: the exact extent of data retention, restoration, or snapshotting is also influenced by execution repository configuration and state lifecycle. **`flowScope` is not synonymous with `HttpSession`**: a single browser session can have multiple flow executions, each carrying its own data. Flow data can be stored via a repository mechanism depending on configuration, so by default not everything in a flow is stored directly in the session either.

A sound booking design keeps `bookingDraft` in `flowScope` while the user steps through the screens, saves the business record to the database upon successful confirmation, and then ends the flow. Only promote data to `conversationScope` or `sessionScope` when broader sharing is genuinely needed.

## 8. Putting the Four Foundations Together in a Spring Web Flow

Suppose a journey consists of three screens/actions:

~~~mermaid
stateDiagram-v2
    [*] --> details
    details --> review: next
    review --> details: back
    review --> finished: confirm / save
    finished --> [*]
~~~

An illustrative XML definition:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="booking" class="com.example.booking.BookingDraft"/>

    <view-state id="details" view="booking/details" model="booking">
        <transition on="next" to="review"/>
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="back" to="details"/>
        <transition on="confirm" to="finished">
            <evaluate expression="bookingService.save(booking)"/>
        </transition>
    </view-state>

    <end-state id="finished" view="booking/finished"/>
</flow>
~~~

This is a **flow definition excerpt**, not a complete application configuration. The example assumes `BookingDraft` can be instantiated, `bookingService` is a Spring bean accessible from the flow, corresponding views exist, Web Flow registry/executor/MVC integration are configured, and necessary validation rules are in place. Real saving logic must check data, permissions, and transactions in the service.

Reading this flow with what you just learned:

- **Spring IoC:** provides `bookingService` and the flow execution infrastructure.
- **Spring MVC:** accepts requests to the flow and coordinates view rendering; Web Flow's adapter integrates with `DispatcherServlet`.
- **Servlet/HTTP:** receives the form POST with the event, cookies, and execution continuation key.
- **Web Flow state/event/transition:** at `details`, the `next` event leads to `review`; at `review`, `back` returns, and `confirm` runs the save action and finishes.
- **Scope:** the flow's `booking` variable holds the draft during the journey, avoiding storing the draft in a singleton controller field.

### 8.1. From One Click to a Transition

1. The browser displays the `details` state's view and submits the form with event `next`.
2. The servlet container and filter chain process the request; `DispatcherServlet` selects the flow handler.
3. Web Flow locates the flow execution using request/repository information and reads the current state.
4. Web Flow binds and may validate form data into the view-state's model according to configuration.
5. If processing succeeds, the `next` transition moves the execution to `review`; the new view is rendered.
6. When event `confirm` occurs, the service executes the save logic and the flow ends.

If binding/validation fails, staying on the view and displaying error messages depends on state/validation configuration; do not write navigation logic assuming the client will always send valid events.

### 8.2. What Belongs in the Controller vs. the Service?

| Component | Primary responsibility |
| --- | --- |
| MVC Controller / flow handler | Request entry point, coordinating web integration |
| Flow definition | Describes states, events, transitions, branches, and journey lifecycle |
| Form/model | Holds input values and validation errors for the screen |
| Service bean | Enforces business rules, permission checks, transaction coordination |
| Repository/database | Persists business state that must be durable |
| Session/flow repository | Maintains temporary execution context according to policy |

**Never put order-saving business logic solely in a controller, transition XML, or session.** Flows describe sequence; the service must guarantee transactions and business invariants even when receiving duplicate requests or requests from multiple tabs.

## 9. Versions and Compatibility: `javax`, `jakarta`, Spring MVC, and SWF

When learning from online examples, identify which library generation an example belongs to. Clear indicators:

| Common generation | Servlet API | Validation API | Consequence |
| --- | --- | --- | --- |
| Spring Framework 5.x | `javax.servlet.*` | `javax.validation.*` | Legacy examples using the Java EE namespace |
| Spring Framework 6.x | `jakarta.servlet.*` | `jakarta.validation.*` | Jakarta EE generation examples; requires compatible dependencies/container |

Do not just swap imports and expect the whole application to run: the Servlet namespace, validation API, Spring MVC version, Web Flow version, Java runtime, and servlet container must form a compatible combination. **Do not infer the supported SWF version solely from the Spring Boot version.** When upgrading a real project, check the release notes and compatibility matrix of the exact artifacts you use.

Checklist when inheriting an older project:

1. Identify the Java, Spring Framework/MVC, SWF, and servlet container versions managed by the BOM or dependency management.
2. Audit `javax.*`/`jakarta.*` imports for Servlet, Validation, and integration libraries.
3. Inspect the configuration for `DispatcherServlet`, flow registry, flow executor, and Web Flow handler mapping/adapter.
4. Inspect execution storage, session management, timeouts, security filter chain, and template paths.
5. Run tests covering navigation, validation, back/refresh, timeout, and duplicate submission after every major change.

## 10. Common Errors and Troubleshooting Direction

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` or service cannot be injected | Bean not registered, wrong component scan, or config conflict | Component scan, `@Bean`, dependency type and package |
| URL returns `404` even though flow/controller is written | Wrong mapping, handler/flow not registered, wrong flow ID | Actual URL, `HandlerMapping`, flow registry, mapping logs |
| Form does not receive data or report errors | Field name mismatch, missing binding/validator, or misreading `BindingResult` | `@ModelAttribute`, field names, validator, parameter order |
| User A sees User B's data | Personal state placed in a mutable singleton field or wrong cache key | Bean scope, where drafts are stored, and access control |
| Every request acts like a new session | Cookie not saved/sent, different hostname/path, inconsistent session store | Cookies, HTTPS/proxy, handling node, session configuration |
| Returning to an old tab reports execution not found | Flow ended, timed out, or execution key is stale/evicted from repository | Execution lifecycle, session timeout, snapshot policy |
| Confirm button saves twice | Request submitted repeatedly, missing idempotency or data constraints | Service and database, not just UI/redirect |
| Errors involving `javax.servlet` / `jakarta.servlet` | Mixing dependencies from two API generations | Dependency tree, BOM, Java/container and SWF version |

When debugging, place breakpoints/logs in the layer **that owns the problem**: filters if cookies/security are involved; MVC if mapping/binding is wrong; Web Flow if events/transitions fail; service if business logic fails. Do not log raw session IDs, execution keys, or sensitive information in production logs.

## 11. Verifiable Practice Exercises

**Exercise A — Trace HTTP/MVC**

1. Build a minimal Spring MVC application with the booking form from section 5 and a route displaying the result.
2. Open Developer Tools → Network: observe the GET form, POST submit, redirect status, and GET of the target page.
3. Intentionally submit an empty name; verify validation returns the form screen with an error and does not call the save service.
4. Set breakpoints in the controller and service to distinguish web orchestration from business logic.

**Exercise B — Identify Scopes**

Draw the `details → review → confirm` journey and decide where each piece of data lives:

| Data | Scope to consider | Reason |
| --- | --- | --- |
| Customer name being entered | `flowScope` / flow model | Needs to span multiple states, but belongs to only one execution |
| Errors from a single submission | Binding/validation and appropriate display scope | Does not need long-term persistence |
| Notice after stepping forward | Flash/view depending on flow | Only needs short-lived display |
| Confirmed appointment | Database | Must be durable with transactional control |
| Shared business configuration | Spring service/configuration bean | Used across many requests, holds no user state |

**Exercise C — Test Session Scenarios**

Open two independent browser windows (or two profiles), enter two different drafts, and confirm they do not mix. Then test refresh, back, duplicate submit, opening two tabs in the same session, and returning after timeout. Record the expected outcome for each case; any behavior not yet guaranteed must be handled in the service or flow.

## 12. Self-Check Questions

1. **Why shouldn't `currentBooking` be placed in a field of `@Controller`?** Because a controller is normally a singleton serving multiple users concurrently; draft data would be shared or overwritten.
2. **Does MVC's `Model` automatically persist to the next request?** No. A regular model serves rendering for the current request; crossing requests requires an appropriate mechanism such as flash, session, or a Web Flow scope.
3. **Do `HttpSession` and `flowScope` share the same lifecycle?** No. One HTTP session can contain/be linked to multiple flow executions; `flowScope` is tied to one specific execution.
4. **Is `@Valid` alone enough to allow a user to confirm an order?** No. Bean Validation validates data; the server must still authenticate, authorize, apply business rules, and protect operations against duplicate processing.
5. **Why is a redirect usually performed after a POST?** To apply the Post/Redirect/Get pattern and reduce the chance of a refresh resending the POST; idempotency in the service is still needed for critical operations.
6. **What happens if an event is sent with no valid transition?** The flow should not navigate arbitrarily at the client's whim; the engine handles it according to the configured state, transitions, and error policy. Design appropriate error messages and recovery paths.

**Key takeaway:** IoC manages **beans and dependencies**; Servlet/HTTP manages **requests, responses, and sessions**; Spring MVC manages **web mapping, binding, and views**; Spring Web Flow organizes **states, events, transitions, and per-journey data** on top of those foundations. Clearly separating the responsibilities and lifecycles of each layer is the prerequisite for building, testing, and recovering multi-step web flows.
