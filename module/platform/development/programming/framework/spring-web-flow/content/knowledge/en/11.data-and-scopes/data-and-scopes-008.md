# Distinguishing Web Flow Scopes from Servlet Request and Session

## Context and Objectives

This lesson belongs to the **Data and Scopes** chapter of the `SPRING_WEB_FLOW` module. Spring Web Flow models multi-step web journeys using states, events, transitions, and subflows. As users move through multiple screens, the application must retain form data, validation results, and business information at the right moments, while knowing which data lives only for one request, which belongs to a running flow, and which is shared across the user's session.

Spring Web Flow provides its own scopes: `request`, `flash`, `view`, `flow`, and `conversation`. The Servlet API also provides request attributes and `HttpSession` attributes. Although some of their lifetimes overlap, they serve different contexts. Confusing them leads to lost data across state transitions, data leaks between flows, conflicts when opening multiple tabs, or retaining information longer than needed.

After this lesson, you will be able to:

- Explain the lifecycle and reach of each scope provided by Spring Web Flow.
- Distinguish Web Flow `requestScope` from Servlet request, and `flow`/`conversation` scope from `HttpSession`.
- Choose the right storage location for multi-step forms and subflows.
- Pass data between parent and child flows via `input`/`output`.
- Avoid collisions across multiple flow executions and test behavior when a request or session ends.

## 1. Two Scope Systems Serving Two Contexts

Spring Web Flow handles a business journey across multiple HTTP requests. On each request, the framework creates or restores a `RequestContext` to process events, states, and transitions. Variables such as `requestScope`, `viewScope`, `flowScope`, and `conversationScope` are the data regions accessible to the flow within that context.

The Servlet API provides `HttpServletRequest` for a single request and `HttpSession` for a user session spanning multiple requests. A Servlet request holds parameters, headers, and attributes; a session holds attributes shared across requests in that session.

The differences can be summarized as follows:

| Criterion | Spring Web Flow Scopes | Servlet Request/Session |
| --- | --- | --- |
| Managing entity | Flow execution and `RequestContext` in Spring Web Flow | Servlet container and Servlet API objects |
| Scope unit | Request, view state, flow session, or flow execution | One HTTP request or one `HttpSession` |
| Primary goal | Manage data along the flow journey lifecycle | Exchange data within a request and maintain web session state |
| Isolation across flows | Can be isolated per flow session or shared within one flow execution | `HttpSession` is generally shared by requests and flows in the same user session |
| Termination point | Per lifecycle of request, view, flow session, or root flow execution | When the request finishes, or when the session expires/is invalidated |
| Access mechanism | Scope variables in flow expressions and `RequestContext` | `HttpServletRequest`, `HttpSession`, or integration APIs |

Both systems can coexist in one application. For example, a Servlet controller can set a message in a request attribute while an active flow keeps an order draft in `flowScope`. Both are valid provided each value is placed in the right location and read in the right context.

Do not assume every variable named `requestScope` is a Servlet request attribute, or that `flowScope` is a sub-region of `HttpSession` directly readable via `session.getAttribute`. Use the API of the corresponding scope system; when bridging the two systems, perform explicit data transfer at the integration boundary.

Spring Web Flow's standard scopes do not include a general `sessionScope` equivalent to `HttpSession`. `conversationScope` is the widest shared scope inside a flow execution, yet it still ends when the root flow execution terminates. If data must live at the user-session level and be shared by multiple independent flows, access the Servlet session via integration APIs or persist the data in the user's profile.

## 2. Scopes Provided by Spring Web Flow

Spring Web Flow offers scopes with distinct lifecycles. Their exact reach ties to flow execution rather than merely the browser lifecycle.

| Scope | Lifecycle | Suitable use cases |
| --- | --- | --- |
| `requestScope` | Only within the current request processing the flow | Temporary data needed only during current event processing |
| `flashScope` | Temporary data held during flow processing until the view pause/render lifecycle point | Short-lived messages or results meant for the next view |
| `viewScope` | From entering a view state until leaving that view state | Form backing object, selections, and data serving one screen |
| `flowScope` | Throughout one flow session | Draft or business data specific to the current flow |
| `conversationScope` | Throughout the root flow execution, shared among flow sessions in that execution | Data intentionally shared between parent flow and subflows |

### `requestScope`

`requestScope` fits data needed only during the request currently being processed. When the user submits another event in the next request, do not expect the previous value to remain. Examples: a flag used inside an action to pick a transition branch, or a calculation result used solely during that processing turn.

Its lifetime resembles a Servlet request, yet it remains a Spring Web Flow scope inside `RequestContext`. If you need to pass data from a controller into a flow, identify the exact integration boundary and API used to read it; do not assume the two maps share the same namespace.

### `flashScope`

`flashScope` holds short-lived data that must cross current processing to appear on the next view. For instance, after saving successfully, a flow can prepare a "Saved" notice for the next view to display. Flash data is managed and cleared by the framework according to the flow's pause/render lifecycle.

It is not multi-step storage. Never put entire forms or business state into `flashScope` expecting it to survive across the whole flow.

### `viewScope`

`viewScope` lives while a view state remains active. It fits form models, temporary selections, or data meaningful only on the current screen. When the flow leaves the view state, its `viewScope` ends.

If a user submits an invalid form and remains in the same view state, data needed to re-render the view continues to be available per the state lifecycle. Once transitioning to a different view state, do not expect old view data to stay alive automatically.

### `flowScope`

`flowScope` spans an entire flow session. This is normally where drafts or data traveling across multiple states within the same flow live, such as order information from entry through confirmation.

Every flow session has its own `flowScope`. When a parent flow calls a subflow, the subflow gets its own flow session and `flowScope`; variables in the parent's `flowScope` do not automatically appear in the child's `flowScope`.

### `conversationScope`

`conversationScope` lives for the entire root flow execution. Flow sessions belonging to the same execution, including parent flow and subflows, can access shared data in `conversationScope`.

This scope helps when a value genuinely needs to be shared across multiple flow levels. However, direct sharing increases coupling between flows. If you only need to pass an input or return a result from a subflow to its parent, subflow `input`/`output` usually expresses intent more clearly.

## 3. Servlet Request and `HttpSession`

### Servlet Request

Each time a browser sends an HTTP request, the Servlet container creates an `HttpServletRequest`. This object carries request metadata such as URL, method, headers, parameters, and attributes. The request ends once the container finishes processing and sends the response.

Two concepts must be kept distinct:

- **Request parameter**: data sent from the client, typically via query string or form body. Read via `getParameter`.
- **Request attribute**: server-side data attached to the request for sharing across components handling that same request. Read/written via `getAttribute` and `setAttribute`.

Controller example:

```java
@GetMapping("/booking")
public String showBooking(HttpServletRequest request) {
    request.setAttribute("notice", "Please verify your booking details");
    return "booking";
}
```

The `notice` attribute lives only during the request rendering the page. If the user submits a form creating a new request, that attribute does not carry over automatically. To show a message after a redirect, use Spring MVC flash attributes or the flash mechanism appropriate for the running flow.

### `HttpSession`

`HttpSession` is a web session managed by the Servlet container. It lets you store attributes across multiple requests belonging to the same session. A session ends upon timeout, when the app calls `invalidate()`, or when the container terminates it under its own policy.

Example:

```java
@PostMapping("/preferences")
public String savePreferences(
        HttpServletRequest request,
        @RequestParam String locale) {

    request.getSession().setAttribute("preferredLocale", locale);
    return "redirect:/profile";
}
```

`preferredLocale` can be read on subsequent requests in the same `HttpSession`. Tabs in the same browser normally send the same session cookie, accessing the same session area. That is convenient for user-session-wide preferences, yet risky if per-wizard or per-flow-execution data is stored under a fixed key.

For instance, if two tabs run two order flows simultaneously and both write `session.setAttribute("currentOrder", ...)`, one tab overwrites the other. `HttpSession` does not automatically partition data by flow execution.

## 4. Comparing `flowScope`, `conversationScope`, and `HttpSession`

This is the easiest area to confuse when building multi-step wizards:

| Criterion | `flowScope` | `conversationScope` | Servlet `HttpSession` |
| --- | --- | --- | --- |
| Reach | One flow session | One root flow execution | One user session |
| Across multiple requests | Yes, while the flow session continues | Yes, while the execution continues | Yes, until the session ends |
| Shared with subflows | Not automatically; subflow has its own `flowScope` | Yes, if within the same execution | Accessible to all flows in the same `HttpSession` |
| How it ends | When the flow session ends | When the root flow execution ends | On timeout or `invalidate` |
| Isolates multiple wizards | Isolated per flow session | Isolated per execution | Requires manual keys and synchronization |
| Example | Address draft of the `address` flow | Correlation ID or shared data between `checkout` and `address` subflow | User locale or UI preferences |

A flow execution can span many HTTP requests. Therefore `flowScope` and `conversationScope` hold data across requests without writing directly to an application-chosen key in `HttpSession`.

The execution repository configuration may use `HttpSession` to store or look up flow execution state. That does not merge `HttpSession` and Web Flow scopes into a single concept. The repository is the execution storage mechanism; `HttpSession` is the Servlet session; `flowScope`/`conversationScope` are data regions with Web Flow-defined lifecycles.

When the root flow finishes, `conversationScope` ends with that execution even though the user's `HttpSession` remains active. Conversely, when `HttpSession` expires, the app may no longer be able to restore an execution stored in a session-backed repository. Handle that case as an expired session or invalid execution.

## 5. Choosing Scopes for a Multi-Step Wizard

Suppose an app has an order flow with steps for details input, shipping address selection, confirmation, and completion. A reasonable scope selection might be:

| Data | Suggested scope | Reason |
| --- | --- | --- |
| Validation errors of current submit | `requestScope` or appropriate message context | Serves only processing and display of the current request |
| Temporary selection on shipping-method screen | `viewScope` | Meaningful only while this view state remains active |
| Order draft | `flowScope` | Must survive across multiple states inside `checkout` |
| Address details returned by subflow | Subflow `output`, then saved into parent's `flowScope` | Passed explicitly across flow boundaries |
| Reference ID shared between `checkout` and subflow | `conversationScope` if truly needed | Both belong to the same flow execution |
| User's UI language | `HttpSession` or user profile | Meaningful at session/user level, not just one flow |
| Short notice after state transition | `flashScope` | Only needs to display on the next view |

For example, the `checkout` flow keeps the booking draft in `flowScope`:

```xml
<flow>
    <on-start>
        <evaluate expression="bookingService.createDraft()"
                  result="flowScope.booking"/>
    </on-start>

    <view-state id="editBooking" view="booking/edit">
        <transition on="next" to="confirmBooking"/>
    </view-state>

    <view-state id="confirmBooking" view="booking/confirm">
        <transition on="back" to="editBooking"/>
        <transition on="finish" to="completed">
            <evaluate expression="bookingService.confirm(flowScope.booking)"/>
        </transition>
    </view-state>

    <end-state id="completed"/>
</flow>
```

The `booking` draft persists across states within the same flow session. When the user exits the flow and the execution ends, `flowScope` ends too. The business service still must persist official data to durable storage; `flowScope` merely holds interactive state during the journey.

## 6. Passing Data Between Parent Flow and Subflow

When a flow invokes a subflow, never use `HttpSession` as a default intermediary box for transferring data. Declare `input` and `output` to state the contract between both flows explicitly.

Parent flow passes customer ID into the subflow:

```xml
<subflow-state id="editAddress" subflow="address">
    <input name="customerId" value="flowScope.customerId"/>

    <transition on="addressSaved" to="confirmOrder">
        <evaluate expression="currentEvent.attributes.address"
                  result="flowScope.shippingAddress"/>
    </transition>
</subflow-state>
```

Child flow receives the input and returns the address on completion:

```xml
<flow>
    <input name="customerId" type="long" required="true"/>

    <!-- States for entering and confirming address -->

    <end-state id="addressSaved">
        <output name="address" value="flowScope.address"/>
    </end-state>
</flow>
```

The child flow keeps its own data in its own `flowScope`. Upon finishing, the output is published on the returned event; the parent flow reads that output inside the transition and stores it in the parent's `flowScope`. This establishes clean boundaries, keeping the two flows decoupled from each other's internal variable names.

If data must be read and updated across multiple flow levels in the same execution, `conversationScope` is an option. Still, define which flow may update it, when data becomes official, and how to handle cancellation of a subflow branch. Avoid letting multiple flows mutate a shared object without consistency rules.

## 7. Interacting with the Servlet Session from Spring Web Flow

Sometimes an app needs to read or write a Servlet session-level value, such as language preferences or an attribute for legacy integration. Spring Web Flow provides `ExternalContext` to access the web environment outside the flow.

In code with access to `RequestContext`, you can work with `ExternalContext`'s session map:

```java
Object locale = context.getExternalContext()
                       .getSessionMap()
                       .get("preferredLocale");

context.getExternalContext()
       .getSessionMap()
       .put("preferredLocale", "vi");
```

This is `HttpSession`-level data, so other requests and flows in the same session can see it. Use this only when data truly carries user-session semantics. If data belongs solely to the current wizard, use `flowScope` or `conversationScope`.

Similarly, `ExternalContext` exposes APIs for the current request. When using the request map or session map, check the exact contract of your Spring Web Flow version and distinguish `ExternalContext` maps from flow expression scope variables. Never store request/response objects or single-request-only data inside `flowScope` or `HttpSession`.

## 8. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing wizard draft under a fixed key in `HttpSession` | Two tabs or flow executions overwrite each other | Use `flowScope`; if sharing with subflows, use `input`/`output` or `conversationScope` |
| Placing multi-step data in `requestScope` | Data vanishes after the current request | Move longer-lived data to `viewScope` or `flowScope` |
| Using `viewScope` for data needed after leaving the view state | Data is gone after transition | Use `flowScope` or pass `output` to parent flow |
| Assuming parent `flowScope` is automatically visible in subflows | Subflow misses expected data or reads wrong values | Declare `input`/`output` or deliberately use `conversationScope` |
| Using `conversationScope` for all data | Hidden coupling across flows; unclear ownership and updates | Share only genuinely needed data; prefer `input`/`output` |
| Storing large or non-serializable objects in session | Memory bloat; errors during passivation/replication or execution persistence | Store IDs and minimal data; reload objects from services when needed |
| Retaining sensitive data in `HttpSession` too long | Expands blast radius if session is exposed or not cleaned promptly | Minimize stored data, set lifetimes, and clear once unneeded |
| Assuming flow termination also ends `HttpSession` | Session attributes outlive the flow lifecycle | Clean up explicit session attributes if the app stored them manually |

In particular, never store `HttpServletRequest`, `HttpServletResponse`, streams, connections, or single-request objects inside `flowScope` or session. They are short-lived, typically non-serializable, and unfit for restoration on later requests. Store plain data, IDs, or needed values, and call services to obtain fresh resources when processing subsequent requests.

## 9. Testing Scope Lifecycles

Tests must prove data exists in its intended scope and disappears when its lifecycle ends. Key test cases:

| Test case | How to execute | Expected outcome |
| --- | --- | --- |
| Next request | Write data to `requestScope`, send next request | Prior request value is gone |
| Continuing view state | Submit invalid form and stay in same view state | Needed view data continues to support re-render per lifecycle |
| Leaving view state | Transition from view state A to B | View state A's private data is not treated as flow-wide live data |
| Multiple states in same flow | Write to `flowScope` in first state, read in later state | Value persists within the same flow session |
| Isolated subflow | Parent writes to `flowScope` then invokes subflow | Subflow does not automatically receive parent's private `flowScope` variables |
| Output passing | Subflow finishes and exposes output | Parent reads output from event and saves it into parent's scope |
| Conversation | Parent and subflow read/write a `conversationScope` value | Flow sessions in the same execution see the shared value per design |
| Two executions in one session | Open two wizards in two tabs | `flowScope` and `conversationScope` of the two executions never mix |
| Session expiration | Expire `HttpSession` or remove execution from session repository | App handles invalid execution cleanly and guides user to restart |
| Root flow termination | Complete or cancel root flow | Session's `flowScope` ends and execution's `conversationScope` is released per lifecycle |

Beyond Spring Web Flow unit/flow tests, add Spring MVC integration tests to verify request mapping, session cookies, repository behavior, and consecutive requests. For apps supporting multiple tabs, run two executions concurrently in the same `HttpSession` to catch shared-key bugs.

## 10. Scope Selection Rules

Use this decision sequence when choosing where to store a value:

1. Needed only during the current request processing turn? Use `requestScope` or the equivalent request mechanism.
2. Serves only the current view state? Use `viewScope`.
3. Needed across multiple states within one flow session? Use `flowScope`.
4. Shared between parent flow and subflow in the same execution? Prefer `input`/`output`; if multiple levels truly need shared access, consider `conversationScope`.
5. Meaningful at user level and needed across independent flows? Consider `HttpSession` or storing in the user profile.
6. Must persist long-term across login sessions or devices? Persist in the business/database layer; never use `flowScope` or `HttpSession` as long-term data storage.

Base this decision on **who owns the data**, **who reads/writes it**, and **when it must be deleted**. Lifetime is only half the design; sharing scope matters equally.

## 11. Hands-On Exercise

Build an ordering wizard in Spring Web Flow with root flow `checkout` and subflow `address`. Users may open two tabs to place two different orders.

1. Place the order draft in `checkout`'s `flowScope`. Explain why you do not store it under a fixed `currentOrder` key in `HttpSession`.
2. Place temporary selections for the address screen in `address`'s `viewScope`.
3. Pass `customerId` from parent flow to subflow via `input` and return the confirmed address via `output`.
4. Create a correlation ID shared across both `checkout` and `address`. Compare using `conversationScope` against passing it via `input`/`output`.
5. Store a language preference in `HttpSession` and demonstrate it can be read in subsequent requests within the same session.
6. Write tests for next request, leaving view state, ending subflow, two concurrent executions, and session expiration.

**Completion criteria:** the learner accurately distinguishes Web Flow's five scopes from Servlet request and `HttpSession`; picks the right scope for each kind of data; explains why two wizards inside one `HttpSession` still need isolated flow data; and proves via tests that data is created, shared, and cleaned up per lifecycle.

## Conclusion

Spring Web Flow scopes manage data according to the lifecycles of requests, view states, flow sessions, and flow executions. Servlet request and `HttpSession` manage data according to web requests and user sessions. `requestScope` has a lifetime close to a Servlet request; `flowScope` and `conversationScope` hold data across multiple requests while remaining isolated per flow session or execution. `HttpSession` is broader and can be shared across multiple flows in the same session. Choosing scopes based on ownership, sharing boundaries, and termination timing keeps wizard data stable, prevents multi-tab collisions, and keeps subflow contracts clear.
