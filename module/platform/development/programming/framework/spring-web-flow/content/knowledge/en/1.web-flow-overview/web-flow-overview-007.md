# Comparing with Controlling Steps Using Controllers and HTTP Session

## 1. One Problem, Two Ways to Organize

A booking application may require users to walk through steps: selecting dates and guest count, choosing a room, reviewing details, and then confirming or canceling. Spring MVC can implement this journey using multiple controller endpoints and storing the draft in an **HTTP session**. Spring Web Flow (SWF) solves the same problem, yet models the journey as a **state machine** made of states, events, and transitions.

Both approaches can work correctly. The main difference lies in where navigation state is stored and how paths are described:

- With **controllers + HTTP session**, the developer manually decides which endpoint comes next, which session attributes to retain, when to clean them up, and how to prevent users from skipping steps.
- With **Spring Web Flow**, a flow definition declares states, events, transitions, and scopes; a flow execution holds the context of one run, and an execution repository supports continuing the journey across multiple requests.

This lesson compares both approaches using the same booking example. The goal is not to pick one technology for every application, but to recognize what kind of **orchestration complexity** makes Web Flow advantageous and when standard controllers remain the cleaner solution.

## 2. Controllers and HTTP Session: State Managed Manually

In the controller model, each step typically corresponds to an endpoint. The controller reads data from the request, checks the current step, updates the draft, and redirects to the next endpoint.

```text
GET  /booking/dates
POST /booking/dates
GET  /booking/room
POST /booking/room
GET  /booking/review
POST /booking/confirm
POST /booking/cancel
```

A common approach uses `@SessionAttributes` to keep a form object across requests handled by the same controller:

```java
@Controller
@RequestMapping("/booking")
@SessionAttributes("bookingForm")
public class BookingWizardController {

    private final BookingService bookingService;

    public BookingWizardController(BookingService bookingService) {
        this.bookingService = bookingService;
    }

    @ModelAttribute("bookingForm")
    public BookingForm newBookingForm() {
        return new BookingForm();
    }

    @GetMapping("/dates")
    public String dates() {
        return "booking/dates";
    }

    @PostMapping("/dates")
    public String saveDates(
            @Valid @ModelAttribute("bookingForm") BookingForm form,
            BindingResult errors) {
        if (errors.hasErrors()) {
            return "booking/dates";
        }
        return "redirect:/booking/room";
    }

    @GetMapping("/room")
    public String room() {
        return "booking/room";
    }

    @PostMapping("/room")
    public String saveRoom(
            @Valid @ModelAttribute("bookingForm") BookingForm form,
            BindingResult errors) {
        if (errors.hasErrors()) {
            return "booking/room";
        }
        return "redirect:/booking/review";
    }

    @GetMapping("/review")
    public String review() {
        return "booking/review";
    }

    @PostMapping("/confirm")
    public String confirm(
            @ModelAttribute("bookingForm") BookingForm form,
            SessionStatus sessionStatus,
            Principal principal) {
        bookingService.confirm(form, principal.getName());
        sessionStatus.setComplete();
        return "redirect:/booking/success";
    }

    @PostMapping("/cancel")
    public String cancel(SessionStatus sessionStatus) {
        sessionStatus.setComplete();
        return "redirect:/booking/cancelled";
    }
}
```

This is a skeleton illustrating the structure. A real application must verify data and ownership at every endpoint, add CSRF, limit draft lifetimes, handle service errors, and prevent duplicate confirmations.

### 2.1. An HTTP Session Does Not Understand Business Steps on Its Own

`@SessionAttributes("bookingForm")` tells Spring MVC to keep the model attribute in the session across requests to that controller. `SessionStatus.setComplete()` signals that the controller has finished using the session attributes managed by `@SessionAttributes`.

However, a session attribute is only **data**. On its own, it does not know:

- Which step the user is currently on.
- Whether the `next` event is valid at the current step.
- Whether going back to a previous step is allowed.
- Whether the review URL may be accessed before selecting a room.
- Whether two tabs are editing the same draft.
- When a branch ends and data needs to be cleaned up.

The developer must manually model these rules using endpoints, status fields, services, and conditional checks.

### 2.2. Manual Approaches Tend to Grow Over Time

As a process adds branches, the controller may end up needing a `currentStep`/`wizardStatus` attribute, previous-step verification checks, Back/Next/Cancel/Retry endpoints, recovery logic when the session expires, mechanisms to distinguish two drafts, and session-attribute cleanup rules. Maintenance cost grows with the number of branches and states that must be coordinated.

This is not a flaw in Spring MVC. Controllers give developers freedom to build those rules themselves; the issue is that navigation rules can become scattered across many endpoints.

## 3. Spring Web Flow: Navigation State Declared in the Flow

In Web Flow, a journey is defined as states. A state can display a view, execute an action, branch, call a subflow, or end the flow.

```mermaid
flowchart TD
    A["enterDates"] -->|"next"| B["selectRoom"]
    B -->|"next"| C["review"]
    B -->|"back"| A
    C -->|"back"| B
    C -->|"confirm"| D["completed"]
    A -->|"cancel"| E["cancelled"]
    B -->|"cancel"| E
    C -->|"cancel"| E
```

Flow XML expresses the paths directly:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="bookingForm"
         class="com.example.booking.BookingForm" />

    <view-state id="enterDates"
                view="booking/dates"
                model="bookingForm">
        <transition on="next" to="selectRoom" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <view-state id="selectRoom"
                view="booking/room"
                model="bookingForm">
        <transition on="next" to="review" />
        <transition on="back" to="enterDates"
                    bind="false" validate="false" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <view-state id="review"
                view="booking/review"
                model="bookingForm">
        <transition on="back" to="selectRoom"
                    bind="false" validate="false" />
        <transition on="confirm" to="completed">
            <evaluate
                expression="bookingService.confirm(bookingForm)" />
        </transition>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <end-state id="completed"
               view="externalRedirect:contextRelative:/booking/success" />
    <end-state id="cancelled"
               view="externalRedirect:contextRelative:/booking/cancelled" />
</flow>
```

This example assumes the flow registry, flow executor, Spring MVC integration, view resolver, `bookingService`, and views are configured. When `next` is sent at `enterDates`, the flow only has the declared transition to move to `selectRoom`. The user cannot pick an arbitrary destination state by sending a custom `step` parameter.

### 3.1. A State Machine Replacing Orchestration Scattered Across Controllers

In a flow definition, `view-state` represents an interactive screen; `on` specifies the event; `to` specifies the target state; `action-state`/`decision-state` perform processing or branching; `subflow-state` calls a child flow; `end-state` marks an endpoint.

As a result, the journey's paths stay centralized in one flow definition. Services still handle business logic such as checking availability, calculating prices, and creating bookings; Web Flow coordinates **when** those services are invoked according to states and events.

## 4. Comparing the Same Step: Receiving Data and Advancing

| Task | Controller + session | Spring Web Flow |
| --- | --- | --- |
| Display date-entry step | GET endpoint `/booking/dates` | `view-state id="enterDates"` |
| Receive submission | POST method in controller | Event sent to flow execution |
| Validate data | `@Valid`, `BindingResult`, service | View-state binder/validator and service |
| Move to room step | Redirect URL `/booking/room` | Transition `on="next" to="selectRoom"` |
| Keep form across requests | `@SessionAttributes` or self-managed session store | Execution's flow scope |
| Go back | Back endpoint and manual state checks | Transition `on="back"` |
| Finish/cancel | Clean up session attributes via app rules | End-state and flow execution lifecycle |

The difference does not lie in which side "has a session." Both can use the HTTP session. The difference is that **Web Flow provides a dedicated execution model and repository for a journey's lifecycle**, whereas controllers usually must combine session data with endpoint logic manually.

## 5. Execution Repository vs. Self-Managed Session Attributes

When a flow is launched, Web Flow creates a **flow execution**. The execution holds information about the running flow, current state, and data in the flow's scopes. On each request, the browser continues the execution via a URL/continuation key issued by Web Flow.

The repository is responsible for persisting and restoring executions according to the configured implementation. With an HTTP-session-based repository, the browser's session stores execution state; other repositories may use different storage mechanisms.

```text
Self-managed controller:
  HTTP session
    └── bookingForm
    └── currentStep
    └── application-defined flags

Spring Web Flow:
  Flow execution repository
    └── execution key
    └── flow execution
         ├── active state
         ├── flowScope
         ├── view/conversation context
         └── info needed to resume
```

### 5.1. What Is an Execution Key?

A Web Flow continuation URL typically includes an execution parameter, for example:

```text
/booking?execution=e1s2
```

`e1s2` is merely an illustrative value. The application must use the URL provided by Web Flow in views, such as `flowExecutionUrl`, instead of constructing or incrementing keys manually.

The execution key helps the repository identify which execution/snapshot to resume. It is not a database booking ID, user ID, proof of authentication, a client-modifiable step value, or a URL meant for long-term bookmarking after the flow ends or the session expires.

A controller + session approach can generate its own draft ID/token, but then the application must implement lookup rules, access control, expiration, versioning, and concurrency itself.

### 5.2. Snapshots and Browser Back

Depending on the repository and retention policy, Web Flow can keep execution checkpoints to support restoring an earlier state. Browser Back can therefore interact with an older execution key; whether resuming works depends on whether the snapshot still exists and the session remains valid.

Controller + session does not provide historical snapshots automatically. If Back must return to exact prior data, the application has to store drafts/versions or define state restoration logic. Keeping a single mutable object in session usually means older values have already been overwritten.

**Never treat Web Flow snapshots as database transactions or durable drafts.** Restoring an execution does not roll back side effects already committed in a service.

## 6. Scope: Does Data Belong to the Journey or the Entire HTTP Session?

In the controller approach, `@SessionAttributes` or `HttpSession` typically stores the form object at the session level. If a user opens two wizards at once and both use the same key `bookingForm`, data can be shared or overwritten unless the application distinguishes each draft.

Web Flow provides scopes with distinct lifecycles:

| Scope | Lifecycle | Example |
| --- | --- | --- |
| `requestScope` | One request | Temporary info during request handling |
| `viewScope` | Current active `view-state` | Option lists and render data specific to one screen |
| `flowScope` | One flow execution | `bookingForm`, `bookingId` of a single wizard |
| `conversationScope` | Root flow and subflows within the conversation | Context intentionally shared across child flows |
| HTTP session | Browser session | Login identity and session-wide attributes |

### 6.1. Multiple Tabs and Multiple Executions

Suppose a user opens `/booking` twice in the same browser session:

- Execution A has `flowScope.bookingForm` for December 10.
- Execution B has `flowScope.bookingForm` for December 15.

The two forms belong to two separate flow executions. They do not overwrite each other just because they share the same variable name. When using a controller with a single session attribute, the application must key by draft ID or manage a lifecycle-controlled map to achieve similar isolation.

Still, do not place entire entity graphs or large files into flow scope. Prefer small DTOs and IDs; durable business data still belongs in the database.

### 6.2. Where Should Each Piece of Data Live?

- Data needed across steps of one wizard: flow scope or a draft record.
- Data serving only a single screen: view scope.
- Data intentionally shared between root flow and subflows: conversation scope.
- Login identity / shared session attributes: HTTP session per the application's security mechanism.
- Data that must survive timeouts/deployments: database or durable store, not flow scope.

## 7. Back, Next, and Path Control

In the controller approach, each endpoint must manually check whether the user completed the previous step. For example:

```java
@PostMapping("/review")
public String review(
        @ModelAttribute("bookingForm") BookingForm form,
        HttpSession session) {

    BookingProgress progress =
        (BookingProgress) session.getAttribute("bookingProgress");

    if (progress == null || !progress.isRoomSelected()) {
        return "redirect:/booking/room";
    }

    return "booking/review";
}
```

If you forget the check on one endpoint, a user can visit the URL directly and skip steps. When adding branches, multiple endpoints must keep rules consistent.

In Web Flow, events are only handled according to transitions declared on the active state. For example, `confirm` exists only in the `review` state. Sending `confirm` while the flow is in `enterDates` does not automatically move the flow to completed.

### 7.1. Web Flow Does Not Replace Authorization

Transitions restrict **paths within the flow**, not proof that a user owns or has rights to the booking. The service must still verify that the booking belongs to the current user, permission to change dates/guest count, room availability, and valid pricing/cancellation policies.

A user can craft HTTP requests manually instead of clicking UI buttons. Therefore, authorization and business invariant checks must always happen on the server.

## 8. Validation and Error Handling

Controller + session can use Bean Validation:

```java
@PostMapping("/dates")
public String saveDates(
        @Valid @ModelAttribute("bookingForm") BookingForm form,
        BindingResult errors) {
    if (errors.hasErrors()) {
        return "booking/dates";
    }
    return "redirect:/booking/room";
}
```

Web Flow associates a model with a view-state and can execute binding/validation before transitioning per configuration:

```xml
<view-state id="enterDates"
            view="booking/dates"
            model="bookingForm">
    <binder>
        <binding property="checkIn" required="true" />
        <binding property="checkOut" required="true" />
        <binding property="guestCount" required="true" />
    </binder>
    <transition on="next" to="selectRoom" />
    <transition on="cancel" to="cancelled"
                bind="false" validate="false" />
</view-state>
```

In both approaches, form validation does not replace business checks in the service. Dates can be syntactically valid while the room is sold out; a user may have permission to view a booking but not modify it.

### 8.1. Differences in Exception Handling

The controller approach usually uses `@ExceptionHandler`, `@ControllerAdvice`, redirects/error pages, or exception resolvers. A flow can configure exception handlers at the flow/state level or handle errors in actions/services and transition to a recovery state.

Do not turn every error into a validation error:

- Input errors: stay on the form and highlight which field needs correction.
- Data conflicts: reload fresh data or ask the user to confirm again.
- Infrastructure errors: show a safe message and log with a correlation ID.
- User cancellation: finish the cancel branch without committing a transaction.

## 9. HTTP Session, Flow Execution, and Transaction Are Three Distinct Lifecycles

A common misconception is assuming that because Web Flow keeps an execution alive across multiple requests, it also keeps a database transaction open across that span. That is false.

| Component | Purpose | Typical lifecycle |
| --- | --- | --- |
| HTTP session | Associates requests with a user session | Can outlive a single flow |
| Flow execution | Holds state and context of one journey | From launch until end-state or expiration |
| Database transaction | Ensures consistency for a group of reads/writes | Should be short, typically within one service call |

With controller + session, you should never open a transaction on the first endpoint and keep it open while the user switches pages. The same applies to Web Flow. Even when using a flow-managed persistence context, never hold a database transaction or connection open while waiting for user input.

A safe service-layer pattern for both approaches is:

1. Load data in a read transaction.
2. Keep DTOs/IDs in session or flow scope.
3. On submit, the service opens a new transaction.
4. Reload the entity, verify permissions and version.
5. Write changes and commit.

If you choose Flow Managed Persistence Context, understand its listener, persistence context, and `commit="true"` end-states for your SWF/Hibernate version. That is a specific option, not an automatic consequence of using flow executions.

## 10. Testing: Multi-Endpoint Controllers vs. Flow Executions

Both approaches require testing against user behavior, though the focus differs.

### 10.1. Controller + Session

Test cases should include:

- Calling the review URL directly before choosing a room.
- Sending POST twice or sending events out of order.
- Two tabs sharing a single session attribute.
- Session expiration between entry and confirmation.
- Whether `cancel` cleans up session attributes properly.
- Whether validation failures retain previously entered valid data.
- A user attempting to modify a booking they do not own.

Tests typically use `MockMvc`, `MockHttpSession`, and mock services or a test database.

### 10.2. Spring Web Flow

Test cases should include:

- Launching the flow enters the expected initial state.
- `next`/`back` events follow the expected transitions.
- Undeclared events cannot bypass states.
- Models in flow scope survive across multiple requests.
- Execution keys are read from the current response/view.
- Session timeouts or evicted snapshots are handled cleanly.
- Subflows return the expected outcomes to the parent.
- End-states only trigger commit/write logic on the success branch.

You can combine flow-level test support with HTTP integration tests through Spring MVC. HTTP tests must preserve cookies/sessions across requests; never hardcode execution keys.

### 10.3. Comparison Matrix

| Situation | Controller + session | Spring Web Flow |
| --- | --- | --- |
| Skipping steps via direct URL | Manually verify progress per endpoint | Events/transitions only valid in active state |
| Two wizards in one session | Manually manage draft IDs/keys | Each launch creates a separate flow execution |
| Back/Next | Manually write endpoints and rules | Declarative transitions |
| Many business branches | Conditions scattered across controllers/services | States/decisions/actions/subflows in flow definition |
| Session timeout | Manually recover or report expiration | Repository cannot resume expired execution; requires recovery |
| Testing | Test each endpoint and session state | Test states/events plus integration requests |
| Stateless APIs | Fits naturally if resource/request-oriented | Usually not a natural fit for stateless APIs |

## 11. When Is Controller + HTTP Session a Good Choice?

Not every multi-page form needs Web Flow. Regular controllers usually fit well when:

- The process has only two or three linear steps.
- Each step has an independent endpoint without heavy branching.
- Data is persisted immediately after each action, with no need to hold a temporary conversation.
- The journey is simple CRUD, a short wizard, or a settings page.
- The application needs stateless REST APIs where the client sends a resource ID and each request can be processed independently.
- The team already has clear controller/service conventions and state-machine overhead outweighs the benefits.

In those cases, `@SessionAttributes` or a draft ID may suffice. Design explicit session cleanup and enforce progress checks on the server.

### 11.1. Do Not Store Too Much in the Session

An HTTP session usually outlives individual requests and may be replicated across nodes. Putting many entities, large collections, or file bytes into the session increases heap usage, replication bandwidth, and serialization risk. Keep small IDs/DTOs and load data through services.

## 12. When Is Spring Web Flow Worth Considering?

Web Flow pays off when a process has **many states and paths that genuinely require orchestration**:

- Multiple branches depending on validation outcomes or application types.
- Back/Next/Cancel with clear semantics.
- A single screen handling intra-state events such as search/pagination.
- Subflows reused across multiple journeys.
- Needing isolated management of multiple flow executions within the same HTTP session.
- Controlling resume, browser history, and execution lifecycles.
- Flows with multi-step interactive journeys that must retain run context.

For example, a credit approval workflow: filing an application, automated checks, requesting supplementary documents, manual underwriting, approval, or rejection. When branches and recovery paths proliferate, a flow definition makes the orchestration structure far easier to inspect.

### 12.1. Cost of Web Flow

Web Flow introduces concepts to learn and operate:

- Flow registry, flow executor, handler mapping/adapter.
- States, events, transitions, scopes, and execution keys.
- Snapshots/retention depending on the repository.
- Configuring view integration, binding, and validation.
- Error handling when flows/sessions expire.

If a process is simple, these concepts can add unnecessary complexity. Choose Web Flow only when the benefits of modeling a state machine are substantial.

## 13. Selection Decision Table

| Question | Leans toward controller + session | Leans toward Spring Web Flow |
| --- | --- | --- |
| How many steps? | Few, linear | Many, with multiple branches |
| Complex Back/Next rules? | No, simple redirects suffice | Yes, needs state-bound constraints |
| Reusable sub-flows? | Few or none | Shared subflows exist |
| What data must persist? | Draft/resource can be saved immediately | Needs one execution's context across states |
| Parallel tabs/wizards? | Manually implement draft keys/isolation | Separate execution per launch |
| Must API be stateless? | Fits more naturally | Usually less suitable |
| Team wants XML/state-machine orchestration? | Not needed | Yes |
| System already has clean simple MVC conventions? | Keep controllers if sufficient | Add only when complexity grows |

A practical rule of thumb: **count branches and step-transition rules**, not just page count. A linear ten-page wizard may still work nicely with controllers; a four-page workflow with multiple branches, subflows, and recovery paths may suit Web Flow better.

## 14. Common Design Mistakes in Both Approaches

| Mistake | Controller + session | Spring Web Flow |
| --- | --- | --- |
| Trusting client data | Trusting a hidden `step` field or ID | Treating events or execution keys as authorization |
| Shared data across tabs | Using one mutable session attribute | Putting data in session scope instead of flow scope |
| Duplicate side effects | Retried POST creates two bookings | Repeated `confirm` event or resuming old snapshot |
| Long transactions | Holding a transaction across redirects/requests | Confusing flow execution with transaction |
| Not cleaning up data | Forgetting `SessionStatus.setComplete()`/TTL | Flow execution and draft data have different lifecycles |
| Access control gaps | Checking only on the first page | Assuming transitions replace authorization |
| Non-durable drafts | Storing only in session | Storing only in flow scope/execution snapshots |

### 14.1. Shared Principles

- Use DTOs/form objects containing only editable fields.
- Verify data ownership in services.
- Keep transactions short and identify commit points clearly.
- Protect create/update operations with idempotency or database constraints.
- Never trust hidden fields, URL parameters, or client-sent events.
- Use a database for data that must outlive session timeouts.
- Test multiple tabs, retries, Back/Refresh, and session expiration.

## 15. Practice Exercises

### Exercise 1 — Identifying Navigation State

A controller stores `bookingForm` in the HTTP session and exposes endpoints `/dates`, `/room`, and `/review`. Does the session object itself tell you which step the user is allowed to visit?

**Answer:** No. It only holds form data. The application must add a progress/state tracker or conditional checks in each endpoint. In Web Flow, the active state and transitions belong to the flow execution.

### Exercise 2 — Choosing an Implementation Approach

A form has three linear steps, each step saves directly to the database, and there are no complex Back branches.

**Hint:** Controller + service is usually enough and involves fewer concepts. Web Flow can still be used, though it may not deliver proportional value.

### Exercise 3 — Multi-Branch Workflow

An application can route to automated approval, manual review, or a request for extra documents; each branch can return to an earlier step.

**Hint:** Web Flow is worth considering because a state machine clearly expresses branches and transitions. Services still handle business decisions and authorization.

### Exercise 4 — Two Tabs in One Session

A user opens two room-booking wizards. With a controller approach having only one `bookingForm` session attribute, what can go wrong?

**Answer:** The two wizards can overwrite the same object. Separate draft IDs/keys and lifecycle-managed maps are needed. Web Flow creates a separate flow execution per launch, isolating data in flow scope.

### Exercise 5 — Is an Execution Key Access Permission?

A user holds a URL containing `execution=...`. Can we assume they are authorized to edit the corresponding booking?

**Answer:** No. The key only serves repository lookup of the execution; the service must still authenticate and check booking ownership.

### Exercise 6 — Choosing Long-Term Draft Storage

An approval process may be reopened after a week or from another device.

**Hint:** Save durable drafts in the database and keep a draft ID. Do not rely on the HTTP session or a flow execution still existing after timeouts or deployments.

## 16. Completion Criteria

- [ ] Can distinguish a session attribute from a flow execution.
- [ ] Can explain why controllers must manually verify progress/step at each endpoint.
- [ ] Can read states, events, and transitions in flow XML.
- [ ] Understands how the execution repository/key resumes a flow execution.
- [ ] Distinguishes flow scope, view scope, conversation scope, and HTTP session.
- [ ] Knows the limits of browser Back, snapshots, and session timeouts.
- [ ] Does not confuse a flow execution with a database transaction.
- [ ] Knows when a simple controller fits better and when Web Flow brings benefits.
- [ ] Can test multiple tabs, retries, access control, and cleanup.

## 17. Key Takeaways

- Controller + HTTP session means manually organizing a wizard with endpoints, session attributes, progress flags, and redirects; Spring MVC does not provide a built-in state machine for the whole journey.
- Spring Web Flow models journeys using **flow executions, states, events, transitions, and scopes**, and uses an execution repository to continue across requests.
- Both approaches can use the HTTP session. The difference is that Web Flow manages each journey's execution; the controller approach must build an equivalent mechanism manually if needed.
- `@SessionAttributes` retains model attributes for a controller and `SessionStatus.setComplete()` ends usage of those managed attributes; it does not enforce step ordering itself.
- Flow scope isolates data per execution; session scope belongs to the user's session. Picking the wrong scope can mix data between two tabs.
- Transitions constrain paths within the flow, yet do not replace authorization, business validation, or idempotency in services.
- A flow execution is not a database transaction. Keep transactions short and persist drafts durably in a database if reopening after timeout is required.
- Choose technology based on actual branching and orchestration rules: controllers excel for simple workflows; Web Flow helps when a state machine reduces complexity.

## References

- [Spring Web Flow 3.0 Reference Guide — Introduction and Flow Execution](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/)
- [Spring Web Flow 3.0 Reference Guide — Flow Scope and Other Scopes](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/)
- [Spring Framework Reference — Annotated Controllers and Session Attributes](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/sessionattributes.html)
- [Spring Framework Reference — HTTP Session and Web MVC](https://docs.spring.io/spring-framework/reference/web/webmvc.html)
