# `requestScope` and Data of a Single Flow Invocation

## 1. A Flow Has Many Requests; Each Request Has Its Own Temporary Data

In **Spring Web Flow**, a multi-step process such as hotel search, account registration, or order placement is modeled using **states**, **events**, and **transitions**. Users can enter criteria, submit a form to view results, and then proceed to confirmation. A flow execution can span many HTTP requests; each request is one round where the application receives and handles the user's interaction with the flow.

Some data only needs to exist during **a single request entering the flow**:

- A list of query results used solely to render the screen in the current response.
- A diagnostic message or temporary value produced by an action while processing an event.
- Intermediate calculation results used only by subsequent actions within the same request.

If you store such data in `flowScope`, it lives longer than needed and can bloat execution snapshots. If you keep it in a local Java variable, the view cannot access it after the action finishes. **`requestScope`** is Web Flow's temporary storage area meant for that lifecycle.

This lesson in the **Data and Scopes** chapter explains the boundaries of `requestScope`, how to read/write data, how it differs from `requestParameters` and longer scopes, and how to choose scopes when a flow involves multiple states, form binding, validation, subflows, and Spring MVC.

## 2. What Is `requestScope`?

`requestScope` is an **attribute map tied to a single flow request processing cycle**. Actions and expressions can write data into it; subsequent processing steps in the same request and the view rendered for that response can read this data.

- A request launching a flow creates a request context for that launch.
- A request resuming a flow creates a new request context for that next processing turn.
- Actions/internal state transitions processed within the same request can share that turn's request scope.
- When the request finishes, request scope is not retained for the next POST/GET request.

For example, a user submits a search form:

```mermaid
sequenceDiagram
    participant U as Browser
    participant W as Spring Web Flow
    participant A as Action
    participant R as Search Service
    U->>W: POST event find
    W->>A: Handle transition and action
    A->>R: Search by criteria
    R-->>A: Result list
    A->>W: Write requestScope.results
    W-->>U: Render results view
    Note over W: Request ends, this requestScope's lifecycle ends
    U->>W: POST event refine (new request)
    Note over W: Creates new request context and new requestScope
```

`results` is created and consumed in the same processing turn to display the results screen. When the user clicks **Refine Search** in the next response, that is a new request; do not expect the old `requestScope.results` to still exist.

### `requestScope` Is Not the Entire Flow Execution

| Interaction | New request? | `requestScope` |
| --- | --- | --- |
| Open `GET /searchHotels` to launch the flow | Yes | Fresh map for the launch |
| Send `find` event and run action-state to render results | Yes | Fresh map for this request, shared across downstream actions and view response |
| Send `refine` event to return to criteria screen | Yes | Fresh map; previous request's data is gone |
| Send `confirm` event to complete | Yes | Fresh map for this resume request |
| Re-render view after validation error | New postback request | Fresh map, not the previous render's map |

**One flow execution does not equal one request.** Putting data into request scope intending to keep it across an entire multi-step journey is a common scope-selection bug.

## 3. Distinguishing `requestScope` from `requestParameters` and Servlet Request

These three concepts have similar names but different responsibilities:

| Concept | Purpose | Can you store arbitrary data in it? |
| --- | --- | --- |
| `requestParameters` | Map of parameters sent by the client in the current HTTP request | Normally read-only; not storage for business results |
| **`requestScope`** | Web Flow's temporary map during a single flow request processing cycle | **Yes**, used to store temporary attributes |
| `HttpServletRequest` / Servlet request attributes | Servlet API request object holding parameters, headers, attributes, and HTTP metadata | Can set Servlet request attributes via Servlet API; a distinct mechanism |

Example:

```xml
<evaluate expression="requestParameters.keyword"
          result="requestScope.normalizedKeyword"/>
```

- `requestParameters.keyword` reads the `keyword` parameter submitted in the incoming request.
- `requestScope.normalizedKeyword` writes the result into Web Flow's temporary request scope.

Do not use `requestParameters` to store computed results, and do not treat `requestScope` as an automatic mirror of every request parameter. Whenever client-supplied data is used in queries or business actions, validate its type, length, access permissions, and business rules before using it.

### Different from Spring's `@RequestScope`

`requestScope` in Web Flow expressions is a **scope of the flow request context**. Spring's `org.springframework.web.context.annotation.RequestScope` annotation, on the other hand, defines a bean whose lifecycle is tied to a Servlet web request. Both share a similar lifetime idea, yet **they are not the same object map**:

- Web Flow `requestScope` stores attributes of a single flow request execution.
- Spring `@RequestScope` controls the lifecycle of an ApplicationContext-managed bean.
- Servlet request attributes live on `HttpServletRequest`.

Never use these three names interchangeably when designing or debugging.

## 4. Using `requestScope` in Flow XML

Suppose a product search flow has a criteria input screen and a results screen. The criteria should stay when the user clicks **Refine**, while the results are only needed to render the current response.

**`/WEB-INF/flows/catalog/search-flow.xml`**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <!-- Model kept across multiple requests in the same flow. -->
    <var name="criteria" class="com.example.catalog.SearchCriteria"/>

    <view-state id="search" view="catalog/search" model="criteria">
        <transition on="find" to="loadResults"/>
    </view-state>

    <action-state id="loadResults">
        <evaluate expression="catalogService.search(flowScope.criteria)"
                  result="requestScope.results"/>
        <transition on="success" to="showResults"/>
    </action-state>

    <view-state id="showResults" view="catalog/results">
        <transition on="refine" to="search"/>
        <transition on="finish" to="finished"/>
    </view-state>

    <end-state id="finished"/>
</flow>
```

When the user clicks **Search**:

1. The POST request emits event `find` at state `search`.
2. Web Flow binds form fields onto the `criteria` model.
3. The transition enters `loadResults`; the action invokes `catalogService.search(...)`.
4. Results are placed in `requestScope.results`.
5. The `success` transition advances to `showResults` within the same request processing turn.
6. The `catalog/results` view renders and can read the temporary results.
7. The response is returned; that turn's request scope ends.

When the user clicks `refine`, a new request resumes the execution. `flowScope.criteria` remains available for editing criteria, whereas the previous search's `requestScope.results` is no longer guaranteed to exist.

### Why Does `criteria` Live in `flowScope` While `results` Lives in `requestScope`?

- `criteria` must survive moving from the search screen to results and back to refine. So it belongs in flow scope.
- `results` is only used to build the just-executed search response. If the user leaves the screen, the data can be re-queried. Thus request scope fits when results do not need to survive into the next request.

If the screen requires multi-request pagination or reopening old results, pick an intentional state mechanism such as `flowScope`, a TTL cache, or re-querying from the service. You cannot use request scope as storage across multiple pagination requests.

## 5. Reading and Writing `requestScope` in Java

In a Java action, `RequestContext` provides the request scope map via `getRequestScope()`. The example below illustrates an action preparing render data:

```java
package com.example.catalog;

import java.util.List;

import org.springframework.webflow.action.AbstractAction;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

public class PrepareResultsAction extends AbstractAction {

    private final CatalogService catalogService;

    public PrepareResultsAction(CatalogService catalogService) {
        this.catalogService = catalogService;
    }

    @Override
    protected Event doExecute(RequestContext context) {
        SearchCriteria criteria =
                (SearchCriteria) context.getFlowScope().get("criteria");

        List<ProductSummary> results = catalogService.search(criteria);
        context.getRequestScope().put("results", results);
        return success();
    }
}
```

`AbstractAction` is a Spring Web Flow support class. `doExecute(...)` runs when the action-state executes; `success()` returns a success event so `on="success"` is chosen.

Register the action as a Spring bean and invoke it from the flow:

```xml
<action-state id="loadResults">
    <evaluate expression="prepareResultsAction"/>
    <transition on="success" to="showResults"/>
</action-state>
```

This is a **snippet** replacing `<evaluate expression="catalogService.search(...)"/>` in the prior example; use only one execution approach to avoid running the search twice.

### Reading the Attribute Again in the Same Request

In an action running after `PrepareResultsAction` and before the response completes, you can retrieve it:

```java
Object results = context.getRequestScope().get("results");
```

Or in a Web Flow expression:

```xml
<evaluate expression="requestScope.results.size()"
          result="requestScope.resultCount"/>
```

Perform this read only when you are sure the prior action wrote `results` with a compatible type. If the action did not run, returned empty, or failed, define explicit handling rather than assuming `results` always exists.

## 6. Which Data Belongs in `requestScope`?

`requestScope` fits data meeting all three criteria:

1. Created while processing the current request.
2. Needed only in subsequent actions/transitions of the same request or while rendering that response.
3. Does not need to be restored when the user sends the next request.

| Data | Put in `requestScope` when... | Unsuitable when... |
| --- | --- | --- |
| Search results | Rendered once immediately after the search event | Paginating, returning, or reloading in later requests without re-querying |
| Temporary fee calculation | Displayed only in the current response | User needs to compare/save quotes across steps |
| Technical notice | Shown only as an error or note in the current render | Notice must survive until the next redirect request |
| Result count | Used only for display in the current response | Needed to drive a transition in a later request |
| Normalized parameter data | Used only during the remainder of this request | Needed across future flow steps |
| Temporary view DTO | Serves immediate rendering only | Draft data that must recover when resuming the flow |

Avoid putting into request scope:

- Data that must survive across a multi-step flow.
- Information that must survive a redirect or subsequent request.
- References to `HttpServletRequest`, response, streams, connections, or thread-bound resources.
- `EntityManager`, Hibernate `Session`, or lifecycle-unsafe objects.
- Large data unnecessary for the current view.
- Tokens, passwords, or secrets placed there merely for convenience.

Request scope is short-lived, yet **it is not a secure vault**. Never dump sensitive data to logs or render it without proper encoding and checks.

## 7. Comparing Spring Web Flow Scopes

Choose a scope based on **how long the data must live**, not how many files reference the variable name.

| Scope | Lifetime | Suitable examples |
| --- | --- | --- |
| `requestScope` | One flow request processing turn | Query results used to render the current response |
| `flashScope` | From when written until the next view-state finishes rendering | "Draft saved" notice after an action |
| `viewScope` | While the flow remains in a specific view-state | Temporary widget state or screen-only data |
| `flowScope` | From when the flow session starts until it ends | Registration model, search criteria, order draft |
| `conversationScope` | Across the conversation of a top-level flow and related subflows | Data shared between parent flow and child flow |

Both `flashScope` and `viewScope` relate to view-states, yet serve different purposes:

- `flashScope` holds "pass-through" data meant for **the next view-state**; once that view renders, flash data is cleared according to its lifecycle.
- `viewScope` binds to **the current view-state itself** and survives postbacks within that state; when leaving the state, the scope is cleared.

`flowScope` fits data that must remain after the user submits a new request. `conversationScope` helps when a parent flow invokes subflows and data must be shared across the conversation. Do not pick conversation scope merely to keep a temporary notice.

### Same Data, Choosing Scope by Usage

Suppose after calculating a shipping fee, the app needs to display `shippingQuote`:

- If displayed only in the immediate response and recalculated on the next form submission: `requestScope`.
- If an action transitions to a next view-state and the quote is only needed in that view: `flashScope` can fit.
- If the user edits multiple fields on the same screen and needs the data across that screen's postbacks: `viewScope` or a view-state model.
- If the quote must survive confirmation, payment, and back navigation: `flowScope` or a durably saved draft.
- If address verification is a subflow and both parent/child need access: `conversationScope` or explicit input/output mapping.

## 8. `requestScope` and Input Data on Flow Launch/Resume

A flow can be invoked via an initial launch URL or resumed via an execution URL. Both request types create their own processing turn, yet **their input sources differ**:

| Source | Example | Lifecycle |
| --- | --- | --- |
| HTTP request parameter | `?keyword=phone` or form field `keyword` | Current request only |
| Flow input | `<input name="catalogId"/>` on flow launch | Received via input mapping; map into a longer scope if needed later |
| `requestScope` | `requestScope.normalizedKeyword` | Current request processing turn only |
| `flowScope` | `flowScope.criteria` | Across multiple requests of a flow execution |
| Execution key | Web Flow-generated parameter in the execution URL | Identifies execution/snapshot; not form or scope data |

For instance, an MVC handler can normalize inputs before launching a flow. Once the flow has begun, resume requests should not be treated like a fresh launch. Data needed for the entire journey must live in a long-lived model/scope or be reloaded from a service by ID with authorization checks.

**Do not confuse `requestScope` with flow input:** input is the data contract when launching a flow; request scope is a temporary scratchpad shared across processing steps within one request. An input may be mapped into flow scope or processed and discarded depending on design.

## 9. `requestScope` Across Multiple Transitions Within One Request

A single request can trigger multiple internal processing steps before Web Flow returns a response. For example, the user submits the `find` event:

```mermaid
flowchart TD
    A["POST event find at view-state search"] --> B["Bind criteria model"]
    B --> C["Transition to action-state loadResults"]
    C --> D["Query service"]
    D --> E["Write requestScope.results"]
    E --> F["Transition to view-state showResults"]
    F --> G["Render catalog/results"]
    G --> H["HTTP response completes"]
    H --> I["This request's requestScope ends"]
```

Throughout steps `B → G`, `requestScope.results` is accessible. When the user clicks `refine`, a new request begins without continuing the old map.

This holds true even when transitions pass through action-states, decision-states, or multiple actions in the same request. Processing several states does not by itself create multiple requests. Conversely, a view-state that finishes rendering and waits for user input normally completes the response; the next submit is a new request.

### A Redirect Ends the Current Request

If an action sets `requestScope.notice` and then redirects the browser to another URL, the following request is not guaranteed to see that value. For messages that must display after a redirect, consider `flashScope` or Spring MVC flash attributes depending on your integration setup. Never try to preserve request scope by storing the request object inside flow scope.

## 10. Combining `requestScope` with Validation and Binding Errors

In multi-step forms, validation typically runs when Web Flow binds request parameters onto the model and processes an event. `requestScope` can hold **temporary display information for the request that encountered an error**, but it must not store the form model that needs editing in the next request.

Example:

```xml
<var name="criteria" class="com.example.catalog.SearchCriteria"/>

<view-state id="search"
            view="catalog/search"
            model="criteria">
    <transition on="find" to="searchResults"/>
</view-state>

<view-state id="searchResults" view="catalog/results">
    <transition on="refine" to="search" validate="false"/>
</view-state>
```

This is an illustrative snippet: `criteria` belongs to the flow and can be bound again in the next request. If validation fails, the view-state can re-render the same model along with error messages managed in the message context. A diagnostic note used only to render the current response can go into request scope; however, validation errors must be recorded through Web Flow's validation/`MessageContext` mechanism, not replaced with an arbitrary string in `requestScope`.

Likewise, `requestScope` does not make an invalid request valid and does not replace authorization checks. If a client sends `catalogId` or `customerId`, the service must still verify the user is allowed to read that data.

## 11. Testing the Lifetime of `requestScope`

Test both properties:

1. Data created during one request is available to downstream actions/views of that same request.
2. Data is not relied upon in the next resume request; values that must persist belong in a longer scope or must be re-queried.

| Scenario | Action | Expected outcome |
| --- | --- | --- |
| Create temporary data | `find` event calls action and sets `requestScope.results` | Downstream action and results view in current response can read it |
| Multiple actions in one request | `loadResults` then `showResults` | Request attributes are not lost across internal transitions |
| Resume in new request | `refine` event sent from results view | Old `requestScope.results` is not assumed to exist |
| Long-lived flow model | Search request then back navigation in later request | `flowScope.criteria` remains per flow lifecycle |
| Flash message | Action writes `flashScope.notice` then renders next view | Next view can display it; flash clears per lifecycle |
| Two independent executions | Two users open the same flow ID | Each request's `requestScope` is never shared across executions |
| Validation failure | Submit invalid form | Model and errors retained per Web Flow mechanism; independent of old request scope |
| Redirect | Write `requestScope` then issue redirect | Target request must not assume old request scope data exists |

### Testing with Flow Test Support

Using `AbstractXmlFlowExecutionTests` or your version's matching test support, you can:

- Call `startFlow(...)` to simulate the launch request and inspect the initial state.
- Emit events via `MockExternalContext.setEventId(...)` and `resumeFlow(...)` to simulate subsequent requests.
- Use a probe/action in the flow to record request scope attributes on each turn.
- Assert that the first request's data is readable before the response finishes, while the second resume request receives a fresh request scope.

Helper assertion names for request scope may vary by test-support version; if no dedicated helper exists, create a test action that records observed attributes into an external test probe. **Probes are for tests only**—never turn request scope into production storage.

A helpful test has a first action write `requestScope.marker`, a subsequent action in the same request confirm `marker` exists, and the next resume request verify `marker` is gone. Simultaneously assert that an attribute like `flowScope.criteria` still exists to prove the test distinguishes the two lifecycles.

## 12. Performance and Safety When Using `requestScope`

Because request scope data is usually not retained across flow execution snapshots, it avoids persisting temporary results into long-lived state. Still, that **does not mean you can stuff arbitrarily large data into request scope**:

- A list of tens of thousands of results still consumes RAM during request processing and rendering.
- If a query runs multiple times in the same request, check whether temporary results can be reused instead of querying repeatedly.
- If pagination is needed, query a page/slice in the service rather than holding the entire list.
- Never store streams, cursors, connections, entity managers, or thread-bound objects in scope.
- Once the request finishes, all temporary data must be eligible for garbage collection; never accidentally copy it into a singleton cache.

On security:

- Data coming from `requestParameters` remains untrusted; validate and authorize before use.
- Never store tokens or secrets in a scope merely because it is short-lived.
- Never render HTML from request data without context-appropriate encoding.
- Never log the entire request scope; it may contain personal data.
- Never assign request-scoped mutable data to a field of a singleton service/controller.

## 13. Common Pitfalls and Diagnostics

| Symptom | Cause | Fix |
| --- | --- | --- |
| Results view cannot see `requestScope.results` | Action did not run, misspelled key, or view transition was not in the same request as assumed | Check action-state, expressions, and transition paths |
| Results appear on initial render but vanish after clicking a button | Using request scope for data needed in a new request | Move retained data to flow/view/conversation scope or re-query |
| `requestParameters.keyword` has no value | Wrong form field name, missing parameter, or unexpected GET/POST method | Inspect Network tab, field names, and HTTP method |
| Writing `requestScope.keyword` leaves parameter unchanged | The two maps serve different purposes | Read from `requestParameters`, write normalized result to `requestScope` |
| Data vanishes after redirect | Redirect starts a new HTTP request | Use flash scope or a longer scope if genuinely needed |
| Two flows mix data | Using static/singleton variables instead of proper scope | Isolate data per request/flow execution; avoid shared mutable fields |
| Validation error wipes form inputs | Model placed in wrong scope or binding misconfigured | Use a view-state model in a scope surviving postback |
| Using `requestScope` for long progress | Confusing a flow execution with a single request | Determine required data lifetime and pick scope accordingly |
| High memory use despite `requestScope` | Oversized results or heavy object allocation in one request | Paginate, shrink DTOs, avoid unnecessary object graphs |
| Cannot read data from a Spring `@RequestScope` bean | Confusing Spring bean scope with Web Flow `requestScope` | Check ApplicationContext, proxies, and Servlet request context |

Diagnostic checklist:

1. Determine whether the incoming request is a **launch or resume**.
2. Identify which action writes the data and which transition leads to the view.
3. Check whether the request ends with a render or a redirect.
4. Decide whether the data is needed only in the current response or also in the next request.
5. Re-select the scope and verify across at least two consecutive requests.

## 14. Hands-On Exercise

Build a `reportSearch` flow with `criteria` and `results` screens:

1. Create `SearchCriteria` in `flowScope` to preserve keywords and filters across multiple requests.
2. When the `search` event is submitted, invoke `reportService.search(criteria)` and store the result list in `requestScope.results`.
3. Render the `results` view and display the list from the current request's temporary data.
4. When the user clicks `refine`, return to `criteria` in a new request; do not rely on the old `requestScope.results` list.
5. Add `flashScope.notice` when results are empty to display a message on the next view.
6. Write tests confirming results exist during the `search` event request, disappear on the subsequent resume request, while `flowScope.criteria` remains intact.
7. Run two executions for two users concurrently and verify request data is never shared.

**Completion criteria:** explain clearly why `results` lives for only one response, why `criteria` belongs in a longer scope, and why `requestParameters` is not result storage. Every new request receives a fresh request scope; data needed later must be stored intentionally.

## 15. Takeaways

- `requestScope` is the temporary map of **a single flow request processing cycle**, not the entire flow execution lifecycle.
- One request can pass through multiple internal actions/states before rendering; those steps can share request scope.
- When the user sends the next HTTP request to resume the flow, a fresh request scope is created; old data is no longer guaranteed.
- `requestParameters` reads client-submitted data; `requestScope` holds temporary data produced by the flow.
- Data needed across multiple steps/requests belongs in `flowScope`, `viewScope`, `flashScope`, or `conversationScope` depending on lifecycle.
- Web Flow's `requestScope` differs from Servlet request attributes and Spring's `@RequestScope` beans.
- Store only small data needed immediately for the response; never hold thread-bound resources, secrets, or oversized lists.

### References

- [Spring Web Flow Reference Guide – Flow Data](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#flow-data): scopes and using data inside flows.
- [Spring Web Flow Reference Guide – Flow Actions](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#flow-actions): action-states, `evaluate`, and putting results into scopes.
- [RequestContext Javadoc](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/RequestContext.html): accessing request scope, flow scope, and external context.
- [Spring Framework – Bean Scopes](https://docs.spring.io/spring-framework/reference/core/beans/factory-scopes.html): singleton, request, and Spring bean scopes.
