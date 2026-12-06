# Resuming an Execution Upon Receiving an Event in Spring Web Flow

A user is filling out an order form. After clicking **Continue**, the application must receive the data, validate it, move from the input step to the review step, and return a new page. If the user clicks **Back**, the flow must follow a different branch. If they hit **Refresh**, the page can re-render without automatically triggering a new business action.

In Spring Web Flow, these interactions are orchestrated by a **FlowExecution**. When an execution is paused at a `view-state`, it waits for the next request. A request carrying execution info and an event can resume the flow: Web Flow restores the execution, identifies the active state, decodes the event from the request, performs binding/validation if configured, and looks up the matching transition. After processing, the execution pauses again for the next request or terminates if it has reached an `end-state`.

This lesson belongs to the **Execution Lifecycle** chapter of the `SPRING_WEB_FLOW` module. It focuses on **resuming an execution upon receiving an event**, including the role of `FlowExecutor`, execution keys, `RequestContext`, event IDs, transitions, listeners, repositories, error handling, and testing across multiple HTTP requests.

After this lesson, you will be able to:

- Distinguish launching a new execution from resuming a paused execution.
- Explain how `FlowHandlerAdapter` and `FlowExecutor` select the launch or resume path.
- Trace the execution key from the `view-state` URL back to the repository.
- Distinguish `FlowExecutionContext`, which spans multiple requests, from `RequestContext`, which lives for a single processing pass.
- Signal events using `_eventId` or `_eventId_<eventId>` from forms and links.
- Describe the sequence of binding, validation, event handling, transition actions, and next state.
- Use lifecycle listeners to observe resume, pause, and error handling.
- Handle invalid events, expired keys, duplicate requests, multiple tabs, and sensitive operations.

## 1. Where Does an Execution Pause and What Does It Wait For?

A flow definition describes states and transitions. When a user starts the flow, Web Flow creates a **FlowExecution** for that specific run. An execution can traverse multiple states in one request; upon reaching a `view-state`, the flow typically renders the view and **pauses to wait for the user**.

Example:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="enterDetails" view="orders/enterDetails">
        <transition on="next" to="review" />
    </view-state>

    <view-state id="review" view="orders/review">
        <transition on="back" to="enterDetails" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" view="orders/completed" />
</flow>
```

Once the execution enters `enterDetails`, it does not automatically move to `review`. It waits for a request carrying the `next` event. Upon receiving a valid event, the state machine processes the transition and moves to the new state. If the new state is `review`, the execution pauses again to display that view.

**Pausing does not mean the execution is destroyed or the HTTP thread is held.** The current request finishes after Web Flow produces the appropriate response. Execution state is managed by the repository mechanism so the next request can continue the same run.

| Moment | What is the execution doing? | What happens next |
| --- | --- | --- |
| Open launch URL | Creates a new execution and starts the flow | Runs from the start state |
| Enter a `view-state` | Renders the view and pauses | Waits for the next request/event |
| Receive request with execution key | Restores the paused execution | Processes the request in the active state |
| Event matches a transition | Runs the transition and associated actions | Moves to the next state or ends |
| Event handled without leaving state | Runs event handler or re-processes view | Re-renders the current state |
| Reach `end-state` | Ends the corresponding flow session/execution | Cannot resume an ended execution |

## 2. Launch and Resume Are Two Distinct Operations

`FlowExecutor` is the high-level entry point for controlling executions. The two key operations have conceptual signatures as follows:

```java
FlowExecutionResult launchExecution(
        String flowId,
        MutableAttributeMap<?> input,
        ExternalContext context);

FlowExecutionResult resumeExecution(
        String flowExecutionKey,
        ExternalContext context);
```

| Operation | Main parameters | Meaning |
| --- | --- | --- |
| `launchExecution` | `flowId`, input, external context | Creates and starts a new execution of a flow definition |
| `resumeExecution` | execution key, external context | Continues a paused execution identified by its key |

A common point of confusion is that **`resumeExecution` does not take an event ID as a separate Java parameter**. It accepts the execution key and the request's `ExternalContext`. The event is decoded from the current request by the view technology or integration component and passed into the active state.

In a Spring MVC application, `FlowHandlerAdapter` connects HTTP requests to `FlowExecutor`. The adapter inspects request details to decide whether to launch a new flow or resume an existing execution. Thus, the same flow path can serve both the launch URL and the execution resume URL.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant MVC as DispatcherServlet
    participant A as FlowHandlerAdapter
    participant X as FlowExecutor
    participant R as ExecutionRepository
    participant F as FlowExecution
    U->>B: Open flow URL
    B->>MVC: GET /orders/checkout
    MVC->>A: Dispatch to flow handler
    A->>X: launchExecution(flowId, input, context)
    X->>F: Create and start execution
    F-->>X: Pause at view-state
    X->>R: Save execution and issue key
    A-->>B: Redirect/render execution URL
    U->>B: Submit form with next event
    B->>MVC: POST execution URL + form data
    MVC->>A: Dispatch resume request
    A->>X: resumeExecution(key, context)
    X->>R: Restore execution
    R-->>X: Paused execution
    X->>F: Resume and handle request/event
    F-->>X: Next state or ended
    X->>R: Save new state if still active
    A-->>B: Next response
```

The diagram shows the event inside the request sent to the existing execution. Exact storage/restoration details depend on repository type and persistence configuration; do not assume every application persists executions the same way.

## 3. The Execution Key Identifies Which Run to Resume

When a flow enters a `view-state`, Web Flow provides a continuation URL, usually containing a parameter like `execution`:

```text
/orders/checkout?execution=<execution-key>
```

`<execution-key>` is an illustrative placeholder, not a value you can invent manually. Keys are issued by Web Flow and must be preserved when forms or links submit subsequent requests.

In JSP, you can use the `flowExecutionUrl` variable exposed by Web Flow:

```jsp
<form method="post" action="${flowExecutionUrl}">
    <input name="customerName" />
    <button type="submit" name="_eventId_next" value="1">
        Continue
    </button>
</form>
```

`flowExecutionUrl` points to the current execution's URL. Never hardcode `execution=...`, never reuse a key from another tab, and never post the form back to the launch URL when the goal is continuing an open wizard.

### Repository and Snapshots

`FlowExecutionRepository` manages saving, retrieving, and updating executions. Depending on configuration, the repository can store executions in the HTTP session or another persistence strategy. An execution key can correspond to a specific state/snapshot to support browser history.

Spring Web Flow lets you cap executions and snapshots:

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-repository
            max-executions="5"
            max-execution-snapshots="30" />
</webflow:flow-executor>
```

- `max-executions` caps the number of flow executions created within a user's HTTP session; when exceeded, the oldest execution may be evicted.
- `max-execution-snapshots` caps the number of history snapshots per execution.
- A value of `0` disables snapshots; `-1` allows unlimited snapshots per documented configuration.

Snapshots support browser Back. If snapshots are disabled, the browser may return to a URL pointing to an unrecorded snapshot and fail to resume as expected. Choose limits based on concurrent wizards, Back/Forward needs, session memory budget, and timeout policies.

**An execution key is not an authorization token.** Possessing a key does not prove the caller has permission to access an order or perform a business operation. Services must still verify the principal, resource permissions, and data state.

## 4. How Are Events Decoded From Requests?

For HTML views using Spring MVC, Spring Web Flow supports two common conventions.

### 4.1. Submit Buttons Named With the Event

When a form has multiple actions, put the event ID in the button's `name`:

```jsp
<form method="post" action="${flowExecutionUrl}">
    <input name="customerName" />

    <button type="submit" name="_eventId_next" value="1">
        Continue
    </button>

    <button type="submit" name="_eventId_cancel" value="1">
        Cancel
    </button>
</form>
```

If the user clicks Continue, the browser sends a parameter named `_eventId_next`; Web Flow takes the suffix after `_eventId_` as event ID `next`. If they click Cancel, the event ID is `cancel`.

Only the activated submit button normally sends its name/value pair. This is convenient when one form offers multiple distinct events.

### 4.2. Hidden `_eventId` Parameter

If a form has only one submit action, you can pass the event ID in a hidden field:

```jsp
<form method="post" action="${flowExecutionUrl}">
    <input name="customerName" />
    <input type="hidden" name="_eventId" value="next" />
    <button type="submit">Continue</button>
</form>
```

Web Flow reads `_eventId=next` as the event ID. Avoid combining a fixed hidden field with multiple buttons carrying separate events unless you explicitly control which parameter gets sent.

### 4.3. Links Signaling Events

A link can also send an event in the URL:

```jsp
<a href="${flowExecutionUrl}&amp;_eventId=cancel">Cancel</a>
```

Links use GET, so they are suitable only for events without sensitive business mutations. For saving data, approvals, payments, deletions, or side-effecting operations, use POST with CSRF protection per Spring Security configuration.

### 4.4. What If the Request Has No Event ID?

With the Spring MVC view implementation, if a request has neither `_eventId` nor a parameter starting with `_eventId_`, then **no flow event is signaled**. This is crucial when distinguishing:

- **Refresh:** browser reloads the current URL; does not spontaneously fire `next` or `confirm`.
- **Resume with event:** request carries both execution key and an appropriate event ID.
- **Launch:** request starts a new flow execution.

Having an execution key on a request does not mean it always triggers a transition. Without an event, Web Flow can serve re-displaying the current view along the appropriate refresh/render path; the state machine never guesses which action the user meant.

## 5. What Happens After an Event Is Received?

For a `view-state` declaring a `model`, a typical postback runs these steps:

1. **Restore execution:** adapter/executor fetches the execution from the repository by key.
2. **Identify active state:** request is handled inside the current flow and state.
3. **Decode event:** view implementation reads `_eventId` or `_eventId_<id>`.
4. **Data binding:** if the state has a model, request data binds to model properties via the binder/conversion service.
5. **Validation:** after binding, model validators run if configured and not suppressed by the transition.
6. **Process transition:** Web Flow finds a transition matching the event ID in the current state.
7. **Run transition actions:** actions declared on the transition may run before leaving the state; an action can block the transition by returning an error outcome.
8. **Change state or re-render:** the flow may move to another state, remain in the state to handle the event, or finish.
9. **Save and respond:** if the execution remains active, the repository saves the new state; the next view renders/redirects per configuration.

```mermaid
flowchart TD
    A["HTTP request to execution URL"] --> B["Restore FlowExecution"]
    B --> C["Identify active state"]
    C --> D["View decodes event ID"]
    D --> E{"Event present?"}
    E -->|No| F["No event-driven transition"]
    E -->|Yes| G["Bind data to model"]
    G --> H{"Binding succeeded?"}
    H -->|No| I["Stay in view-state and show errors"]
    H -->|Yes| J["Validate model"]
    J --> K{"Validation passed?"}
    K -->|No| I
    K -->|Yes| L["Find matching transition"]
    L --> M["Run transition actions"]
    M --> N{"Transition allowed to proceed?"}
    N -->|No| I
    N -->|Yes| O["Transition state / end flow"]
    O --> P["Save execution or return outcome"]
```

This is the conceptual path for a postback with a model. For views without models, AJAX requests, same-state event handlers, or `action-state`s, some steps differ.

### Binding Must Succeed for an Event to Trigger a Transition

If a `view-state` declares `model`, Web Flow binds request values before the event can trigger a transition. If conversion/binding fails, the view re-renders for the user to correct; do not treat that request as a successful state transition.

Validation runs after binding. Therefore, these two errors differ:

| Error | Example | Consequence |
| --- | --- | --- |
| Binding/conversion | Submitting `quantity=abc` for an `Integer` property | Cannot convert the string into the model's type |
| Validation | Submitting `quantity=-2`, which parses but violates `@Positive` | Model receives the value, yet fails validity rules |

### Adjusting Binding and Validation per Event

```xml
<view-state id="editOrder" view="orders/edit" model="orderForm">
    <binder>
        <binding property="quantity" required="true" />
        <binding property="note" />
    </binder>

    <transition on="next" to="review" />
    <transition on="back" to="previous" validate="false" />
    <transition on="cancel" to="cancelled" bind="false" />
</view-state>
```

- `validate="false"` skips model validation for that event, while **binding still occurs**.
- `bind="false"` skips both binding and validation for that event.
- Do not put `bind="false"` on a Back button if you need to retain values the user just typed.

## 6. Events Must Be Handled in the Current State

An event ID alone does not pick the target state. Transitions belong to the active state:

```xml
<view-state id="edit" view="orders/edit">
    <transition on="next" to="review" />
    <transition on="cancel" to="cancelled" />
</view-state>

<view-state id="review" view="orders/review">
    <transition on="back" to="edit" />
    <transition on="confirm" to="placeOrder" />
</view-state>
```

In state `edit`, event `next` transitions to `review`; event `confirm` is not declared there. Once the execution is in `review`, event `confirm` becomes the valid action to advance to `placeOrder`.

Points to remember:

- The same event can be declared in multiple states with different outcomes.
- `global-transitions` allows declaring transitions that apply across multiple view-states.
- A transition without `to` can handle an event **without changing state**, then re-render the view or a fragment.
- Never fire an arbitrary event from the client expecting the flow to deduce a target state by event name.

Example of an event handler staying in the same `view-state` for pagination:

```xml
<view-state id="searchResults" view="orders/search">
    <on-render>
        <evaluate expression="orderService.search(criteria)"
                  result="viewScope.results" />
    </on-render>

    <transition on="nextPage">
        <evaluate expression="criteria.nextPage()" />
        <render fragments="searchResultsFragment" />
    </transition>
</view-state>
```

Event `nextPage` updates the criteria and requests re-rendering the fragment. The flow stays in `searchResults`; the execution remains active without transitioning to another state.

## 7. An `action-state` Can Also Emit Internal Events

Not every event comes from the browser. In an `action-state`, the return value of an action can be mapped into an event to select a transition.

Example:

```xml
<action-state id="placeOrder">
    <evaluate expression="orderService.place(orderForm)" />
    <transition on="success" to="completed" />
    <transition on="rejected" to="review" />
</action-state>
```

If `orderService.place(orderForm)` returns the string `"success"`, Web Flow maps that string to event ID `success`. If it returns `"rejected"`, the matching transition is taken.

Common mapping rules:

| Action result type | Event ID |
| --- | --- |
| `String` | The string value itself |
| `Boolean true` | `yes` |
| `Boolean false` | `no` |
| `Enum` | Enum name |
| Other result types | `success` |

These are **internal action-produced events**, distinct from view-submitted event IDs. An `action-state` can chain across multiple states/actions within the same request before pausing at a `view-state` or terminating.

### When an Action Must Reject a Transition

A transition action can return an error outcome to prevent leaving the state and re-render the view:

```xml
<view-state id="review" view="orders/review">
    <transition on="confirm" to="completed">
        <evaluate expression="orderService.validateAndReserve(orderForm, messageContext)" />
    </transition>
</view-state>
```

In this example, the service/action method must be designed to return an outcome compatible with transition action conventions, or record messages and block the transition per Web Flow mechanics. Do not treat declaring `to="completed"` as a guarantee the flow will always get there; actions can refuse to proceed.

For critical write operations, services must still use transactions, check permissions, and prevent duplicate processing. Do not embed all business rules inside transition XML.

## 8. `RequestContext` Differs From `FlowExecutionContext`

When an execution resumes, Web Flow creates a **RequestContext** for the current processing pass. This context is passed through runtime components such as states, actions, transition criteria, and listeners.

| Object | Lifetime | What does it contain? |
| --- | --- | --- |
| `FlowExecutionContext` | Tied to the execution and state spanning multiple requests | Active flow, current state, execution status |
| `RequestContext` | Single call into the flow system; invalid once processing ends | Current event, current transition, message context, request scope, and external context |
| `ExternalContext` | Represents the calling environment for this pass | Request/response, session, and adapter-specific environment attributes |
| `FlowExecutionKey` | Identifies the execution/snapshot to resume | Routing info pointing to the repository-managed execution |

In XML/EL, Web Flow provides these variables:

- `flowRequestContext`: accesses the current request's `RequestContext` API.
- `flowExecutionContext`: accesses the execution context.
- `currentEvent`: the event currently being processed; may be absent if the request fired no event.
- `flowExecutionUrl`: continuation URL for the current `view-state`.
- `requestParameters`: parameters of the current request.
- `messageContext`: collects error/success messages for view display.

Example action reading the event and writing an audit log:

```java
public class FlowAuditAction {

    public void record(RequestContext context) {
        Event event = context.getCurrentEvent();
        if (event == null) {
            return;
        }

        String eventId = event.getId();
        String stateId = context.getCurrentState().getId();

        // Log non-sensitive metadata: flow/state/event/correlation ID.
        auditService.recordFlowEvent(stateId, eventId);
    }
}
```

This is an illustrative example; `auditService` is application-provided and retrieving flow ID/correlation ID depends on your design. **Never store `RequestContext` in `flowScope` or retain it after the request finishes.** This context is valid only for the current processing pass.

## 9. Observing the Resume Lifecycle With `FlowExecutionListener`

If you need to track when an execution is restored, events are handled, and the flow pauses, register a `FlowExecutionListener` with the flow executor.

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="flowAuditListener" />
    </webflow:flow-execution-listeners>
</webflow:flow-executor>
```

Useful lifecycle callbacks:

| Callback | Timing | Observation purpose |
| --- | --- | --- |
| `requestSubmitted` | Request enters to interact with execution | Record request start |
| `resuming` | Execution restored after pause, **before event processing** | Measure latency / count resumes |
| `paused` | After request processing when execution waits again | Count returns to waiting state |
| `requestProcessed` | Request finished processing | Record processing duration and overall outcome |
| `exceptionThrown` | Exception raised during execution | Capture errors for diagnostics |

Verify exact callback names and signatures against the Javadoc of your Web Flow version. Listeners suit metrics, auditing, and lifecycle integration; **never use listeners to replace transitions or run core business logic**. Operations like creating orders or charging payments belong in clearly transacted actions/services.

### When Should You Use a Listener?

- Counting how often a flow resumes to spot anomalous request loops.
- Measuring event handling latency or execution pause counts.
- Recording flow/state/outcome for distributed tracing.
- Bridging the flow with persistence contexts via framework-supported mechanisms.
- Recording exceptions before exception handlers process them.

Never log passwords, OTP codes, card details, full forms, CSRF tokens, or live execution keys into general logs. For audits, log only necessary metadata with access controls.

## 10. What Happens If the Execution Has Ended or the Key Is Invalid?

Once an execution reaches an `end-state`, its status is **ended** and it cannot be resumed like a paused execution. If a request sends a key no longer in the repository, Web Flow may throw an exception such as `NoSuchFlowExecutionException`.

In the default Spring MVC integration, `FlowHandlerAdapter` may handle `NoSuchFlowExecutionException` by restarting the flow; applications can customize this with a `FlowHandler` to decide how outcomes or exceptions are handled.

| Scenario | Possible cause | How to handle |
| --- | --- | --- |
| Key does not exist | Execution evicted, session expired, or malformed URL | Show message and guide user to relaunch |
| Key points to old snapshot | Snapshot exceeded limit/evicted | Handle Back/Forward per repository policy |
| Execution already ended | Resume request sent with old key after `end-state` | Redirect to result page or intentionally start a new flow |
| Two requests resume the same execution | Double-click, multiple tabs, or retries | Check state, handle concurrency, prevent duplicate side effects |
| HTTP session expired | Cookie/session no longer valid | Prompt re-authentication or restart |
| Flow definition changed on deploy | Old execution incompatible with new runtime | Plan draining, invalidation, or draft recovery |

### Customizing With `FlowHandler`

`FlowHandler` is the servlet integration extension point, letting an application:

- Determine the flow ID from the request.
- Build input for a new execution.
- Handle outcomes when the flow ends.
- Handle exceptions thrown while invoking the flow.

Sketch example:

```java
public class CheckoutFlowHandler extends AbstractFlowHandler {

    @Override
    public String getFlowId() {
        return "checkout";
    }

    @Override
    public String handleExecutionOutcome(
            FlowExecutionOutcome outcome,
            HttpServletRequest request,
            HttpServletResponse response) {

        if ("completed".equals(outcome.getId())) {
            Object orderId = outcome.getOutput().get("orderId");
            return "/orders/" + orderId;
        }
        return "/cart";
    }
}
```

This is a directional example; APIs can vary slightly across Web Flow generations. Check `FlowHandler`/`AbstractFlowHandler` signatures for your version. Returned URLs must be built safely, enforce order read permissions, and avoid putting sensitive data in query strings.

## 11. Refresh, Back, and PRG Are Not the Same as Firing an Event

By default, Spring Web Flow issues a client redirect when entering a `view-state`, following the **Post/Redirect/Get (PRG)** pattern. Thus, after POSTing a step transition event, the browser usually displays the view via GET; hitting Refresh reloads the page without automatically re-sending the processed POST.

Distinguish:

| Action | Does it fire a flow event? | Meaning |
| --- | --- | --- |
| Submit form with `_eventId_next` | Yes | Fires event `next` to the active state |
| Click link with `_eventId=back` | Yes | Sends request firing event `back` |
| Refresh execution URL without event parameter | No | Requests re-displaying the view for the current execution |
| Browser Back | Not automatically | Moves through browser history/snapshots |
| GET launch URL | Not necessarily | Can start a new execution |

For AJAX or flows embedded inside another page, default redirects may be inappropriate. Web Flow provides an embedded mode to avoid redirects during AJAX requests; configure and submit requests per the integration docs. Do not mechanically apply full-page PRG logic to fragment requests.

**Refresh is not guaranteed to be GET every time.** If a POST response is rendered directly in special cases, the browser may ask whether to re-submit the form. Inspect Network traffic to see the actual methods and responses.

## 12. Never Confuse Event IDs With Access Permissions

An event ID is client-supplied request data. Users can craft requests with `_eventId=confirm`, even when the UI hides the confirmation button. Therefore:

- Transitions govern paths inside the flow; they do not replace authentication/authorization.
- Services must verify the user has rights on the exact object, business status, and current data.
- POSTs require CSRF protection per Spring Security configuration.
- Binder allowlists restrict bindable properties; validation checks values after binding.
- Critical writes require transactions and idempotency/unique constraints.

For example, showing a **Confirm Order** button only to authorized users is not a security boundary. A forged request can still send `confirm`; the service must verify permissions and order state at commit time.

### A Repeated Event Does Not Guarantee a Transition Runs Only Once

Browser retries, double-clicks, or two tabs sharing one execution can send multiple requests to the server. Snapshots and execution keys help manage state, but **do not replace business idempotency**.

For order creation, use a request identifier or appropriate unique constraint; inside the transaction, check whether the order already exists and return the existing result on replay. Do not rely solely on disabling buttons in JavaScript.

## 13. Testing Event-Driven Execution Resumption

Tests must prove all three things:

1. The request resumes the right execution.
2. The event is decoded and processed in the right state.
3. Transition/action outcomes and business data are correct.

| Test case | Request/action | Expected outcome |
| --- | --- | --- |
| Launch flow | GET launch URL | Creates new execution, enters first state |
| Resume via event | POST execution URL with `_eventId_next` | Same execution continues and reaches target state |
| Hidden field event | POST `_eventId=next` | View adapter decodes event accurately |
| Missing event parameter | GET execution URL | Fires no event, does not auto-transition |
| Event undeclared in state | Send `_eventId=confirm` from `edit` | Cannot bypass state transition rules |
| Valid binding | POST form with valid types | Model updates and transition can run |
| Binding failure | Send unparseable string | View re-renders; does not transition as valid request |
| Validation failure | Send parseable data violating constraint | Stays in `view-state`, displays errors |
| `validate="false"` | Send Back event | Binding runs while model validation is skipped |
| `bind="false"` | Send Cancel event | Skips both binding and validation for that event |
| Targetless event handler | Send pagination event | Runs action, re-renders same state/fragment |
| `action-state` outcome | Service returns `success` | Outcome maps to internal event and picks transition |
| Listener lifecycle | Resume and pause execution | Callbacks observe correct lifecycle order |
| Expired key | Send old execution URL | Recovers per `FlowHandler`/exception policy |
| Ended execution | Re-send key after `end-state` | Does not resume an already ended execution |
| Refresh after PRG | Refresh view URL | Does not re-fire previous POST event |
| Double submit | Send two close confirm POSTs | Service does not create two transactions |
| Two independent tabs | Each tab launches new execution | Scopes and states do not leak across tabs |
| Two tabs sharing key | Both resume same execution | Handles snapshots/stale requests per policy |
| Invalid CSRF | POST without valid token | Spring Security rejects per configuration |

### Testing With `AbstractXmlFlowExecutionTests`

Spring Web Flow provides test harnesses like `AbstractXmlFlowExecutionTests` to test XML flows. A typical test:

1. Loads the flow definition and dependent beans.
2. Launches the flow with appropriate inputs.
3. Asserts the execution pauses at the first `view-state`.
4. Signals an event like `next` using the test harness.
5. Inspects current state, scopes, message context, and action results.
6. Signals further events to verify Back/Cancel/Confirm branches.

Exact test harness method names can vary by version; use the API of your installed dependency. Flow tests do not replace HTTP integration tests: add Spring MVC tests to check execution URLs, form parameters, redirects, sessions, and CSRF.

### Debugging Tips

- Log flow ID, state ID, event ID, and correlation ID.
- Inspect the URL containing the Web Flow-issued execution key.
- Compare request method, query string, form data, and response `Location`.
- Inspect `RequestContext.getCurrentEvent()` and `getCurrentTransition()` when debugging actions.
- Check message context to tell binding/validation errors apart from invalid events.
- Check whether the repository still holds the corresponding execution/snapshot.
- Compare database state before and after an event to catch repeated side effects.

## 14. Common Pitfalls

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| Every button click starts a new wizard | Form posts to launch URL instead of execution URL | Use `flowExecutionUrl` |
| Clicking button leaves state unchanged | Event name mismatches transition or wasn't sent | Check `_eventId` and Form Data |
| Event runs in unexpected state | Request used old execution key or state already changed | Check active state and snapshot |
| Form re-renders despite event | Binding/conversion/validation failed | Check binding errors and message context |
| Cancel is blocked by validation | Transition missing `bind="false"` when discarding input | Configure binding per event semantics |
| Back loses entered data | Used `bind="false"` improperly or scope re-initialized | Check model/scope and `validate="false"` |
| Refresh triggers resubmit warning | Prior response was a direct POST render without PRG | Check redirect policy and request history |
| Cannot resume old key | Execution/snapshot expired or evicted | Recover via `FlowHandler` and saved drafts |
| Multiple tabs overwrite each other | Same execution key/snapshot or stale business data | Check versioning, concurrency, and idempotency |
| Listener is not invoked | Not registered on `FlowExecutor` or criteria mismatch | Check listener configuration |
| Action runs repeatedly on render | Side effect placed in `on-render` | Move side effect to appropriate transition/action-state |

## 15. Practice Exercise: Order Confirmation Wizard

Create a `checkout` flow with `enterDetails`, `review`, `placeOrder`, `completed`, and `cancelled`:

1. Declare `CheckoutForm` with recipient name, address, and notes; use a binder allowlist for editable fields.
2. From `enterDetails`, use a form POST to `flowExecutionUrl` with event `next`.
3. In `review`, allow event `back` to return and event `confirm` to enter the `action-state`.
4. Configure service `placeOrder` to return outcome `success` or `rejected`; only valid outcomes proceed to `completed`.
5. Use a listener to record when the execution resumes and pauses, logging only necessary metadata.
6. Try sending a request missing an event ID, an event in the wrong state, and an old execution key; observe responses.
7. Hit Refresh after a successful POST; verify the browser does not spontaneously re-send the confirm event.
8. Send two close confirm requests; verify the service/database does not create two orders.
9. Open two tabs with two independent executions, then try copying the same execution URL into the second tab.
10. Write flow tests and MVC integration tests covering binding, validation, redirects, sessions, CSRF, and resume errors.

**Self-assessment questions:**

- Why does `FlowExecutor.resumeExecution` take an execution key and external context instead of taking an event ID directly?
- How do `FlowExecutionContext` and `RequestContext` differ in lifetime?
- If a request includes an execution key but no `_eventId`, does the flow transition automatically?
- Why must binding succeed before an event can trigger a `view-state` transition?
- How does `validate="false"` differ from `bind="false"`?
- When an `action-state` receives result `"success"`, how is the internal event created?
- How do repository snapshots support browser Back?
- Why does an execution key not replace authorization and idempotency?

## 16. References

- [Spring Web Flow 4.0.2 Reference Guide](https://docs.spring.io/spring-webflow/docs/current/reference/) — sections **Spring MVC Integration**, **Signaling an Event from a View**, **Binding to a Model**, **Flow Managed Persistence**, and **Testing Flows**.
- [FlowExecutor API — Spring Web Flow 3.0.1](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/executor/FlowExecutor.html) — `launchExecution` and `resumeExecution` contracts.
- [FlowExecution API — Spring Web Flow 3.0.1](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/FlowExecution.html) — paused/ended status and resume behavior.
- [FlowExecutionListener API — Spring Web Flow 3.0.0](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/execution/FlowExecutionListener.html) — lifecycle observation callbacks, including `resuming`.
- [RequestContext API — Spring Web Flow 2.5.1](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/RequestContext.html) — context for a single flow request pass; when upgrading, cross-check against your active version's API.

## Key Takeaways

When a `view-state` pauses, the execution waits for the next request. Spring MVC's `FlowHandlerAdapter` inspects the request to choose launch or resume; `FlowExecutor.resumeExecution` restores the execution using the key and external context. The view decodes events from `_eventId` or `_eventId_<id>`; without an event parameter, no event fires and no event-driven transition occurs. For states with a model, Web Flow binds and validates before allowing an event to transition. After processing, the execution pauses at a `view-state` or ends at an `end-state`. To keep journeys reliable, preserve the exact execution URL, understand `RequestContext` lifetime, configure repository/snapshots carefully, test realistic requests, and protect all side effects with authorization, transactions, and idempotency in services.
