# Preparing Display Data with `on-render`

## Lesson Objectives

A `view-state` in Spring Web Flow both represents a step in a journey and serves as the screen where data is rendered for users to observe and interact with. Some screens need a draft from earlier steps, some need to query the latest list, and some need to compute totals or prepare auxiliary data for tables and filters.

`<on-render>` is the hook dedicated to **preparing data right before the view is rendered**. This lesson focuses on using that hook inside `view-state`, placing results in `viewScope`, coordinating with services and templates, and avoiding redundant queries or side effects when a view re-renders.

After this lesson, you will be able to:

- Explain the relationship between `view-state`, `viewScope`, and `<on-render>`.
- Distinguish between data kept across multiple states and data serving only one screen.
- Use `<evaluate>` inside `<on-render>` to invoke a service and assign the result to an explicit scope.
- Prepare data for initial renders, refreshes, pagination, and Ajax fragments.
- Choose appropriate DTOs/projections so views do not depend on detached JPA entities.
- Handle populated, empty, error, and stale data states.
- Keep render actions safe under repeated invocations, with proper performance and access control.

## 1. What Data Does a `view-state` Need to Display?

Suppose a course registration flow has a class selection screen:

```text
Choose Course → Select Class → Review → Confirm
```

The **Select Class** screen might need:

- A list of classes still open for registration.
- Remaining seats and class schedules.
- Filters by campus or time slot.
- Total result count and pagination details.
- A notice if no matching classes exist.

This is data serving **one specific view-state**. It can change when the user filters, paginates, or returns to the screen after some time.

Meanwhile, `enrollmentDraft` is a draft kept across multiple steps. It should not be recreated simply because the user refreshes the class list.

| Data type | Example | Suitable storage |
| --- | --- | --- |
| Journey-wide draft | `enrollmentDraft`, `bookingDraft` | `flowScope` |
| Search criteria kept when returning to screen | `classSearchCriteria` | `flowScope` if needed across states; `viewScope` if only for the current state |
| List results for the open screen | `availableClasses`, `searchResults` | `viewScope` |
| Total row count, current page, auxiliary table state | `resultCount`, `pageSummary` | Usually `viewScope` |
| Confirmed, long-lived business data | Enrollment record, order | Database via business service |

**Design principle:** retain what is needed to continue the journey; re-prepare what is purely display data and can be queried or computed at render time.

## 2. Lifecycle of `viewScope` and `on-render`

When a flow enters a `view-state`, Spring Web Flow creates a new `viewScope`. This scope lives as long as the flow stays in that state and is destroyed when the flow exits it. It can be reused across multiple requests on the same screen, such as Ajax requests or pagination events.

`<on-render>` runs **before the view is rendered**:

- On first entry into the `view-state`.
- When the same state re-renders after an event.
- When the view is refreshed.
- When only a fragment is re-rendered under partial rendering.

```mermaid
sequenceDiagram
    participant B as Browser
    participant W as Spring Web Flow
    participant S as CatalogQueryService
    B->>W: Open flow and enter selectClass
    W->>W: Create viewScope
    W->>W: on-render
    W->>S: findAvailableClasses(criteria)
    S-->>W: ClassSearchResult
    W->>W: Assign viewScope.availableClasses
    W-->>B: Render view
    Note over B,W: User remains in the same view-state
    B->>W: Event nextPage
    W->>W: Transition action increments page
    W->>W: on-render
    W->>S: findAvailableClasses(updated criteria)
    S-->>W: Next page results
    W-->>B: Re-render view or fragment
    B->>W: Event chooseClass
    W->>W: Leave selectClass, destroy viewScope
```

The key point is that **pagination events do not necessarily leave the state**. Therefore `on-entry` does not run again, yet `on-render` still runs when the framework prepares to display the screen again.

### Comparing `on-entry` with `on-render`

| Hook | When does it run? | Used for |
| --- | --- | --- |
| `<on-entry>` | Each time the flow enters the state | Initializing values when starting a stay in the state |
| `<on-render>` | Before each render of the view-state | Reading fresh data, computing display data, updating template results |
| `<on-exit>` | When leaving the state | Cleanup or work tied to exiting the state |

For example, `on-entry` fits setting a flag like `viewScope.firstVisit`, whereas a list query that must re-run during pagination belongs in `on-render`.

**Do not place a query that must update after every event solely inside `on-entry`.** If an event keeps the flow in the same state, data will not be re-prepared because the state was not re-entered.

## 3. Basic Syntax of `<on-render>`

Minimal example:

```xml
<view-state id="selectClass" view="enrollment/classes">
    <on-render>
        <evaluate expression="catalogQueryService.findAvailableClasses(classSearchCriteria)"
                  result="viewScope.availableClasses" />
    </on-render>
</view-state>
```

Reading from the outside in:

1. The `view-state` has ID `selectClass`.
2. Logical view `enrollment/classes` is used to render the UI.
3. Before rendering, Web Flow executes the actions inside `on-render`.
4. `<evaluate>` invokes `findAvailableClasses(...)` on the Spring bean `catalogQueryService`.
5. The return value is assigned to `viewScope.availableClasses`.
6. The template can read `availableClasses` to render the list.

### Always Specify the Scope of the Result

When assigning an action result to a new variable, explicitly specify the scope:

```xml
result="viewScope.availableClasses"
```

This makes clear that the data belongs only to the current screen. If you want to keep a value across the entire flow, you can use `flowScope`, though large display lists should not be placed in flow scope merely for convenience.

A common mistake is writing:

```xml
<!-- Ambiguous where the new variable is stored -->
<evaluate expression="catalogQueryService.findAvailableClasses(classSearchCriteria)"
          result="availableClasses" />
```

For a new variable, specify `viewScope.availableClasses`, `flowScope.availableClasses`, or the appropriate scope. When updating an already existing variable, you can reference it directly according to Web Flow EL rules.

### One `on-render` Can Have Multiple Actions

Example:

```xml
<on-render>
    <evaluate expression="catalogQueryService.findAvailableClasses(classSearchCriteria)"
              result="viewScope.availableClasses" />
    <evaluate expression="catalogQueryService.countAvailableClasses(classSearchCriteria)"
              result="viewScope.totalAvailable" />
    <evaluate expression="catalogPresentationService.createPageSummary(availableClasses)"
              result="viewScope.pageSummary" />
</on-render>
```

Actions declared in the hook prepare multiple pieces of data for the same view. In practice, consider combining queries that can return a single composite DTO to avoid unnecessary database round-trips.

The example above assumes `availableClasses` was assigned in the preceding action and `createPageSummary(...)` can read it. When actions depend on each other, keep their declaration order clear and test input/output values.

## 4. Declaring a View Variable with `<var>`

Besides assigning results inside `<on-render>`, a `view-state` can declare its own variable with `<var>`:

```xml
<view-state id="searchClasses" view="enrollment/search">
    <var name="classSearchCriteria"
         class="com.example.enrollment.ClassSearchCriteria" />

    <on-render>
        <evaluate expression="catalogQueryService.search(classSearchCriteria)"
                  result="viewScope.searchResult" />
    </on-render>
</view-state>
```

`<var>` inside `view-state` creates a variable serving that view-state. When leaving the state, the view scope ends and the variable no longer belongs to that screen.

When should you use it?

- Search criteria only meaningful on the current search screen.
- A table controller or filter object used exclusively in that state.
- Data that does not need to travel to confirmation steps or subflows.

If the search criteria must survive navigating to another state and returning, initialize it in flow scope instead:

```xml
<var name="classSearchCriteria"
     class="com.example.enrollment.ClassSearchCriteria" />

<view-state id="searchClasses" view="enrollment/search">
    <on-render>
        <evaluate expression="catalogQueryService.search(classSearchCriteria)"
                  result="viewScope.searchResult" />
    </on-render>
</view-state>
```

Here `<var>` sits directly inside the flow definition, so the variable belongs to the flow and lives until the flow ends.

### Choosing the Right Scope

| Declaration | Lifetime | Use case |
| --- | --- | --- |
| `<var>` at flow level | From flow start to flow end | Models/filters shared across multiple states |
| `<var>` inside `view-state` | From entering the state to leaving it | Auxiliary model used only on one view |
| `result="viewScope.x"` | Current view-state | Query results and render data |
| `result="flowScope.x"` | Current flow | Drafts or data kept across steps |

With default implementations, objects stored in flow scope and view scope must support serialization because flow state may be saved between requests. Use small DTOs and never keep streams, database connections, or `EntityManager` instances in scope.

## 5. End-to-End Example: Class Search and Pagination

Suppose a class registration page has:

- Campus and keyword filters.
- A list of classes with open seats.
- Result count.
- Previous Page / Next Page buttons.
- An event to select a class and move to the confirmation screen.

### 5.1. Flow XML

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="classSearchCriteria"
         class="com.example.enrollment.ClassSearchCriteria" />

    <on-start>
        <evaluate expression="enrollmentDraftFactory.create()"
                  result="flowScope.enrollmentDraft" />
    </on-start>

    <view-state id="searchClasses"
                view="enrollment/search"
                model="classSearchCriteria">

        <binder>
            <binding property="keyword" />
            <binding property="campusId" />
        </binder>

        <on-render>
            <evaluate expression="classCatalogService.search(classSearchCriteria)"
                      result="viewScope.searchResult" />
        </on-render>

        <transition on="search">
            <evaluate expression="classSearchCriteria.resetPage()" />
        </transition>

        <transition on="nextPage" bind="false">
            <evaluate expression="classSearchCriteria.nextPage()" />
        </transition>

        <transition on="previousPage" bind="false">
            <evaluate expression="classSearchCriteria.previousPage()" />
        </transition>

        <transition on="chooseClass" to="reviewEnrollment" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="reviewEnrollment" view="enrollment/review">
        <transition on="back" to="searchClasses" bind="false" />
        <transition on="confirm" to="saveEnrollment" bind="false" />
    </view-state>

    <action-state id="saveEnrollment">
        <evaluate expression="enrollmentCommandService.enroll(enrollmentDraft)" />
        <transition on="created" to="completed" />
        <transition on="full" to="classNoLongerAvailable" />
    </action-state>

    <view-state id="classNoLongerAvailable"
                view="enrollment/unavailable">
        <transition on="searchAgain" to="searchClasses" bind="false" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

The classes/beans in this example are illustrative components that the application must implement. `classSearchCriteria` is a flow variable because the user can move to the Review screen and come back. `searchResult` is view data because it is only used to render the class list in `searchClasses`.

The XML focuses on preparing the list. In a real application, `chooseClass` must record the chosen class on `enrollmentDraft` before transitioning; the final confirmation service must still verify that the class is still open and has available seats.

### 5.2. Search Criteria Model

```java
import java.io.Serializable;

public class ClassSearchCriteria implements Serializable {
    private static final long serialVersionUID = 1L;

    private String keyword;
    private Long campusId;
    private int page;
    private int pageSize = 20;

    public String getKeyword() {
        return keyword;
    }

    public void setKeyword(String keyword) {
        this.keyword = keyword;
    }

    public Long getCampusId() {
        return campusId;
    }

    public void setCampusId(Long campusId) {
        this.campusId = campusId;
    }

    public int getPage() {
        return page;
    }

    public int getPageSize() {
        return pageSize;
    }

    public void resetPage() {
        page = 0;
    }

    public void nextPage() {
        page++;
    }

    public void previousPage() {
        page = Math.max(0, page - 1);
    }
}
```

This is a minimal illustrative DTO. In a real application, the service must cap `pageSize`, prevent out-of-range pages, sanitize keywords, and validate `campusId` against user permissions. Never allow clients to supply an arbitrarily huge `pageSize`.

### 5.3. Result DTO for the View

```java
import java.io.Serializable;
import java.util.List;

public class ClassSearchResult implements Serializable {
    private static final long serialVersionUID = 1L;

    private final List<ClassRow> items;
    private final long totalElements;
    private final int page;
    private final int pageSize;

    public ClassSearchResult(List<ClassRow> items,
                             long totalElements,
                             int page,
                             int pageSize) {
        this.items = List.copyOf(items);
        this.totalElements = totalElements;
        this.page = page;
        this.pageSize = pageSize;
    }

    public List<ClassRow> getItems() {
        return items;
    }

    public long getTotalElements() {
        return totalElements;
    }

    public int getPage() {
        return page;
    }

    public int getPageSize() {
        return pageSize;
    }
}
```

`ClassRow` is also a display DTO containing the needed fields such as `id`, `name`, `schedule`, `campusName`, and `availableSeats`. Returning DTOs keeps views independent of JPA entities and unloaded `LAZY` associations.

### 5.4. Read Service

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ClassCatalogService {
    private final ClassQueryRepository repository;

    public ClassCatalogService(ClassQueryRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public ClassSearchResult search(ClassSearchCriteria criteria) {
        int safePage = Math.max(0, criteria.getPage());
        int safePageSize = Math.min(
                Math.max(1, criteria.getPageSize()), 50);

        return repository.searchVisibleClasses(
                criteria.getKeyword(),
                criteria.getCampusId(),
                safePage,
                safePageSize
        );
    }
}
```

`ClassQueryRepository` and `searchVisibleClasses(...)` are illustrative contracts. In a real implementation, the repository should perform database-level pagination, filter by tenant/permissions, and return DTOs/projections. `@Transactional(readOnly = true)` wraps the read call; it ends when the service returns, rather than staying open while the user views the page.

### 5.5. Template Consuming the Data

The logical template `enrollment/search` can read:

```text
searchResult.items
searchResult.totalElements
searchResult.page
searchResult.pageSize
```

One way to structure the view:

```html
<main>
  <section id="classFilters">
    <!-- Form for keyword and campusId -->
  </section>

  <section id="classResults" aria-live="polite">
    <!-- Display searchResult.items -->
  </section>

  <section id="pagination">
    <!-- Current page / total pages and navigation buttons -->
  </section>
</main>
```

This is an illustrative UI structure. Accessing the model in an actual template depends on whether the application uses JSP, Thymeleaf, JSF, or another view technology. An HTML `id` does not automatically become a Spring Web Flow fragment ID if the view renderer does not support fragment mapping.

## 6. Execution Order When the User Sends an Event

For a screen with a `model`, a postback request can include binding, validation, transition actions, and view re-rendering. When preparing data, it is important that the transition updates the criteria first, and then `on-render` reads the updated criteria.

Example:

```xml
<view-state id="searchClasses"
            model="classSearchCriteria">
    <on-render>
        <evaluate expression="classCatalogService.search(classSearchCriteria)"
                  result="viewScope.searchResult" />
    </on-render>

    <transition on="nextPage" bind="false">
        <evaluate expression="classSearchCriteria.nextPage()" />
        <render fragments="classResults,pagination" />
    </transition>
</view-state>
```

Processing flow:

1. The browser sends the `nextPage` event.
2. Web Flow restores the execution and runs the transition in `searchClasses`.
3. The transition action increments the page number in `classSearchCriteria`.
4. Web Flow prepares to re-render the view/fragments.
5. `on-render` calls `classCatalogService.search(...)` with the new page number.
6. The new result is assigned to `viewScope.searchResult`.
7. The renderer returns the rendered content; the client updates the corresponding UI regions.

If the query were placed in `on-entry`, it would not re-run when `nextPage` stays in the same state. If the query were duplicated in every transition, you could easily miss render paths caused by validation errors or refreshes. `on-render` centralizes data preparation in one place.

### When Should You Use `bind="false"`?

The `nextPage` event does not necessarily need to re-bind filter fields from the form. Use `bind="false"` when a pagination request only changes the page and does not need to update the model from form inputs. Conversely, `search` typically needs to bind new criteria before running the transition:

```xml
<transition on="search">
    <evaluate expression="classSearchCriteria.resetPage()" />
</transition>
```

If binding/validation of the filter form fails, the `search` transition should not execute; the view re-renders with errors. `on-render` should handle cases where the model might hold invalid values or fall back to previously applied criteria.

## 7. Preparing Data for JSF Tables Using `result-type="dataModel"`

When using JSF `h:dataTable`, the view often needs a `DataModel` instead of just a `List`. Spring Web Flow supports converting an action result into a data model structure:

```xml
<view-state id="searchClasses" view="enrollment/search">
    <on-render>
        <evaluate expression="classCatalogService.searchRows(classSearchCriteria)"
                  result="viewScope.classes"
                  result-type="dataModel" />
    </on-render>
</view-state>
```

The example above is for **JSF integration**. With JSP, Thymeleaf, or view engines that do not use JSF `DataModel`, do not add `result-type="dataModel"` just because the variable is a list. Keep DTO/list types suited to your view technology.

In JSF, a table can read:

```xhtml
<h:dataTable value="#{classes}" var="course">
    <h:column>
        <f:facet name="header">Class Name</f:facet>
        #{course.name}
    </h:column>
    <h:column>
        <f:facet name="header">Schedule</f:facet>
        #{course.schedule}
    </h:column>
</h:dataTable>
```

Here `classes` is a view variable created via `result-type="dataModel"`. JSF and Web Flow must be properly integrated so the view's EL can see that variable.

## 8. Preparing Data When the View Has No Results

A search screen does not always return results. Do not let templates assume the list always has at least one element.

For example, the DTO can return:

```text
searchResult.items = []
searchResult.totalElements = 0
searchResult.page = 0
```

Templates should distinguish:

| State | UI content |
| --- | --- |
| Results found | Render table and pagination |
| No results | Message "No matching classes found" |
| Insufficient filters | Prompt to enter additional criteria |
| Data no longer available | Show message and ask user to search again |
| Query failed | Show retryable error message without exposing a stack trace |

You can use a composite view model:

```java
public class ClassSearchViewData {
    private final ClassSearchResult result;
    private final String notice;
    private final boolean retryable;

    // Constructor/getters
}
```

This example only illustrates the structure; build a serializable DTO and appropriate messaging rules. If the service throws an exception, do not catch every exception inside `on-render` and return an empty list, because users will mistake a system outage for "no results." Let errors flow through flow/MVC exception handling or map known business errors into clear display states.

## 9. Keeping Display Data Safe During Database Access

A read service typically opens a short-lived transaction:

```java
@Transactional(readOnly = true)
public ClassSearchResult search(ClassSearchCriteria criteria) {
    // Query and map to DTOs inside the transaction.
}
```

When the method returns, the transaction-scoped persistence context usually closes. If `viewScope.searchResult` holds JPA entities with `LAZY` associations, a template accessing an unloaded association can throw `LazyInitializationException`.

Prefer designing with:

- **DTOs/projections** containing the exact fields the view needs.
- Queries with pagination and bounded page sizes.
- Computing total result counts in the query/service when required.
- Enforcing data access permissions in the service.
- Never storing an `EntityManager`, connection, stream, or open resource in a flow scope.

There is no need to keep a JPA transaction open while the user views the page. Web Flow holds navigation state; the service manages transactions for each read/write call.

### Checking Permissions on Every Relevant Query

A list displayed earlier might no longer be authorized if user permissions change or tenant context differs. Thus the service must apply access checks inside the query or before returning DTOs. Having cached a list in `viewScope` does not prove the user remains authorized to view it indefinitely.

## 10. `on-render` Must Be Safe to Re-Run

Because `on-render` runs on the initial display and on subsequent refreshes or partial renders, actions inside it must be designed assuming **they can be called multiple times**.

### Good Practices in `on-render`

- Reading lists and details for display.
- Computing totals, labels, summaries, and UI options.
- Preparing auxiliary data for dropdowns.
- Fetching current status to show accurate messages.
- Writing results into `viewScope`.

### Avoid Doing in `on-render`

- Creating orders or registration records.
- Deducting inventory, reserving seats, or recording payments.
- Sending emails/SMS or calling APIs with non-idempotent side effects.
- Incrementing usage counters or advancing durable business states.
- Writing business audit records assuming a single render.

Example of what not to do:

```xml
<on-render>
    <!-- Wrong: each render could create another order -->
    <evaluate expression="orderService.createOrder(orderDraft)"
              result="flowScope.order" />
</on-render>
```

Move write commands to an action triggered by a confirmation event:

```xml
<view-state id="reviewOrder" view="checkout/review">
    <on-render>
        <evaluate expression="orderQueryService.createSummary(orderDraft)"
                  result="viewScope.orderSummary" />
    </on-render>
    <transition on="confirm" to="saveOrder" bind="false" />
</view-state>

<action-state id="saveOrder">
    <evaluate expression="orderCommandService.submit(orderDraft)" />
    <transition on="saved" to="completed" />
</action-state>
```

`createSummary` should be a read/calculation operation with no business writes. `submit` runs inside a service transaction, validates permissions and fresh data, and provides idempotency in case the request is retried.

**Do not use an `alreadyRendered` flag in scope to mask side effects.** The right solution is placing side effects at the proper business action point and protecting idempotency in the service/database.

## 11. Pagination and Partial Rendering

`on-render` is especially helpful when the same `view-state` displays large lists. The user triggers a pagination event, the transition updates the criteria, and requests fragment rendering:

```xml
<view-state id="searchClasses">
    <on-render>
        <evaluate expression="classCatalogService.search(classSearchCriteria)"
                  result="viewScope.searchResult" />
    </on-render>

    <transition on="nextPage" bind="false">
        <evaluate expression="classSearchCriteria.nextPage()" />
        <render fragments="classResults,pagination" />
    </transition>
</view-state>
```

When partial rendering is properly integrated, the server only sends back the selected fragments. Yet `on-render` still runs to prepare data before rendering those fragments. This means:

- The client receives less HTML.
- Queries may still execute on the server.
- Services must still paginate at the database level.
- Partial rendering is no excuse to skip query optimization.

Fragment names like `classResults,pagination` must match how the view technology maps fragments. A plain HTML `id` alone does not guarantee the resolver can extract a fragment.

## 12. Performance and Avoiding Redundant Queries

If a page has 5 dropdown lists and 3 result sections, calling 8 separate services in `on-render` can multiply database queries. Several optimizations help:

| Scenario | Approach |
| --- | --- |
| Multiple pieces of data from one source | Create an aggregate query service returning a screen DTO |
| Rarely changing dropdowns | Time-bounded or safe shared caching |
| Large lists | Paginate in the database instead of loading everything and slicing in Java |
| Same data computed twice | Compute once in the service and return multiple fields |
| A fragment does not need all data | Design queries/renderers aligned with fragments |
| Queries vary by user/tenant | Partition caches and enforce permission checks |
| Slow rendering due to JPA relations | Use projections/fetches, avoid lazy loading in views |

Aggregate service example:

```java
@Transactional(readOnly = true)
public ClassSearchViewData prepareSearchView(ClassSearchCriteria criteria) {
    ClassSearchResult result = repository.search(criteria);
    List<CampusOption> campuses = campusRepository.findVisibleOptions();
    return new ClassSearchViewData(result, campuses);
}
```

Then the XML needs only one action:

```xml
<on-render>
    <evaluate expression="classCatalogService.prepareSearchView(classSearchCriteria)"
              result="viewScope.searchViewData" />
</on-render>
```

This consolidates data preparation for the view. Repositories and DTOs must be implemented accordingly; if `campuses` rarely changes, cache it separately instead of re-querying on every render.

### Measuring Render Cost

When optimizing, measure:

- How many times `on-render` runs per event.
- How many times query services are called.
- Query duration and template render duration.
- Row count / byte size returned.
- Size of objects stored in `viewScope`.
- Rate of duplicate or concurrent Ajax requests.

Measurement reveals whether bottlenecks live in queries, services, templates, or clients; never conclude from a subjective impression that a page feels faster.

## 13. Common Errors and How to Diagnose Them

### 13.1. Data Is Only Right on Initial Open

**Symptom:** changing pages or filters leaves the list stale.

**Check:** is the query inside `on-render`? Does the transition update criteria before rendering? Is `result` assigned to `viewScope` properly? Does the service use the updated page/filter?

### 13.2. Returning to the View Loses Auxiliary Data

**Cause:** data lived only in `viewScope`, which was destroyed upon leaving the state.

**Fix:** keep needed criteria or drafts in `flowScope`; let `on-render` re-query screen-specific results.

### 13.3. Template Reports Missing Variable

**Cause:** `evaluate` result was not assigned to the right scope, EL misspelled the name, or the view reads a variable outside its scope.

**Fix:** explicitly declare `result="viewScope.searchResult"` and verify variable names in the template. `viewScope` can only be referenced within its corresponding `view-state`.

### 13.4. `LazyInitializationException`

**Cause:** service returned entities with uninitialized lazy relations; template accessed them after the transaction closed.

**Fix:** return DTOs/projections or fetch all needed fields inside the service transaction.

### 13.5. Empty Results Cause Template Errors

**Cause:** template accesses the first element without checking for emptiness, or service returns `null`.

**Fix:** return empty collections instead of `null` from service contracts; handle empty states in templates.

### 13.6. Multiple Refreshes Create Duplicate Data

**Cause:** a write action was placed inside `on-render`.

**Fix:** move writes to an action-state/transition triggered by a business event; enforce idempotency in the service/database.

### 13.7. Queries Run Even When Rendering Only One Fragment

This is expected behavior: render actions run before both full renders and partial renders. If a query is unnecessary for a fragment, consider splitting data by region or using a model/cache suited to your integration. Do not assume partial rendering automatically skips `on-render`.

### 13.8. Displayed Data Is No Longer Authorized

**Cause:** stale results in scope or cache were reused without checking permissions on the new access.

**Fix:** enforce authorization inside read services, key caches by user/tenant when needed, and refresh data per security policy.

## 14. Testing Data Preparation for Views

Tests should verify not only which state the flow is in, but also **which data the view receives**.

| Scenario | What to verify |
| --- | --- |
| First entry into `searchClasses` | `on-render` calls query with default criteria and sets `viewScope.searchResult` |
| Valid `search` event | New criteria bound, page reset, fresh data loaded |
| `nextPage` event | Page increments before query; list reflects the new page |
| `previousPage` at page 0 | Page does not go negative; results stay valid |
| Leave state then return | Fresh `viewScope` created; `flowScope` keeps needed criteria |
| Empty results | Template shows empty state without throwing errors |
| Query service throws exception | Error/recovery shown rather than pretending results are empty |
| Ajax fragment | Render action runs and fragments receive fresh data |
| Read-only view | No business write commands in `on-render` |
| Rapid consecutive requests | Older responses do not unintentionally overwrite newer results |
| Different users/tenants | Service returns only records the caller is permitted to see |
| Flow snapshot/restore | DTOs in view/flow scope satisfy repository serialization requirements |

### Flow Testing

You can use Spring Web Flow's test support to:

1. Launch the flow and assert the current state is `searchClasses`.
2. Mock `classCatalogService.search(...)` to return sample results.
3. Assert `viewScope.searchResult` is populated after rendering.
4. Send the `nextPage` event.
5. Assert page criteria changed and the query was called with the updated value.
6. Transition to Review and back; assert results are re-prepared.

This is a test outline; exact APIs depend on your test context setup and Web Flow version. Flow unit tests alone cannot prove actual HTML renders correctly through `ViewResolver`; if using Ajax/fragments or JSF `DataModel`, add matching view integration tests.

### Isolated Service Testing

Read services should be tested for:

- Page and `pageSize` bounds.
- Invalid filters.
- User/tenant authorization.
- Empty result sets.
- Projection/DTO mapping.
- Performance and pagination on large datasets.

Do not rely on a single mocked test to conclude database pagination works; write repository/database integration tests when pagination accuracy matters.

## 15. Practice Exercise

You need to build a clinic selection screen in an appointment booking flow:

```text
selectClinic → reviewAppointment → completed
```

The `selectClinic` screen displays:

- Filters by area and specialty.
- List of clinics still accepting appointments.
- Total result count and pagination.
- A notice if there are no results.

Requirements:

1. Initialize `ClinicSearchCriteria` in flow scope if it must persist when returning.
2. Use `<on-render>` to call `clinicQueryService.search(criteria)`.
3. Assign the result to `viewScope.clinicResults`.
4. The `search` event binds filters and resets the page.
5. The `nextPage`/`previousPage` events stay in the same state and load the new page.
6. The `chooseClinic` event transitions to `reviewAppointment`.
7. Do not create an appointment inside `on-render`; write only when the user confirms and the service verifies the slot is still open.

**Extension tasks:**

- Design a serializable `ClinicSearchResult` DTO.
- Implement the query service with a read-only transaction and database pagination.
- Add empty state and error state handling.
- Add tests confirming `on-render` runs on initial entry, pagination, and state return.
- Explain which data belongs in `flowScope`, which belongs in `viewScope`, and why.

## 16. Key Takeaways

- `view-state` is a UI step; it has its own `viewScope` from entering the state until leaving it.
- `<on-render>` runs before every render, including initial renders, refreshes, and partial re-renders.
- Use `<evaluate>` in this hook to call services and assign results explicitly to `viewScope`.
- Keep drafts and multi-step criteria in `flowScope`; keep lists and screen-only display data in `viewScope`.
- Use DTOs/projections so views never depend on detached JPA entities or lazy associations.
- Put query/read preparation in `on-render`; put business writes in actions/transitions invoking transactional services.
- Partial rendering reduces HTML payload size but does not skip render actions or replace query optimization.
- Design render actions to be safe under repeated calls; verify permissions and fresh data in the service layer.

### References

- [Spring Web Flow 3.0.2 Reference Guide — View Scope](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#view-scope): view scope lifecycle and declaring view variables.
- [Spring Web Flow 3.0.2 Reference Guide — Assigning a `viewScope` Variable](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#view-scope): assigning action results into view scope.
- [Spring Web Flow 3.0.2 Reference Guide — Running Render Actions](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#running-render-actions): render actions on initial render, refresh, and partial render.
- [Spring Web Flow 3.0.2 Reference Guide — Manipulating Objects in View Scope](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#manipulating-objects-in-view-scope): handling data and pagination within the same view-state.
- [Spring Web Flow 3.0.2 Reference Guide — JSF Data Models](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#data-model-implementations): wrapping results into JSF `DataModel` when integrating JSF.
