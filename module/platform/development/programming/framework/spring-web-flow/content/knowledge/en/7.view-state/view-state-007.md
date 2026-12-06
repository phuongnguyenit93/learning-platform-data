# Handling Multiple Events on the Same Screen

In **Spring Web Flow (SWF)**, a `view-state` is not limited to a single Next button. The same screen can receive multiple events: search, filter, sort, paginate, reset filters, view details, or cancel. Each action is sent as an **event**; the flow selects the matching transition based on the current state.

This lesson belongs to the **View-state** chapter of the `SPRING_WEB_FLOW` module. We will build a catalog search screen with multiple action buttons. Some events only update data and re-render part of the screen; others navigate to another view-state. Through this example, you will learn how to name events, send events from multiple buttons in the same form, use multiple forms on one view, control binding/validation per event, and test every path.

The examples use **Java 17, Spring Framework 6.x, Spring Web Flow 3.x, Spring MVC, and Thymeleaf**. Event-decoding syntax depends on the view technology; the HTML snippets below illustrate Spring MVC/Thymeleaf integration. With JSP, FreeMarker, or JSF, event-firing syntax may differ, while flow definitions can still declare multiple transitions inside the same `view-state`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why a single `view-state` can handle multiple distinct events.
2. Distinguish events that navigate to another state from events handled directly on the same screen.
3. Send events from multiple submit buttons using the `_eventId_<eventId>` naming convention.
4. Choose between named submit buttons, a hidden `_eventId` input, and event-emitting links.
5. Write multiple local transitions inside one `view-state`.
6. Use transitions without `to` to stay in the current state and re-render the view.
7. Update one or more fragments after an Ajax event.
8. Control binding and validation per event via `bind` and `validate`.
9. Combine `on-render`, `viewScope`, and `flowScope` to maintain data.
10. Test individual events, postback data, and resulting states.

Expected outcome:

~~~mermaid
flowchart TD
    A["view-state: search"] --> B["filter"]
    A --> C["nextPage"]
    A --> D["previousPage"]
    A --> E["reset"]
    A --> F["openItem"]
    B --> G["Re-render results, stay in search"]
    C --> G
    D --> G
    E --> G
    F --> H["view-state: details"]
~~~

Five events originate from one screen, yet only `openItem` leaves `search`. The other four operate on displayed data and keep the user in the same view-state.

## 2. One `view-state` Can Receive Many Events

`view-state` defines a step that renders UI and waits for the next request. When the user interacts, the view emits an event back to the flow. A state can declare **one or more `transition` elements**, each matching an event via its `on` attribute.

Example:

~~~xml
<view-state id="search" view="catalog/search">
    <transition on="filter"/>
    <transition on="nextPage"/>
    <transition on="previousPage"/>
    <transition on="reset"/>
    <transition on="openItem" to="details"/>
</view-state>
~~~

| Event | Transition | Result |
| --- | --- | --- |
| `filter` | No `to` | Processes and re-renders the search screen |
| `nextPage` | No `to` | Displays the next page of results |
| `previousPage` | No `to` | Displays the previous page of results |
| `reset` | No `to` | Clears search criteria and re-renders |
| `openItem` | `to="details"` | Leaves the search screen to view details |

Points to remember:

- `on` is the **event name** sent by the view.
- `to` is the **target state ID** in the flow.
- A transition without `to` is an event handler that does not move the flow to another state.
- Each transition is evaluated only while the flow is in that state, except transitions declared at the global level.

A view having many events does not mean each button needs its own controller. The flow definition keeps navigation rules centralized, while the view simply signals what the user chose.

## 3. Choosing Clear Event Names

Event IDs are the contract between views and flow XML. Use short, action-oriented, stable names:

| UI action | Suggested event ID |
| --- | --- |
| Apply search filters | `filter` |
| Go to next page | `nextPage` |
| Go to previous page | `previousPage` |
| Clear search filters | `reset` |
| Open a result row | `openItem` |
| Return to list | `back` |
| Confirm selection | `confirm` |
| Close screen | `close` |

Do not use state names as events when the two concepts mean different things. For example, `details` is the target state, while `openItem` is the event emitted by the user to request opening that state.

Event names should:

- Follow a consistent convention, such as camelCase.
- Describe the action rather than a button's layout position.
- Never contain user-entered data.
- Avoid colliding with form field names in ways that obscure requests.
- Avoid reusing a generic `submit` event for every button when buttons carry distinct business meanings.

## 4. Sending Multiple Events from the Same HTML Form

With Spring MVC views, Web Flow supports named submit buttons. Each button has a name starting with `_eventId_`; the remainder of the name is the event ID.

~~~html
<form method="post"
      th:action="${flowExecutionUrl}"
      th:object="${criteria}">

    <label for="keyword">Keyword</label>
    <input id="keyword" type="search" th:field="*{keyword}">

    <label for="category">Category</label>
    <select id="category" th:field="*{category}">
        <option value="">All</option>
        <option value="BOOK">Book</option>
        <option value="COURSE">Course</option>
    </select>

    <button type="submit" name="_eventId_filter" value="filter">
        Apply
    </button>
    <button type="submit" name="_eventId_nextPage" value="nextPage">
        Next Page
    </button>
    <button type="submit" name="_eventId_previousPage" value="previousPage">
        Previous Page
    </button>
    <button type="submit" name="_eventId_reset" value="reset"
            formnovalidate>
        Reset
    </button>
</form>
~~~

When the user clicks **Apply**, the browser submits a parameter named `_eventId_filter`; Web Flow decodes the event ID as `filter`. Clicking **Next Page** sends `nextPage`.

Only the clicked submit button sends its name/value. Therefore, multiple buttons can share a single form and a single execution URL.

### 4.1. Event ID Comes from the Name, Not the Value

With:

~~~html
<button type="submit" name="_eventId_filter" value="filter">
    Apply
</button>
~~~

The event ID is `filter`, derived from the suffix after `_eventId_` in the **parameter name**. `value="filter"` makes the HTML clearer, but it is not the primary source for determining the event in this decoding mode.

### 4.2. Non-Submit Buttons Do Not Emit Events This Way

~~~html
<!-- This button does not submit the form -->
<button type="button" name="_eventId_filter">Apply</button>
~~~

`type="button"` is merely a UI button. It does not send a request or emit a Web Flow event unless custom JavaScript/Ajax sends the request. To use the standard form mechanism, use `type="submit"`.

### 4.3. Do Not Mix a Fixed Hidden `_eventId` with Named Buttons

Another approach is a hidden field:

~~~html
<input type="hidden" name="_eventId" value="filter">
~~~

Spring MVC view decoding checks for the `_eventId` parameter first; only if absent does it look for parameters starting with `_eventId_`. Consequently, if a form has a hidden `_eventId=filter` alongside a named button `_eventId_reset`, the hidden field can force every request to decode as `filter`.

**Pick one event-signaling mechanism per form.** Use named submit buttons for multi-button forms; a hidden `_eventId` fits forms with only one event.

## 5. Using Multiple Independent Forms on the Same View

Not every action has to share one form. For example, a list page might have:

- One form to filter the list.
- A separate form per row to open details.
- A separate form to export data.

Each form can send its own event:

~~~html
<form method="post" th:action="${flowExecutionUrl}"
      th:object="${criteria}">
    <input type="search" th:field="*{keyword}">
    <button type="submit" name="_eventId_filter">Search</button>
</form>

<div id="resultsPanel">
    <article th:each="item : ${results}">
        <h2 th:text="${item.name}">Item Name</h2>
        <form method="post" th:action="${flowExecutionUrl}">
            <input type="hidden" name="itemId" th:value="${item.id}">
            <button type="submit" name="_eventId_openItem">
                View Details
            </button>
        </form>
    </article>
</div>
~~~

In this example, the filter form submits `criteria` data; the row form submits `itemId` and the `openItem` event. The `openItem` transition can set `bind="false"` so the row form's request does not re-bind the search model.

Never nest an HTML form inside another form. If you need an action button per row, use separate forms or the HTML `form` attribute referencing an appropriate form ID.

## 6. Complete Example: Search Screen with Five Events

Let us create a catalog flow:

1. User opens the search screen.
2. Enters keyword/category and clicks Apply.
3. Clicks Next Page or Previous Page to change result pages.
4. Clicks Reset to clear search criteria.
5. Clicks View Details on a row to move to the details screen.
6. From details, clicks Back to return to search.

### 6.1. Flow XML

Create `src/main/resources/flows/catalog/catalog-flow.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="criteria"
         class="com.example.catalog.SearchCriteria"/>

    <view-state id="search"
                view="catalog/search"
                model="criteria">

        <binder>
            <binding property="keyword"/>
            <binding property="category"/>
            <binding property="page"/>
            <binding property="pageSize"/>
        </binder>

        <on-render>
            <evaluate expression="catalogService.search(criteria)"
                      result="viewScope.results"/>
        </on-render>

        <!-- Event 1: bind and validate search criteria -->
        <transition on="filter">
            <render fragments="searchSummary,resultsPanel,pager"/>
        </transition>

        <!-- Event 2: keep binding, skip validation -->
        <transition on="nextPage" validate="false">
            <evaluate expression="criteria.nextPage()"/>
            <render fragments="resultsPanel,pager"/>
        </transition>

        <!-- Event 3: keep binding, skip validation -->
        <transition on="previousPage" validate="false">
            <evaluate expression="criteria.previousPage()"/>
            <render fragments="resultsPanel,pager"/>
        </transition>

        <!-- Event 4: do not bind old form data -->
        <transition on="reset" bind="false">
            <evaluate expression="criteria.reset()"/>
            <render fragments="searchForm,searchSummary,resultsPanel,pager"/>
        </transition>

        <!-- Event 5: leave search screen to view details -->
        <transition on="openItem" to="details" bind="false">
            <evaluate expression="catalogService.findById(requestParameters.itemId)"
                      result="flowScope.selectedItem"/>
        </transition>
    </view-state>

    <view-state id="details" view="catalog/details">
        <transition on="back" to="search" validate="false"/>
    </view-state>
</flow>
~~~

The `filter`, `nextPage`, `previousPage`, and `reset` transitions have no `to`, so they handle events inside `search` and re-render the view/fragments. The `openItem` transition has `to="details"`, so the flow exits `search` and moves to the details state.

`criteria` is a flow variable, living across states in the same flow execution. `viewScope.results` holds result data for the active view and refreshes on each render. When the user returns to `search`, `on-render` re-queries data using the current `criteria`.

### 6.2. Search Model

~~~java
package com.example.catalog;

import java.io.Serializable;

public class SearchCriteria implements Serializable {
    private static final long serialVersionUID = 1L;

    private String keyword;
    private String category;
    private int page = 0;
    private int pageSize = 10;

    public String getKeyword() { return keyword; }
    public void setKeyword(String keyword) { this.keyword = keyword; }

    public String getCategory() { return category; }
    public void setCategory(String category) { this.category = category; }

    public int getPage() { return page; }
    public void setPage(int page) { this.page = Math.max(0, page); }

    public int getPageSize() { return pageSize; }
    public void setPageSize(int pageSize) {
        this.pageSize = Math.max(1, Math.min(pageSize, 100));
    }

    public void nextPage() {
        page++;
    }

    public void previousPage() {
        page = Math.max(0, page - 1);
    }

    public void reset() {
        keyword = null;
        category = null;
        page = 0;
        pageSize = 10;
    }
}
~~~

This is an illustrative model. In a real application, the server must still validate `page`/`pageSize` and constrain queries. Never trust hidden field values or client inputs simply because the binder populated the model.

### 6.3. Search View with Events

Create `templates/catalog/search.html`:

~~~html
<!DOCTYPE html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <title>Catalog Search</title>
</head>
<body>
    <h1>Catalog Search</h1>

    <form id="searchForm" method="post"
          th:action="${flowExecutionUrl}"
          th:object="${criteria}">
        <label for="keyword">Keyword</label>
        <input id="keyword" type="search" th:field="*{keyword}">

        <label for="category">Category</label>
        <select id="category" th:field="*{category}">
            <option value="">All</option>
            <option value="BOOK">Book</option>
            <option value="COURSE">Course</option>
        </select>

        <button type="submit" name="_eventId_filter">Apply</button>
        <button type="submit" name="_eventId_reset"
                formnovalidate>Reset</button>
    </form>

    <section id="searchSummary">
        <p>Matching results list.</p>
    </section>

    <section id="resultsPanel">
        <article th:each="item : ${results}">
            <h2 th:text="${item.name}">Item Name</h2>
            <p th:text="${item.description}">Description</p>

            <form method="post" th:action="${flowExecutionUrl}">
                <input type="hidden" name="itemId" th:value="${item.id}">
                <button type="submit" name="_eventId_openItem">
                    View Details
                </button>
            </form>
        </article>
    </section>

    <nav id="pager" aria-label="Pagination">
        <form method="post" th:action="${flowExecutionUrl}"
              th:object="${criteria}">
            <button type="submit" name="_eventId_previousPage"
                    th:disabled="*{page == 0}">
                Previous Page
            </button>
            <span th:text="*{page + 1}">1</span>
            <button type="submit" name="_eventId_nextPage">
                Next Page
            </button>
        </form>
    </nav>
</body>
</html>
~~~

In this example, `results` is placed in view scope by `on-render`. `criteria` is a flow variable, so both the filter form and pagination form can read the model. Each form has its own event; the details form also submits `itemId`.

If Spring Security CSRF protection is enabled, every POST form needs a valid token. Thymeleaf/Spring Security integration can auto-inject the token when using `th:action`; inspect the rendered HTML instead of assuming the token is always present.

### 6.4. Details View

Create `templates/catalog/details.html`:

~~~html
<!DOCTYPE html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <title>Details</title>
</head>
<body>
    <h1 th:text="${selectedItem.name}">Item Name</h1>
    <p th:text="${selectedItem.description}">Detailed description</p>

    <form method="post" th:action="${flowExecutionUrl}">
        <button type="submit" name="_eventId_back">Back to Results</button>
    </form>
</body>
</html>
~~~

The flow variable `selectedItem` is populated when the `openItem` event runs. In a real application, `catalogService.findById` must verify that the record exists and the user is authorized to view it.

## 7. Targeted Transitions vs. Targetless Event Handlers

The two transition types have distinct meanings:

| Characteristic | With `to` | Without `to` |
| --- | --- | --- |
| Changes state? | Yes | No |
| Current view-state | Exited | Retained |
| `viewScope` | Destroyed upon exit | Continues to live |
| Render | Target state's view | Current view or fragments |
| Example | `openItem` → `details` | `nextPage`, `reset` |

### 7.1. Event Handlers

A transition without a target is called an **event handler**:

~~~xml
<transition on="nextPage">
    <evaluate expression="criteria.nextPage()"/>
</transition>
~~~

An event handler executes its actions and then re-renders the current view. If `<render fragments="..."/>` is omitted, the current view is re-rendered according to your view integration setup.

### 7.2. When Should You Stay in the Same State?

Use an event handler when the action only modifies data on the same screen:

- Filtering results.
- Paginating.
- Sorting lists.
- Expanding/collapsing sections.
- Recalculating totals or previews.
- Clearing filters and displaying default results.

If an action requires a new screen, a dedicated processing flow, or ending the flow, use a targeted transition.

### 7.3. Do Not Use a Self-Transition Just to Re-Render

You can declare a transition pointing back to the current state itself, but that behaves differently from a targetless event handler: the flow exits and re-enters the state. `viewScope` and `on-entry`/`on-render` lifecycles can re-run per state entry. If you only need to update part of the page, a targetless event handler usually expresses the intent more cleanly.

## 8. Rendering Fragments After an Event

When an event only changes part of a screen, `<render>` asks Web Flow to render one or more fragments:

~~~xml
<transition on="nextPage" validate="false">
    <evaluate expression="criteria.nextPage()"/>
    <render fragments="resultsPanel,pager"/>
</transition>
~~~

`fragments` references element IDs in the view:

~~~html
<section id="resultsPanel">
    <!-- Search results -->
</section>

<nav id="pager">
    <!-- Pagination controls -->
</nav>
~~~

Fragment names must match IDs in the template. Multiple IDs can be listed, separated by commas. This mechanism is typically paired with Ajax to update only the needed regions.

### 8.1. Ajax Events vs. Regular Submit Events

- With properly integrated Ajax requests, Web Flow can return only the requested fragments for the client to update.
- With non-Ajax requests, the flow can re-render the current view according to the configured redirect/render behavior.
- Adding `<render>` in XML does not generate JavaScript or automatically turn a button into an Ajax request.

Verify your project's Ajax handler and view factory. Marking Ajax requests and extracting fragments differ across Thymeleaf, JSP, and JSF.

### 8.2. `on-render` Re-Runs When Fragments Are Rendered

`on-render` runs on the initial render and subsequent renders, including refreshes and partial re-renders. Therefore:

- You can put read queries and `viewScope` updates there.
- You should not put writes, sending emails, charging payments, or creating orders in `on-render`.
- Render actions should be safe to run repeatedly.
- If data was already computed inside a transition, consider storing it in scope to avoid duplicate queries.

## 9. Controlling Binding and Validation Per Button

When a `view-state` declares `model`, Web Flow binds form data into the model when receiving a view event. After binding, validation runs if enabled and a matching validator exists. Each transition can override these two steps.

| Configuration | Binding | Validation | Use case |
| --- | --- | --- | --- |
| Default | Yes | Yes | Applying filters or continuing with entered input |
| `bind="false"` | No | No | Reset/cancel without capturing current form input |
| `validate="false"` | Yes | No | Pagination or going back while preserving entered data |

### 9.1. Filter: Normal Binding and Validation

~~~xml
<transition on="filter">
    <render fragments="resultsPanel,pager"/>
</transition>
~~~

The `filter` event reads fields from the form, binds them to `criteria`, and validates the input. If binding/validation fails, Web Flow re-renders the view so the user can fix errors.

### 9.2. Pagination: Bind Without Validation

~~~xml
<transition on="nextPage" validate="false">
    <evaluate expression="criteria.nextPage()"/>
    <render fragments="resultsPanel,pager"/>
</transition>
~~~

Users might be in the middle of typing an incomplete keyword and still want to go to the next page or go back. `validate="false"` skips validation for this event while still binding form inputs.

### 9.3. Reset: Skip Both Binding and Validation

~~~xml
<transition on="reset" bind="false">
    <evaluate expression="criteria.reset()"/>
    <render fragments="searchForm,searchSummary,resultsPanel,pager"/>
</transition>
~~~

Without `bind="false"`, values the user just typed could be bound before the reset action runs. For a reset button meant to discard current form input, skipping binding makes the behavior clearer.

### 9.4. Allowlist Only Necessary Fields for Binding

If `<binder>` is omitted, public properties of the model may be eligible for binding. On a multi-event screen, this matters especially because any event with binding enabled can receive request parameters.

Declare the allowed property list:

~~~xml
<view-state id="search" model="criteria">
    <binder>
        <binding property="keyword"/>
        <binding property="category"/>
        <binding property="page"/>
        <binding property="pageSize"/>
    </binder>
</view-state>
~~~

Do not add `ownerId`, `role`, `price`, `approved`, or privileged fields to a form model just for display convenience. `bind="false"`/`validate="false"` do not replace authorization or service-layer validation.

## 10. Transition Actions and Execution Order

A transition can contain one or more actions before completing. An action can:

- Update the model or criteria.
- Call a service to read data.
- Check business preconditions.
- Add messages to `messageContext`.
- Return a result allowing or blocking the transition.

Example confirmation event for a selection:

~~~xml
<transition on="confirm" to="completed">
    <evaluate expression="catalogActions.confirmSelection(
        criteria, messageContext)"/>
</transition>
~~~

A Java method returning `boolean` can control whether the transition continues:

~~~java
public boolean confirmSelection(
        SearchCriteria criteria,
        MessageContext messages) {
    if (!selectionIsStillAvailable(criteria)) {
        messages.addMessage(new MessageBuilder()
            .error()
            .defaultText("Selection is no longer available. Please choose again.")
            .build());
        return false;
    }
    return true;
}
~~~

`true` lets the transition run; `false` prevents leaving the view-state and re-renders the view. For methods returning `String`, outcomes `success`, `yes`, or `true` allow the transition; other values halt it.

### 10.1. Sequential Multiple Actions

If a transition declares multiple actions, they run in order. If an action returns an error outcome, remaining actions in the chain do not execute. When multiple steps must always be coordinated together, combine them into one facade method instead of splitting them into separate actions.

### 10.2. Avoid Side Effects in Repeatable Event Handlers

`filter`, `nextPage`, `previousPage`, and `reset` events can be re-sent on refresh, retry, or rapid clicks. Keep them limited to updating criteria and reading data. For writes such as creating orders, charging payments, or sending notifications, enforce transactions and idempotency in the service/database layer.

## 11. Global Transitions When Events Are Shared Across Screens

If an event has the exact same meaning on every view, declare `global-transitions`:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <global-transitions>
        <transition on="help" to="help"/>
        <transition on="logout" to="logout"/>
    </global-transitions>

    <view-state id="search" view="catalog/search">
        <transition on="filter"/>
    </view-state>

    <view-state id="details" view="catalog/details">
        <transition on="back" to="search"/>
    </view-state>

    <end-state id="help" view="common/help"/>
    <end-state id="logout"/>
</flow>
~~~

Global transitions are typically used for shared menu actions like help or logout. Do not use a global transition merely because two screens share a button label. If `cancel` on the search screen means closing the flow, whereas `cancel` on the confirmation screen means going back to edit, declare local transitions to express the exact semantics.

A global transition inside a flow only routes within the flow; it does not automatically replace Spring Security logout or clear the HTTP session.

## 12. `viewScope` and `flowScope` on a Multi-Event Screen

A `view-state` creates `viewScope` upon entry and destroys it upon exit. This scope fits data serving multiple requests on the same screen, especially Ajax updates.

| Scope | Lifetime | Example |
| --- | --- | --- |
| `requestScope` | Single request | Temporary info for one render |
| `viewScope` | Within one view-state | Display results, auxiliary fragment data |
| `flowScope` | Within one flow execution | Search criteria kept when opening details and returning |
| `conversationScope` | Across related parent/subflows | Data shared within a larger workflow |

In our example:

- `criteria` lives in flow scope to preserve keyword/category when moving from `search` to `details`.
- `viewScope.results` holds result data for the active view and refreshes on every render.
- `on-render` reloads `results` based on `criteria` after each event that remains in the view-state.

If `criteria` is declared inside `view-state` using `<var>`, it lives only for that view-state and is discarded upon transitioning to another state. Choose scope by data lifetime, not just code placement.

## 13. Common Mistakes When Handling Multiple Events

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Clicking button emits no event | Button is `type="button"` or does not submit form | Use a submit button or an Ajax request emitting the event |
| Always runs the same event regardless of button | Fixed hidden `_eventId` in the form | Pick one mechanism; remove hidden field when using named buttons |
| Event does not match transition | `_eventId_...` differs from `on="..."` | Match spelling and case exactly |
| Event sent but ignored | Current state lacks a matching transition | Check current state and `global-transitions` |
| Pagination blocked by validation | Transition lacks `validate="false"` | Disable validation on pagination if appropriate |
| Reset still keeps newly typed values | Binding ran before the reset action | Add `bind="false"` to reset |
| Opening details loses filters | Criteria stored in `viewScope` | Move criteria to `flowScope` |
| Ajax returns the full page | Request not recognized as Ajax or fragments not configured | Check `AjaxHandler`/view factory and fragment IDs |
| Fragment fails to update | ID in `render fragments` mismatches HTML | Verify exact element IDs |
| Queries run too often | `on-render` re-runs on every render | Keep render actions read-only and optimize queries |
| One event writes data twice | Non-idempotent side effect | Guard in service/database |
| Unintended field gets bound | Binder not restricted | Declare property allowlist |
| Later transition action does not run | Earlier action returned an error outcome | Check order and group logic in a facade |
| Disabled button still triggers request | Relying only on UI state | Re-verify preconditions on the server |

### 13.1. Step-by-Step Diagnosis Order

When a button does not produce the expected behavior:

1. Check whether the button actually sends an HTTP request.
2. Inspect request parameters for `_eventId` or `_eventId_<name>`.
3. Confirm the view technology decodes events using the expected convention.
4. Determine which state the flow is currently in.
5. Check whether that state has a transition whose `on` matches the event.
6. Check for binding or validation errors.
7. Check whether a transition action returned an outcome preventing continuation.
8. If the state stayed the same, inspect `render` and fragment IDs.
9. If the state changed, inspect the target state's view and execution URL.

Do not edit templates before confirming the event was received properly by Web Flow.

## 14. Testing Multiple Events on the Same `view-state`

Spring Web Flow provides `AbstractXmlFlowExecutionTests` to test flow XML. You can use `MockExternalContext#setEventId(...)` to fire events and assert the state after the flow resumes.

### 14.1. Testing an Event That Stays in the Same State

Test skeleton example:

~~~java
public void testNextPageKeepsSearchState() {
    setCurrentState("search");

    getFlowScope().put("criteria", new SearchCriteria());

    MockExternalContext context = new MockExternalContext();
    context.setEventId("nextPage");
    resumeFlow(context);

    assertCurrentStateEquals("search");
}
~~~

This test verifies that `nextPage` is a targetless event handler. You can add assertions verifying `criteria.page` incremented and the search service was called with the new page.

### 14.2. Testing an Event That Navigates to Another State

~~~java
public void testOpenItemGoesToDetails() {
    setCurrentState("search");

    MockExternalContext context = new MockExternalContext();
    context.setEventId("openItem");
    context.putRequestParameter("itemId", "42");
    resumeFlow(context);

    assertCurrentStateEquals("details");
}
~~~

This illustrates a targeted event. In a real test, register a stub `catalogService` in the flow builder context to supply the item with that ID.

### 14.3. Test Matrix

| ID | State | Event | Verification target |
| --- | --- | --- | --- |
| V01 | Start | Open flow | Enters `search`, renders initial results |
| V02 | search | `filter` | Binds model, validates, renders results |
| V03 | search | `nextPage` | Increments page, stays in `search` |
| V04 | search | `previousPage` | Decrements page, never below 0 |
| V05 | search | `reset` | Skips binding, resets criteria, re-renders |
| V06 | search | `openItem` | Transitions to `details` |
| V07 | details | `back` | Returns to `search`, keeps criteria |
| V08 | search | Unknown event | Does not transition unexpectedly |
| V09 | search | `filter` with invalid data | Renders errors, does not use invalid criteria |
| V10 | search | `nextPage` with incomplete field | Skips validation while still binding |
| V11 | search | `reset` on invalid form | Reset still runs when `bind=false` |
| V12 | search | `filter` sent twice | Produces no duplicate write side effects |
| V13 | search | Ajax `nextPage` | Updates only requested fragments |
| V14 | search | Wrong fragment ID | Test detects missing fragment update |
| V15 | search | Both hidden `_eventId` and named button present | Verify actual event decoding and eliminate conflict |
| V16 | details | Global event `help` | Global transition works |
| V17 | search | Field outside binder | Non-allowlisted properties remain unbound |
| V18 | search | `on-render` re-runs | View data loads properly without side effects |

### 14.4. Flow Tests vs. HTTP Tests

Flow tests verify the state machine and event handling. To confirm the browser/Thymeleaf template sends the right parameters, add MVC/HTTP integration tests:

- GET the start URL and check the rendered view.
- Verify HTML contains the right named buttons and action URL.
- POST each button and verify the decoded event.
- If CSRF is enabled, submit a valid token in tests.
- Check fragment responses with the real Ajax handler.
- Check preserved form inputs and validation messages.

## 15. Practice Exercises

### Exercise A — Add Sort Buttons

Add "Price Ascending" and "Price Descending" buttons on the same screen. Emit `sortAscending` and `sortDescending`, declare two transitions without `to`, update `criteria.sort`, and re-render `resultsPanel`.

**Done when:** both buttons stay in `search` and results appear in the right order.

### Exercise B — Add a Clear Keyword Event

Add a "Clear Keyword" button using `clearKeyword`. Use `validate="false"` if you want to bind other fields while skipping validation, or `bind="false"` if you want to ignore postback data and clear the keyword via action. Explain your choice.

**Done when:** remaining fields behave according to user intent.

### Exercise C — Two Forms on One View

Keep the filter form separate and add a form on each result row to open details. Verify that submitting a row form does not accidentally re-bind the search model.

**Done when:** `openItem` receives the right ID and `criteria` remains intact.

### Exercise D — Ajax Fragments

Switch pagination to Ajax. The targetless `nextPage` transition invokes the page-increment action and renders `resultsPanel,pager`. Verify the outer header/layout is not replaced.

**Done when:** the flow stays in `search` and only the requested fragments update.

### Exercise E — Verify Event Names

Rename button `_eventId_filter` to `_eventId_applyFilter` without updating XML yet. Observe the request and error. Then align `on="applyFilter"` and re-test.

**Done when:** you can explain why event names must match transitions.

### Exercise F — Per-Event Validation

Add a validator for `filter`, while letting `nextPage` skip validation. Test when a user has typed an incomplete keyword and clicks Next Page.

**Done when:** binding/validation follow each transition, without disabling validation for events that require checks.

## 16. Checklist When Designing a Multi-Event View

- [ ] Every button has a clear, stable event ID.
- [ ] Named submit buttons use the `_eventId_` prefix properly.
- [ ] Multi-button forms do not include a fixed hidden `_eventId` that overrides events.
- [ ] Every form posts to `flowExecutionUrl`.
- [ ] No nested HTML forms.
- [ ] Every event is declared in the current state or `global-transitions`.
- [ ] In-screen events use targetless transitions.
- [ ] Navigating events point to valid target states.
- [ ] Binding/validation settings are chosen per button intent.
- [ ] Binder restricts updatable properties.
- [ ] `viewScope` and `flowScope` match data lifetimes.
- [ ] `on-render` performs only operations safe for repeated renders.
- [ ] Fragment IDs in XML match template IDs.
- [ ] Ajax integration is configured and tested end-to-end.
- [ ] Transition actions have clear ordering and error handling.
- [ ] Side effects are protected by transactions and idempotency.
- [ ] Server checks permissions and data rather than relying on hidden/disabled buttons.
- [ ] Tests cover all events, error branches, and real HTTP requests.

## 17. Self-Check Questions

**1. How many transitions can a `view-state` have?** It can have multiple transitions, each handling a different event.

**2. How does a named button send an event?** Web Flow looks for a request parameter starting with `_eventId_` and uses the remainder as the event ID.

**3. When should you use a hidden `_eventId`?** When a form emits only a single event; avoid combining it with named buttons in the same form.

**4. What does a transition without `to` do?** Handles the event while staying in the same state, then re-renders the view or fragments.

**5. What value does `render fragments` take?** Element IDs in the view to update; multiple IDs can be comma-separated.

**6. How does `bind="false"` differ from `validate="false"`?** `bind="false"` skips both binding and validation; `validate="false"` still binds while skipping validation.

**7. Does `on-render` run again when rendering fragments?** Yes; render actions execute on initial render as well as refreshes and partial re-renders.

**8. When should you use `flowScope` instead of `viewScope`?** When data must survive across multiple view-states; `viewScope` is destroyed when leaving the view-state.

**9. Which events fit global transitions?** Events with the exact same meaning across every view, such as help or logout.

**10. Why should write operations not go into `on-render`?** Because rendering can execute repeatedly due to refreshes or Ajax, easily duplicating side effects.

## 18. References

1. [Spring Web Flow 3.0.2 Reference — Defining View Transitions](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/) — transition actions, global transitions, event handlers, and fragment rendering.
2. [Spring Web Flow 3.0.2 Reference — Signaling an Event from a View](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/) — named HTML buttons, hidden event parameters, and link events.
3. [Spring Web Flow 3.0.2 Reference — Binding to a Model](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/) — view-to-model binding and validation lifecycle.
4. [Spring Web Flow 3.0.2 Reference — Suppressing Binding and Validation](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/) — `bind="false"` and `validate="false"`.
5. [Spring Web Flow 3.0.2 Reference — View Scope](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/) — `viewScope` lifecycle and variables inside `view-state`.
6. [Spring Web Flow 3.0.2 Reference — Testing Flows](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/) — `AbstractXmlFlowExecutionTests`, `MockExternalContext`, and testing events.

**Key takeaway:** A single `view-state` can receive multiple events from multiple buttons or multiple forms. A transition with `to` navigates to another state; a transition without `to` handles the event right on the screen and can re-render one or more fragments. Choosing the right event IDs, binding/validation settings, scopes, and render lifecycle lets one screen handle many actions while keeping the flow clear and testable.
