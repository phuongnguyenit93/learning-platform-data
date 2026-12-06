# Retaining Data in `viewScope` Across Interactions in the Same State

In Spring Web Flow, a screen is rarely rendered just once. Users enter data, emit events, receive validation errors, change selections, or request partial UI updates and keep working on that exact same screen. These interactions can generate multiple HTTP requests while the flow stays in the same **view-state**.

**viewScope** is the data scope dedicated to the active view-state. It preserves temporary selections, auxiliary data, and UI state across multiple renders or event handlers within the same state. When the flow leaves the view-state, this scope ends. Understanding that lifecycle helps prevent losing screen state on validation failures, avoid unintended data re-initialization, and determine which data must move to **flowScope** before advancing to the next step.

This lesson belongs to the **View-state** chapter of the **Spring Web Flow** module. The module teaches how to model multi-step web journeys using states, events, transitions, and subflows, while practicing form binding, validation, scope and session management, Spring MVC integration, testing, and flow error recovery.

## 1. Why Does a `view-state` Need to Retain Data?

Suppose a search screen lets users enter a keyword, pick a status, and adjust date filters. The user clicks "Search", but the input is invalid or the system requires another field. The flow returns the same search screen so the user can fix it.

If every render recreated the form from scratch, the entered keyword and filters would vanish. The user would have to re-type them, creating a frustrating experience. Similarly, a product picker screen might need to keep the active tab, currently highlighted item, or temporary selections across multiple interactions.

Putting all of this into **sessionScope** makes the lifetime too broad: multiple flows or screens might accidentally share state. Putting it into **flowScope** keeps data alive longer than needed, even after the user has left that screen. **viewScope** fits data that only needs to live while the current view-state is active.

## 2. Lifecycle and Rules of `viewScope`

`viewScope` is created and bound to a single entry into a view-state. While the flow execution remains in that view-state, data in the scope stays available across subsequent renders and event executions.

Three rules to remember:

1. **On entering the state:** the view-state activates and its `viewScope` is ready to hold data.
2. **While staying in the state:** subsequent requests are processed without leaving the view-state—such as re-rendering on validation errors or handling an on-screen event. `viewScope` data persists.
3. **On leaving the state:** a transition to another state ends the current `viewScope`'s lifecycle. If the flow later returns to that view-state, it is a fresh state entry and view-scoped data is re-initialized.

Conceptual lifecycle diagram:

~~~mermaid
flowchart TD
    A["Flow enters view-state"] --> B["Create / initialize viewScope"]
    B --> C["Render view"]
    C --> D["User emits event"]
    D --> E{"Does flow stay in view-state?"}
    E -->|Yes: validation error or in-place handling| F["Keep viewScope and re-render"]
    F --> C
    E -->|No: transition to another state| G["Leave view-state"]
    G --> H["Destroy viewScope"]
    H --> I["Next state"]
~~~

`viewScope` is tied to the active view-state inside a flow execution, not to a store lasting the entire HTTP session. Nor is it durable storage. Once the state ends, the application should not expect data in this scope to survive for resuming a journey after session expiration or re-login.

## 3. Distinguishing `viewScope` from Other Scopes

Choose a scope by asking: how long does the data need to live, and how broadly is it shared?

| Scope | Lifetime | Good examples |
|---|---|---|
| `requestScope` | Single HTTP request | Temporary info used only while handling the current request |
| `flashScope` | Short-lived data passed across flow processing steps | Status notice after completing an action |
| `viewScope` | While one view-state stays active | Active tab, local filters, temporary picks, screen preview data |
| `flowScope` | Entire flow execution | Data needed across multiple view-states in the same flow |
| `conversationScope` | Conversation spanning related flow executions | Data shared between root flow and subflows |
| `sessionScope` | Across the HTTP session | Preferences or info shared at the session level |

Example in a profile creation journey:

- Search screen keywords and filters needed only while on the search screen: put in `viewScope`.
- Selected profile needed across review and confirmation steps: put in `flowScope`.
- Data shared between the root flow and a subflow: consider `conversationScope`.
- UI preferences shared across journeys in the same session: may belong in `sessionScope`, if business lifecycle genuinely requires it.

Do not pick `flowScope` merely because you want data to survive multiple requests. One view-state can span many requests without its data living for the entire flow. Conversely, if data must be used in the next state, `viewScope` ends too soon; promote that data to a longer-lived scope.

## 4. Initializing Data Once Upon Entering `view-state`

Place initialization logic in `on-entry`. This action runs when the flow enters the state. `on-render` runs every time the view renders, so recreating a form inside `on-render` risks overwriting what the user just entered on re-render.

The example below creates a search form upon entering the view-state:

~~~xml
<view-state id="search" view="search" model="searchForm">
    <on-entry>
        <set name="flowScope.searchForm"
             value="searchService.newSearchForm()" />
        <set name="viewScope.activeTab" value="'basic'" />
        <set name="viewScope.preview" value="null" />
    </on-entry>

    <binder>
        <binding property="keyword" />
        <binding property="status" />
        <binding property="fromDate" />
        <binding property="toDate" />
    </binder>

    <transition on="preview">
        <evaluate expression="searchService.preview(searchForm)"
                  result="viewScope.preview" />
    </transition>

    <transition on="search" to="results">
        <evaluate expression="searchService.search(searchForm)"
                  result="flowScope.searchResults" />
    </transition>

    <transition on="cancel" to="home" />
</view-state>
~~~

In this example:

- `searchService.newSearchForm()` builds the initial model.
- The form model is stored in `flowScope.searchForm` so the view-state binds to the model named `searchForm`.
- `viewScope.activeTab` and `viewScope.preview` hold screen-specific state while the user remains in the search state.
- `binder` declares the form properties allowed for binding. Declare only the UI fields that genuinely need updating.
- When `search` succeeds, the service executes the search and places results in `flowScope.searchResults` for the next state.
- When transitioning to `results` or `home`, the search view-state ends and its `viewScope` is no longer a data store for later steps.

`model="searchForm"` names the model the view-state binds to the view. Here the form model lives in `flowScope`, a common view-state pattern; `viewScope` holds auxiliary values needed only on that screen, such as the selected tab and preview data. Separating these two categories avoids relying on subtle model-resolution details across Web Flow setups.

A JSP view using Spring form tags might look like:

~~~jsp
<form:form modelAttribute="searchForm" method="post">
    <label for="keyword">Keyword</label>
    <form:input path="keyword" id="keyword" />

    <label for="status">Status</label>
    <form:select path="status" id="status">
        <form:option value="" label="All" />
        <form:option value="ACTIVE" label="Active" />
        <form:option value="INACTIVE" label="Inactive" />
    </form:select>

    <button type="submit" name="_eventId_search">Search</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form:form>
~~~

Event names on submit buttons are used by Web Flow to match the corresponding transition. When the view re-renders in the same state, the model is restored from its configured scope; auxiliary states in `viewScope` are also preserved so the UI keeps its exact context.

## 5. Preserving Data When Validation Fails

A classic scenario showing `viewScope`'s value is validation. The user fills out a form and clicks submit, but some data is invalid. The application must show error messages and preserve the valid fields already entered so the user only fixes the problematic fields.

In Spring Web Flow, validation can occur via model binding/validation or a business action using `MessageContext`. When errors exist and the flow continues displaying the current view-state, the state has not ended. Hence `viewScope` data remains intact while that state stays active.

Validation action example:

~~~xml
<view-state id="editProfile" view="profile/edit" model="profileForm">
    <on-entry>
        <set name="flowScope.profileForm"
             value="profileService.newForm(currentUser)" />
    </on-entry>

    <transition on="submit" to="review">
        <evaluate expression="profileService.validate(profileForm, messageContext)" />
    </transition>
</view-state>
~~~

The service can add error messages to `messageContext`. When validation fails and the flow stays in the view-state, `viewScope` keeps auxiliary screen state such as active tabs or expanded sections; the form model continues holding bound values in its configured scope. Once data is valid and the transition to `review` completes, the edit state ends.

Remember not to re-initialize the form inside `on-render`:

~~~xml
<!-- Avoid: each render may create a new form and lose data -->
<on-render>
    <set name="flowScope.profileForm"
         value="profileService.newForm(currentUser)" />
</on-render>
~~~

`on-render` can run many times during a single view-state lifecycle. Reserve it for work that truly needs to run on every render, such as preparing display data for the current render. For default values, prefer `on-entry` or only populate properties when unset.

## 6. Handling Multiple Interactions in the Same `view-state`

A single `view-state` can host multiple interactions before advancing to the next step. For instance, a report configuration screen lets users tweak filters, preview results, change sort order, and finally confirm.

UI state can live in `viewScope`:

~~~xml
<view-state id="configureReport" view="report/configure">
    <on-entry>
        <set name="viewScope.reportOptions"
             value="reportService.defaultOptions()" />
        <set name="viewScope.preview" value="null" />
    </on-entry>

    <transition on="preview">
        <evaluate expression="reportService.preview(viewScope.reportOptions)"
                  result="viewScope.preview" />
    </transition>

    <transition on="reset">
        <set name="viewScope.reportOptions"
             value="reportService.defaultOptions()" />
        <set name="viewScope.preview" value="null" />
    </transition>

    <transition on="continue" to="confirmReport">
        <set name="flowScope.confirmedOptions"
             value="viewScope.reportOptions" />
    </transition>
</view-state>
~~~

Both `preview` and `reset` are handled within the configuration screen. Because they do not target another state, the flow stays in the current view-state and `viewScope` data survives for the next render. `continue` transitions to `confirmReport`; before leaving the state, the transition copies the needed options into `flowScope.confirmedOptions`.

When applying this pattern, verify transition behavior under your Web Flow configuration. If an event moves the flow to another state and returns, that is a new entry into the state; never rely on the old `viewScope` to carry data across that boundary.

## 7. Moving Needed Data to `flowScope` Before Leaving the State

`viewScope` has a short lifecycle tied to the view-state. Before transitioning to another state, identify which data is needed in the next step. Transfer that exact subset to `flowScope` or another suitable scope.

Example:

~~~xml
<transition on="continue" to="review">
    <set name="flowScope.submittedOptions"
         value="viewScope.reportOptions" />
</transition>
~~~

After the transition, `review` can use `flowScope.submittedOptions` without depending on the previous state's `viewScope`.

If the object can still be mutated in the new state, direct assignment makes both scopes point to the same instance during the transition. When you need an immutable snapshot, call a service to construct a DTO or copy containing only the required fields:

~~~xml
<transition on="continue" to="review">
    <evaluate expression="reportService.toReviewCommand(viewScope.reportOptions)"
              result="flowScope.reviewCommand" />
</transition>
~~~

Do not copy the entire form into `flowScope` out of habit. Keep only the fields needed for upcoming steps to minimize data kept longer than necessary.

## 8. Common Design Mistakes

| Practice | Consequence | Fix |
|---|---|---|
| Re-initializing form inside `on-render` | Data lost after every re-render | Initialize inside `on-entry` |
| Placing single-screen data in `flowScope` | Data outlives its need and risks misuse in other states | Use `viewScope` |
| Changing states while expecting old `viewScope` to survive | Data lost in the next step | Copy needed data into `flowScope` before transitioning |
| Putting huge entities or full query results in view scope | Increases memory and execution snapshot overhead | Keep IDs or minimal display data; paginate when needed |
| Allowing binding on all object properties | Users can submit unexpected fields | Declare a binder allowlist and validate in services |
| Treating `viewScope` as a security boundary | Data can still be tampered with in client requests | Enforce authentication, authorization, and business rules on the server |
| Relying on `viewScope` for post-timeout recovery | No data remains to resume | Persist durable drafts if business rules require recovery |

Additionally, watch out for these scenarios:

- **Multiple tabs or stale requests:** users may submit a form rendered from an earlier state. The flow execution key or execution state may have changed. Handle expired executions or invalid events with clear user guidance instead of exposing internal errors.
- **Concurrent requests:** conversation/flow execution locking helps the framework coordinate state access, yet it does not replace database transactions, optimistic versioning, or business idempotency.
- **Sensitive data:** never store passwords, long-lived secret tokens, or sensitive payment credentials in view scope. All data coming from browsers must be re-validated on the server.
- **Subflows:** `viewScope` belongs to the current view-state. If data must be shared between root flow and subflow, use explicit input/output parameters or `conversationScope` by design, rather than assuming a parent state's view scope is accessible inside subflow states.

## 9. Testing Data Retention Within the Same State

A good test proves that data persists while the flow stays in the state and is released when the state ends.

| Scenario | Expected result |
|---|---|
| Enter view-state for the first time | `on-entry` creates model and defaults |
| Initial view render | View receives the expected model and initial values |
| Submit event failing validation | Flow stays in view-state; entered user data is preserved |
| Re-render after error | Error messages render and valid fields are not reset |
| Send in-place events like `preview`/`reset` | `viewScope` attributes stay usable on the next render |
| Transition to another state | Data belonging solely to the view-state is no longer relied upon |
| Re-enter the view-state later | `on-entry` starts a fresh view scope lifecycle |
| Session or execution expires | Application guides user to restart or recover from persistent storage |

You can test using a flow executor with a mocked request context, asserting the current state and scope contents after each event. Spring MVC integration tests should verify form binding, proper event ID submission, re-rendering on error, and state transitions on valid data.

A practical test suite for the search form can follow this sequence:

1. Start the flow and assert the form is initialized.
2. Submit `search` with one invalid field.
3. Assert the flow stays in `search` and valid entered values remain intact.
4. Re-submit after fixing the input.
5. Assert the flow moves to `results` and results are saved in `flowScope`.
6. Return to the search screen via a new transition path and assert the form is recreated for a new lifecycle.

Do not assert only UI markup values. Check both the flow execution state and server-side scopes to catch cases where a view accidentally displays stale data after the flow has moved states.

## 10. Checklist for Choosing and Managing `viewScope` Data

When designing a `view-state`, ask yourself:

1. Does the data serve only the current screen? If yes, consider `viewScope`.
2. When is the data created? Initialize once in `on-entry` if it must survive multiple renders.
3. Which events keep the flow in the current state? Review validation, preview, reset, and other in-place events.
4. Which events leave the state? Move data needed later into `flowScope` or a broader scope before transitioning.
5. Must data survive after the flow or session ends? If yes, save it through the application's persistence layer.
6. Does form binding restrict updatable fields? Use an appropriate binder and re-validate in business services.
7. Have re-renders, stale requests, multiple tabs, and expiration cases been tested?

`viewScope` enables a `view-state` to retain UI state and screen-specific auxiliary data across interactions while the flow remains in the same state. By initializing data at the right time, avoiding resets on every render, and transferring needed data to longer-lived scopes before exiting the state, a Spring Web Flow application keeps form behavior consistent while controlling data lifecycles cleanly.
