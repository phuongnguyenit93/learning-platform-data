# `on-render` and Data Prepared for Rendering

## Lesson Objectives

In Spring Web Flow, a **flow execution** can pass through multiple `view-state`s, receive events such as `next`, `back`, and `search`, and advance through `transition`s. A `view-state` is not rendered only when the user first enters it: the same screen can be re-rendered after filtering a list, paginating, submitting an invalid form, or performing an Ajax action.

Therefore, when designing the **execution lifecycle** in Spring Web Flow, we must answer two distinct questions:

1. **What data should be created at startup or upon entering a state?**
2. **What data must be re-prepared right before every time the UI is rendered?**

`<on-render>` solves the second question. After this lesson, you will be able to:

- Identify when `<on-start>`, `<on-entry>`, `<on-render>`, and `<on-exit>` run.
- Explain why `<on-render>` runs on full view rendering **and** partial rendering.
- Use `<evaluate>` inside `<on-render>` to read data through a service, place results in the right scope, and update the screen.
- Distinguish `requestScope`, `viewScope`, and `flowScope` lifetimes in re-rendering scenarios.
- Combine same-state events, binding, validation, pagination, and Ajax fragments.
- Avoid write operations, side-effecting API calls, or long-lived transactions inside render actions.
- Troubleshoot common issues such as stale results, missing scoped data, lazy loading, or excessive repeated queries.

## 1. Context: Rendering a View Happens More Than Once

Consider a three-step order flow:

```text
Choose Products → Review Cart → Confirm
```

On the **Choose Products** screen, the user can:

- Open the screen for the first time.
- Enter keywords and click **Search**.
- Move from result page 1 to page 2.
- Enter invalid criteria and need to correct them.
- Use Ajax to update only the product table.
- Leave the screen for **Review Cart**, then go back to **Choose Products**.

If we query the product list only once when creating the flow, results will not keep up with filters and pagination. Yet if we manually invoke the query inside every individual transition, we risk duplicating code and missing a rendering path.

`<on-render>` provides a centralized point for **preparing data immediately before the view is drawn**.

```xml
<view-state id="chooseProducts" view="catalog/list">
    <on-render>
        <evaluate expression="catalogQueryService.search(searchCriteria)"
                  result="viewScope.productResults" />
    </on-render>
</view-state>
```

In this example, `catalogQueryService` is an application-provided Spring bean; `searchCriteria` is a model holding search criteria. The result is placed in `viewScope.productResults` for the `catalog/list` template to use. The view name must be resolved by the application's view mechanism.

**Principle:** `on-render` serves **preparing data for display**, not executing order creation, payment recording, or sending emails.

## 2. Distinguishing Hooks Along the Lifecycle

The following hooks are easy to confuse because all of them can contain `<evaluate>`:

| Hook | When it runs | Common purpose |
| --- | --- | --- |
| `<on-start>` | Once when **the flow starts** | Creating a draft, initializing models used across multiple steps |
| `<on-entry>` | When **entering a state** | Initializing data specific to this state entry, preparing initial flags/status |
| `<on-render>` | Before **each render** of a `view-state` | Re-reading lists, counts, display details, or messages that need refreshing |
| `<on-exit>` | When **leaving a state** via transition | Cleaning up temporary data, running state-closing tasks if appropriate |

Illustrative example combining three hooks:

```xml
<on-start>
    <evaluate expression="catalogFlowService.newSearchCriteria()"
              result="flowScope.searchCriteria" />
</on-start>

<view-state id="chooseProducts" view="catalog/list">
    <on-entry>
        <set name="viewScope.pageOpened" value="true" />
    </on-entry>

    <on-render>
        <evaluate expression="catalogQueryService.search(searchCriteria)"
                  result="viewScope.productResults" />
    </on-render>

    <transition on="review" to="reviewCart" />
</view-state>
```

Distinction:

- `on-start` creates initial search criteria for **the flow run**.
- `on-entry` runs when `chooseProducts` is **entered**; if the flow leaves and returns, that is a new entry.
- `on-render` fetches the product list every time Web Flow prepares to **render this screen**, even when staying in `chooseProducts` without a new state entry.

### Timeline of a Paginated Screen

```mermaid
sequenceDiagram
    participant U as Browser
    participant W as Spring Web Flow
    participant S as CatalogQueryService
    U->>W: Start flow
    W->>W: on-start → create searchCriteria
    W->>W: Enter chooseProducts → on-entry
    W->>S: on-render → search(criteria, page=0)
    S-->>W: Page 1 results
    W-->>U: Render view
    Note over U,W: User stays in same state
    U->>W: Event nextPage
    W->>W: Transition action → page = 1
    W->>S: on-render → search(criteria, page=1)
    S-->>W: Page 2 results
    W-->>U: Re-render view/fragment
    U->>W: Event review
    W->>W: Leave chooseProducts → enter reviewCart
```

On the `nextPage` request, the state does not change; therefore there is no reason for `chooseProducts`'s `on-entry` to re-run. However, the view needs to show new data, so `on-render` is executed.

**Watch out for execution counts:** a UI interaction may trigger a redirect followed by a render request; render actions run when the framework actually renders. Do not deduce from a single button click that `on-render` was called only once.

## 3. Triggering Rules for `on-render`

`<on-render>` belongs to a `view-state` and runs **before rendering the view**. Common paths:

| Scenario | Does rendering preparation happen? | Meaning of `on-render` |
| --- | --- | --- |
| Flow enters `view-state` for the first time | Yes | Prepares data for initial display |
| Transition without `to` stays in the same state | Usually yes | Refreshes data after an in-screen action |
| Binding/validation fails and the form re-displays | Yes | Re-prepares display data needed alongside errors |
| Ajax event updates a fragment | Yes | Prepares data before rendering the fragment |
| Transition to another `view-state` | Yes, at the new state | The **target state**'s `on-render` runs when the target view renders |
| Passing through `action-state` or `decision-state` without rendering | Does not render itself in those states | `on-render` applies only to `view-state`s when rendering occurs |
| Flow reaches `end-state` and terminates | No waiting `view-state` left to render | Does not automatically invoke the old state's `on-render` |

Error/binding scenarios may re-render fully or partially depending on the view mechanism. The invariant is that **when Web Flow prepares to render a `view-state`, that state's render actions execute**.

### Render Differs From Transition

Compare two declarations:

```xml
<!-- Event handled within the current state -->
<transition on="refresh" bind="false" />

<!-- Event moving the flow to another state -->
<transition on="next" to="reviewCart" />
```

With `refresh`, the flow stays in the current state and may re-render the view, causing `on-render` to run. With `next`, the flow leaves the current state; if `reviewCart` is a `view-state`, `reviewCart`'s render actions run when the new state is displayed.

**Do not confuse `on-render` with transition actions.** Transition actions run while handling a specific event; `on-render` runs whenever the view needs to be displayed, regardless of which event led to that display.

## 4. Complete Example: Preparing Data for Search and Pagination

Suppose a flow lets users filter products and then proceed to an order review screen. You want to:

1. Preserve search criteria across multiple requests.
2. Fetch fresh search results before each render.
3. Refresh the result page when the user searches or paginates.
4. Change state when products are chosen.

### 4.1. XML Configuration

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <on-start>
        <evaluate expression="catalogFlowService.newSearchCriteria()"
                  result="flowScope.searchCriteria" />
    </on-start>

    <view-state id="chooseProducts"
                view="catalog/list"
                model="searchCriteria">

        <binder>
            <binding property="keyword" />
            <binding property="categoryId" />
        </binder>

        <on-render>
            <evaluate expression="catalogQueryService.search(searchCriteria)"
                      result="viewScope.productResults" />
        </on-render>

        <!-- User edits filters and requests a new search. -->
        <transition on="search">
            <evaluate expression="searchCriteria.resetPage()" />
        </transition>

        <!-- Pagination event only changes page, without rebinding filters. -->
        <transition on="nextPage" bind="false">
            <evaluate expression="searchCriteria.nextPage()" />
        </transition>

        <transition on="previousPage" bind="false">
            <evaluate expression="searchCriteria.previousPage()" />
        </transition>

        <!-- Move to next step once user finishes selecting. -->
        <transition on="review" to="reviewCart" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="reviewCart" view="catalog/review">
        <transition on="back" to="chooseProducts" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

This example focuses on **rendering and navigation**. To run in a real application, you must register the two service beans, search DTOs, view renderer, form binding/validation, and product selection handling. The `confirm` step here only illustrates a transition; if an actual order must be created, call a business service before entering `completed` and handle write errors as well.

### 4.2. Model Holding Search Criteria

Simple DTO example:

```java
import java.io.Serializable;

public class SearchCriteria implements Serializable {
    private static final long serialVersionUID = 1L;

    private String keyword = "";
    private Long categoryId;
    private int page;

    public String getKeyword() {
        return keyword;
    }

    public void setKeyword(String keyword) {
        this.keyword = keyword;
    }

    public Long getCategoryId() {
        return categoryId;
    }

    public void setCategoryId(Long categoryId) {
        this.categoryId = categoryId;
    }

    public int getPage() {
        return page;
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

`SearchCriteria` is placed in `flowScope` inside `<on-start>`, so events within `chooseProducts` see the same search criteria. If the user moves to `reviewCart` and goes back to `chooseProducts`, the data in `flowScope` can still be used to re-run the query.

In a real application, validate/bound `keyword`, `categoryId`, page number, and `pageSize` on the server side. `nextPage()` here is intentionally minimal for illustration: the service must reject excessive page numbers or invalid pagination states.

### 4.3. Read-Only Service Layer for Display Data

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CatalogQueryService {
    private final ProductQueryRepository repository;

    public CatalogQueryService(ProductQueryRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public ProductSearchResult search(SearchCriteria criteria) {
        // Apply validated page/pageSize limits and filters.
        // Fetch only data permitted for the current user.
        // Build the required DTO or projection before the transaction ends.
        return repository.findVisibleProducts(
                criteria.getKeyword(),
                criteria.getCategoryId(),
                criteria.getPage()
        );
    }
}
```

`ProductQueryRepository`, `ProductSearchResult`, and `findVisibleProducts(...)` are illustrative application-implemented components. `ProductSearchResult` should be a compact DTO containing the product list, total count, and pagination metadata; avoid keeping large JPA entities or uninitialized proxies in scope.

The read transaction exists only while the service method runs. After returning the DTO, the flow holds the result for the view without keeping an `EntityManager` or database connection open while waiting for user interaction.

### 4.4. Why Is `on-render` the Right Place?

In order:

```text
First visit:
  on-start → create SearchCriteria(page=0)
  enter chooseProducts → on-render search(page=0) → render

Click Search:
  bind keyword/categoryId → transition search → resetPage()
  on-render search(page=0, new filters) → re-render

Click Next Page:
  transition nextPage → page increments
  on-render search(new page) → re-render

Go to Review:
  transition review → leave chooseProducts → enter reviewCart

Click Back from Review:
  return to chooseProducts (new entry)
  on-render search(using SearchCriteria still held) → render
```

If you placed the query in `chooseProducts`'s `<on-entry>`, `search` or `nextPage` actions that **remain in the same state** would not create a new state entry, so data might not refresh. If you placed the query inside every individual transition, validation-failure render paths or backward navigations are easy to miss.

## 5. Which Scope Should Data in `on-render` Use?

A render action can read data from multiple scopes and write results to an appropriate scope.

| Scope | Typical lifetime | Suitable examples |
| --- | --- | --- |
| `requestScope` | Currently processed request | Auxiliary data needed only during the current render pass |
| `viewScope` | From entering `view-state` until leaving the state | Product list, screen pagination info |
| `flowScope` | Throughout a flow execution | Order draft, search criteria kept across multiple steps |
| `conversationScope` | Top-level flow and subflows | Data shared between parent and child flows when genuinely needed |
| `flashScope` | Short-lived data/messages across render/redirect cycle | Messages meant to display briefly |

In the example:

```xml
<evaluate expression="catalogQueryService.search(searchCriteria)"
          result="viewScope.productResults" />
```

`searchCriteria` lives in `flowScope`, whereas `productResults` belongs to `viewScope`. This split is deliberate:

- Users want to keep their keywords or category when returning from the review step.
- The result list can be reloaded when entering `chooseProducts`, so there is no need to retain it across all screens.
- When `on-render` runs again in **the same state**, it overwrites `viewScope.productResults` with the fresh result.

### `viewScope` Is Destroyed Upon Leaving the State

When the flow leaves `chooseProducts` and enters `reviewCart`, the old `viewScope` of `chooseProducts` is gone. Upon returning, it is a fresh entry and `on-render` re-queries products using the `searchCriteria` still held in `flowScope`.

Therefore, if data is **a draft that must cross steps**, store it in `flowScope`; if it is only **reconstructible display data**, use `viewScope` or `requestScope` appropriately.

### Do Not Put Everything Into `flowScope`

A list of thousands of JPA entities with relationships can bloat the flow execution/snapshot, hinder serialization, and increase session storage cost. Instead of stashing the entire list in `flowScope`, retain the search criteria and required IDs, and re-read results in `on-render`.

Conversely, avoid unnecessarily re-reading expensive immutable data on every request. You can use time-bounded caching or keep a small DTO in an appropriate scope, while considering permission sensitivity, user sessions, and updates from other requests.

## 6. `on-render` With Binding and Validation

Suppose the search form has `minPrice` and `maxPrice` fields. The user submits:

```text
minPrice=5000000
maxPrice=100000
```

When the validator determines the price range is invalid, Web Flow can **re-render the same view-state** for the user to fix. During that render, `<on-render>` remains the point that prepares screen data.

However, note three details:

1. **Validation happens before the corresponding transition executes.** If validation blocks the `search` event, actions inside the transition—such as `resetPage()`—may not have run yet.
2. **A render action is not a validator.** Field errors and messages should be produced by binding/validation mechanisms and passed to the template via `MessageContext` or the corresponding view facility.
3. **Form data may not yet be valid for querying.** A service called from `on-render` must have a policy for a model with errors: use the last valid criteria, return an empty result with explanation, or skip querying when data is incomplete.

Do not let `catalogQueryService.search(...)` assume all criteria are valid on every render; the user may have just submitted invalid input. You can maintain two separate models:

- `filterForm`: data currently being entered and validated.
- `appliedCriteria`: criteria already accepted for querying.

When the `search` event is valid, a transition action copies validated values from `filterForm` to `appliedCriteria`. `on-render` only reads `appliedCriteria`. That way, when the user enters invalid input, the screen can still show results matching the latest valid filter alongside the error prompt.

```mermaid
flowchart TD
    A["Form sends search event"] --> B{"Binding / Validation"}
    B -->|"Invalid"| C["Stay in state, display errors"]
    B -->|"Valid"| D["Transition: update appliedCriteria"]
    C --> E["on-render: read appliedCriteria"]
    D --> E
    E --> F["Render view with results + messages"]
```

**Do not work around errors by forcing `validate="false"` on all transitions.** Events requiring form validation must go through validation; cancel or pagination events may opt into `bind="false"` when business logic permits.

## 7. Both Full Rendering and Ajax Fragments Need Data

`on-render` does not run only when returning a **full page**. When an Ajax event requests refreshing a fragment, data for that fragment must also be prepared.

Example:

```xml
<view-state id="chooseProducts"
            view="catalog/list"
            model="searchCriteria">
    <on-render>
        <evaluate expression="catalogQueryService.search(searchCriteria)"
                  result="viewScope.productResults" />
    </on-render>

    <transition on="search">
        <evaluate expression="searchCriteria.resetPage()" />
        <render fragments="resultsPanel,messagesPanel" />
    </transition>

    <transition on="nextPage" bind="false">
        <evaluate expression="searchCriteria.nextPage()" />
        <render fragments="resultsPanel" />
    </transition>
</view-state>
```

For the `nextPage` event, the typical sequence is:

1. The Ajax request carries the `nextPage` event along with a valid execution key.
2. Web Flow restores the execution, executes the transition, and increments the page.
3. `<on-render>` queries results for the new page.
4. A compatible view renderer renders only `resultsPanel` as requested.
5. The client receives the response and updates the corresponding region.

**Integration note:** `<render fragments="resultsPanel" />` declares which fragment to render; to actually return only a DOM region, the view technology and Ajax integration must recognize this fragment and know how to handle the response. Simply adding `<div id="resultsPanel">` in HTML or calling `fetch(...)` manually does not guarantee Web Flow will slice the HTML. Integrations like JSF Ajax, legacy Tiles, or custom adapters have different fragment contracts.

### Partial Rendering Does Not Automatically Make Queries Lighter

Even when the browser only updates `resultsPanel`, `on-render` may still execute `catalogQueryService.search(...)`. Therefore, optimize queries in the service: use database pagination, cap page sizes, return compact DTOs/projections, and avoid fetching oversized object graphs.

## 8. Do Not Place Side-Effecting Writes in `on-render`

A dangerous design mistake:

```xml
<!-- AVOID: re-rendering can create the order multiple times -->
<on-render>
    <evaluate expression="orderService.createOrder(orderDraft)" />
</on-render>
```

Because `on-render` can run multiple times, order creation could repeat on page refresh, validation failures, client Ajax events, or whenever the flow needs to re-render for any other reason.

Instead, put write commands into a dedicated business step:

```xml
<view-state id="reviewOrder" view="checkout/review">
    <on-render>
        <evaluate expression="checkoutQueryService.prepareSummary(orderDraft)"
                  result="viewScope.orderSummary" />
    </on-render>

    <transition on="confirm" to="submitOrder" />
</view-state>

<action-state id="submitOrder">
    <evaluate expression="orderCommandService.submit(orderDraft)" />
    <transition on="success" to="completed" />
</action-state>

<end-state id="completed" />
```

`checkoutQueryService.prepareSummary(...)` should be a read/view-preparation operation. `orderCommandService.submit(...)` lives in a service with a short transaction that re-checks permissions, pricing, inventory, and business rules. The XML above illustrates the happy path; a real application must include recovery branches for persistence failures and duplicate-submission protection.

### "Safe to Re-invoke" Property of Render Actions

A good render action generally has these traits:

- **Safe to invoke repeatedly** without mutating business data.
- Reads only data the user is permitted to see.
- Does not send emails, process payments, deduct inventory, or make lasting state updates.
- Does not depend on which render iteration this is, unless intentionally designed and tested.
- Does not hold an `EntityManager`, stream, or transaction open once results are returned for view rendering.

A read query may still consume resources or emit technical logs/audits; that is a performance and observability concern. The essential point is never placing **non-repeatable business side effects** inside render actions.

## 9. Connecting the Service Layer, Read Transactions, and DTOs

`on-render` often calls a service to read from a database. In Spring, this can be implemented with:

```java
@Transactional(readOnly = true)
public ProductSearchResult search(SearchCriteria criteria) {
    // Query data; map into renderable DTOs within the transaction.
    return repository.search(...);
}
```

Once the transaction ends, **JPA entities fetched within it may become detached**. If the view renders after the service returns and attempts to access an uninitialized `LAZY` association, the application can hit lazy initialization errors.

Therefore, data returned to the view should be:

- DTOs/projections containing the fields needed for display.
- Bounded, paginated lists.
- Objects suitable for storage in Web Flow scopes/snapshots if required.
- Data already authorized and sanitized per security requirements.

An anti-pattern to avoid is keeping a JPA connection open while waiting for the user. A `view-state` can pause for minutes or longer; transactions should conclude inside service calls, letting Web Flow persist executions separately.

## 10. Preparing Dynamic Data vs. Stable Data

Not every kind of data needs to be queried on every render.

| Data type | Where to consider preparing it | Reason |
| --- | --- | --- |
| Filtered, paginated result list | `on-render` + query service | Changes across events within the same state |
| Result counts, pagination labels | `on-render` or derived from query result | Must match the current list |
| Multi-step order draft | `on-start` + `flowScope` | Must persist across view-states |
| Slowly changing country/product type lists | Cache/service, loaded when needed | Avoids redundant queries |
| Data needed only upon first entering a state | `on-entry` | No need to re-run on every render |
| Request validation messages | Validator/`MessageContext` | Reflects current binding/validation errors |
| Persisting order after confirmation | Write service from transition/action-state | Ensures mutation is driven by a business event |
| Data visibility per current account | Read service/permission policy | Must be checked at access time, even if cached |

For example, a static filter menu can be cached, while the result table should update per keyword/page. Choosing the right preparation point keeps `on-render` readable and prevents scope abuse.

### Service Data Can Change While the User Waits

A user opens the product screen, and afterward prices or stock levels change. `on-render` allows showing updated info when the view re-renders. Yet displaying updated info **does not replace** re-checking prices/stock in the service when submitting the order: those two moments can still be minutes apart.

## 11. Common Pitfalls and How to Fix Them

### 11.1. Pagination Runs, Yet Results Stay on the Old Page

**Symptom:** `nextPage()` incremented the page, but the table still displays the previous page.

**Check:** Is the query inside `on-render` or only `on-entry`? Does `search(...)` actually use `searchCriteria.page`? Is `viewScope.productResults` being overwritten by a later action?

### 11.2. Returning to a Screen Makes the List Disappear

**Common cause:** the list was stored in the old `viewScope`; when leaving the state, that scope was destroyed.

**Fix:** keep **search criteria** in `flowScope`, and re-prepare results in `on-render` upon returning. Never assume `viewScope` survives across states.

### 11.3. Form Is Invalid, Yet `on-render` Throws an Exception

**Cause:** the query service assumed fields were already validated, while the form still contains invalid data during re-render.

**Fix:** validate inputs in the service and have a strategy for invalid filters; you can keep a separate valid `appliedCriteria`. Let validators provide error messages instead of catching everything and returning misleading empty results.

### 11.4. Refreshing Creates Another Record

**Cause:** a write command was placed inside `<on-render>`.

**Fix:** move writes to an `action-state` or confirmation transition action; implement transactions/idempotency in the service. Do not rely on an `alreadyRendered` session flag as your primary duplicate-write guard.

### 11.5. Fragment Renders, Yet Data Is Stale

**Check:** Is the Ajax event decoded properly? Did `on-render` run? Were filter parameters bound properly? Does the fragment renderer read the new `viewScope.productResults`? Is the client response being overwritten by an out-of-order concurrent request?

### 11.6. `LazyInitializationException` After the Service Finishes Reading

**Cause:** the view accesses a `LAZY` property on a detached entity.

**Fix:** use DTOs/projections or fetch all render-required fields inside the read transaction. Do not hold an entire persistence context inside the flow execution.

### 11.7. Screen Slows Down Over Repeated User Interactions

**Check:** Is `on-render` querying large unpaginated lists, making redundant service calls, or building heavy object graphs? Can static data be cached or queries combined sensibly? Are snapshots/sessions storing oversized objects?

### 11.8. User Loses Permissions, Yet Fragment Still Shows Old Data

**Cause:** data was cached in a broad scope without binding to access permissions or re-checking permissions during query.

**Fix:** enforce authorization inside the query service, and design per-user/tenant caches with proper invalidation policies. Never treat hiding a client button as security.

## 12. Testing `on-render` Against Realistic Scenarios

When writing flow tests, do not verify only the `state ID`: confirm that display data is prepared properly **on every render path**.

| Scenario | State | Expectations for `on-render` and data |
| --- | --- | --- |
| Start flow | `chooseProducts` | First-page query runs, results appear |
| Submit valid `search` | Stay in `chooseProducts` | New criteria applied and re-queried |
| Submit `nextPage` | Stay in `chooseProducts` | Page increments, next page results shown |
| Submit `previousPage` | Stay in `chooseProducts` | Page decrements with lower bound, non-negative |
| Binding/validation error | Stay in `chooseProducts` | Form shows errors, render action causes no writes |
| Ajax update `resultsPanel` | Stay in `chooseProducts` | Fresh data prepared before fragment renders |
| Move to `reviewCart` | Leave `chooseProducts` | Does not re-invoke old state's `on-render` to cause side effects |
| Return to `chooseProducts` | Re-enter state | Query runs with criteria retained in `flowScope` |
| User session/flow expired | Old execution cannot resume | Returns appropriate session error; does not fake lost scopes |
| Read service fails | Do not render bogus data | Has notification/retry policy or error view |
| Access permissions change | Re-render | Data contains only items the user is still permitted to view |
| Repeated refreshes | Same state on valid requests | Does not create orders, send emails, or duplicate business ops |

### Unit Testing Service Logic and Flow Integration

You can mock the query service in flow tests to verify:

```text
startFlow()
  → state = chooseProducts
  → search(criteria page=0) is called

event nextPage
  → state remains = chooseProducts
  → criteria.page = 1
  → search(criteria page=1) is called when view renders

event review
  → state = reviewCart
```

This is a **test description**, not directly runnable code. Exact test APIs depend on Web Flow version, how `MockExternalContext` is constructed, and how views are rendered in the test environment.

With Ajax, you need **view/HTTP integration tests** to prove the fragment is genuinely rendered and the client updates the right DOM region. Unit testing state transitions alone cannot verify `ViewResolver`, fragment responses, redirects, or behavior when JavaScript is disabled.

### Metrics to Watch When Optimizing

When a render action queries a database, you can measure:

- Number of `on-render`/query service calls per interaction.
- Query and render duration.
- Rows/bytes fetched and DTO size in scope.
- Number of consecutive or retried Ajax events.
- Rate of validation errors forcing view re-renders.

These metrics help identify overly heavy render actions rather than merely concluding "Ajax is faster" from UI feel.

## 13. Practice Exercise

Design the `view-state` for a `selectCourse` screen in a course registration flow:

```text
selectCourse → reviewEnrollment → completed
```

Requirements:

1. When starting the flow, create `CourseSearchCriteria` with `keyword=""`, `page=0`.
2. Before each render, `courseCatalog.search(criteria)` fetches the course list and writes it to `viewScope.courses`.
3. Event `filter` binds `keyword`, resets `page=0`, and re-renders the list.
4. Event `nextPage` increments the page while remaining in `selectCourse`.
5. Event `review` transitions to `reviewEnrollment`.
6. When the user navigates back from `reviewEnrollment`, search criteria are preserved and the list is reloaded.
7. No official enrollment write occurs inside `on-render`.

Suggested XML snippet:

```xml
<on-start>
    <evaluate expression="courseFlowService.newCriteria()"
              result="flowScope.criteria" />
</on-start>

<view-state id="selectCourse"
            view="courses/select"
            model="criteria">
    <on-render>
        <evaluate expression="courseCatalog.search(criteria)"
                  result="viewScope.courses" />
    </on-render>

    <transition on="filter">
        <evaluate expression="criteria.resetPage()" />
    </transition>

    <transition on="nextPage" bind="false">
        <evaluate expression="criteria.nextPage()" />
    </transition>

    <transition on="review" to="reviewEnrollment" />
</view-state>
```

Add the service model and error display handling when keywords or filter criteria are invalid. If you want to update `courseList` via Ajax, add fragment rendering **after** selecting a supporting view technology, then test full-page rendering as well.

**Self-check question:** If you move `courseCatalog.search(criteria)` from `<on-render>` to `<on-entry>`, will `nextPage` inside `selectCourse` still automatically reload the new list? If not, where would you have to adjust data preparation?

## 14. Key Takeaways

`<on-render>` is an important hook in Spring Web Flow's **render lifecycle**:

- It runs immediately before a `view-state` is rendered, including same-state re-renders and supported fragment updates.
- It is suited for **reading and preparing display data**, such as lists, result counts, summaries, and form choices.
- `on-start` creates flow-wide data; `on-entry` runs only upon entering a state; `on-render` can run multiple times during a single stay in a state.
- `flowScope` suits data needed across steps, while `viewScope` suits results specific to the currently open screen.
- Render actions should be **safe to invoke repeatedly** and contain no side-effecting write logic.
- Binding/validation, access permissions, query performance, and fragment rendering capability must match the application's actual mechanisms.

### References

- [Spring Web Flow Reference Guide 3.0.x — View State and Render Actions](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/): sections on `view-state`, `on-render`, event handlers, and view scope.
- [Spring Web Flow Reference Guide 3.0.x — Rendering Views](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/): full view rendering, fragment rendering, and Ajax integration.
- [Spring Framework Reference — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): short transactions in the service layer.
- [Spring Data JPA Reference — Repositories](https://docs.spring.io/spring-data/jpa/reference/repositories.html): repository data querying and pagination.
