# Search, Pagination, and Result Selection in a Single view-state

A hotel lookup screen typically involves several interactions: the user enters a keyword and filters, views the result list, moves to the next page, goes back to the previous page, and then selects a hotel to inspect its details. If every minor interaction transitioned to a different state, the flow would proliferate states just to update one region of the UI.

Spring Web Flow lets you handle these interactions inside **a single view-state** using transitions without a `to` attribute. Those transitions act as **event handlers**: they receive an event, run an action, and re-render either the current view or a view fragment. Combined with `viewScope`, `on-render`, `DataModel`, and fragment rendering, you can build a paginated search screen with item selection without leaving the state until the user actually picks an item to advance.

This exercise belongs to the **Integrated Practice** chapter of the `SPRING_WEB_FLOW` module. The example uses a hotel search screen to illustrate flow XML, a search model, a paginated service, a JSF view, and a Spring MVC/JSP variant. It also covers binding restrictions, permission checks on selection, and testing events within the same state.

## 1. Why Keep Search and Pagination in One view-state?

A view-state represents a UI step: the flow renders a view and waits for user events. Multiple transitions can be declared within that state:

- `search`: apply keyword/filters and return to the first page.
- `next`: advance to the next page of results.
- `previous`: go back to the previous page.
- `select`: pick a result row and transition to the detail state.
- `clear`: reset search criteria and display the initial list again.

Events `search`, `next`, `previous`, and `clear` do not need to leave the state. They update data in the view and trigger a re-render. The `select` event is the true transition point: it captures the user's choice, verifies permissions, and places the verified object into flow scope before moving to the next state.

~~~mermaid
flowchart TD
    A["searchResults view-state"] -->|"search"| B["Update criteria + reset to page 1"]
    B --> A
    A -->|"next / previous"| C["Change page number"]
    C --> A
    A -->|"clear"| D["Clear filters + reset to page 1"]
    D --> A
    A -->|"select"| E["Validate selected item"]
    E -->|"Valid"| F["reviewSelected view-state"]
    E -->|"Invalid"| A
~~~

The key point is that a transition omitting `to` **does not enter a new state**. It handles the event and re-renders the current view-state. When an event only needs to refresh part of the UI, `<render fragments="..."/>` can render just that fragment of the view.

## 2. Partitioning Data by Scope

The search screen manages three groups of data with different lifecycles:

| Data | Examples | Appropriate Scope | Reason |
|---|---|---|---|
| Search criteria and current page | keyword, city, sort, page number | `viewScope` | Only needed while on the search screen |
| Results and page metadata | hotel list, total pages, hasNext | `viewScope` | Reloaded before every render |
| Selected hotel | hotel the user wants to inspect next | `flowScope` | Must survive after leaving the search screen |

`viewScope` is created when the flow enters the view-state and destroyed when the flow exits it. That makes it the right place for `searchCriteria` and page data. `flowScope` persists across the entire flow execution, so the selected item must be stored there before transitioning to the detail state.

Avoid storing entire search results in `conversationScope` if only one view-state uses them. Under default repository settings, scoped objects may need to be serializable; prefer lightweight DTOs over JPA entities or objects holding connections/resources.

## 3. Designing the Search Model and Paginated Results

The example uses three types:

- `HotelSearchCriteria`: search filters and current page number.
- `HotelSearchPage`: a single page of results plus previous/next page indicators.
- `HotelSummary`: a compact DTO for table display.

### 3.1. HotelSearchCriteria

~~~java
package com.example.hotel.search;

public class HotelSearchCriteria {

    private String keyword;
    private String city;
    private String sort = "name";
    private String selectedItemId;
    private int pageNumber;

    public String getKeyword() { return keyword; }
    public void setKeyword(String keyword) { this.keyword = keyword; }

    public String getCity() { return city; }
    public void setCity(String city) { this.city = city; }

    public String getSort() { return sort; }
    public void setSort(String sort) { this.sort = sort; }

    public String getSelectedItemId() { return selectedItemId; }
    public void setSelectedItemId(String selectedItemId) {
        this.selectedItemId = selectedItemId;
    }

    public int getPageNumber() { return pageNumber; }

    public void setPageNumber(int pageNumber) {
        this.pageNumber = Math.max(0, pageNumber);
    }

    public void firstPage() {
        pageNumber = 0;
        selectedItemId = null;
    }

    public void nextPage(HotelSearchPage currentPage) {
        if (currentPage != null && currentPage.hasNext()) {
            pageNumber++;
            selectedItemId = null;
        }
    }

    public void previousPage() {
        pageNumber = Math.max(0, pageNumber - 1);
        selectedItemId = null;
    }

    public void clear() {
        keyword = null;
        city = null;
        sort = "name";
        pageNumber = 0;
        selectedItemId = null;
    }
}
~~~

`pageNumber` uses a 0-based index. Users do not need to submit this value directly through the form; `next` and `previous` events invoke server-side methods to adjust the page. As a result, clients cannot arbitrarily set page size or sort properties via hidden fields.

### 3.2. HotelSearchPage

~~~java
package com.example.hotel.search;

import java.util.List;

public class HotelSearchPage {

    private final List<HotelSummary> items;
    private final int pageNumber;
    private final int totalPages;

    public HotelSearchPage(
            List<HotelSummary> items,
            int pageNumber,
            int totalPages) {
        this.items = items;
        this.pageNumber = pageNumber;
        this.totalPages = totalPages;
    }

    public List<HotelSummary> getItems() { return items; }
    public int getPageNumber() { return pageNumber; }
    public int getTotalPages() { return totalPages; }

    public boolean hasPrevious() {
        return pageNumber > 0;
    }

    public boolean hasNext() {
        return pageNumber + 1 < totalPages;
    }

    public boolean contains(String hotelId) {
        return items.stream()
            .anyMatch(hotel -> hotel.getId().equals(hotelId));
    }
}
~~~

`totalPages` is 0 when there are no results. On the first page, `hasPrevious()` is false; on the last page, `hasNext()` is false. The service should clamp the page number if underlying data changes between requests—for instance, if deleted hotels cause the last page to disappear.

`HotelSummary` should hold only display fields such as `id`, `name`, `city`, `rating`, and reference price. There is no reason to store full entities in view scope when the screen renders only a few fields.

## 4. Search Service and Page Navigation

The flow should not write database queries or compute pagination inside XML expressions. A service accepts criteria, validates parameters, and returns a `HotelSearchPage`:

~~~java
package com.example.hotel.search;

import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;

public class HotelSearchService {

    private static final int PAGE_SIZE = 10;

    private static final Set<String> ALLOWED_SORTS =
        new HashSet<>(Arrays.asList("name", "rating", "price"));

    private final HotelRepository hotelRepository;

    public HotelSearchService(HotelRepository hotelRepository) {
        this.hotelRepository = hotelRepository;
    }

    public HotelSearchPage search(HotelSearchCriteria criteria) {
        String keyword = normalize(criteria.getKeyword());
        String city = normalize(criteria.getCity());

        String sort = ALLOWED_SORTS.contains(criteria.getSort())
            ? criteria.getSort()
            : "name";

        int pageNumber = Math.max(0, criteria.getPageNumber());

        HotelSearchPage page = hotelRepository.search(
            keyword,
            city,
            sort,
            pageNumber,
            PAGE_SIZE
        );

        if (page.getTotalPages() == 0) {
            criteria.firstPage();
            return page;
        }

        if (pageNumber >= page.getTotalPages()) {
            criteria.setPageNumber(page.getTotalPages() - 1);
            return hotelRepository.search(
                keyword,
                city,
                sort,
                criteria.getPageNumber(),
                PAGE_SIZE
            );
        }

        return page;
    }

    private String normalize(String value) {
        return value == null ? "" : value.trim();
    }
}
~~~

This snippet illustrates the service and repository contract; `HotelRepository.search(...)` must return a `HotelSearchPage` for the requested page number and page size. If the requested page exceeds the last available page, the service resets criteria to a valid page and re-queries. `PAGE_SIZE` is server-configured rather than read directly from the request.

Key principles:

- Normalize keywords before querying.
- Accept sort keys only from an allowlist.
- Filter cities/categories within the data scope the user is authorized to view.
- Cap page size so requests cannot demand thousands of rows.
- Use DTOs and database-level pagination rather than loading all rows and slicing a list in Java.

### 4.1. Selecting a Hotel Must Re-Check Access Permissions

A row appearing in results does not mean the client is authorized to open any ID it submits. The selection service must verify that the ID exists, the user is authorized to view it, and the item remains valid at selection time:

~~~java
public HotelSummary findSelectableHotel(
        String hotelId,
        HotelSearchPage currentPage,
        String username) {

    if (hotelId == null
            || currentPage == null
            || !currentPage.contains(hotelId)) {
        return null;
    }

    return hotelRepository.findVisibleHotel(hotelId, username);
}
~~~

`currentPage.contains(...)` confirms the ID belongs to the currently displayed page; `findVisibleHotel(...)` must enforce server-side access controls. Never rely on `selectedRow` or a hidden field alone as authorization proof.

## 5. Declaring a view-state That Handles Search and Pagination

The flow XML below retains `searchCriteria`, `page`, and `results` within the same view-state:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="searchResults"
                view="hotels/search"
                model="searchCriteria">

        <var name="searchCriteria"
             class="com.example.hotel.search.HotelSearchCriteria" />

        <binder>
            <binding property="keyword" />
            <binding property="city" />
            <binding property="sort" />
        </binder>

        <on-render>
            <evaluate
                expression="hotelSearchService.search(searchCriteria)"
                result="viewScope.page" />

            <evaluate
                expression="page.items"
                result="viewScope.results"
                result-type="dataModel" />
        </on-render>

        <!-- Event handlers below do not leave searchResults. -->
        <transition on="search">
            <evaluate expression="searchCriteria.firstPage()" />
            <render fragments="searchForm:resultsPanel" />
        </transition>

        <transition on="next">
            <evaluate expression="searchCriteria.nextPage(page)" />
            <render fragments="searchForm:resultsPanel" />
        </transition>

        <transition on="previous">
            <evaluate expression="searchCriteria.previousPage()" />
            <render fragments="searchForm:resultsPanel" />
        </transition>

        <transition on="clear">
            <evaluate expression="searchCriteria.clear()" />
            <render fragments="searchForm:resultsPanel" />
        </transition>

        <transition on="select" to="reviewSelected">
            <evaluate
                expression="hotelSelectionAction.select(
                    results.selectedRow,
                    page,
                    currentUser,
                    flowRequestContext)" />
        </transition>
    </view-state>

    <view-state id="reviewSelected" view="hotels/selected" />

</flow>
~~~

Four points to note:

1. `searchCriteria` is declared via `<var>` inside the view-state, so it lives in view scope. It is created on entering the search screen and destroyed upon leaving it.
2. `<on-render>` executes on initial display and before every subsequent render, including partial renders. The service result is stored in `viewScope.page`; `page.items` is wrapped as a `DataModel` to support row selection in JSF.
3. Transitions `search`, `next`, `previous`, and `clear` **have no `to` attribute**. They update criteria, request fragment rendering, and stay in `searchResults`.
4. The `select` transition specifies `to="reviewSelected"`, because the user has chosen a hotel and intends to move to the next screen.

Beans `hotelSearchService` and `hotelSelectionAction` must be registered in the Spring `ApplicationContext`. If your view uses Spring MVC/JSP instead of JSF, how you capture the selected row differs; a later section shows the ID-binding variant.

### 5.1. Why Use on-render to Load Results?

`on-render` centralizes data preparation right before the view renders. Consequently, initial entry, new searches, and page turns all flow through the same loading point.

Sequence of a `next` event:

~~~mermaid
sequenceDiagram
    participant User as User
    participant View as searchResults view
    participant Flow as Spring Web Flow
    participant Service as HotelSearchService
    User->>View: Click Next
    View->>Flow: Event next
    Flow->>Flow: searchCriteria.nextPage(page)
    Flow->>Service: on-render: search(criteria)
    Service-->>Flow: New HotelSearchPage
    Flow->>View: Render resultsPanel
    View-->>User: Next page of results
~~~

Because `on-render` runs on both full and partial renders, the service is re-invoked after every event requesting a render. This is intentional so the view reflects the updated page number. If the query is expensive, optimize the query, use short-lived caching, or render only the needed fragment; never move data loading into DTO getters.

## 6. JSF UI: Result Table and Events

JSF example using `DataModel` to display the list and supply `selectedRow`:

~~~xhtml
<h:form id="searchForm">

    <h:panelGrid columns="2">
        <h:outputLabel for="keyword" value="Hotel Name" />
        <h:inputText id="keyword"
                     value="#{searchCriteria.keyword}" />

        <h:outputLabel for="city" value="City" />
        <h:inputText id="city"
                     value="#{searchCriteria.city}" />

        <h:outputLabel for="sort" value="Sort By" />
        <h:selectOneMenu id="sort"
                         value="#{searchCriteria.sort}">
            <f:selectItem itemValue="name" itemLabel="Name" />
            <f:selectItem itemValue="rating" itemLabel="Rating" />
            <f:selectItem itemValue="price" itemLabel="Price" />
        </h:selectOneMenu>
    </h:panelGrid>

    <h:commandButton value="Search" action="search">
        <f:ajax execute="@form" render="resultsPanel" />
    </h:commandButton>
    <h:commandButton value="Clear Filters" action="clear">
        <f:ajax execute="@form" render="resultsPanel" />
    </h:commandButton>

    <h:panelGroup id="resultsPanel" layout="block">

        <h:outputText
            value="Page #{page.pageNumber + 1} / #{page.totalPages}" />

        <h:dataTable value="#{results}" var="hotel">
            <h:column>
                <f:facet name="header">Hotel Name</f:facet>
                <h:outputText value="#{hotel.name}" />
            </h:column>

            <h:column>
                <f:facet name="header">City</f:facet>
                <h:outputText value="#{hotel.city}" />
            </h:column>

            <h:column>
                <f:facet name="header">Rating</f:facet>
                <h:outputText value="#{hotel.rating}" />
            </h:column>

            <h:column>
                <h:commandLink value="Select" action="select" />
            </h:column>
        </h:dataTable>

        <h:commandLink value="Previous Page"
                       action="previous"
                       rendered="#{page.hasPrevious}">
            <f:ajax execute="@form" render="resultsPanel" />
        </h:commandLink>

        <h:commandLink value="Next Page"
                       action="next"
                       rendered="#{page.hasNext}">
            <f:ajax execute="@form" render="resultsPanel" />
        </h:commandLink>

    </h:panelGroup>
</h:form>
~~~

Command buttons/links fire events via action outcomes matching transition IDs in the view-state. When the user clicks a row in `h:dataTable`, `DataModel` populates `selectedRow` for the `select` event. Fragment names in the flow must match the target region's client ID; with form ID `searchForm` and panel ID `resultsPanel`, the example uses `searchForm:resultsPanel`.

If not using Ajax, omit `<render fragments="..."/>` and let SWF re-render the full view. When using Ajax, configure JSF Ajax properly so requests update only the result panel; partial rendering does not happen automatically merely by listing a fragment name in XML.

## 7. Selecting a Row and Passing Data into Flow Scope

`DataModel.selectedRow` is convenient for JSF, but never treat that object as proof of access permission. Before leaving the search screen, the action must validate the selection and load an authorized DTO for the current user.

~~~java
package com.example.hotel.search;

import java.security.Principal;

import org.springframework.binding.message.MessageBuilder;
import org.springframework.webflow.execution.RequestContext;

public class HotelSelectionAction {

    private final HotelAccessService hotelAccessService;

    public HotelSelectionAction(HotelAccessService hotelAccessService) {
        this.hotelAccessService = hotelAccessService;
    }

    public boolean select(
            HotelSummary selectedRow,
            HotelSearchPage currentPage,
            Principal currentUser,
            RequestContext context) {

        if (selectedRow == null
                || currentPage == null
                || !currentPage.contains(selectedRow.getId())
                || currentUser == null) {
            context.getMessageContext().addMessage(
                new MessageBuilder()
                    .error()
                    .defaultText("Please select a valid hotel.")
                    .build()
            );
            return false;
        }

        HotelSummary selected = hotelAccessService.findVisibleHotel(
            selectedRow.getId(),
            currentUser.getName()
        );

        if (selected == null) {
            context.getMessageContext().addMessage(
                new MessageBuilder()
                    .error()
                    .defaultText("Hotel is no longer available.")
                    .build()
            );
            return false;
        }

        context.getFlowScope().put("selectedItem", selected);
        return true;
    }
}
~~~

The transition action returns `boolean`. Per Web Flow's transition-action semantics, `false` aborts the transition to the target state; the current view re-renders and can display messages. When returning `true`, the verified object is stored in `flowScope.selectedItem` for the next state.

Here, `HotelAccessService.findVisibleHotel(...)` must run a server-side query enforcing access controls. `HotelSearchService` and `HotelAccessService` are two illustrative service contracts; they can be merged if it fits your architecture, provided authorization rules are enforced on the server.

### 7.1. Which Data Should Move to flowScope?

If the next state needs fresh details, reload them via a service using the ID and principal:

~~~xml
<view-state id="reviewSelected" view="hotels/selected">
    <on-render>
        <evaluate expression="hotelDetailsService.loadForReview(
                                  flowScope.selectedItem.id,
                                  currentUser)"
                  result="viewScope.hotelDetails" />
    </on-render>
</view-state>
~~~

Do not treat an object in flow scope as the source of truth for prices, room availability, or ownership if those values can change after the user runs a search.

## 8. Spring MVC/JSP Variant: Submitting selectedItemId

`DataModel.selectedRow` is convenient when using JSF `DataTable`. With Spring MVC/JSP, a common pattern renders a radio button per result and binds `selectedItemId` onto the criteria object.

The binder must allow that property:

~~~xml
<binder>
    <binding property="keyword" />
    <binding property="city" />
    <binding property="sort" />
    <binding property="selectedItemId" />
</binder>
~~~

In JSP, the form emits the `select` event along with the chosen row's ID:

~~~jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>

<form:form method="post"
           action="${flowExecutionUrl}"
           modelAttribute="searchCriteria">

    <form:input path="keyword" />
    <form:input path="city" />

    <button type="submit" name="_eventId_search">Search</button>

    <div id="resultsPanel">
        <c:forEach items="${page.items}" var="hotel">
            <label>
                <form:radiobutton path="selectedItemId" value="${hotel.id}" />
                <c:out value="${hotel.name}" /> -
                <c:out value="${hotel.city}" />
            </label>
        </c:forEach>

        <c:if test="${page.hasPrevious}">
            <button type="submit" name="_eventId_previous">Previous Page</button>
        </c:if>
        <c:if test="${page.hasNext}">
            <button type="submit" name="_eventId_next">Next Page</button>
        </c:if>
        <button type="submit" name="_eventId_select">Select Hotel</button>
        <form:errors path="selectedItemId" cssClass="error" />
    </div>
</form:form>
~~~

In JSP, EL reads `flowExecutionUrl`, `page.items`, and each `hotel`'s properties. Use `<c:out>` for text output to escape HTML. Events are triggered via `_eventId_<eventId>` button names. `selectedItemId` is bound to the model via the binder.

The `select` transition can call an action checking that the ID belongs to the current page and the user has view access, then store the verified DTO in flow scope:

~~~xml
<transition on="select" to="reviewSelected">
    <evaluate expression="hotelSelectionAction.selectById(
        searchCriteria.selectedItemId,
        page,
        currentUser,
        flowRequestContext)" />
</transition>
~~~

`selectById(...)` applies the same validation rules as the JSF action: verify the ID is inside `page.items`, re-query user access, and write `flowScope.selectedItem` only when valid. Example method body:

~~~java
public boolean selectById(
        String hotelId,
        HotelSearchPage currentPage,
        Principal currentUser,
        RequestContext context) {

    if (hotelId == null || currentPage == null
            || !currentPage.contains(hotelId) || currentUser == null) {
        context.getMessageContext().addMessage(
            new MessageBuilder().error()
                .defaultText("Please select a valid hotel.").build());
        return false;
    }

    HotelSummary selected = hotelAccessService.findVisibleHotel(
        hotelId, currentUser.getName());
    if (selected == null) {
        context.getMessageContext().addMessage(
            new MessageBuilder().error()
                .defaultText("Hotel is no longer available.").build());
        return false;
    }

    context.getFlowScope().put("selectedItem", selected);
    return true;
}
~~~

If the method returns `false`, the transition stays in `searchResults`. Never rely on a hidden field or radio value alone for authorization; users can modify the request to send a different ID.

## 9. Safe and Stable Pagination

Pagination is more than incrementing or decrementing a page number. You must handle changing data, unexpected events, and oversized queries.

| Scenario | Handling |
|---|---|
| On first page, receives `previous` event | Keep `pageNumber = 0` |
| On last page, receives `next` event | Do not increment page number |
| Filters change | Reset to first page |
| No results | Empty `items`, `totalPages = 0`, hide pagination controls |
| Data deleted between two requests | Clamp page to a valid page |
| Client submits unknown sort key | Enforce allowlist or default sort |
| Client submits huge page size | Use server-controlled page size |
| User submits ID outside current page | Reject or reload per permission policy |

If using offset pagination on very large tables, deep pages can grow slow as the database skips many rows. Consider keyset/cursor pagination while keeping the same in-state event model: `next` advances the cursor and `previous` uses stored cursor history.

Another detail is deterministic ordering. If sorting by rating when multiple hotels share the same rating, add ID as a tie-breaker so paging neither duplicates nor skips records when data changes little.

## 10. Search and Pagination with Ajax Fragments

When lists are long or you want snappier UI updates, re-render only the results region instead of reloading the entire view. Inside a transition, `<render fragments="..."/>` instructs SWF to render the specified fragments after handling the event.

~~~xml
<transition on="next">
    <evaluate expression="searchCriteria.nextPage(page)" />
    <render fragments="searchForm:resultsPanel" />
</transition>
~~~

`searchForm:resultsPanel` is the target component to re-render in the view. Exact IDs depend on the view technology and naming containers; JSF typically requires the full client ID. With JSP or other Ajax handlers, configure fragments according to that view technology's conventions.

Ajax flow:

1. User clicks Next.
2. View sends event `next`.
3. Transition increments the page number if more pages exist.
4. `on-render` queries the new page and updates `viewScope.page`/`viewScope.results`.
5. SWF renders the results fragment.
6. The rest of the page stays intact.

`on-render` runs before both full-view and partial renders. Therefore, this action must be idempotent/safe to run repeatedly, without writing business data or sending emails. It should only load data needed for display.

## 11. Testing Events Within a Single view-state

Flow tests must verify not only page contents, but also **the current state** after every event. `search`, `next`, and `previous` must keep the state at `searchResults`; only a valid `select` transitions to `reviewSelected`.

Test matrix:

| Test Case | Event | Expected Outcome |
|---|---|---|
| Initial screen load | Start flow | State `searchResults`, loads first page |
| Search by keyword | `search` | Stays in `searchResults`, page number resets to 0 |
| Search by city | `search` | Results include only matching city |
| Next page | `next` | Stays in state, page number increments when `hasNext` |
| Previous page | `previous` | Stays in state, page number decrements without going below 0 |
| Click Next on last page | `next` | Does not advance past last page |
| Clear filters | `clear` | Criteria reset to defaults, displays first page |
| Select valid result | `select` | Moves to `reviewSelected`, flow scope holds verified DTO |
| No row selected | `select` | Stays in `searchResults`, shows guidance message |
| Tampered ID in request | `select` | Service rejects, no unauthorized data opened |
| Unauthorized user | `select` | Stays in search state or shows proper error |
| No results | `search` | Empty list, no index errors |
| Refresh view | GET execution URL | Results reload using criteria in view scope |

### 11.1. Flow Execution Test Example

SWF 2.x test support can use `AbstractXmlFlowExecutionTests`, `MockExternalContext`, `startFlow(...)`, and `resumeFlow(...)`. The example below assumes the test fixture loads the flow XML and replaces the search service with a fake:

~~~java
public void testSearchAndPaginationStayInOneViewState() {
    MockExternalContext context = new MockExternalContext();
    startFlow(context);

    assertCurrentStateEquals("searchResults");
    assertEquals(0, fakeHotelSearchService.getLastPageNumber());

    MockExternalContext searchContext = new MockExternalContext();
    searchContext.setEventId("search");
    searchContext.putRequestParameter("keyword", "Da Lat");
    resumeFlow(searchContext);

    assertCurrentStateEquals("searchResults");
    assertEquals(0, fakeHotelSearchService.getLastPageNumber());
    assertEquals("Da Lat", fakeHotelSearchService.getLastKeyword());

    MockExternalContext nextContext = new MockExternalContext();
    nextContext.setEventId("next");
    resumeFlow(nextContext);

    assertCurrentStateEquals("searchResults");
    assertEquals(1, fakeHotelSearchService.getLastPageNumber());

    MockExternalContext previousContext = new MockExternalContext();
    previousContext.setEventId("previous");
    resumeFlow(previousContext);

    assertCurrentStateEquals("searchResults");
    assertEquals(0, fakeHotelSearchService.getLastPageNumber());
}
~~~

This test demonstrates event handlers staying in the same state. In a real test, the fake service must provide at least two pages so `hasNext()` returns true; each new context represents a new request. Helper names and test base signatures must match your project's Spring Web Flow/test-support version.

### 11.2. Testing Selection Separately

With JSF `DataModel`, verify the action receives the selected row and transitions to the detail state. With JSP, pass `selectedItemId` as a request parameter and verify the binder/action handles it. In both cases, test service authorization separately to ensure IDs outside the user's scope are rejected.

Do not conclude from flow unit tests alone that Ajax fragments, JSF component trees, JSP rendering, execution URLs, and Spring Security filter chains work properly. Those layers require matching MVC/view integration tests.

## 12. Common Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| Clicking Next does not change page | `nextPage()` didn't update criteria or current page has no next page | Check `hasNext` and page number |
| Clicking Next jumps to another state | Transition mistakenly specifies `to` | Remove `to` to make it an event handler |
| Results fail to refresh after search | Service not called in `on-render` or fragment failed to render | Check lifecycle and fragment ID |
| Search runs twice | Service invoked in both transition and `on-render` | Let transition only update criteria; load data in `on-render` |
| Row selection receives null | Results not wrapped in `DataModel` or view doesn't use it | Set `result-type="dataModel"` when using `selectedRow` |
| JSP fails to bind selected ID | Binder omits property or request parameter name mismatches | Add `selectedItemId` to `<binder>` |
| Turning pages loses filters | Criteria recreated per request or placed in wrong scope | Keep criteria in the state's view scope |
| Returning to search screen loses filters | View scope destroyed upon leaving state | Use flow scope if filters must persist across states |
| Last page shows empty results | Underlying data changed or page number out of range | Clamp page number in service |
| Rows repeat or skip across pages | Sort lacks a stable tie-breaker | Add a unique key to sort order |
| User can select an ID not in the list | Trusting request parameters/hidden fields | Validate membership and permissions in service |
| Ajax reloads the whole page | Non-Ajax request or wrong fragment ID | Check Ajax handler and fragment naming |
| `on-render` triggers repeated side effects | Render action writes data | Load display data only in `on-render`; write in appropriate transition/action |

## 13. Practice Exercise

Build a product search screen inside a single `searchProducts` view-state:

- Filters include keyword, category, and in-stock status.
- Results display 10 products per page.
- Users can search, advance to the next page, go back, and select a product.
- Upon selection, the flow transitions to `reviewProduct` with a product DTO authorized by the service.

Requirements:

1. Create `ProductSearchCriteria` in view scope.
2. Create `ProductSearchPage` holding items, page number, and `hasNext`/`hasPrevious` flags.
3. Load results inside `on-render`.
4. Declare a binder allowlist for only the filter fields; do not bind page size.
5. Add transitions without `to` for `search`, `next`, `previous`, and `clear`.
6. Use `<render fragments="..."/>` to update the results region during Ajax requests.
7. Implement the `select` event to change state; verify the ID and user permissions in the service.
8. Write flow tests proving search/pagination stay in the same state and selection advances to the detail state.
9. Test empty lists, last page, invalid sort keys, and forged IDs.
10. If using JSP instead of JSF, implement `selectedItemId` binding and compare it with `DataModel.selectedRow`.

**Completion criteria:** learners can explain why a transition without `to` stays in the view-state, when `on-render` loads data, how `viewScope` differs from `flowScope`, which area fragment rendering updates, and why selection must be verified on the server. Once those concepts click, a search screen can handle many consecutive actions within a single view-state while keeping the flow structure clean.

## References

- Spring Web Flow 2.5.1 Reference Guide — [Rendering Views](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/views.html): view-state, view scope, on-render, binding, event handlers, and fragment rendering.
- Spring Web Flow 2.5.1 Reference Guide — [JSF Integration](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/): `DataModel`, row selection in data tables, and search/pagination events.
- Spring Web Flow 2.5.1 Reference Guide — [Testing Flows](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/testing.html): testing flow definitions and flow executions.

*Compatibility note:* XML syntax and test APIs in these examples follow Spring Web Flow 2.5.x. `DataModel.selectedRow` suits view technologies supporting Web Flow `DataModel` (especially JSF); for Spring MVC/JSP, use ID binding or your view technology's row-selection mechanism. Verify APIs, fragment component IDs, and Ajax setup for your actual version.
