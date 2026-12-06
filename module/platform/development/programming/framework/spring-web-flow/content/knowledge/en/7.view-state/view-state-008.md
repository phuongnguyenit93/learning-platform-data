# In-Place Updates When a Transition Does Not Switch Screens

In a multi-step web journey, not every user action needs to open a new screen. When searching, filtering a list, recalculating a price, or validating input, an application often needs to process an event and display the outcome right on the current screen. Spring Web Flow supports this pattern with transitions that omit a target state: the flow processes the event and actions, then stays in the active `view-state`.

This is a useful technique in `SPRING_WEB_FLOW`, where states, events, transitions, and subflows model the journey instead of scattering navigation logic across controllers. Combining an in-place transition with form binding, validation, and the right scope lets a `view-state` handle short interactions while preserving state across HTTP requests. Keep staying in the same `view-state` distinct from updating only part of the DOM with AJAX: the two are related, not identical.

## 1. What Is an In-Place Transition?

A `view-state` represents a screen or interaction point waiting for the user. A transition receives an event from the view, optionally binds form data, runs validation, and executes actions. If the transition does not declare `to`, the flow does not switch to another state and remains in the current `view-state`.

For example, a search screen can accept a `search` event, call a service to retrieve results, and re-render the same search screen:

```xml
<view-state id="search" model="searchForm">
    <transition on="search" bind="true" validate="true">
        <evaluate expression="searchService.search(searchForm)"
                  result="viewScope.results" />
    </transition>
</view-state>
```

The `search` transition has no `to` attribute, so after the action finishes, the flow remains in the `search` state. The result is placed in `viewScope.results` so the current view can display it. `searchForm` is a model already prepared in the flow; the example assumes an appropriate validator exists for this model if validation is enabled in the application.

Such a transition fits operations whose results belong on the same screen:

- Searching or filtering a list by user-entered criteria.
- Checking a promo code and showing the discount or an error.
- Estimating shipping fees, taxes, or order totals.
- Checking availability of an option before the user proceeds.
- Loading auxiliary details so the user can decide without leaving the screen.

Once the operation completes, the user remains at the same point in the flow. Another event, such as `continue`, can move them to the next state when they are ready.

## 2. Processing Lifecycle of an In-Place Event

A request sending a `view-state` event passes through these main steps:

1. The browser submits the flow execution key and event ID, along with form data if any.
2. Spring Web Flow restores the corresponding execution and identifies the active `view-state`.
3. The framework binds submitted fields onto the model per the transition's configuration.
4. Validation runs if required by the transition. If errors occur, the flow keeps the user in the `view-state` to display errors.
5. If valid, actions inside the transition execute sequentially.
6. Because the transition has no target state, execution stays in the current `view-state` and the view re-renders.

```mermaid
sequenceDiagram
    participant U as User
    participant V as Current View
    participant W as Spring Web Flow
    participant S as Service

    U->>V: Enter criteria and select Search
    V->>W: Event search + form data + execution key
    W->>W: Restore execution and bind model
    W->>W: Validate model
    alt Invalid data
        W-->>V: Stay in view-state, return binding/validation errors
    else Valid data
        W->>S: Run search action
        S-->>W: Return results
        W->>W: Store results in viewScope
        W-->>V: Re-render the same view-state
    end
```

Throughout this process, `FlowExecution` retains the journey's context. The repository handles saving and restoring execution state between requests; the transition decides what the event does; the view renders the model and results.

## 3. Binding and Validation Before Running Actions

For a form, an in-place transition typically needs data binding and validation. Setting `bind="true"` instructs the framework to bind request data into the `view-state` model. Setting `validate="true"` triggers validation using the configured mechanism. Writing both attributes explicitly in examples makes the transition's intent clear, especially when the same view has other events with different validation policies.

JSP example using Spring Form tags:

```jsp
<form:form modelAttribute="searchForm"
           method="post"
           action="${flowExecutionUrl}">
    <label for="keyword">Keyword</label>
    <form:input path="keyword" id="keyword" />
    <form:errors path="keyword" cssClass="error" />

    <button type="submit" name="_eventId_search">Search</button>
</form:form>

<c:if test="${not empty results}">
    <ul>
        <c:forEach items="${results}" var="item">
            <li>${item.name}</li>
        </c:forEach>
    </ul>
</c:if>
```

`flowExecutionUrl` is the URL to continue the active execution. The button name `_eventId_search` emits the `search` event per Spring Web Flow's event parameter convention. `modelAttribute="searchForm"` must match the model declared in `view-state`; `results` is the data placed in scope by the flow for the view to read.

If validation fails, the transition's actions should not run to execute business operations like searching or writing data. The view re-renders with binding results and error messages so the user can correct the form. If you want an event to bypass validation—such as a cancel or clear-filters button—configure that specific transition intentionally; do not turn off validation globally just to make one button work.

Validation also spans two layers. Form validators verify user input such as required keywords or valid date ranges. Business services must still verify permissions, data state, and conditions that may change after the form was rendered. A valid form does not guarantee a business operation is permitted.

## 4. Managing Data While Staying in the Same `view-state`

In-place transitions often produce fresh data for the view to render. Choose each value's scope based on its lifetime:

| Scope | When to use | Example on search screen |
|---|---|---|
| `requestScope` | Needed only for the current request | Temporary value for a single render |
| `viewScope` | Needed only while the current `view-state` remains active | Search results, notices, or on-screen sub-selections |
| `flowScope` | Must survive across multiple `view-state`s in the same flow session | Search criteria reused on a confirmation step |
| `conversationScope` | Must be shared across parent flow and subflows | Shared context used by child steps |

The example puts results in `viewScope.results` because they serve only the search screen. If the user advances to a confirmation state and still needs the search criteria, store the criteria in `flowScope`. Avoid pushing large query result sets into flow scope just to make them live longer; prefer storing criteria or IDs and re-querying via a service when needed.

Because the transition does not leave the `view-state`, `viewScope` data continues to belong to that screen across re-renders. When the flow moves to another `view-state`, the current `viewScope` lifecycle ends per the framework's lifecycle rules. Any data needed in subsequent steps must live in a broader scope.

## 5. `on-entry`, `on-render`, and Actions Inside Transitions

Three places to declare actions execute at different times:

| Location | Timing | Suitable work |
|---|---|---|
| `on-entry` | When the flow enters the `view-state` | Initializing baseline data for the screen |
| `on-render` | Every time the `view-state` renders | Loading display data that must refresh on render |
| Action in `transition` | When the matching event is processed | Performing the exact operation the user requested |

For instance, suggestion data can be loaded each time the screen renders:

```xml
<view-state id="search" model="searchForm">
    <on-entry>
        <evaluate expression="searchService.loadInitialFilters()"
                  result="viewScope.filters" />
    </on-entry>

    <on-render>
        <evaluate expression="searchService.loadSuggestions()"
                  result="viewScope.suggestions" />
    </on-render>

    <transition on="search" bind="true" validate="true">
        <evaluate expression="searchService.search(searchForm)"
                  result="viewScope.results" />
    </transition>
</view-state>
```

This XML illustrates the role of each hook; in a real application, model names and placements must align with the `view-state`'s `model` configuration. Avoid putting data writes or non-idempotent side effects in `on-render`, because it can execute repeatedly when the same view re-renders. Bind such operations to explicit events and protect them in the service layer.

`on-entry` does not replace actions inside an in-place transition: when a transition stays in the state, the flow does not enter a new state. To refresh results on the `search` event, place the action in the transition. Use `on-render` for data that must load on every render while keeping those actions lightweight and safe to repeat.

## 6. Staying in the Same `view-state` Is Not Automatic AJAX Partial Update

When a transition omits `to`, Spring Web Flow keeps execution in the same `view-state` and renders that view. On a normal HTTP request, the browser may still receive the full page and reload the document. This is still an in-place update within the flow step, yet it does not guarantee that only one HTML region changes.

If the UX requirement is updating only part of the UI without a full page reload, combine flow events with an AJAX and fragment-rendering mechanism supported by your view technology or UI library. In that setup:

- Spring Web Flow still receives the event, restores the execution, binds and validates the model, and runs transition actions.
- The AJAX layer sends the request and handles responses in the format supported by the view layer.
- The view layer determines which fragments are rendered and swapped in the DOM.
- The execution key must still be sent accurately so the request continues the right flow execution.

Do not assume that merely omitting `to` makes the browser update only part of the DOM. Verify both sides: that the request is sent as AJAX, and that the response returns fragments the client knows how to swap. If using Spring JavaScript or another library, follow the exact documentation for your deployed version to configure the handler and fragment responses.

## 7. Error Handling and Side-Effect Operations

An in-place transition can fail when calling a service. For instance, the search service may be temporarily unavailable or a promo code may have expired. Translate predictable failures into user-friendly messages so the `view-state` stays rendered, while logging sufficient technical details for diagnostics. Never expose stack traces or internal details to users.

For read-only operations like search, re-sending an event usually carries low risk. For state-mutating operations such as applying a discount code, reserving an item, or saving a draft, consider:

- The service must re-verify business preconditions at execution time.
- Actions may be re-sent due to double-clicks, refreshes, or network retries; design them to be idempotent when appropriate.
- Transactions must live in the business service layer, not rely on the user staying in the same `view-state`.
- If the operation succeeds but rendering fails, a subsequent request must not accidentally repeat the side effect.

If the session expires or the execution key becomes invalid, the framework may fail to restore the `view-state` to process the event. Handle that case with a session-expired message and guide the user to restart the flow. Never synthesize a fresh execution from old form data as if it were already validated state.

## 8. Testing In-Place Transitions

Tests should verify both flow behavior and the data received by the view. For a search `view-state`, key scenarios include:

1. Send a valid event and verify the service is called with the bound model.
2. Verify execution stays in the same `view-state` after a transition without `to`.
3. Verify results are stored in the right scope and appear in the model on the next render.
4. Send invalid data and verify errors are displayed while the search action does not run.
5. Send another event like `continue` and verify the flow transitions to the next defined state.
6. Re-render the view multiple times and verify `on-render` causes no unintended side effects.
7. If using AJAX, verify requests include the active execution key and responses update the right fragments.
8. Send duplicate events or simulate service errors to confirm business operations are not executed twice.

In integration tests, exercise multiple requests to confirm scopes and executions persist accurately. Unit tests on services remain essential for verifying business rules, whereas flow tests focus on binding, validation, events, states, and rendered data. Do not check only that a page returns HTTP success; verify the flow stays in the expected state and the model holds the expected data.

## 9. When to Update In-Place vs. Transition to Another State?

An in-place transition fits when an action only enriches information or updates data on the current screen. Moving to another state fits when the user genuinely enters a new phase, such as moving from data entry to confirmation, or from search results to an item's detail screen.

Avoid turning every action into an in-place transition just to keep users on one URL. When an event marks a distinct business step, a separate state usually makes the flow easier to read, test, and recover. Conversely, there is no need to invent a new state solely to display filtered results or validation errors for the current form.

When designing, ask three questions: what does the event mean, what data needs to change, and is the user actually leaving the current interaction point? The answers clarify whether an action belongs in an in-place transition, in `on-render`, or in a transition to the next state.

A transition without a target state is a clean way to handle interactions directly inside the active `view-state`. When paired properly with form binding, validation, scopes, and lifecycle actions, an application can update on-screen data while preserving flow progress. If partial UI updates are required, layer AJAX support at the view tier and test the fragment-rendering protocol separately.
