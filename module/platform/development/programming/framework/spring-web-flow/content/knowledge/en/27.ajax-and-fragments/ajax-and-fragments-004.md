# The render Element and fragments List in Spring Web Flow

In a multi-step journey, users sometimes need to **refresh part of a screen** while remaining in the current state. For example, at the course selection step, they change the keyword, click **Search**, and only the results area and count summary update. They do not need to reload the navigation bar, header, or the entire registration page.

Spring Web Flow provides the **`<render>`** element, commonly written as **`<render fragments="..."/>`** inside a `view-state` transition. It describes **which parts of the active view need to be rendered**, so the view/Ajax system can return an appropriate response. To use it properly, you must distinguish three layers: **Web Flow selects the fragments**, **the view renderer generates the fragment content**, and **the UI library inserts that content into the right DOM region**.

This lesson belongs to the **Ajax and Fragments** chapter of the **SPRING_WEB_FLOW** module. Related concepts include states, events, transitions, form binding/validation, flow/view scope, Spring MVC integration, testing Ajax requests, and recovering from expired executions. The goal is to practice designing `<render fragments="..."/>` from XML to the UI while understanding the limits of each component.

After this lesson, you will be able to:

1. Describe the meaning of `<render>` and the `fragments` attribute; distinguish them from transition `to` and `on-render`.
2. Use internal transitions of a `view-state` to handle events and re-render one or more fragments.
3. Design a fragment-name contract between flow XML, the view renderer, and the JavaScript/JSF client.
4. Handle binding/validation errors, `viewScope` data, and selections that must remain in `flowScope` during partial page updates.
5. Test partial rendering, Ajax redirects, response content, requests to old flow executions, and race conditions.

> **Technology note:** the `<render fragments="..."/>` syntax belongs to Spring Web Flow; however, "slicing" HTML into fragments depends on a compatible rendering engine. Examples using Spring JavaScript/Apache Tiles in historical docs do not work out of the box on every modern Spring stack. With JSF, the Ajax protocol and component IDs also follow their own rules. Integration examples should be verified against your exact versions of Spring Web Flow, Spring MVC, view technology, and browser library.

## 1. Why Is the render Element Needed?

A `view-state` typically represents the screen with which the user is interacting. There are two main categories of events:

- **Step-transition events:** moving from `browse` to `review` after selecting a course.
- **Same-screen events:** filtering results, pagination, refreshing suggestions, opening dependent lists.

If every filter action moved to a new state and reloaded the entire page, the UX could flicker, lose scroll position, lose focus, and waste rendering resources. When an event **does not leave the view-state**, Spring Web Flow can specify which parts to re-render:

```xml
<view-state id="browse" view="catalog/browse">
    <transition on="search">
        <render fragments="resultsPanel"/>
    </transition>
</view-state>
```

This snippet expresses the intent: handle the `search` event while in `browse`, keep the active view, and request rendering `resultsPanel`. It **does not yet** specify where the result list comes from; the data-query action and view renderer will be added in later sections.

Three responsibilities to keep separate:

| Component | What does it decide? | What does it NOT do on its own? |
| --- | --- | --- |
| `<transition on="search">` | Which event is handled in the current state | Does not query data or update the DOM automatically |
| `<render fragments="resultsPanel"/>` | Which part of the view is requested to render | Does not slice an arbitrary JSP/HTML file on its own |
| View/Ajax integration | How fragments are generated and packaged into a response | Does not decide which business events are valid |
| JavaScript/JSF runtime | Inserts results into the matching region/component | Does not guarantee business data is valid or transactions committed |

Key point: **`<render>` is a flow rendering instruction**, not a direct JavaScript command and not a separate URL for a fragment.

## 2. Syntax of `<render>` and the fragments List

Common form:

```xml
<transition on="refresh">
    <render fragments="resultsPanel"/>
</transition>
```

When multiple regions are needed:

```xml
<transition on="search">
    <render fragments="resultsPanel,summaryPanel,messagesPanel"/>
</transition>
```

In this case:

- `resultsPanel` is the search results region.
- `summaryPanel` is the summary region: active filters, total result count.
- `messagesPanel` is the messages region, such as no results or warnings.

The `fragments` attribute represents **a list of fragment identifiers** requested for rendering, normally written as comma-separated names in Spring Web Flow configuration. Names must fit the **view technology**: they may be fragments in a layout structure, or a component/view fragment with an ID understood by the renderer.

**Do not confuse commas with a CSS selector.** `fragments="resultsPanel,summaryPanel"` is not automatically equivalent to `document.querySelectorAll("#resultsPanel,#summaryPanel")`. Spring Web Flow stores the render request; the view renderer is responsible for resolving each fragment; and the client updates the corresponding DOM.

For a specific renderer or JSF integration, verify the actual list and ID syntax per version. Matching names in XML and HTML alone is not enough to prove the renderer supports partial rendering.

### Naming Fragments with Clear Responsibilities

An intentional naming scheme is easier to maintain than vague names:

| Recommended name | Purpose | Needs updating when |
| --- | --- | --- |
| `resultsPanel` | Matching course list | Keyword, filters, or page changes |
| `summaryPanel` | Result count and active filters | Searching or paginating |
| `messagesPanel` | Errors/warnings/result notices | Validation or query errors |
| `paginationPanel` | Page navigation buttons | Total results or current page changes |
| `searchFormPanel` | Form and current execution URL | Renderer produces a new action URL or replaces the form |

Avoid generic names like `body` if a page has multiple regions that update independently; conversely, do not split into dozens of tiny fragments if a group always updates together and creates extra work for the renderer and client.

## 3. How Do `<render>`, `on-render`, and `to` Differ?

All three constructs can appear in the same `view-state`, each serving a distinct purpose:

| Construct | Meaning | Example |
| --- | --- | --- |
| `<render fragments="..."/>` | Specifies fragments to include in the transition's render response | Update the list and total count |
| `<on-render> ... </on-render>` | Runs an action when the view-state is about to be rendered per lifecycle | Reload the list before rendering |
| `to="review"` on a transition | Changes the target state | Move to reviewing the selected course |

A search event that stays in the same state:

```xml
<transition on="search">
    <evaluate expression="catalogService.search(query)"
              result="viewScope.results"/>
    <render fragments="resultsPanel,summaryPanel"/>
</transition>
```

A step-transition event:

```xml
<transition on="next" to="review"/>
```

With a transition **without `to`**, the flow can run actions and continue rendering the active view **without leaving and re-entering the `view-state`**. Conversely, a transition with `to="browse"` is a state transition request; even when the target name equals the current state, lifecycle hooks and view scope may change. For in-place interactions, do not use a self-transition with `to` as an unconditional substitute.

### When to Use `on-render`

If data must be loaded every time the view renders, you can configure:

```xml
<view-state id="browse" view="catalog/browse">
    <on-render>
        <evaluate expression="catalogService.search(query)"
                  result="viewScope.results"/>
    </on-render>
    <transition on="search">
        <render fragments="resultsPanel,summaryPanel"/>
    </transition>
</view-state>
```

This is **a different strategy** and should not be pasted blindly into the main example if the main example already calls the search service inside the transition. Combining both carelessly can trigger **two queries** for a single event. `on-render` should contain read/calculation work that is safe to re-run; do not put payments or order creation in a render hook.

## 4. End-to-End Problem: Searching for a Course in a Registration Flow

Design a journey:

1. The user starts in `browse`, enters a keyword and course level.
2. Clicks **Search**: the server filters results, stays in `browse`, and updates `resultsPanel` and `summaryPanel`.
3. Clicks **Refresh**: re-queries the list, still on the same screen.
4. Selects a course, clicks **Continue**: binds `selectedCourseId`, validates, and moves to `review`.
5. In `review`, the user can return to `browse` or confirm registration submission.
6. When the service detects the course is closed for enrollment, the flow has a business `unavailable` branch back to selection; technical errors are handled separately.

```mermaid
stateDiagram-v2
    [*] --> browse
    browse --> browse: search / render results,summary
    browse --> browse: refresh / render results,summary
    browse --> review: next [valid selectedCourseId]
    browse --> cancelled: cancel
    review --> browse: edit
    review --> submitRegistration: confirm
    review --> cancelled: cancel
    submitRegistration --> completed: success
    submitRegistration --> unavailable: unavailable
    submitRegistration --> retryView: retryableFailure
    unavailable --> browse: chooseAgain
    retryView --> submitRegistration: retry
    retryView --> cancelled: cancel
    completed --> [*]
    cancelled --> [*]
```

The `browse → browse` arrows in Mermaid only depict **the UI outcome remaining on the same screen**. The corresponding XML uses **transitions without `to`** to keep the view-state context rather than performing an actual state re-entry.

## 5. Choosing Scopes for Render Data and Business Data

Use two groups of variables:

- `query`: filter draft and `selectedCourseId` that must persist across screen transitions. Can be declared as `<var>` in the flow, managed as **flow execution** data.
- `viewScope.results`: current search results serving only the `browse` screen. Can be replaced on each `search`/`refresh` and does not need to be carried to `review`.

| Data | Recommended location | Reason |
| --- | --- | --- |
| `query.keyword` | `flowScope` via model `query` | Preserves filter if user navigates back |
| `query.level` | `flowScope` | Preserves level choice |
| `query.selectedCourseId` | `flowScope` | Passed to `review` and service |
| `viewScope.results` | `viewScope` of `browse` | Needed only when rendering results |
| Binding/validation messages | Message context/view per integration | Tied to current input errors |
| Committed registration | Database | Must persist after flow ends |
| Request ID/idempotency key | Server-managed model and appropriate storage | Prevents duplicate confirmation submits |

Remember that `viewScope` typically lives for **one entry into and interaction with a view-state**. When `search` is handled in place, view scope can be updated across multiple HTTP requests. When `next` leaves for `review`, do not rely on the old `viewScope.results`. If the user returns to `browse`, reload the list via `on-entry` or an appropriate action.

Do not place the entire results list into hidden inputs to carry to review: the client can tamper with that data and the list can go stale. Pass only the selected ID and let the service re-verify course availability before registering.

## 6. Filter Model and Service Contract

A sample JavaBean:

```java
package com.example.catalog;

import java.io.Serializable;
import java.util.UUID;

public class CourseQuery implements Serializable {
    private static final long serialVersionUID = 1L;

    private String keyword = "";
    private String level = "ALL";
    private String selectedCourseId;

    // Server-generated for one logical registration request.
    private final String requestId = UUID.randomUUID().toString();

    public CourseQuery() {}

    public String getKeyword() { return keyword; }
    public void setKeyword(String keyword) {
        this.keyword = keyword;
    }

    public String getLevel() { return level; }
    public void setLevel(String level) {
        this.level = level;
    }

    public String getSelectedCourseId() {
        return selectedCourseId;
    }
    public void setSelectedCourseId(String selectedCourseId) {
        this.selectedCourseId = selectedCourseId;
    }

    public String getRequestId() { return requestId; }
}
```

Illustrative service interface:

```java
package com.example.catalog;

public interface CourseCatalogService {
    CourseSearchResult search(CourseQuery query);

    boolean canSelect(String courseId);
}
```

`CourseSearchResult` is an application-defined DTO containing, for example, `items`, `totalCount`, and pagination metadata. For rendering in JSP or another view, each result item may include displayable `id`, `title`, and `description`.

Limit keyword length, page bounds, and result counts on the server; do not trust filter parameters sent by the browser. When `selectedCourseId` is chosen, the service must verify the ID exists, is allowed to be viewed/selected, and is still available; a previously rendered list is no guarantee the course is still open.

## 7. Complete Flow XML with a fragments List

Example `catalog-registration-flow.xml`. It assumes beans `courseCatalogService`, `registrationAction`, class `CourseQuery`, and the views are configured by the application.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="browse">

    <var name="query" class="com.example.catalog.CourseQuery"/>

    <view-state id="browse"
                view="catalog/browse"
                model="query">

        <!-- Each time browse is entered, view-local results are reloaded. -->
        <on-entry>
            <evaluate expression="courseCatalogService.search(query)"
                      result="viewScope.results"/>
        </on-entry>

        <!-- Only these UI fields are allowed to bind. -->
        <binder>
            <binding property="keyword"/>
            <binding property="level"/>
            <binding property="selectedCourseId"/>
        </binder>

        <!-- Search event updates only regions of browse. -->
        <transition on="search"
                    bind="true"
                    validate="false">
            <evaluate expression="courseCatalogService.search(query)"
                      result="viewScope.results"/>
            <render fragments="resultsPanel,summaryPanel,messagesPanel"/>
        </transition>

        <transition on="refresh"
                    bind="false"
                    validate="false">
            <evaluate expression="courseCatalogService.search(query)"
                      result="viewScope.results"/>
            <render fragments="resultsPanel,summaryPanel"/>
        </transition>

        <!-- Moving to another screen: do not use in-place render. -->
        <transition on="next"
                    to="review"
                    bind="true"
                    validate="true"/>

        <transition on="cancel"
                    to="cancelled"
                    bind="false"
                    validate="false"/>
    </view-state>

    <view-state id="review" view="catalog/review">
        <transition on="edit" to="browse"/>
        <transition on="confirm" to="submitRegistration"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <action-state id="submitRegistration">
        <evaluate expression="registrationAction.submit(query)"/>
        <transition on="success" to="completed"/>
        <transition on="unavailable" to="unavailable"/>
        <transition on="retryableFailure" to="retryView"/>
    </action-state>

    <view-state id="unavailable" view="catalog/unavailable">
        <transition on="chooseAgain" to="browse"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <view-state id="retryView" view="catalog/retry">
        <transition on="retry" to="submitRegistration"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <end-state id="completed" view="catalog/completed"/>
    <end-state id="cancelled" view="catalog/cancelled"/>
</flow>
```

### Reading Each Transition Accurately

| Transition | Binding/validation | Does state change? | Render |
| --- | --- | --- | --- |
| `search` | Binds filters; e.g., disables full-model validation | No | `resultsPanel`, `summaryPanel`, `messagesPanel` |
| `refresh` | Does not bind request inputs | No | `resultsPanel`, `summaryPanel` |
| `next` | Binds and validates model per configuration | Yes, to `review` | `review` view per render/redirect policy |
| `cancel` | Does not bind/validate | Yes, ends | Cancelled outcome |
| `edit` in `review` | N/A for `browse` form | Yes, back to `browse` | Reloads results in `on-entry` |
| `confirm` | Does not send outcome event directly | Yes, to action-state | Based on service outcome |

**Why does `search` use `validate="false"`?** The `query` draft may have a required constraint on `selectedCourseId` when the user clicks **Continue**. If full-model validation ran on every search, users who have not yet picked a course would be blocked from searching. So we allow searching with filter inputs before a selection is made, while **the search service must still validate and sanitize** the keyword/`level`. On the `next` event, configure selection validation properly and re-check in the service; do not mistake `validate="true"` for automatically enforcing every rule without an actual validator.

Note: `refresh` with `bind="false"` does not save edits just typed without clicking **Search**. It queries using the `query` currently in flow scope, not necessarily what is currently displayed in DOM inputs. If your product expects refresh to also apply newly typed values, change that event's binding policy and test it.

### Two Error Types to Handle Separately

If an email, keyword, or `level` is invalid, that is an input/binding or validation error. If the search service times out, that is a technical error; do not turn it into "no courses found" or fabricate an empty `results` list as a business conclusion. Action/exception handler configuration and error views must accurately reflect that indeterminate state.

## 8. Rendering Fragments Is Not Arbitrary HTML Rendering

The directive:

```xml
<render fragments="resultsPanel,summaryPanel"/>
```

is useful only when the view technology can **resolve each fragment name** and build a response the client understands.

Example agreement between renderer and client:

| Fragment name from Web Flow | Client HTML region | Server content |
| --- | --- | --- |
| `resultsPanel` | `#resultsPanel` | Course list |
| `summaryPanel` | `#summaryPanel` | Total count and filters |
| `messagesPanel` | `#messagesPanel` | Errors/warnings/messages |
| `paginationPanel` | `#paginationPanel` | Pagination buttons |

HTML identifiers can match fragment names for straightforward mapping, yet **merely putting `id="resultsPanel"` in a JSP does not make Web Flow extract that piece into a partial response**. The view resolver or renderer must know how to produce per-region output. The browser needs a matching parser/adapter to apply the response.

### Contract-Driven Render Pipeline

```mermaid
flowchart TD
    A["Ajax sends search event to flow execution"] --> B["Web Flow in browse state"]
    B --> C["Action updates viewScope.results"]
    C --> D["render fragments=resultsPanel,summaryPanel,messagesPanel"]
    D --> E["View renderer locates each fragment"]
    E --> F["Builds response per chosen protocol"]
    F --> G["JavaScript/JSF runtime decodes response"]
    G --> H["Updates target region/component"]
```

If step **E** is unsupported, `<render>` alone cannot produce partial updates. If step **G** does not know the response structure, the DOM will not update even when the server renders properly.

## 9. View Technologies and the Meaning of Fragment Names

Several mechanisms exist for building UIs with Spring Web Flow. Each maps fragment names differently.

| View technology | How fragments are interpreted | Integration requirements |
| --- | --- | --- |
| Spring JavaScript + Apache Tiles (legacy) | Region/fragment names known to the renderer from Tiles layouts | Ajax-aware view resolver, Tiles definitions, matching Spring JS client |
| JSF/Facelets Ajax | Component IDs or regions to render in the JSF component tree | Spring Faces/JSF integration, `JsfAjaxHandler`, JSF partial-response runtime |
| JSP + custom JavaScript | Application-defined names | Custom partial view renderer and client parser must agree on contract |
| Thymeleaf + custom JavaScript | Application-defined fragments/templates | Custom resolver/controller/view strategy compatible with Web Flow |
| Standard full-page HTML | No partial updates needed | Browser performs normal render/redirect |

### Spring JavaScript and Apache Tiles (Legacy Technology)

Some older Web Flow applications use `AjaxUrlBasedViewResolver` and `FlowAjaxTiles3View` with Apache Tiles. These classes render Tiles fragments when a request is detected as Ajax. Historical configurations may look like:

```xml
<bean id="flowTilesViewResolver"
      class="org.springframework.webflow.mvc.view.AjaxUrlBasedViewResolver">
    <property name="viewClass"
              value="org.springframework.webflow.mvc.view.FlowAjaxTiles3View"/>
</bean>
```

This is a **reference configuration snippet for compatible Spring Web Flow/Tiles versions**, not a complete setup for modern Spring releases. Verify class existence, dependencies, and how Spring MVC selects view resolvers. Apache Tiles 3 is retired; do not treat this example as the default choice for new projects.

### JSF/Facelets: Component IDs with Naming Containers

With JSF, Ajax requests can target specific components. Example:

```xml
<h:form id="searchForm"
        xmlns:h="http://xmlns.jcp.org/jsf/html"
        xmlns:f="http://xmlns.jcp.org/jsf/core">

    <h:inputText id="keyword" value="#{query.keyword}"/>

    <h:commandButton value="Search" action="search">
        <f:ajax execute="@form"
                render="resultsPanel summaryPanel messagesPanel"/>
    </h:commandButton>

    <h:messages id="messagesPanel"/>

    <h:panelGroup id="summaryPanel">
        <h:outputText value="#{viewScope.results.totalCount}"/>
    </h:panelGroup>

    <h:panelGroup id="resultsPanel">
        <!-- Components displaying the list. -->
    </h:panelGroup>
</h:form>
```

This example **specifically illustrates JSF's `f:ajax render` mechanism** and should not simply be pasted into the JSP flow from earlier sections. For Jakarta Faces 4, replace legacy JSF namespaces with `jakarta.faces.html` / `jakarta.faces.core` URIs and use a compatible Spring Faces version. Verify how expressions accessing Web Flow `viewScope` are exposed by the JSF EL resolver, and inspect actual component IDs (e.g., `searchForm:resultsPanel`), since JSF naming containers alter client IDs.

For Web Flow + JSF, `<render fragments="..."/>` and `<f:ajax render="...">` both relate to partial rendering yet belong to **two different API layers**. Do not assume their name lists and syntax are always interpreted identically; check the integration mechanism in your version.

## 10. A Sample View with Clearly Named Regions

Suppose the renderer exposes `viewScope.results` as the JSP variable `results`. Illustrative content for `catalog/browse`:

```jsp
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<h1>Choose a Course</h1>

<form:form id="catalogForm"
           modelAttribute="query"
           action="${flowExecutionUrl}"
           method="post">

    <label for="keyword">Keyword</label>
    <form:input id="keyword" path="keyword"/>

    <label for="level">Level</label>
    <form:select id="level" path="level">
        <form:option value="ALL" label="All"/>
        <form:option value="BEGINNER" label="Beginner"/>
        <form:option value="ADVANCED" label="Advanced"/>
    </form:select>

    <button type="submit" name="_eventId_search">
        Search
    </button>

    <button type="submit" name="_eventId_refresh">
        Refresh
    </button>

    <div id="messagesPanel" role="status">
        <form:errors path="*" cssClass="field-error"/>
    </div>

    <section id="summaryPanel">
        <p>
            Found <c:out value="${results.totalCount}"/> results.
        </p>
    </section>

    <section id="resultsPanel">
        <c:forEach items="${results.items}" var="course">
            <div class="course-option">
                <label>
                    <form:radiobutton path="selectedCourseId"
                                      value="${course.id}"/>
                    <c:out value="${course.title}"/>
                </label>
            </div>
        </c:forEach>
    </section>

    <button type="submit" name="_eventId_next">
        Continue
    </button>

    <button type="submit" name="_eventId_cancel">
        Cancel
    </button>
</form:form>
```

The attributes in this markup only express **region structure and binding mechanics**. For Ajax to update individual `section` elements, the renderer must be able to deliver the requested regions, such as a response containing `summaryPanel`, `resultsPanel`, and `messagesPanel`. A full-page-rendered JSP does not become a fragment API just because a few `id` attributes exist in the HTML.

**CSRF note:** POST forms must send a valid token if Spring Security CSRF protection is enabled. `form:form` can automatically insert the token via MVC/Security configuration; when using custom forms/JS, verify actual requests.

**Data safety note:** `<c:out>` escapes content supplied by users or services. Never insert untrusted output directly via `innerHTML` on the client without a contract guaranteeing escaping/sanitization.

## 11. The Client Must Understand the Response Protocol Before Replacing DOM

Spring Web Flow does not turn every Ajax request into JSON by default. Depending on `AjaxHandler`/view renderer:

- Requests may be detected via `Accept: text/html;type=ajax` or the `ajaxSource` parameter in a `DefaultAjaxHandler` configuration.
- Responses may contain HTML fragments per the view renderer.
- A redirect may be encoded via the `Spring-Redirect-URL` header so JavaScript can navigate.
- JSF uses **`partial-response`** per the JSF protocol; a simple HTML parser cannot read it like a JSP response.

For an application-designed HTML renderer, define the *contract* before writing JavaScript. For example:

> A successful response contains wrapper elements with IDs `resultsPanel`, `summaryPanel`, `messagesPanel`. The client parses the HTML, locates those exact IDs, and replaces the matching elements. If a valid redirect header is present, the client navigates instead of parsing fragments. A response violating the contract is treated as an error and never arbitrarily injected into the DOM.

**Illustrative** JavaScript example for that HTML contract:

```javascript
let latestSearchId = 0;

// Assumes the form remains in the DOM after replacing the three panels.
async function submitSearch(form) {
  const searchId = ++latestSearchId;
  const body = new FormData(form);
  body.append("_eventId_search", "");

  const response = await fetch(form.action, {
    method: "POST",
    credentials: "same-origin",
    headers: {
      Accept: "text/html;type=ajax"
    },
    body
  });

  if (searchId !== latestSearchId) return;

  const redirect = response.headers.get("Spring-Redirect-URL");
  if (redirect) {
    const url = new URL(redirect, window.location.href);

    // Do not navigate to external origins unless explicitly allowed.
    if (url.origin !== window.location.origin) {
      throw new Error("Redirect not allowed");
    }
    window.location.assign(url.href);
    return;
  }

  if (!response.ok) {
    throw new Error("Search request failed");
  }

  const html = await response.text();
  const documentFromServer =
      new DOMParser().parseFromString(html, "text/html");

  for (const id of [
    "resultsPanel",
    "summaryPanel",
    "messagesPanel"
  ]) {
    const current = document.getElementById(id);
    const incoming = documentFromServer.getElementById(id);
    if (!current || !incoming) {
      throw new Error("Missing fragment: " + id);
    }
  }

  // Only replace the DOM after confirming all required regions exist.
  for (const id of [
    "resultsPanel",
    "summaryPanel",
    "messagesPanel"
  ]) {
    const current = document.getElementById(id);
    const incoming = documentFromServer.getElementById(id);
    current.replaceWith(incoming);
  }
}
```

This snippet is **not an official Spring Web Flow Ajax library** and only covers the case where the server returns HTML with wrapper IDs. If the renderer uses a different XML/JSON envelope, write a parser for that exact format. `<render fragments="..."/>` alone does not guarantee responses will have the HTML shown in the example.

What to add when deploying to a real application:

1. Attach a submit listener to the search form, calling `preventDefault()` only for Ajax buttons; `next` can still use POST/full-page.
2. Include the CSRF token in requests per Spring Security policy.
3. From the new view/fragment, **update the execution URL** if the server changes the action URL or snapshot.
4. Handle network errors, loading indicators, button disabled states, and keyboard accessibility.
5. Ignore late-arriving responses; a client request ID solves display issues only and does not replace server concurrency control.
6. Avoid replacing the whole form whenever possible if it causes loss of focus and event handlers; if the form must be replaced, use event delegation or re-attach listeners reliably.

## 12. Why Rendering Multiple Fragments Keeps the UI Consistent

Suppose a search event returns 8 results instead of 25. If only `resultsPanel` is rendered, `summaryPanel` still displays "25 results". If pagination depends on the total result count, `paginationPanel` can also become inaccurate.

Therefore, the `fragments` list should include **every region that depends on the changed data**:

```xml
<transition on="search">
    <evaluate expression="courseCatalogService.search(query)"
              result="viewScope.results"/>
    <render fragments="resultsPanel,summaryPanel,paginationPanel,messagesPanel"/>
</transition>
```

However, multiple fragments do not mean multiple database queries. The `search` action only needs to produce **one consistent query result** in `viewScope.results`; the rendered regions all read from that same object. Avoid having each fragment run its own query and display inconsistent data snapshots.

A helpful rule of thumb:

- **One event → one intentional source data computation → multiple fragments reading the same result.**
- **One validation error → all relevant error-display regions must update.**
- **One real state transition → handle navigation/redirect for the new state rather than forcing new-page content into old-view regions.**

If updating too many fragments creates payloads larger than a full page, measure actual performance instead of assuming Ajax is always faster.

## 13. Binding, Validation, and Error Branches in Partial Rendering

Ajax does not bypass Web Flow binding/validation. When the form sends `search`, properties allowed by `<binder>` can still be bound to the model; when sending `next`, validation must determine whether the selected course is valid.

### When search Allows Incomplete Filters

In the main XML, `search` uses `validate="false"` because `selectedCourseId` is not yet required. Even so, you must validate inputs in the search service:

- Limit the character length of `keyword`.
- Accept only allowed `level` values.
- Bound pagination/sort fields to prevent expensive queries.
- Escape content when rendering into HTML.
- Enforce authorization before returning the course list.

### When the User Clicks Next

`next` has `bind="true" validate="true"`. If `selectedCourseId` is missing, an appropriate validator must attach errors to the model. Because the transition does not complete, the flow may remain in `browse`. Ensure the view renderer/Ajax client **displays the errors**, rather than rendering only `resultsPanel` and ignoring the messages area.

**An important detail:** when view-state binding/validation fails, the framework may re-render the view via the error mechanism **without executing the actions/`<render>` inside the transition body as on the success path**. Therefore, never treat `<render fragments="messagesPanel"/>` inside a transition as a promise that every validation failure will return that exact fragment. Test responses with invalid inputs and configure view/message handling accordingly.

### When the Search Service Fails

A result-query request can time out. Do not turn a timeout into "0 results", because it is **a technical error**, not a business outcome. You can display a transient message in `messagesPanel` once the action layer classifies the error; unexpected failures must still follow technical handlers and be logged/monitored.

### When the Flow Execution Expires

An Ajax request with an old execution URL can result in an execution-not-found error, a login redirect, or an error page. The client must **not** inject an entire login page into `resultsPanel`. Detect out-of-contract responses, show a safe flow restart/recovery path, and never automatically replay business write commands.

## 14. Changing View-States, PRG, and Embedded Mode

In Spring Web Flow, **POST–Redirect–GET** is typically used when transitioning to another view-state to prevent browser form-resubmission prompts on refresh. Ajax in the same view-state, by contrast, can render fragments directly.

| Situation | Expected behavior |
| --- | --- |
| `browse` receives `search` | Stay in state; return matching fragments |
| `browse` receives `refresh` | Stay in state; reload data and return fragments |
| `browse` receives `next` | Move to `review`; client handles render/redirect per config |
| `review` receives `confirm` | Run action; finish or take business branch |
| Ajax needs redirect | Ajax handler sends instruction client understands, e.g. `Spring-Redirect-URL` |
| Flow running embedded | Can transition across multiple view-states inside embedded region with matching config/protocol |

Do not use `<render fragments="resultsPanel"/>` to try updating `review` after changing states: the `resultsPanel` fragment belongs to `browse` and may not exist in the new view.

**Embedded mode** is used when a flow runs inside a page region or modal; redirect and partial-rendering behavior depends on the UI technology. It does not remove the requirement to build a fragment renderer and a client that follows the right protocol.

## 15. Performance, Snapshots, Concurrency, and Security

### Avoid Large Data in View Scope

Search results used only within one view-state can reside in `viewScope`, but should not hold thousands of JPA entities, unclosed streams, or connection resources. Use lean DTOs, paginate, and reload as needed. Depending on the flow execution repository, scopes may participate in snapshots/serialization; oversized data inflates memory or causes recovery failures.

### Out-of-Order Responses

If a user types quickly and fires multiple Ajax requests, an older search response can arrive after a newer one. The client must avoid overwriting the UI with stale results. However, if two requests both **write to the same flow execution** on the server, the problem goes beyond display: check locking/snapshot mechanisms and request cancellation/serialization policies. Resending an event with an old execution key can cause the server to reject it as a stale execution.

### Do Not Treat HTML Fragments as Automatically Trusted

Returned HTML may contain user-supplied or external data. The server must escape in the proper context, the client must insert HTML only from trusted sources into the DOM, and must never treat error/redirect responses as markup. Redirect headers must also be restricted to allowed URLs to avoid open redirects.

### Do Not Send Write Events via GET

Searching/filtering are normally read operations; registration confirmation events have side effects. For write events, use POST and CSRF protection. Yet POST alone does not stop duplicate writes: services need transactions, access checks, and idempotency mechanisms.

## 16. Test Suite for `<render fragments="..."/>`

Test **three independent layers**: whether the flow requests the right fragments, whether the renderer builds responses matching the contract, and whether the browser updates the UI accurately.

| ID | Scenario | What to assert |
| --- | --- | --- |
| T1 | Launch flow | State `browse`, `viewScope.results` data loaded |
| T2 | `search` with valid filters | Still `browse`, service receives new query, `results` updated |
| T3 | `refresh` without binding | Still `browse`, model query unaffected by unsubmitted input |
| T4 | Render single fragment | Corresponding response includes `resultsPanel` per renderer |
| T5 | Render three fragments | `resultsPanel`, `summaryPanel`, `messagesPanel` complete, no overlap |
| T6 | Results change from 25 to 8 | UI results and total count stay consistent |
| T7 | Search returns no results | Shows valid "not found" message, not treated as system error |
| T8 | Invalid filter input | Service rejects/sanitizes per policy, UI shows no bogus results |
| T9 | `next` without selecting course | Does not enter `review`; message rendered |
| T10 | `next` with valid course | Reaches `review` and handles view transition properly |
| T11 | `review` → `edit` | Returns to `browse`, query in flow scope kept, results reloaded |
| T12 | Ajax redirect | Client reads header/protocol, does not inject target page into panel |
| T13 | Renderer omits a fragment | Client reports contract error, does not partially mutate DOM |
| T14 | Ajax request to expired execution | Reports session expiration, does not auto-replay confirm |
| T15 | Two search requests arrive out of order | UI keeps the latest valid results |
| T16 | Confirm event sent twice | Service guarantees one logical request, no duplicate writes |
| T17 | Invalid CSRF | Server rejects per policy |
| T18 | Data contains HTML characters | Content escaped, no script execution |
| T19 | Renderer returns full HTML instead of fragment | Client does not treat it as a successful partial response |
| T20 | User logs out then Ajax searches | Login/unauthorized response detected distinctly |

### Pseudocode for Flow-Layer Tests

```text
startFlow("catalogRegistration")
  -> assertCurrentState("browse")
  -> assertViewScope("results", initialResults)

submitEvent("search", keyword="webflow", level="BEGINNER")
  -> assertCurrentState("browse")
  -> assertFlowScope("query.keyword", "webflow")
  -> assertViewScope("results", filteredResults)
  -> assertCatalogSearchCalledOnce()

submitEvent("refresh", keyword="ignored because bind=false")
  -> assertCurrentState("browse")
  -> assertFlowScope("query.keyword", "webflow")
  -> assertViewScope("results", refreshedResults)

submitEvent("next", selectedCourseId="COURSE-101")
  -> assertCurrentState("review")
  -> assertFlowScope("query.selectedCourseId", "COURSE-101")

submitEvent("edit")
  -> assertCurrentState("browse")
  -> assertQueryPreserved()
  -> assertResultsLoadedOnEntry()
```

This is pseudocode, **not the actual test framework API**. Spring Web Flow test support can verify states/events/scopes with mock services. Confirming that responses contain the fragments and that the DOM updates in the right places requires **integration/E2E tests** with the view renderer and browser.

### Testing the Renderer and Client Contract

A browser test should:

1. Open the form and record the text/HTML of `resultsPanel` and `summaryPanel` before interacting.
2. Send an Ajax search using the exact `flowExecutionUrl` and event name.
3. Inspect Network: method, `Accept`/Ajax detection parameter, CSRF, response status/headers/body.
4. Assert target fragments changed while outer areas (header/navigation) remained untouched.
5. Assert the post-render execution form/action URL remains valid for the next event.
6. Have the server return a redirect instruction and verify the client navigates instead of parsing fragments.
7. Simulate a response missing a region or an old response arriving late; UI must not overwrite newer data.
8. Open two independent executions and verify states/drafts do not bleed between them.

## 17. Common Mistakes

**Putting `id="resultsPanel"` in JSP and expecting `<render>` to work.** HTML IDs only serve browser-side mapping; the view renderer must support fragment extraction.

**Putting `<render>` on a state-changing transition expecting to replace an old page's fragment.** Moving to `review` requires handling the new view/redirect, not replacing a piece of `browse`.

**Writing `to="browse"` for every filter.** Self-transitioning can re-run lifecycle hooks and reset `viewScope`; to stay in place, use an internal transition without `to`.

**Calling search in both the transition and `on-render` without checking execution count.** A single request can invoke the service twice, increasing cost and causing inconsistent data.

**Rendering only the list and forgetting totals and messages.** The UI displays contradictions when results change or validation fails.

**Assuming `fragments` is a CSS selector.** It is a fragment name under the view technology's contract, not an automatic DOM query.

**Treating every HTTP 200 as partial HTML.** Login pages, errors, or full-page HTML can appear after redirects/timeouts; the client must verify protocol and IDs.

**Failing to handle JSF partial-response separately.** JSF XML responses require the JSF Ajax runtime or a compliant parser, not a generic HTML DOM parser.

**Keeping an old execution URL in JavaScript.** After a snapshot/transition, the action URL can change; use the URL provided by Web Flow in the updated view.

**Trusting previously rendered search results to confirm registration.** Courses may fill up or permissions may change; the service must re-verify on commit.

## 18. Practice Exercise: Filter-Dependent Lists

Starting from `browse`, expand it to two filters—**category** and **level**:

1. When changing category, send event `changeCategory` and fetch the matching list of levels.
2. Update fragments `levelPanel`, `resultsPanel`, `summaryPanel`, and `messagesPanel`.
3. Keep `category` in the flow-scoped model; place view-only level options in `viewScope.availableLevels`.
4. When the user changes category, reset any level selection that is no longer valid before re-rendering.
5. Use a transition **without `to`** for `changeCategory` to stay on the screen.
6. On **Continue**, validate both course selection and access permissions.
7. Build a client/parser reading responses in the exact protocol provided by the renderer.
8. Test concurrent requests, timeouts, stale execution keys, and changing course results.
9. Add a full-page fallback path when JavaScript is unavailable, as long as UX and backend permit.
10. For JSF systems, try converting to `f:ajax` and verify component IDs/partial responses instead of using a JSP HTML parser.

Submissions should include a state diagram, XML `<render>` with the fragments list, scope rules, a view example, the response contract, and flow-level plus browser tests.

## 19. Pre-Completion Checklist

- [ ] In-place update events are declared in the right `view-state`.
- [ ] Internal transitions omit `to` when staying in the same view-state.
- [ ] `<render fragments="..."/>` lists all regions that need updating.
- [ ] Every fragment name is supported by the view renderer and mapped cleanly by the client.
- [ ] Data shared across multiple rendered regions comes from a single consistent source.
- [ ] `on-entry`, `on-render`, and transition actions do not trigger unintended duplicate queries.
- [ ] `viewScope` holds only view-local data; `flowScope` holds cross-step selections.
- [ ] Binding/validation and error messages are handled even when an event fails.
- [ ] Real state transitions are handled via proper navigation/redirects rather than injecting mismatched HTML.
- [ ] Ajax requests send the valid execution URL, event, and CSRF token.
- [ ] JSF partial responses are not parsed as arbitrary HTML fragments.
- [ ] Client guards against late responses, detects session expiration, and handles redirects.
- [ ] HTML output is escaped; write actions remain protected by services.
- [ ] Flow tests, renderer tests, and E2E tests cover multi-fragment updates.

**Conclusion:** `<render fragments="..."/>` lets a Spring Web Flow transition **explicitly declare which parts of a view to update** when handling an event, especially in Ajax interactions that stay in the same `view-state`. Yet this directive is not the entire partial-rendering system. You must design a **consistent fragments list**, provide a **view renderer that understands those names**, use an **Ajax client that handles responses and redirects properly**, and uphold the binding, validation, scope, security, and testing principles of a multi-step web journey.
