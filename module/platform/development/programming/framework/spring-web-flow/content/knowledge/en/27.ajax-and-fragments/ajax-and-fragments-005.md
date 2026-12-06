# Same-State Transitions for Updating Data

## 1. The Problem: Updating Results Without Leaving the Current Screen

In **Spring Web Flow (SWF)**, a `view-state` typically displays a screen and waits for the user to fire an event. Once the event is processed, the flow can transition to another state or **stay in the current state** to update data and re-render part of the UI.

For example, a hotel room search page has:

- A form for entering city, check-in/check-out dates, and number of guests.
- A matching room list region.
- **Search**, **Previous Page**, and **Next Page** buttons.
- An error message or result count area.

The user wants to click Next Page and update only the results list. The form, page heading, and surrounding regions remain untouched. This fits a **same-state transition** combined with **partial rendering**.

Spring Web Flow provides two mechanisms on the flow side:

1. **Event handler:** declare a transition without a `to` attribute. The flow processes the event while staying in the current view-state.
2. **Render action:** use `<render fragments="..."/>` inside the transition to request re-rendering one or more view fragments.

When the request is sent via Ajax and the view infrastructure supports fragment rendering, the browser receives the HTML of the updated region and replaces the matching area on the page. Without Ajax, the same event can still be processed as a regular form submission, and the page is re-rendered according to Web Flow's navigation policy.

**Lesson goal:** understand the boundary between state transitions, Ajax requests, and fragment renderers; build a paginated search page; preserve execution and data across requests; and test both the Ajax flow and the non-JavaScript fallback.

## 2. What Is a Same-State Transition?

A transition inside a view-state can simply process an event and its actions without transitioning to another state:

```xml
<view-state id="searchResults" view="search">
    <transition on="next">
        <evaluate expression="searchCriteria.nextPage()" />
        <render fragments="searchResultsFragment" />
    </transition>
</view-state>
```

The transition above has no `to="..."`. It is an **event handler** of the `searchResults` view-state. After handling the `next` event, the flow remains in `searchResults` and requests rendering the `searchResultsFragment` fragment.

Compare:

```xml
<!-- Transition to another view-state -->
<transition on="proceed" to="reviewBooking" />

<!-- Stay in the current view-state -->
<transition on="next">
    <evaluate expression="searchCriteria.nextPage()" />
    <render fragments="searchResultsFragment" />
</transition>
```

| Characteristic | Transition with `to` | Transition without `to` |
| --- | --- | --- |
| Post-processing state | Moves to target state | Remains current state |
| Common use cases | Next step, review, completion | Searching, pagination, filtering, refreshing a data region |
| Rendered view | Target state's view | Current view or requested fragments |
| Suitable for single-region Ajax updates | Possible, though not the primary purpose of same-state handlers | Very well suited |
| Example | `enterDetails → review` | `searchResults → searchResults` |

**A transition without `to` does not automatically render only part of the page.** Without `<render>`, Web Flow may re-render the entire current view. For partial rendering, you must specify the fragments and configure view/Ajax integration accordingly.

### 2.1. Event Handlers Still Execute Flow Processing

A same-state transition does not bypass the flow engine. The request still needs to:

- Be sent to the right flow execution via its continuation URL.
- Carry an event ID matching the transition.
- Pass through binding/validation if the view-state has a model and the transition permits it.
- Execute actions inside the transition in declaration order.
- Update scopes, then render the view/fragments.

The difference is that the flow **does not leave the current view-state**. Thus, variables in `viewScope` remain in the same view-state lifecycle; they are not destroyed as when exiting a state.

### 2.2. When Should You Use It?

Same-state transitions are useful for:

- Searching and filtering data.
- Paginating lists.
- Sorting results by price, date, or name.
- Refreshing inventory status or seat availability.
- Updating displayed messages, counts, or totals.
- Checking a condition and showing errors directly on the current screen.

If an event must move the user to a new business step—such as from data entry to confirmation—use a transition with `to`. Do not collapse an entire process into a single state just to avoid page reloads.

## 3. Which Part of the View Is a Fragment?

A **fragment** is a region that can be rendered independently by the active view technology. On the browser side, the returned HTML replaces part of the existing DOM.

Search page example:

```text
Search page
├── searchForm
│   ├── city
│   ├── checkIn / checkOut
│   └── Search button
├── searchSummary
└── searchResultsFragment
    ├── result count
    ├── hotel list
    └── pagination controls
```

When the user changes pages, only `searchResultsFragment` needs to update. The search form does not need to change.

### 3.1. Fragment IDs Are Interpreted at the View Renderer Layer

In the flow:

```xml
<render fragments="searchResultsFragment" />
```

`searchResultsFragment` is **a fragment identifier that the view technology/integration must recognize**. Do not assume it is always an arbitrary HTML DOM ID:

- With Spring MVC integration using Tiles, a fragment usually corresponds to an **attribute name** in a Tiles definition.
- With JSF, partial rendering can use JSF component IDs.
- With another templating engine, you need a view implementation/resolver that supports extracting and rendering template parts.

An HTML `<div id="searchResultsFragment">` tag helps the browser locate the region to replace, yet **merely adding an id attribute does not automatically make a JSP renderer return that region on its own**.

### 3.2. Multiple Fragments

You can request rendering multiple fragments by separating names with commas:

```xml
<render fragments="searchResultsFragment,searchSummary" />
```

For example, after filtering, both the list and the result count change. Select the right fragments to update to avoid re-sending a large layout or losing state in unrelated areas.

## 4. Complete Example: Hotel Search and Pagination

Suppose the application has:

- `SearchCriteria`: form model holding city, keyword, and page number.
- `hotelSearchService`: search service.
- View `hotels/search`.
- Results fragment `searchResultsFragment`.

### 4.1. Form Model

```java
public class SearchCriteria {

    private String city;
    private String keyword;
    private int page = 0;
    private int pageSize = 10;

    public String getCity() {
        return city;
    }
    public void setCity(String city) {
        this.city = city;
    }
    public String getKeyword() {
        return keyword;
    }
    public void setKeyword(String keyword) {
        this.keyword = keyword;
    }
    public int getPage() {
        return page;
    }
    public void setPage(int page) {
        this.page = page;
    }
    public int getPageSize() {
        return pageSize;
    }
    public void setPageSize(int pageSize) {
        this.pageSize = pageSize;
    }
    public void resetPage() {
        this.page = 0;
    }
    public void nextPage() {
        this.page++;
    }
    public void previousPage() {
        this.page = Math.max(0, this.page - 1);
    }
}
```

This is an illustrative form model. In a real application, do not trust `pageSize` or `page` sent by the client. You can bind only `city` and `keyword`, keeping page/pageSize in scope or bounding values in the service. The service must verify the page is within valid bounds and enforce page size limits.

### 4.2. Flow XML

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="searchCriteria"
         class="com.example.hotels.SearchCriteria" />

    <view-state id="searchResults"
                view="hotels/search"
                model="searchCriteria">

        <!-- Runs on initial render and also when re-rendering fragments. -->
        <on-render>
            <evaluate
                expression="hotelSearchService.search(searchCriteria)"
                result="viewScope.results" />
        </on-render>

        <!-- Binds new inputs, skips full model validation. -->
        <transition on="search" validate="false">
            <evaluate expression="searchCriteria.resetPage()" />
            <render fragments="searchResultsFragment,searchSummary" />
        </transition>

        <transition on="next" bind="false" validate="false">
            <evaluate expression="searchCriteria.nextPage()" />
            <render fragments="searchResultsFragment,searchSummary" />
        </transition>

        <transition on="previous" bind="false" validate="false">
            <evaluate expression="searchCriteria.previousPage()" />
            <render fragments="searchResultsFragment,searchSummary" />
        </transition>
    </view-state>
</flow>
```

Explanation:

1. `<var>` creates `searchCriteria` for the flow execution.
2. `model="searchCriteria"` allows form data to bind to the model on view events.
3. `<on-render>` loads results before the view renders. It runs on the first render and subsequent renders, including partial rendering.
4. The `search` event binds new inputs, resets the page to 0, and requests rendering two fragments.
5. `next`/`previous` only change the page; `bind="false"` avoids unnecessarily re-binding form data from pagination buttons.
6. Transitions without `to` keep the flow in the `searchResults` state.

**Watch out for querying twice:** the example puts the `hotelSearchService.search(...)` call in `on-render`. Because `on-render` runs before every render, transitions only mutate criteria and invoke `<render>`. Do not call the same service again inside a transition unless there is a specific reason, otherwise an Ajax event could query twice.

If you want full form data validation during search, configure an appropriate validator rather than turning off validation arbitrarily. `validate="false"` skips model validation on the transition; binding still runs. Checking permissions, query limits, and inputs in the service remains necessary.

### 4.3. Processing Diagram

```mermaid
sequenceDiagram
    participant U as Browser
    participant F as Spring Web Flow
    participant S as hotelSearchService
    participant V as View renderer

    U->>F: GET /hotels (launch)
    F->>S: search(default criteria)
    S-->>F: Result page
    F->>V: Render search page
    V-->>U: Full HTML
    U->>F: Ajax POST continuation URL + next event
    F->>F: Update criteria.page
    F->>S: search(new page criteria) via on-render
    S-->>F: New result page
    F->>V: Render searchResultsFragment
    V-->>U: HTML fragment
    U->>U: Replace results region in DOM
```

The diagram depicts the same flow execution across multiple requests. Ajax requests must still carry the proper **continuation URL/execution key** and the user's session cookie. Ajax only changes how content is sent/received on the browser side; it does not bypass the flow engine.

## 5. Rendering Fragments in the View Layer

The flow requests rendering fragments named `searchResultsFragment` and `searchSummary`. The view must declare corresponding parts using the composition mechanism employed by the view resolver.

### 5.1. Illustrative JSP Structure

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>

<section id="searchForm">
    <form:form id="hotelSearchForm"
               modelAttribute="searchCriteria"
               method="post"
               action="${flowExecutionUrl}">
        <label for="city">City</label>
        <form:input path="city" id="city" />

        <label for="keyword">Keyword</label>
        <form:input path="keyword" id="keyword" />

        <button type="submit"
                id="searchButton"
                name="_eventId_search"
                value="search">
            Search
        </button>
    </form:form>
</section>

<section id="searchSummary">
    <p>
        <c:out value="${viewScope.results.totalElements}" />
        matching results
    </p>
</section>

<section id="searchResultsFragment">
    <c:forEach items="${viewScope.results.content}" var="hotel">
        <article>
            <h2><c:out value="${hotel.name}" /></h2>
            <p><c:out value="${hotel.city}" /></p>
        </article>
    </c:forEach>

    <form method="post" action="${flowExecutionUrl}">
        <button type="submit"
                name="_eventId_previous"
                value="previous">
            Previous Page
        </button>
        <button type="submit"
                name="_eventId_next"
                value="next">
            Next Page
        </button>
    </form>
</section>
```

The JSP above illustrates data structure and events. In a **Tiles** configuration, the layout can be split into separate attributes; attribute names used to render fragments must match those in `<render fragments="..."/>`. If the view resolver only renders a full JSP without fragment extraction support, putting `id` on `<section>` is not enough for the server to return that section alone.

### 5.2. Composition Example with Tiles

A Tiles structure can divide the page into parts:

```xml
<definition name="hotels/search" extends="standardLayout">
    <put-attribute name="body" value="hotels/searchBody" />
</definition>

<definition name="hotels/searchBody"
            template="/WEB-INF/jsp/hotels/search.jsp">
    <put-attribute name="searchForm"
                   value="/WEB-INF/jsp/hotels/searchForm.jsp" />
    <put-attribute name="searchSummary"
                   value="/WEB-INF/jsp/hotels/searchSummary.jsp" />
    <put-attribute name="searchResultsFragment"
                   value="/WEB-INF/jsp/hotels/searchResults.jsp" />
</definition>
```

In this model, `searchSummary` and `searchResultsFragment` are parts recognized by the composition engine. The view resolver/Ajax view implementation must be configured to return the right attributes when a request is Ajax. With Spring MVC + Web Flow, the Spring Web Flow docs show examples using `AjaxUrlBasedViewResolver` and `FlowAjaxTilesView`/`FlowAjaxTiles3View` depending on the Tiles version.

**Do not copy Tiles class names verbatim from old examples without checking versions.** Applications using Tiles 2, Tiles 3, plain JSP, Thymeleaf, or JSF integrate differently. The core requirement is that the view layer can render the fragments requested by the flow.

## 6. Sending Ajax Events from the Browser

The flow specifies events and fragments; the browser side must send asynchronous requests when the user interacts.

### 6.1. With Spring JavaScript (Legacy Integration)

Spring Web Flow previously provided integration with **Spring JavaScript** via `AjaxEventDecoration`. Example:

```jsp
<script type="text/javascript"
        src="<c:url value='/resources/spring/Spring.js' />"></script>
<script type="text/javascript"
        src="<c:url value='/resources/spring/Spring-Dojo.js' />"></script>

<script type="text/javascript">
    Spring.addDecoration(new Spring.AjaxEventDecoration({
        elementId: "searchButton",
        event: "onclick",
        formId: "hotelSearchForm"
    }));
</script>
```

The decoration binds a click event to the button and submits the form via Ajax. Spring JS's response handler receives the fragments and updates the matching regions. Since the flow already declares `<render fragments="..."/>`, the server decides which fragments to render; the client does not need to pick fragment names itself when the server-side flow definition specifies them.

**Library lifecycle note:** `spring-js-resources` is a legacy module, no longer recommended for new projects and provided only optionally for backward compatibility. Use this example only when maintaining an existing Spring JS stack.

### 6.2. With Another Ajax Library

Web Flow needs to recognize requests as Ajax to apply the right behavior, especially avoiding full-page redirects during partial updates. Spring JS integration uses `SpringJavascriptAjaxHandler` by default in its configuration. With another library, you may need to supply a custom `AjaxHandler` implementation to `FlowHandlerAdapter` or `FlowController`.

With `fetch`, jQuery, HTMX, or other modern libraries, requests must:

- Target the **continuation URL** provided by the current view.
- Send the right event ID, such as `_eventId_next`.
- Preserve session cookies per browser policy.
- Send the CSRF token if required by Spring Security.
- Be recognized as Ajax by the application's `AjaxHandler`.
- Receive fragment responses in a format the client can swap into the DOM.

Do not hand-write Ajax requests that send only an event while forgetting the execution key or cookies. Otherwise the server may fail to resume the running flow.

### 6.3. Fallback When JavaScript Fails

A standard HTML form with `method="post"`, `action="${flowExecutionUrl}"`, and a submit button having `name="_eventId_next"` can still work when JavaScript is disabled. Requests follow the normal submission path:

1. Web Flow receives the execution key and event.
2. The same-state transition processes the action.
3. The current view is rendered per normal redirect/render policy.
4. The browser receives a full page instead of just a fragment.

This is **progressive enhancement**: Ajax improves UX while form and event semantics still operate on the server.

## 7. Binding, Validation, and Data in the Same View-State

A same-state transition typically interacts with the form model and display data in `viewScope`.

### 7.1. View Scope Fits Data Used Only on the Current Screen

`viewScope` is created when entering a view-state and destroyed when leaving it. It suits:

- Currently displayed search results.
- Current page of the list.
- Temporary selections relevant only to this screen.
- Supporting data for rendering fragments.

Because a same-state transition does not leave the view-state, `viewScope` data can be manipulated across multiple requests on the same screen. If transitioning to another state, do not expect the old `viewScope` to persist.

### 7.2. When to Use `validate="false"`

With filter forms, users may type a short keyword or leave fields blank when searching. If the model has a validator requiring all fields to be complete, the `search` transition could be blocked even for a valid filter request.

You can use:

```xml
<transition on="search" validate="false">
    <evaluate expression="searchCriteria.resetPage()" />
    <render fragments="searchResultsFragment" />
</transition>
```

`validate="false"` disables **model validation** for this event, though binding can still occur. It does not disable all input checks and does not replace service-side validation.

If data must be checked before searching, validate relevant fields with appropriate rules or call a dedicated validator/service. Never skip checking query limits, access permissions, or input bounds just because the request is Ajax.

### 7.3. Pagination Should Not Unnecessarily Re-bind the Form

When the user clicks `next` or `previous`, the goal is only to switch result pages. You can use `bind="false" validate="false"`:

```xml
<transition on="next" bind="false" validate="false">
    <evaluate expression="searchCriteria.nextPage()" />
    <render fragments="searchResultsFragment" />
</transition>
```

This avoids re-binding form fields if pagination buttons do not submit them. However, if new criteria only existed in the previous request and were not yet saved into the model, disabling binding prevents those values from being updated. Verify whether the form model already holds the needed values before choosing this approach.

## 8. Differences Between Same-State Ajax and Embedded Flows

These two concepts are frequently confused:

### 8.1. Same-State Ajax

A flow in `searchResults` receives the `next` event, updates results, and remains in `searchResults`. When the request is recognized as Ajax, Web Flow can return fragments without a full-page redirect. This suits searching, filtering, pagination, and validation on a single screen.

### 8.2. Embedded Flow

If a flow is embedded in a parent page or modal and must **step through multiple view-states** while still updating only the flow container, it may need to run in embedded mode. In Web Flow docs, this mode can be specified via the launch parameter `mode=embedded`; when invoking a subflow, you can pass the `mode` input with value `embedded`.

Caller example:

```xml
<subflow-state id="bookingPanel" subflow="booking">
    <input name="mode" value="'embedded'" />
</subflow-state>
```

Embedded mode alters the flow's redirect behavior when handling Ajax. It is useful when a flow lives inside a larger page region and must preserve the surrounding content even while transitioning across different view-states.

| Scenario | Same-state Ajax | Embedded flow |
| --- | --- | --- |
| Event staying in same view-state | Suitable | Also usable |
| List pagination | Suitable | Not required |
| Validation and error updates in same view | Suitable | Not required |
| Stepping through multiple view-states inside an embedded area | Insufficient to avoid redirects | Better suited |
| Preserving parent page/modal layout across states | Not primary goal | Goal of embedded mode |

By default, Web Flow can redirect when entering a view-state, even when staying in the same state for non-Ajax requests. For Ajax same-state events, redirects are normally avoided. However, transitioning to **a new view-state** can still trigger a redirect; if you need to embed the entire journey, evaluate embedded mode rather than just adding `<render>`.

## 9. Handling Messages and Errors on the Same Screen

An Ajax event may encounter search errors, invalid inputs, or a temporarily unavailable service. Instead of transitioning to a separate error state in every case, you can add messages to `MessageContext` and render a messages fragment alongside the results region.

POJO action example:

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;

public class HotelSearchAction {

    public void search(SearchCriteria criteria,
                       MessageContext messageContext) {
        if (criteria.getCity() == null || criteria.getCity().isBlank()) {
            messageContext.addMessage(
                new MessageBuilder()
                    .error()
                    .source("city")
                    .defaultText("Please enter a city to search.")
                    .build()
            );
        }
    }
}
```

The snippet illustrates writing messages to the context; the application must wire the action/validator properly into the flow and avoid calling the search service when criteria are invalid. You can render:

```xml
<transition on="search" validate="false">
    <evaluate expression="hotelSearchAction.search(searchCriteria, messageContext)" />
    <render fragments="searchMessages,searchResultsFragment" />
</transition>
```

In the view, `searchMessages` is a fragment supported by the view renderer that can display messages from the context. With JSP, accessing messages may go through Spring form errors/message tags or your application's view integration; with JSF, messages can be displayed via the corresponding message component.

### 9.1. Do Not Use the Same Error Branch for Every Situation

Distinguish:

- **Input error:** stay in the view-state, show errors in the message/form fragment.
- **No results:** still a valid search outcome; show an empty state.
- **Recoverable business error:** add a message and allow the user to adjust criteria.
- **Infrastructure error:** log with a correlation ID, show an appropriate message, and do not expose internal details.
- **Errors requiring workflow changes:** transition to an error state or recovery state if the user needs a different action.

## 10. Security and Correctness When Updating Fragments

Partial rendering does not make a request any safer than a regular HTTP request. Keep these principles:

1. **CSRF:** Ajax POSTs must send the CSRF token per Spring Security configuration.
2. **Authorization:** services check data access permissions; never trust IDs/criteria sent by the client.
3. **Output encoding:** result data and messages must be HTML-escaped in context; never inject raw user HTML into fragments.
4. **Query bounds:** limit page size, keyword length, and filter scope to prevent expensive queries.
5. **Idempotency:** read-only events like search/page usually have minimal side effects, but transitions that update data must handle duplicate submissions.
6. **Execution key:** use the continuation URL provided by Web Flow; never fabricate or piece together keys.
7. **Race conditions:** two rapid consecutive Ajax requests may arrive out of order; consider disabling buttons while sending, client request sequencing, and server state control.

### 10.1. Preventing Stale Requests from Overwriting Newer Results

For example, a user types "Ha" and immediately types "Hanoi". Both Ajax requests may run concurrently; the "Ha" response returns after "Hanoi" and overwrites the newer UI results.

Client-side mitigations can include:

- Aborting the previous request before sending a new search request if supported.
- Using sequence numbers and applying only the latest response.
- Debouncing input during keystroke-by-keystroke searching.
- Disabling buttons or showing a loading state when operations must not run concurrently.

On the server side, still enforce query and state control; do not treat client-side discarding of old responses as a substitute for protecting business data.

## 11. Testing Same-State Transitions and Fragment Rendering

Tests should verify both **flow state** and **the updated UI regions**.

### 11.1. Flow-Level Testing

| Test case | Event | Expected result |
| --- | --- | --- |
| Initial search | `search` | Stays in `searchResults`, criteria bound |
| Next page | `next` | Still in `searchResults`, page increments and results change |
| Previous page | `previous` | Still in state, page does not drop below 0 |
| Invalid criteria | `search` | Still in state, messages/errors present per validator |
| No results | `search` | Still in state, empty state shown |
| Other event | `unknown` | Must not transition unexpectedly |
| Step-transition event | `openDetails` with `to` | Moves to details state, no longer a same-state handler |

Pseudocode:

```text
launchFlow("hotelSearch")
assertCurrentState("searchResults")

signalEvent("search", { city: "Hanoi", keyword: "lake" })
assertCurrentState("searchResults")
assertViewScope("results").hasContent()

signalEvent("next")
assertCurrentState("searchResults")
assertSearchCriteriaPage(1)

signalEvent("previous")
assertCurrentState("searchResults")
assertSearchCriteriaPage(0)
```

This is pseudocode describing assertions, not a runnable verbatim API. Use the test support of your project's Web Flow version.

### 11.2. HTTP/Ajax Testing

With MockMvc or browser tests, verify:

- Form action points to the active continuation URL.
- Requests send the right event IDs: `_eventId_search`, `_eventId_next`.
- Session cookie/execution key is preserved across requests.
- Ajax requests are recognized by `AjaxHandler`.
- Responses contain only the configured fragments per the view renderer.
- Client replaces the target DOM region without removing the outer form or layout.
- When JavaScript is disabled, regular form submissions still handle events.

Do not hardcode execution keys. With MockMvc, reuse the same `MockHttpSession`; with browser tests, use the same browser context/cookie jar.

### 11.3. Error and Race Testing

| Test case | How to execute | What to verify |
| --- | --- | --- |
| Missing CSRF | Send Ajax POST without token | Blocked per security configuration |
| Expired session | Send old continuation URL after session loss | Error handled cleanly without leaking data |
| Wrong key | Send key not belonging to execution | Does not resume wrong flow |
| Slow service | Simulate long-running search | UI shows loading state and handles timeouts |
| Two consecutive requests | Send search "Ha" then "Hanoi" | Old response does not overwrite new response |
| View missing fragment | Misconfigured fragment name | Test catches renderer error, not just status 200 |
| Full submit fallback | Disable JavaScript then click Search | Server still handles event and renders view |

## 12. Common Errors and Fixes

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Clicking button reloads whole page | Ajax decoration not running or request not detected as Ajax | Check JavaScript, `AjaxHandler`, and network request |
| Flow moves to another state | Transition accidentally has `to` | Remove `to` if the goal is a same-state event handler |
| Server returns full page instead of fragment | Missing `<render>`, view lacks fragment support, or Ajax undetected | Check flow action, view resolver, and `AjaxHandler` |
| Fragment does not appear | Wrong fragment name or missing in view composition | Match `fragments` with ID/attribute supported by renderer |
| DOM is not replaced | Client response handler not bound to fragment region | Check Ajax callback and selector/element |
| Form data lost after Ajax | Model unbound, wrong form action/key, or wrong scope | Check `model`, event, continuation URL, and scope |
| Service called twice | Called in both transition and `on-render` | Pick one place to query; remember `on-render` runs for partial renders too |
| Validation blocks search | Validator requires fields unsuitable for search criteria | Adjust validation or use `validate="false"` with needed checks |
| Pagination buttons unexpectedly alter form | Re-binding unnecessary fields | Consider `bind="false"` for pagination events |
| State change refreshes full page in embedded area | Flow is in default redirect mode | Evaluate embedded mode |
| Spring JS does not run in new app | Spring JS module is legacy or resources not served | Use a supported Ajax library and configure `AjaxHandler` |
| Ajax returns 403 | Missing CSRF token or insufficient permissions | Send token and check security rules |
| Old results overwrite new results | Multiple search requests return out of order | Debounce/cancel/sequence on client |

### 12.1. Step-by-Step Debugging Process for an Update

Follow this chain:

1. **Browser:** did the click trigger an Ajax request or a regular form submit?
2. **Request:** are method, URL, cookies, execution key, event ID, and CSRF correct?
3. **Flow:** did the request resume the right execution and active state?
4. **Transition:** did the transition match the event and accidentally set `to`?
5. **Action:** were criteria updated and the service called only once?
6. **Render:** which fragments did `<render fragments>` request? Did `on-render` run properly?
7. **View resolver:** can the renderer return fragments for the declared identifiers?
8. **Client:** was the response swapped into the right DOM region?

Checking only HTTP status 200 is not enough to prove partial rendering succeeded. Inspect **the response body, content type, fragment names, and post-update DOM**.

## 13. Practice Exercises

### Exercise 1 — Paginating Without Leaving the State

A flow has a `searchResults` state and the user needs to click Next Page. Write the transition:

```xml
<transition on="next" bind="false" validate="false">
    <evaluate expression="searchCriteria.nextPage()" />
    <render fragments="searchResultsFragment" />
</transition>
```

**Explanation:** omitting `to` keeps the flow in `searchResults`; the action increments the page; the render action requests updating the results fragment.

### Exercise 2 — Why Does the Service Run Twice?

The flow calls `hotelSearchService.search(criteria)` inside the `search` transition and also calls the same service inside `on-render`.

**Question:** during a partial render, what can happen?

**Answer:** `on-render` runs before subsequent renders, including partial rendering. If both the transition and `on-render` query, one request can call the service twice. You can let the transition only update criteria and let `on-render` load the results.

### Exercise 3 — Wrong Fragment ID

The flow declares:

```xml
<render fragments="hotelResults" />
```

Yet the Tiles definition only has the attribute `searchResultsFragment`.

**Answer:** the fragment names do not match. Standardize on the identifier supported by the view renderer—for instance, use `searchResultsFragment` in the flow if that is the Tiles attribute to render.

### Exercise 4 — Same-State or Embedded?

A dashboard page has a hotel search widget. Users filter and paginate in the same view-state, then click Select Hotel to move to the `reviewBooking` view-state. If the entire flow must remain inside a modal without refreshing the outer layout, is using same-state transitions alone sufficient?

**Answer:** no. Same-state transitions handle updates within the same state. When transitioning to a new state, Web Flow by default may redirect. If the flow must remain embedded across multiple states inside a region, consider embedded mode and Ajax handling for the entire journey.

### Exercise 5 — Debugging a Request Missing the Execution Key

Custom JavaScript sends a POST to `/hotels` with `_eventId_next` instead of using the action URL rendered by Web Flow.

**Question:** why might the request fail to resume the execution?

**Answer:** the start URL does not necessarily contain the running flow's execution key. Send to the active continuation URL while preserving the session cookie and CSRF token. Do not construct keys manually or hardcode URLs.

## 14. Completion Criteria

- [ ] The flow has a search view-state with a form model and result data.
- [ ] `search`, `next`, and `previous` transitions omit `to` when the goal is to stay on the same screen.
- [ ] `<on-render>` loads results for the initial render and subsequent partial renders.
- [ ] `<render fragments>` specifies the exact fragments to update.
- [ ] The view technology can render fragments by the declared names.
- [ ] Ajax requests preserve the continuation URL, session cookie, event ID, and CSRF.
- [ ] The browser replaces only the target results region and keeps the outer form/layout intact.
- [ ] The form retains a regular submit fallback when JavaScript does not run.
- [ ] Tests verify state stays unchanged, data updates, and the service is not called redundantly.
- [ ] If the flow crosses multiple view-states inside an embedded region, embedded mode has been evaluated.

## 15. Key Takeaways

- A **same-state transition** is a transition in a view-state without `to`; it processes an event and keeps the flow in the current state.
- **An event handler does not automatically mean partial rendering.** Use `<render fragments="..."/>` to request updating one or more parts of the view.
- Fragment IDs must be supported by the view technology/renderer; a bare HTML `id` does not make JSP render an element in isolation.
- `<on-render>` runs on the initial render and subsequent renders, including partial renders. Avoid calling the same service in both the transition and `on-render` unnecessarily.
- Ajax requests still require the proper **continuation URL, execution key, session cookie, event ID, and CSRF**.
- Spring JS is a legacy library; when using another Ajax library, configure a matching `AjaxHandler` and ensure the view renderer can return fragments.
- **Same-state Ajax** fits search, filtering, and pagination; **embedded mode** is for flows that must navigate across multiple view-states inside a page region.
- Test flow states, fragment responses, DOM updates, session/CSRF errors, non-JS fallbacks, and racing requests.

## References

- Spring Web Flow 3.0 Reference Guide — Rendering Views, Event Handlers, and Rendering Fragments: https://docs.spring.io/spring-webflow/docs/3.0.0/reference/
- Spring Web Flow 3.0 Reference Guide — Spring JavaScript and Ajax handling: https://docs.spring.io/spring-webflow/docs/3.0.0/reference/
- Spring Web Flow 2.5 Reference Guide — Spring JavaScript Quick Reference: https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/spring-js.html
