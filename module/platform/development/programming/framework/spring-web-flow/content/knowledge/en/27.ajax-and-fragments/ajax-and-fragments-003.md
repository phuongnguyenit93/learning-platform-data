# Full View Rendering and Partial Rendering in Spring Web Flow

## Learning Objectives

Spring Web Flow models multi-step web journeys using **states**, **events**, **transitions**, and **subflows**. Each `view-state` typically waits for user interaction before the flow continues. In the **Ajax and Fragments** chapter, an important question is: when an event is sent to the server, should the application **re-render the entire screen** or only **update a UI region**?

This lesson explains **full view rendering** and **partial rendering (fragment rendering)** in Spring Web Flow, including:

- Distinguishing both rendering modes by **UI update scope**, without confusing them with state transitions.
- Using `view-state`, transitions without `to`, `<render fragments="..."/>`, and `<on-render>` to implement filtering/pagination.
- Understanding the requirements at the template, Spring MVC/JSF, and Ajax handler layers so fragments actually appear on the page.
- Distinguishing Ajax requests in the same `view-state` from Ajax requests that **transition to another view-state**, along with the meaning of `mode=embedded`.
- Handling form binding, validation, messages, expired sessions, duplicate requests, and security issues.
- Building a test matrix for full rendering, partial rendering, and step transitions.

## 1. Two Rendering Approaches Serving Different Needs

Suppose a product search page in an ordering process displays the following regions:

```text
┌──────────────────────────────────────────────┐
│ Navigation bar, user status                  │
├──────────────────────────────────────────────┤
│ Product filters                              │
├──────────────────────────────────────────────┤
│ Results list + pagination                    │
├──────────────────────────────────────────────┤
│ Messages and total product count             │
└──────────────────────────────────────────────┘
```

When the user opens the screen initially, the server must produce **the entire page**. However, when they click "Next Page", the part that needs to change is usually only **the results list** and possibly the total count message. Reloading the navigation bar, layout, and unrelated regions makes the UI flicker or transfers more content than necessary.

| Criterion | Full view rendering | Partial (fragment) rendering |
| --- | --- | --- |
| Output scope | Entire view content per renderer configuration | Only one or more selected fragments |
| Typical experience | Opening a flow, switching screens, refreshing the page | Pagination, list filtering, updating messages |
| HTTP | Usually browser navigation or a full-render response | Usually an Ajax request, then client replaces DOM regions |
| May reload layout | Yes | Usually does not reload the entire layout |
| Flow state | May newly enter a `view-state` or re-render the old state | Usually stays in the same `view-state` and runs an internal event |
| Server-side data/work | Render actions and queries can still run | Render actions and queries **can still run**; does not automatically save server work |
| Integration prerequisites | Appropriate view resolver/renderer | Also requires Ajax detection and **accurate fragment rendering** |

**Important distinction:** "partial rendering" describes **the UI-updating response content**, while "staying in the same state" describes **flow navigation**. The two often go together, but they are not strictly equivalent.

## 2. Full View Rendering: Rendering an Entire Screen

A `view-state` defines where the application displays a UI and waits for an event:

```xml
<view-state id="searchProducts" view="catalog/search">
    <transition on="chooseProduct" to="reviewProduct" />
</view-state>
```

When the flow enters `searchProducts`, Web Flow resolves the logical view `catalog/search` according to configuration, prepares data, and returns the UI to the browser. When the `chooseProduct` event is handled successfully, the flow transitions to `reviewProduct`; another view-state may be rendered next.

A full render typically proceeds as follows:

```mermaid
sequenceDiagram
    participant U as Browser
    participant F as Spring Web Flow
    participant V as View renderer
    U->>F: Launch flow / navigate to view-state
    F->>F: Select state and run render actions
    F->>V: Render view
    V-->>F: Full view content
    F-->>U: HTTP response / redirect then render
    Note over U,F: User interacts; render request has finished
```

In normal mode, Spring Web Flow favors **Post/Redirect/Get (PRG)** when transitioning to a new view-state: the server may return a redirect and the browser performs a GET to fetch the view. This makes Refresh/Back behavior more predictable during multi-step navigation.

However, **full view** is not synonymous with a new state. A `view-state` can also be full-rendered again if:

- A request targets the same state without requesting fragments.
- An event completes without specifying partial rendering.
- Binding/validation fails and the current screen must re-display errors.
- The client performs an appropriate GET/refresh to reload the whole page.

If the user is only switching result pages on the same screen, you can design a partial-update flow instead of creating a separate state for each page number.

## 3. Partial Rendering: Refreshing Only Fragments

A **fragment** is a UI region that the view technology can identify and render independently. For instance, `resultsPanel` contains only the results table and pagination buttons. With an Ajax request, the server can return the fragment's HTML and the client swaps the corresponding section on the open page.

```text
Current page                                After nextPage event
─────────────────────────────              ─────────────────────────────
Header: unchanged                          Header: unchanged
Filters: unchanged                         Filters: unchanged
resultsPanel: Page 1        ──────────>    resultsPanel: Page 2
Messages: unchanged                        Messages: unchanged
Footer: unchanged                          Footer: unchanged
```

In Spring Web Flow, the common way to express this is declaring `<render>` inside a transition:

```xml
<view-state id="searchProducts" view="catalog/search">
    <transition on="nextPage">
        <evaluate expression="searchCriteria.nextPage()" />
        <render fragments="resultsPanel" />
    </transition>
</view-state>
```

Meaning:

1. The flow is in the `searchProducts` state.
2. The browser sends the `nextPage` event.
3. The transition **has no `to` attribute**, so it is an event handler in **the same state**.
4. `<evaluate>` updates the page number on `searchCriteria`.
5. `<render fragments="resultsPanel" />` instructs the renderer to return the `resultsPanel` fragment after processing the event.
6. With compatible Ajax integration, the client receives the fragment and updates the matching region.

This is the fragment-rendering syntax documented by Spring Web Flow. **Merely adding `<render>` to XML is not enough for arbitrary template engines and JavaScript snippets to update the DOM automatically.** The view layer must know what that fragment is, and the Ajax layer must understand the response.

### Rendering Multiple Fragments Together

When pagination also changes the total result count or messages:

```xml
<transition on="nextPage">
    <evaluate expression="searchCriteria.nextPage()" />
    <render fragments="resultsPanel,messagesPanel" />
</transition>
```

Fragment IDs are separated by **commas**. Both names must match units recognized by the view technology. With Tiles, a fragment can correspond to a **Tiles definition attribute**; with JSF, it can be a **component ID/client ID**; with a custom template mechanism, it depends on how the server resolves fragments.

Do not assume that simply having `<div id="resultsPanel">` in an HTML file means every `ViewResolver` will automatically slice out and return that fragment.

## 4. Complete Example: Filtering and Pagination in the Same `view-state`

Suppose the first step of an ordering flow lets users filter products, browse result pages, and then choose a product to move to the confirmation step.

### 4.1. Flow Definition

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <on-start>
        <evaluate expression="catalogFlowService.newCriteria()"
                  result="flowScope.searchCriteria" />
    </on-start>

    <view-state id="searchProducts"
                view="catalog/search"
                model="searchCriteria">

        <binder>
            <binding property="keyword" />
            <binding property="categoryId" />
        </binder>

        <on-render>
            <evaluate expression="catalogFlowService.search(searchCriteria)"
                      result="viewScope.products" />
        </on-render>

        <!-- Apply filters while staying on the search screen. -->
        <transition on="applyFilter">
            <evaluate expression="searchCriteria.resetPage()" />
            <render fragments="resultsPanel,messagesPanel" />
        </transition>

        <!-- Two pagination events that do not need to re-bind filter inputs. -->
        <transition on="nextPage" bind="false">
            <evaluate expression="searchCriteria.nextPage()" />
            <render fragments="resultsPanel" />
        </transition>

        <transition on="previousPage" bind="false">
            <evaluate expression="searchCriteria.previousPage()" />
            <render fragments="resultsPanel" />
        </transition>

        <!-- Once a product is chosen, the flow transitions to another screen. -->
        <transition on="chooseProduct" to="reviewSelection" />

        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="reviewSelection" view="catalog/review">
        <transition on="back" to="searchProducts" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

This is an XML sample focused on rendering mechanics. To run in practice, a project needs flow configuration, a `catalogFlowService` bean, the `SearchCriteria` class, views, a fragment renderer/Ajax integration, validation, and product selection logic. `reviewSelection` here only illustrates navigation; a real application must persist the selection and run business checks before confirmation.

### 4.2. Meaning of the Data in the Example

`catalogFlowService.newCriteria()` creates a search object stored in `flowScope` because the user might go to the review screen and return. You can picture the model as follows:

```java
import java.io.Serializable;

public class SearchCriteria implements Serializable {
    private static final long serialVersionUID = 1L;

    private String keyword;
    private Long categoryId;
    private int page = 0;

    public void nextPage() {
        page++;
    }

    public void previousPage() {
        page = Math.max(0, page - 1);
    }

    public void resetPage() {
        page = 0;
    }

    // Getters/setters for properties needed for binding and reading from the service.
}
```

The model can be extended with `pageSize`, `sort`, price filters, and validation. In a real application, the service should enforce valid page bounds, limit items per page, and prevent the client from setting arbitrary unchecked query values.

Query results are written to `viewScope.products`, since this data only serves the search screen. When leaving the state for `reviewSelection`, `searchProducts`'s view scope ends; if the user returns, the render action can re-query. If the list is large, keep lightweight DTOs/projections rather than entire JPA object graphs.

### 4.3. Why Use `<on-render>`?

```xml
<on-render>
    <evaluate expression="catalogFlowService.search(searchCriteria)"
              result="viewScope.products" />
</on-render>
```

`<on-render>` executes **before rendering the view** in these situations:

- Entering `searchProducts` for the first time.
- An event handler requests **re-rendering the full view**.
- An event handler requests **rendering one or more fragments**.

Therefore, when `nextPage()` increments the page number, `search(...)` fetches the new page's data before `resultsPanel` is re-rendered. If the query were placed only in `<on-entry>`, it **would not re-run** after each pagination event in the same state.

Choosing `<on-render>` also has a consequence: **partial rendering can still query the database, invoke services, and consume CPU**. Partial rendering primarily reduces the UI/response area that must be updated; it does not automatically shortcut all server-side work. Never place order creation, email sending, payment charging, or non-idempotent writes inside `<on-render>`, because it may run multiple times.

### 4.4. Why Do Some Transitions Omit `to`?

Compare:

```xml
<!-- Same view-state, handle event then render fragment. -->
<transition on="nextPage" bind="false">
    <evaluate expression="searchCriteria.nextPage()" />
    <render fragments="resultsPanel" />
</transition>

<!-- Leave current state to go to another state. -->
<transition on="chooseProduct" to="reviewSelection" />
```

The `nextPage` transition is an **event handler**: flow logic does not leave `searchProducts`, so the state's `viewScope` remains intact. The `chooseProduct` transition moves the flow to `reviewSelection`; the new state is rendered according to the corresponding navigation mechanism.

**Do not create separate states for "Page 1", "Page 2", "Page 3"** if they are all the same screen displaying different data. Using one state with a model object like `SearchCriteria` keeps the flow definition much easier to read.

## 5. The Template Must Actually Support Fragments

The XML fragment:

```xml
<render fragments="resultsPanel" />
```

expresses Spring Web Flow's **intent to select render regions**. For the server to return the right content and the client to apply it, a consistent **fragment contract** is needed across the view technology, server, and Ajax library.

### 5.1. Conceptual UI Example

A full view might be structured into sections:

```html
<main id="catalogPage">
  <section id="filterPanel">
    <!-- Form inputs for keyword and categoryId -->
  </section>

  <section id="messagesPanel" aria-live="polite">
    <!-- Messages and errors related to actions -->
  </section>

  <section id="resultsPanel" aria-live="polite">
    <!-- Product list + pagination buttons -->
  </section>
</main>
```

This is a **DOM model** to help learners visualize update regions. It is **not** a template engine that performs fragment extraction automatically. HTML `id` values must map to fragment names in a way supported by the specific resolver or view renderer.

### 5.2. With Spring MVC and Tiles

Official Spring Web Flow documentation describes fragment integration with **Tiles** via Ajax-aware view classes. In the Tiles model, fragments are identified by **attributes in a Tiles definition**.

Example definition structure (illustrative):

```xml
<definition name="catalog/search" template="/WEB-INF/layouts/main.jsp">
    <put-attribute name="body" value="catalog.body" />
</definition>

<definition name="catalog.body" template="/WEB-INF/catalog/index.jsp">
    <put-attribute name="filterPanel" value="/WEB-INF/catalog/filter.jsp" />
    <put-attribute name="resultsPanel" value="/WEB-INF/catalog/results.jsp" />
    <put-attribute name="messagesPanel" value="/WEB-INF/catalog/messages.jsp" />
</definition>
```

When the view infrastructure is configured properly for Ajax/Tiles, `resultsPanel` can be used as a fragment name in `<render fragments="resultsPanel"/>`. Web Flow 3.x documentation illustrates classes like `AjaxUrlBasedViewResolver` and `FlowAjaxTiles3View` for Tiles 3.

**Version warning:** this is the integration described in Web Flow documentation tied to the older Tiles/Spring JavaScript ecosystem. Do not assume Tiles is the default choice for every modern Spring MVC project. Before using it, verify compatible dependencies and Spring/Servlet versions.

### 5.3. With Other Template Engines

An application using Thymeleaf, JSP composition, custom templates, or modern frontend libraries can support rendering individual blocks, provided it has **a matching view/fragment resolver and response format**.

If the server simply renders full HTML and returns the whole page, a hand-written `fetch(...)` client will **not automatically understand** `<render fragments="...">`. You need one of these integration paths:

- Use an adapter/view technology with built-in Web Flow fragment rendering support.
- Write a compatible renderer/adapter to extract fragments and return responses in a contract the client understands.
- Design dedicated partial UI endpoints while maintaining clear boundaries with Web Flow events and states.

Crucially, avoid pairing two incompatible rendering mechanisms and assuming that matching `id` names alone will make things work.

## 6. Sending Ajax Events While Resuming the Right Flow Execution

Every Web Flow event must identify **the current flow execution**. With standard Spring MVC views, the framework can provide the flow continuation URL, usually via the `flowExecutionUrl` variable. Events can be sent via the `_eventId` parameter or a button name `_eventId_<eventName>`.

Illustrative form in a JSP view:

```html
<form id="catalogForm" action="${flowExecutionUrl}" method="post">
    <input name="keyword" type="search" />
    <select name="categoryId">
        <option value="">All</option>
        <!-- Category options rendered server-side -->
    </select>
    <button type="submit" name="_eventId_applyFilter">
        Apply
    </button>
    <button type="submit" name="_eventId_nextPage">
        Next Page
    </button>
</form>
```

In a **standard** request, the form causes the browser to navigate and receive a full page. For **Ajax**, the client must send the event through an Ajax library mechanism compatible with Web Flow, including the current execution URL, relevant form data, and CSRF token.

Example **Ajax protocol illustration snippet**, not yet a complete adapter:

```javascript
async function sendFlowEvent(form, eventName) {
  const data = new FormData(form);
  data.set("_eventId", eventName);

  const response = await fetch(form.action, {
    method: "POST",
    body: data,
    credentials: "same-origin",
    headers: {
      "X-Requested-With": "XMLHttpRequest"
    }
  });

  if (!response.ok) {
    throw new Error("Flow update request failed");
  }

  // From here you need an adapter matching the server's return contract:
  // - parse the fragment response or redirect information,
  // - locate the target element,
  // - replace content safely,
  // - update the flow execution URL/key if required by the response.
  // Do not assume response.text() is solely the HTML of resultsPanel.
  return response;
}
```

The `fetch` snippet above **cannot work end-to-end simply by adding `X-Requested-With`**. Ajax detection depends on the configured `AjaxHandler`; response content depends on the view technology. If a project uses an Ajax library other than Spring JavaScript, it usually must integrate that library via an `AjaxHandler` or equivalent adapter.

For applications whose UI must work when JavaScript is disabled, allow the form to submit normally and receive a full view as **a fallback**, then layer Ajax on top as progressive enhancement.

### Note on Legacy Spring JavaScript

Web Flow documentation shows examples using `Spring.AjaxEventDecoration` and `SpringJavascriptAjaxHandler`. However, the 3.x docs explicitly state that **`spring-js-resources` is a legacy module retained only for backward compatibility and is no longer recommended for new projects**. When studying older examples, focus on the event/fragment principles; for new implementations, verify which Ajax/renderer solution is supported by your target version.

## 7. `AjaxHandler`, Redirects, and Embedded Mode

### 7.1. How Does the Server Recognize an Ajax Request?

Spring Web Flow provides the `org.springframework.js.AjaxHandler` API to integrate Ajax behavior, especially when deciding **whether to redirect** after a request. Documentation notes `SpringJavascriptAjaxHandler` as the default in the Spring JavaScript ecosystem; another implementation can be used when integrating a different frontend library.

This explains why two requests carrying the same event can yield different outcomes at the response layer:

| Request | Flow processing | UI response |
| --- | --- | --- |
| Standard POST `nextPage` | Event handler, stays in `searchProducts` | Can render full view for browser display |
| Ajax `nextPage` with matching fragment renderer | Event handler, stays in `searchProducts` | Can render and return `resultsPanel` |
| Standard POST `chooseProduct` | Transitions to `reviewSelection` | Usually redirects, then renders next view |
| Ajax `chooseProduct` when not embedded | Transitions state | May need redirect/full-page handling |
| Ajax in `mode=embedded` flow | Can transition state | Can avoid flow execution redirect to update embedded flow region |

**Key point:** `AjaxHandler` helps Web Flow recognize requests and handle redirects appropriately; the view renderer decides **which fragments are returned**, and the client must know **how to update the UI**. These responsibilities must connect properly.

### 7.2. State Transitions Normally Redirect

In default mode:

```xml
<transition on="nextPage">
    <render fragments="resultsPanel" />
</transition>
```

does not leave the `view-state`; Ajax partial rendering fits well. Conversely:

```xml
<transition on="chooseProduct" to="reviewSelection" />
```

transitions to a new state. Spring Web Flow 3.x documentation states that **entering a new view-state is normally followed by a client-side redirect** in standard mode. Therefore, do not assume the client can simply swap a small fragment when transitioning to a new screen.

### 7.3. `mode=embedded` for Embedded Flows

If a flow is displayed inside a region of a larger page or inside a dialog, transitioning states by reloading the whole page can lose content outside the flow region. Spring Web Flow supports **embedded mode** to avoid flow execution redirects when handling **Ajax requests**.

Example launching a flow via URL:

```text
/checkout?mode=embedded
```

The `mode=embedded` parameter is passed when **launching the flow**; there is no need to repeat it manually on every request once embedded mode has been entered properly.

For a subflow, the documentation also illustrates passing an input:

```xml
<subflow-state id="editDelivery" subflow="deliveryFlow">
    <input name="mode" value="'embedded'" />
</subflow-state>
```

Embedded mode **does not build frontend components for you**, does not choose HTML fragments automatically, and does not bypass flow execution management. It solves the **redirect** aspect when a flow operates via Ajax inside an embedded region. Client/rendering still require compatible integration.

## 8. Validation: Errors May Require Rendering Multiple Regions

Suppose the user applies filters but enters invalid data, such as `minPrice` greater than `maxPrice`. Form binding/validation can prevent the transition or re-render the view with messages.

```xml
<view-state id="searchProducts" model="searchCriteria">
    <transition on="applyFilter">
        <evaluate expression="searchCriteria.resetPage()" />
        <render fragments="resultsPanel,messagesPanel" />
    </transition>
</view-state>
```

If validation succeeds, the transition runs and requests updating both fragments. If validation fails **before the transition runs**, do not assume `<render>` inside the transition still executes: depending on the flow/view integration, the framework may re-render the current view to display errors.

Therefore, your design should answer:

1. If field errors live inside `filterPanel`, yet the response only updates `resultsPanel`, where will the user see the errors?
2. When a transition is blocked by validation, does the error rendering path send both `messagesPanel` and form controls?
3. If an error occurs while querying the service, should old content remain visible or should a retry notice appear?
4. When Ajax fails, is there a fallback to submit a normal request and receive the full screen?

A helpful design choice is updating both **the form region containing errors** and **the message region** when applying filters, rather than only rendering the results table.

Template example:

```html
<section id="filterPanel">
  <!-- Fields, labels, and field errors -->
</section>

<section id="messagesPanel" role="status" aria-live="polite">
  <!-- Success or error messages -->
</section>

<section id="resultsPanel">
  <!-- Results -->
</section>
```

As in section 5, these `id` attributes only illustrate **DOM regions to update**; server-side fragment names must be mapped properly by the view technology. `aria-live` supports dynamic announcements; for critical errors, consider moving focus to the error region or providing instructions readable by keyboard and screen readers.

## 9. Data Consistency Across Multiple Ajax Requests

Ajax makes it easy for users to fire multiple consecutive events. For example:

```text
T0: User clicks nextPage (request A: page 1 → 2)
T1: Clicks nextPage again (request B: page 2 → 3)
T2: Response B arrives before response A
```

If the client naively swaps the DOM whenever each response arrives, **an older page can overwrite a newer page**. Web Flow's repository provides execution management and locking, but it cannot replace all client-side response coordination logic.

Several mitigations:

- Temporarily disable pagination buttons while loading, or limit concurrent requests.
- Attach a request ID/data version to interactions so only the latest response is applied.
- Abort stale requests on the client if supported by the library, while remembering that an aborted client request may still have reached the server.
- Keep `flowExecutionUrl` and execution keys synchronized with valid responses/redirects; never resend stale keys arbitrarily.
- If an event has business side effects, enforce idempotency and transactions in the service; **never put write operations in a render action**.

In particular, if a user opens multiple tabs for the same flow execution, concurrent updates can cause conflicts or stale snapshots. Define a clear UX policy for stale tabs: prompt to refresh, explain session expiration, or start a new flow.

## 10. Security and Sensitive Data

Partial rendering **does not relax security requirements** compared to full-page rendering. A fragment-updating request is still an HTTP request that can be crafted manually.

| Risk | Recommended measure |
| --- | --- |
| Sending unauthorized events | Check permissions on states/transitions and in services |
| Tampering with out-of-scope form parameters | Binder whitelist + server-side validation |
| CSRF on Ajax POST | Send token per configured Spring Security mechanism |
| XSS inside HTML fragments | Context-aware escaping in templates; never inject raw HTML from input |
| Data leakage in fragment responses | Check data access permissions before rendering; never rely on "hidden buttons" |
| Stale or stolen flow execution keys | Session policy, expiration handling, do not log full sensitive keys |
| Rendering sensitive fragments | Configure appropriate HTTP caching policies; do not allow shared caching by default |

Never use `innerHTML` to insert untrusted content directly without guarantees that the HTML is safe and the response came from an authenticated source. For server-rendered fragments, the server still needs proper context-aware escaping and template controls.

## 11. Performance Trade-offs: Less Downloaded HTML Does Not Guarantee Fewer Queries

Partial rendering can improve user experience by updating only one DOM region and typically transferring fewer bytes over the network. However, it does not automatically cut all processing costs:

| Cost | Full view rendering | Partial rendering |
| --- | --- | --- |
| HTML returned | Full page | Usually smaller |
| DOM regions replaced | Many, possibly the whole page | Selected region(s) |
| `<on-render>` | Runs | **Still runs** |
| Queries in `catalogFlowService.search(...)` | May run | **May still run** |
| Service transaction lifecycle | Follows service calls | Follows service calls; does not change automatically |
| Client/server complexity | Usually simpler | Requires fragment contract, Ajax/redirect, and error handling |

For instance, with a 100,000-product catalog, replacing only `resultsPanel` does not make `search(...)` use SQL pagination automatically. The service must use paginated queries, fetch only displayed fields, enforce reasonable page sizes, and avoid loading huge collections into the session.

Use `<on-render>` for **repeatable read and view-preparation actions**. For expensive work, controlled optimization/caching can help, provided caching never leaks results across users or hides critical authorization changes.

## 12. Common Errors and How to Diagnose Them

### 12.1. Clicking Next Page Reloads the Whole Page

Check whether the request is actually recognized as Ajax by `AjaxHandler`, whether the event matches `nextPage`, and whether the view technology supports fragments. Putting `<render fragments="resultsPanel"/>` on a normal HTML form submission **does not guarantee** the browser will replace a DOM region automatically.

### 12.2. Server Returns Full HTML, Client Tries to Inject It into `resultsPanel`

Check the resolver and response contract. If fragments are not extracted, the entire HTML layout can end up nested inside the results table area. Do not hack around this by slicing HTML strings; fix the view renderer or fragment protocol.

### 12.3. Fragment ID Not Found

`resultsPanel` in XML may not match an ID supported by the renderer. With Tiles, check attribute names; with JSF, check client IDs and naming containers; with other template engines, check fragment mappings. Distinguish **client HTML IDs** from **server fragment identifiers**.

### 12.4. Results Do Not Change Even Though `nextPage()` Ran

Check whether `<on-render>` runs after the event, whether the service reads `searchCriteria.page`, and whether `viewScope.products` is updated. If the query was only in `<on-entry>`, results will not update when re-rendering the same state.

### 12.5. Validation Messages Disappear

Check whether the message container is included in the fragment list. If validation blocks the transition, verify that the error path renders the appropriate form/messages. Do not merely check for HTTP 200; verify that users actually see the error.

### 12.6. Ajax Navigates Screens and Loses Parent Page Content

If a flow is embedded in a modal or page region, review `mode=embedded` and how the client handles responses when changing `view-state`. In default mode, entering a new state usually redirects, which can reload the page outside the flow container.

### 12.7. Ajax Request Reports Non-Existent Execution

Causes include session timeout, invalid/stale execution key, an already-completed flow, or evicted snapshots. The client must handle the expiration flow and let the user restart or recover a business draft rather than forging keys.

### 12.8. Two Rapid Actions Make the UI Jump Backward

Check request/response ordering and how the client applies updates. Consider disabling buttons, aborting older requests, or applying only the newest response; for write operations, combine with service-level concurrency/idempotency checks.

### 12.9. Updating a Fragment Loses Event Bindings

When replacing part of the DOM, JavaScript listeners attached directly to old nodes can disappear. Use event delegation or controlled widget/listener re-initialization after updates. This is a client DOM lifecycle issue, not a `view-state` bug.

## 13. Testing Full View and Partial Rendering

Test two layers separately:

1. **Flow logic:** which events stay in the same state, which transition states, which actions run, and how `viewScope`/`flowScope` change.
2. **HTTP/view/client integration:** whether Ajax requests are detected, whether fragments match the format, whether the right DOM regions are replaced, and how redirects/validation/session errors are handled.

| Scenario | Flow expectation | UI expectation |
| --- | --- | --- |
| Open search page first time | Enters `searchProducts` | Renders full view with filters and results |
| Ajax `nextPage` | Stays in `searchProducts`; page increments | Only `resultsPanel` updates |
| Ajax `previousPage` | Stays in state; page decrements safely | Correct page shown; surrounding layout unchanged |
| Valid Ajax `applyFilter` | Filters bound, page reset | Results and message fragments update |
| `applyFilter` form without JavaScript | Still handles event appropriately | Can fall back to full view rendering |
| Invalid `applyFilter` data | Validation prevents invalid processing | Field/message errors clearly visible |
| `chooseProduct` event | Transitions to `reviewSelection` | Navigates to new view, handles redirect properly |
| Embedded flow state transition via Ajax | Transitions per rules | Embedded flow region updates without reloading parent page |
| Wrong fragment ID | Logic may run | Produces diagnosable rendering error |
| `on-render` with query | Runs on both full and partial renders | Results match criteria/page |
| Expired session/flow | Does not resume old execution | Expiration message and recovery path |
| Two consecutive Ajax requests | Does not corrupt flow state | Old response does not overwrite new response |
| Unauthorized event or missing CSRF | Server rejects | No fragment or sensitive data leaked |

**Note:** `AbstractXmlFlowExecutionTests` or similar flow tests help assert states/events, yet **are not sufficient** to prove that HTML fragments were rendered by `ViewResolver` and updated properly by the browser. That requires MVC/view integration tests and, where applicable, browser tests.

### HTTP Testing Suggestions

In a test environment:

1. Send a request to launch the flow, identify the rendered view, and capture the valid execution URL.
2. Send a request resuming the flow with the `nextPage` event, the Ajax indicator supported by the app, and a valid CSRF token.
3. Verify the response does not contain the full outer layout when partial rendering is configured.
4. Verify page 2 data actually appears and `searchProducts` remains the current state.
5. Send a non-Ajax request for the same event to confirm the full-render path (if progressive enhancement is supported).
6. Send a state-transitioning event to verify redirect or embedded behavior per configuration.

Exact headers/parameters depend on the project's `AjaxHandler` and view technology; do not write tests assuming every frontend uses the same Ajax header.

## 14. Practice Exercise

You are building a course enrollment flow with a `selectCourse` screen. On this screen:

- `filterPanel` contains category and keyword filters.
- `courseList` contains the course list and pagination.
- `messagePanel` displays errors if no matching courses are found.
- `nextPage` and `previousPage` events update only the results without leaving the state.
- `applyFilter` resets to the first page and must update both the list and messages.
- `chooseCourse` transitions to `reviewEnrollment`.

**Requirements:**

1. Write the `view-state` with `<on-render>` querying the list based on the model.
2. Write transitions without `to` for the two pagination events with `<render fragments="courseList"/>`.
3. Write the `applyFilter` transition with `<render fragments="courseList,messagePanel"/>`.
4. Write a transition with `to="reviewEnrollment"` when the user selects a course.
5. Explain what must be configured so Ajax requests actually return only fragments, and what to do when form validation fails.
6. Add tests verifying the browser still works when JavaScript is disabled or the execution has expired.

Suggested structure:

```xml
<view-state id="selectCourse" view="enrollment/select"
            model="courseCriteria">
    <on-render>
        <evaluate expression="courseCatalog.search(courseCriteria)"
                  result="viewScope.courses" />
    </on-render>

    <transition on="nextPage" bind="false">
        <evaluate expression="courseCriteria.nextPage()" />
        <render fragments="courseList" />
    </transition>

    <transition on="previousPage" bind="false">
        <evaluate expression="courseCriteria.previousPage()" />
        <render fragments="courseList" />
    </transition>

    <transition on="applyFilter">
        <evaluate expression="courseCriteria.resetPage()" />
        <render fragments="courseList,messagePanel" />
    </transition>

    <transition on="chooseCourse" to="reviewEnrollment" />
</view-state>
```

This is the flow skeleton; learners should supply the model, service, valid templates/fragments, and corresponding Ajax integration for a real application.

## 15. Key Takeaways

- **Full view rendering** returns the entire view, fitting flow entry or navigating to another screen; standard mode may use Post/Redirect/Get redirects.
- **Partial rendering** requests updating only specific fragments, commonly used when an Ajax event stays in the same `view-state`.
- A transition without `to` is an **event handler**; `<render fragments="fragmentA,fragmentB" />` selects which fragments to re-render.
- `<on-render>` runs **on both full renders and fragment renders**; do not place non-repeatable side-effecting writes inside it.
- `AjaxHandler`, the view resolver/renderer, and the frontend must share **a compatible response contract**. A lone HTML `id` or `X-Requested-With` header does not guarantee partial rendering.
- `mode=embedded` helps embedded flows avoid redirects when transitioning states via Ajax; it does not replace the renderer or client update logic.
- Binding, validation, security, execution key management, and session handling must still be correct even when refreshing just one corner of a screen.

### References

- [Spring Web Flow 3.0.2 Reference Guide — Rendering Views](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#rendering-views): `view-state`, `on-render`, event handlers, and `<render fragments>`.
- [Spring Web Flow 3.0.2 Reference Guide — Spring MVC Integration](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#spring-mvc-integration): form events and embedded flows.
- [Spring Web Flow 3.0.2 Reference Guide — Spring JavaScript Quick Reference](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#spring-javascript-quick-reference): Ajax handlers, Tiles fragment rendering, and the legacy `spring-js-resources` note.
- [Spring Web Flow 3.0.2 Reference Guide — JSF Integration](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#jsf-integration): partial rendering via JSF Ajax and component ID lists.
