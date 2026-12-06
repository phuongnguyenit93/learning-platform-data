# Creating Variables Scoped to a Single `view-state`

In a multi-step flow, not all data needs to survive from the beginning to the end of the journey. For example, a user registers for a course in three steps: **search courses → review selection → confirm**. On the search screen, the application needs to keep the search keyword, the current results page, and the course list to support pagination or Ajax searching. Once the user leaves this screen, however, the review screen only needs to know the **selected course**, without carrying along all the search data.

**Spring Web Flow** supports this pattern through variables that live in **`viewScope`**. A direct way is declaring `<var>` **inside `<view-state>`** instead of at the `<flow>` level. The variable is created upon entering the view-state and managed within the active view scope; once the state is exited, you should no longer rely on that variable.

This lesson belongs to the **View-state** chapter of the **SPRING_WEB_FLOW** module. It focuses on **creating variables that exist only inside a single view-state**, then using them with model binding, validation, events, transitions, Ajax updates, and data management when returning. The examples also connect to Spring MVC, execution URLs, sessions, testing, and error recovery in a web journey.

Learning objectives:

1. Distinguish between `<var>` at the flow level and `<var>` inside `<view-state>`.
2. Understand when a view-local variable is initialized, updated, and reaches the end of its lifecycle.
3. Create a view-local model with a JavaBean, bind a form to it, and store query results in `viewScope`.
4. Use in-place events on the same view-state for pagination/filtering without accidentally wiping the variable.
5. Transfer **data that must live longer** into `flowScope` before leaving the state.
6. Test the difference between refreshing in place and leaving the screen then coming back.

## 1. Two `<var>` Locations — Two Different Lifecycles

Consider two XML snippets:

**Flow-wide variable:**

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="registration"
         class="com.example.registration.RegistrationDraft"/>

    <view-state id="browse" view="catalog/browse">
        <!-- Can use registration in this state. -->
    </view-state>
</flow>
```

**Variable belonging only to the `browse` screen:**

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <view-state id="browse" view="catalog/browse">
        <var name="filter"
             class="com.example.catalog.CourseFilter"/>
    </view-state>
</flow>
```

The key difference lies in **where the `<var>` element is placed**:

| Characteristic | `<var>` inside `<flow>` | `<var>` inside `<view-state>` |
| --- | --- | --- |
| Default scope | `flowScope` | `viewScope` |
| Created when | Flow execution starts | Execution enters the view-state |
| Survives transition to another state | Yes, for the flow's lifetime | No, the old view-state's scope ends |
| Suitable for | Drafts, information needed across steps | Filters, pagination, local UI state |
| When returning to a state | Flow data remains if unchanged | Entering the view-state creates a new local variable |
| Using at business confirmation | Can hold data passed to services | Should not be the sole data source after leaving the state |

For a variable declared via `<var>`, Spring Web Flow instantiates the specified class. The class must suit the framework's instantiation mechanism, such as a JavaBean with a no-arg constructor, and **should implement `Serializable`** because executions/snapshots may be persisted between requests.

A view-local variable can be referenced as `filter` in expressions inside the view-state, or written explicitly as `viewScope.filter` when disambiguation is needed. Accessibility from JSP/JSF depends on the integrated view/EL mechanism; verify the actual model name exposed to the template.

## 2. When Is `viewScope` Created and Destroyed?

`viewScope` is tied to **a single entry into a view-state within a flow execution**. It is neither equivalent to an HTTP request nor to a global object stored in the session.

Typical sequence:

1. The flow transitions from `chooseCategory` into `browse`.
2. Web Flow creates a new view scope for `browse`, containing the declared `filter` variable.
3. The `browse` screen renders; data in `filter` can be bound and read across multiple requests while remaining in this state.
4. The user emits `search`, `nextPage`, or `previousPage`. If the transition handles the event in place and **omits the `to` attribute**, the active view-state stays intact.
5. The user picks a course and transitions to `review`. That entry's view scope for `browse` ends.
6. From `review`, the user clicks `edit` to return to `browse`. This is a new entry, so `filter` is freshly initialized according to configuration.

```mermaid
stateDiagram-v2
    [*] --> browse
    browse --> browse: search / in-place handling
    browse --> browse: nextPage / in-place handling
    browse --> browse: previousPage / in-place handling
    browse --> review: choose / save selectedCourseId
    review --> browse: edit / enter new view-state
    review --> submitted: confirm
    submitted --> [*]

    note right of browse
        viewScope.filter
        viewScope.results
        live only during this browse entry
    end note
```

**Note on reading the diagram:** the `browse → browse` arrows simply represent **the UI staying on the same screen**. In XML, to keep the current view-state/`viewScope`, use a transition **without specifying `to`**. A self-transition written as `to="browse"` can cause exiting and re-entering the state, changing variable lifecycles; do not treat the two forms as guaranteed equivalents.

### How Does `viewScope` Differ from `requestScope`?

If each Ajax search fires a new HTTP request, the previous `requestScope` is already gone. `viewScope` can retain `filter.pageIndex` and UI values across those requests **as long as the execution stays in the same view-state**.

### Does `viewScope` Survive Transitioning to `review`?

Not according to its lifecycle contract. If `review` needs `selectedCourseId`, move that value into a broader scope, such as `flowScope.registration.selectedCourseId`, **before leaving `browse`**.

## 3. Choosing Between View-Local Variables and Multi-Screen Data

In the course registration example, we split the data like this:

| Data | Purpose | Recommended location |
| --- | --- | --- |
| `filter.keyword` | Search keyword | `filter` variable in `viewScope` |
| `filter.level` | Course level filter | `filter` variable in `viewScope` |
| `filter.pageIndex` | Current results page | `filter` variable in `viewScope` |
| `filter.selectedCourseId` | Temporary selection on search screen | Can stay in `viewScope` until user clicks Choose |
| `viewScope.results` | Search results for rendering | `viewScope` |
| `registration.selectedCourseId` | ID shown on review and used on confirm | `flowScope` |
| `registration.requestId` | Logical registration request key to prevent duplicate submits | `flowScope`, server-managed |
| Confirmed registration record | Durable business result | Database |

Not every variable that *can* live in flow scope *should* live there. Keeping full search results in `flowScope` keeps objects alive across states unnecessarily and can inflate snapshot sizes.

Conversely, leaving `selectedCourseId` only in view scope and exiting the screen starves `review` of data. Thus **local variables need clear data-export boundaries** when transitioning to another state.

## 4. Creating JavaBeans for a `view-state` Variable

`CourseFilter` holds search and pagination state on the `browse` screen:

```java
package com.example.catalog;

import java.io.Serializable;

public class CourseFilter implements Serializable {
    private static final long serialVersionUID = 1L;

    private String keyword = "";
    private String level = "ALL";
    private String selectedCourseId;
    private int pageIndex = 0;

    public CourseFilter() {}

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

    public int getPageIndex() { return pageIndex; }

    public void resetPage() { pageIndex = 0; }

    public void nextPage() {
        if (pageIndex < 100) {
            pageIndex++;
        }
    }

    public void previousPage() {
        if (pageIndex > 0) {
            pageIndex--;
        }
    }
}
```

In a real application, the service should enforce pagination bounds and determine whether a next page exists; the `100` cap here is just a simple example guardrail, not a universal business rule.

To carry the selection across screens, create a flow-level model:

```java
package com.example.registration;

import java.io.Serializable;
import java.util.UUID;

public class RegistrationDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    private String selectedCourseId;
    private final String requestId = UUID.randomUUID().toString();

    public RegistrationDraft() {}

    public String getSelectedCourseId() {
        return selectedCourseId;
    }

    public void setSelectedCourseId(String selectedCourseId) {
        this.selectedCourseId = selectedCourseId;
    }

    public String getRequestId() {
        return requestId;
    }
}
```

The two objects have distinct lifecycles:

- `CourseFilter` exists only during a single entry into `browse`.
- `RegistrationDraft` exists from flow start to flow end and supports the `review`/`confirm` steps.

Do not let the client bind `requestId` arbitrarily. This key must be server-managed and used by the service for idempotency on write operations.

## 5. Minimal XML: Declaring a Variable Inside `view-state`

Here is the smallest example illustrating the core concept:

```xml
<view-state id="browse"
            view="catalog/browse"
            model="filter">

    <var name="filter"
         class="com.example.catalog.CourseFilter"/>

    <transition on="search"/>
    <transition on="cancel" to="cancelled"
                bind="false" validate="false"/>
</view-state>
```

Meaning:

- `<view-state id="browse">` defines the screen that receives events.
- `<var name="filter" .../>` is placed **inside** the view-state, creating a **view instance variable**.
- `model="filter"` instructs the view's form to bind data to the `filter` object.
- `<transition on="search"/>` is an event handled inside the view-state without changing the target state.
- `cancel` exits the screen with `bind="false" validate="false"` so incomplete input does not block cancellation.

`<var>` differs from `<set>`: `<var>` declares an object by class and scope lifetime, whereas `<set>` assigns a value or expression to an existing variable or property.

**Do not place `<var>` at the `<flow>` level and expect it to vanish when leaving `browse`**. Same variable name, different declaration site changes its lifetime.

## 6. Complete XML: Local Variable, Render Data, and Passing Data to Review

The following `catalog-registration-flow.xml` example includes the flow-wide model, the `browse` screen's local model, rendered results, and registration submission. The `CourseFilter` and `RegistrationDraft` classes, `courseCatalogService` and `registrationAction` beans, and view templates must be provided by the application; the flow snippet assumes they are registered.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="browse">

    <!-- Variable shared from browse through review/confirm. -->
    <var name="registration"
         class="com.example.registration.RegistrationDraft"/>

    <view-state id="browse"
                view="catalog/browse"
                model="filter">

        <!-- Variable existing only during this browse entry. -->
        <var name="filter"
             class="com.example.catalog.CourseFilter"/>

        <!-- Prevent the form from directly modifying pageIndex and internal fields. -->
        <binder>
            <binding property="keyword"/>
            <binding property="level"/>
            <binding property="selectedCourseId"/>
        </binder>

        <!-- Load data each time browse renders. -->
        <on-render>
            <evaluate
                expression="courseCatalogService.search(filter)"
                result="viewScope.results"/>
        </on-render>

        <!-- In-place search: bind filters without requiring course selection yet. -->
        <transition on="search"
                    bind="true"
                    validate="false">
            <evaluate expression="filter.resetPage()"/>
            <render fragments="resultsPanel,summaryPanel"/>
        </transition>

        <!-- Paginate in the same view-state without binding the form. -->
        <transition on="nextPage"
                    bind="false"
                    validate="false">
            <evaluate expression="filter.nextPage()"/>
            <render fragments="resultsPanel,summaryPanel"/>
        </transition>

        <transition on="previousPage"
                    bind="false"
                    validate="false">
            <evaluate expression="filter.previousPage()"/>
            <render fragments="resultsPanel,summaryPanel"/>
        </transition>

        <!-- Transfer only the single value that must survive into flowScope. -->
        <transition on="choose"
                    to="review"
                    bind="true"
                    validate="true">
            <set name="registration.selectedCourseId"
                 value="filter.selectedCourseId"/>
        </transition>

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
        <evaluate expression="registrationAction.submit(registration)"/>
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

### Why Do the Two `<var>` Locations Matter So Much?

At the root level, `registration` belongs to flow scope, so `review` and `submitRegistration` can read `registration.selectedCourseId`.

Inside `browse`, `filter` belongs to view scope. The `search`/`nextPage` transitions can use it because the flow has not left the view-state. When `choose` moves to `review`, the XML only **copies the needed course ID** via `<set name="registration.selectedCourseId" value="filter.selectedCourseId"/>`; it does not move the `filter` object or the `results` list.

In `review`, do not write `filter.selectedCourseId` because the view-local model is no longer in the active context. Use `registration.selectedCourseId`.

### Action Results in `on-render` Can Also Be View-Local Variables

`result="viewScope.results"` stores the data returned by `courseCatalogService.search(filter)` in view scope. This is the **second way to create a view-scope entry**: not declared via `<var>`, but by assigning an expression result to a view-scoped name.

Because `on-render` runs before rendering the view, including on appropriate re-renders, search results can update according to `filter.pageIndex` after running pagination events. Ensure the search call is safe to execute repeatedly and performs no write transactions.

### Limitations of the XML Example

This is an integration skeleton, not a self-running application from a single XML file. For `validate="true"` to work properly, a validator must be configured for the `filter` model. For `<render fragments="..."/>` to actually update page regions, you need a view technology that supports fragment rendering and a browser-side Ajax library that understands the response. Do not assume plain JSP with an HTML `id="resultsPanel"` automatically supports partial rendering.

## 7. Variable Lifecycles Across Events: Progression Table

| Action | Active state | Fate of `filter` | Fate of `registration` |
| --- | --- | --- | --- |
| Start flow | `browse` | New `CourseFilter` created | `RegistrationDraft` created |
| Search | `browse` | Updates keyword/level, resets page; same view scope | Unchanged |
| Next results page | `browse` | Increments `pageIndex` on the same object | Unchanged |
| Choose course | `browse` → `review` | Reads `selectedCourseId` before exit; scope ends | Receives `selectedCourseId` from `filter` |
| Review | `review` | No longer relies on `browse` object | Holds `selectedCourseId` |
| Click Edit | `review` → `browse` | New `CourseFilter` created with default values | Still holds old `selectedCourseId` |
| Confirm | `review` → action-state | Not involved | Supplies selected course to service |
| End flow | `completed`/`cancelled` | Already ended earlier | Flow scope ends |

The "Click Edit" row often surprises people. If product requirements want to **preserve both the keyword and current page** when returning from review, using only a view-local variable **will not meet the requirement**. In that case you can choose to:

- Move the filters you want to preserve into a flow-level variable while keeping the results list in view scope.
- Copy a few properties worth remembering into flow scope before leaving the screen; on re-entry, initialize the view-local variable from that data.
- Persist filters in a durable draft if the journey must recover after session expiration.

In short, **storage scope must follow lifecycle requirements**, not whether a variable "looks like UI data."

## 8. Binding a Model to a `view-state` Variable

In the main XML, `model="filter"` instructs Web Flow to bind the form to the `filter` JavaBean declared inside `browse`.

```xml
<view-state id="browse"
            view="catalog/browse"
            model="filter">
    <var name="filter" class="com.example.catalog.CourseFilter"/>

    <binder>
        <binding property="keyword"/>
        <binding property="level"/>
        <binding property="selectedCourseId"/>
    </binder>

    <transition on="search" bind="true" validate="false"/>
    <transition on="choose" to="review"
                bind="true" validate="true"/>
</view-state>
```

`<binder>` defines the allowlist of bindable properties. Do not include `pageIndex` or `requestId` simply because they have getters/setters on other objects. For filtering, `search` can accept keyword and level before a course is chosen; `choose` requires a valid course ID.

Distinguish two error types:

- **Binding/conversion:** an HTTP request contains a value that cannot be converted to the property's type; for instance, if `pageSize` is an integer and the client sends `abc`.
- **Validation:** binding succeeds, but the value violates a rule; for example, `selectedCourseId` is empty when clicking Choose or `level` is outside the allowed set.

`validate="true"` merely invokes the configured validation mechanism; it **does not auto-generate business rules**. To avoid blocking search before a course is selected, the example uses `validate="false"` on `search`, yet the search service must still validate keyword length, level, and pagination bounds.

### View-State Validator Example

If using Spring Web Flow's bean/model convention for validators, you can register a `filterValidator` bean with a validation method for the `browse` state:

```java
package com.example.catalog;

import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.validation.ValidationContext;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

@Component("filterValidator")
public class CourseFilterValidator {

    public void validateBrowse(
            CourseFilter filter,
            ValidationContext context) {

        if (!StringUtils.hasText(filter.getSelectedCourseId())) {
            context.getMessageContext().addMessage(
                new MessageBuilder()
                    .error()
                    .source("selectedCourseId")
                    .defaultText("Please select a course before continuing.")
                    .build()
            );
        }
    }
}
```

Ensure bean lookup and validation method conventions match your project's Web Flow version and configuration. Also verify at the service layer that the course ID exists and is eligible for selection, especially at confirmation time.

## 9. JSP: Displaying and Sending Events to the Active Execution

Assume Spring MVC/Web Flow view integration exposes `filter` and `results` to the model seen by JSP. This `catalog/browse.jsp` snippet illustrates:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>

<h1>Find Courses</h1>

<form:form modelAttribute="filter"
           action="${flowExecutionUrl}"
           method="post"
           id="courseForm">

    <label for="keyword">Keyword</label>
    <form:input path="keyword" id="keyword"/>

    <label for="level">Level</label>
    <form:select path="level" id="level">
        <form:option value="ALL" label="All"/>
        <form:option value="BEGINNER" label="Beginner"/>
        <form:option value="ADVANCED" label="Advanced"/>
    </form:select>

    <button type="submit" name="_eventId_search">
        Search
    </button>

    <div id="summaryPanel">
        Found <c:out value="${results.totalCount}"/> results.
    </div>

    <div id="resultsPanel">
        <c:forEach items="${results.items}" var="course">
            <label>
                <form:radiobutton path="selectedCourseId"
                                  value="${course.id}"/>
                <c:out value="${course.title}"/>
            </label>
        </c:forEach>
        <form:errors path="selectedCourseId" cssClass="field-error"/>
    </div>

    <button type="submit" name="_eventId_previousPage">
        Previous Page
    </button>
    <button type="submit" name="_eventId_nextPage">
        Next Page
    </button>
    <button type="submit" name="_eventId_choose">
        Choose Course
    </button>
    <button type="submit" name="_eventId_cancel">
        Cancel
    </button>
</form:form>
```

Notes:

- `modelAttribute="filter"` matches the view-local variable name, not `registration` in flow scope.
- `flowExecutionUrl` ensures events are posted to the **current execution**. Never POST directly to the JSP's path.
- `_eventId_search` and `_eventId_nextPage` are distinct events, each with its own binding settings.
- `<c:out>` escapes course text when rendering; external data still needs proper context-appropriate validation/escaping.
- With Spring Security CSRF protection enabled, POST forms must submit a valid token according to MVC/Security configuration.
- `results` in the example is a DTO returned by the service; its name and structure must match what the view resolver actually exposes.

**A UX behavior to design intentionally:** because `nextPage` has `bind="false"`, if a user edits the keyword without clicking Search and then clicks Next Page, the flow uses the **previously bound keyword**, not necessarily what is currently typed in the text box. This is an event design choice, not a view-scope bug. Adjust the binding policy if pagination buttons should also apply new filter inputs.

## 10. Re-Rendering View-Local Data via Ajax

Because `filter` belongs to view scope, an Ajax pagination event in the same view-state can update `filter.pageIndex` and load new results via `on-render`.

```xml
<transition on="nextPage"
            bind="false"
            validate="false">
    <evaluate expression="filter.nextPage()"/>
    <render fragments="resultsPanel,summaryPanel"/>
</transition>
```

The client-side contract must be clear:

1. Send a request to the current flow execution URL with the `nextPage` event.
2. Web Flow stays in `browse` and increments `filter.pageIndex`.
3. `on-render` re-queries data and writes to `viewScope.results`.
4. The view renderer returns the requested fragment contents.
5. JavaScript/JSF runtime replaces `resultsPanel` and `summaryPanel`.

```mermaid
sequenceDiagram
    participant U as Browser
    participant WF as Spring Web Flow
    participant VC as viewScope
    participant S as Catalog Service
    participant V as View Renderer

    U->>WF: POST flowExecutionUrl + nextPage
    WF->>VC: filter.nextPage()
    WF->>S: search(filter)
    S-->>WF: SearchResult
    WF->>VC: results = SearchResult
    WF->>V: render resultsPanel, summaryPanel
    V-->>U: partial response
    U->>U: Update results region
```

`<render fragments="..."/>` itself **does not automatically slice a JSP page into fragments just because HTML elements have `id` attributes**. You need a view technology that supports partial rendering and a client parser that understands the response/redirect. JSF has its own component IDs and `partial-response` protocol; JSP/Thymeleaf may need custom renderers or a compatible stack.

With traditional HTML forms, you can still perform full-page re-renders after events; understanding the view-scope lifecycle **does not require** Ajax.

## 11. Data Crossing the `view-state` Boundary Must Be Transferred

The most important XML snippet when leaving `browse`:

```xml
<transition on="choose"
            to="review"
            bind="true"
            validate="true">
    <set name="registration.selectedCourseId"
         value="filter.selectedCourseId"/>
</transition>
```

When the `choose` event is valid:

1. Web Flow binds form data to `filter`.
2. The configured validator checks the selection.
3. The `<set>` action writes `selectedCourseId` into the flow-scoped `registration` object.
4. The transition moves to `review`.
5. The view-local scope for that `browse` entry ends; `registration` survives.

From the review screen, use:

```xml
<view-state id="review" view="catalog/review">
    <transition on="edit" to="browse"/>
    <transition on="confirm" to="submitRegistration"/>
</view-state>
```

In the review JSP, display `registration.selectedCourseId` and safe details looked up by the service from that ID; do not attempt to read `filter.keyword` or `viewScope.results` from the screen you already left.

If returning from review to `browse` via `edit`, `filter` is **freshly initialized**. To preserve some filter values, use flow scope or pass data back in when entering the state; this must be explicitly designed and tested, rather than happening by accident.

### Do Not Push All View Data Into Flow Scope

Avoid doing this:

```xml
<!-- Anti-pattern: keeping a large list across multiple screens. -->
<set name="flowScope.results"
     value="viewScope.results"/>
```

In most cases, `review` only needs `selectedCourseId`. Retaining full search results increases memory/snapshot size, carries stale data, and couples screens unnecessarily.

## 12. How Does `<var>` in `view-state` Differ from `<evaluate result="viewScope...">`?

Both put data into view scope, but create it differently:

| Mechanism | When to use | Example |
| --- | --- | --- |
| `<var name="filter" class="..."/>` in view-state | Need a typed view-local object with state across multiple events | Filters, pagination, temporary selection |
| `<evaluate expression="..." result="viewScope.results"/>` | Store computed/service results in view scope | Result list and total count |
| `<set name="viewScope.message" value="..."/>` | Assign a simple value in the view-state context | Display flag or short-lived UI notice |
| `<var name="registration" .../>` at flow level | Need a model across multiple view-states | Registration draft |

A single view-state can both declare `filter` via `<var>` and use `<on-render>` to assign `results`. The two data structures are related, yet should not be merged into one huge object: `filter` holds user criteria/interaction state, while `results` is derived data that can be re-queried.

### `on-entry` and `on-render` Are Different

- `on-entry` runs when **entering** the state; suitable for initializing data needed only once when opening the state.
- `on-render` runs before **every applicable render**, including re-renders/partial renders; suitable for lists that must reflect updated filters.
- A transition without `to` can modify `filter` and re-render the same view-state without destroying view scope.
- A transition with `to` leaves the state; on return, `on-entry` and view-local variable declarations execute for a fresh entry.

A common mistake is loading results in **both the pagination transition and `on-render`** without noticing the call count, causing two queries per event. Pick one clear strategy and assert service call counts in tests.

## 13. Comparing Lifecycles: Root Variables Leak Across Screens, View Variables Disappear on Exit

To observe this yourself, create three variables:

```xml
<!-- Flow-level: lives across multiple states. -->
<var name="registration"
     class="com.example.registration.RegistrationDraft"/>

<view-state id="browse" view="catalog/browse">
    <!-- View-level: new instance every time browse is entered. -->
    <var name="filter"
         class="com.example.catalog.CourseFilter"/>

    <on-render>
        <!-- Derived data also lives in viewScope. -->
        <evaluate expression="courseCatalogService.search(filter)"
                  result="viewScope.results"/>
    </on-render>
    <transition on="choose" to="review"/>
</view-state>
```

Observe the actual behavior:

- While still in `browse`, pagination events can update `filter.pageIndex` across multiple requests.
- Once moved to `review`, `viewScope.filter` and `viewScope.results` from the old state are no longer active.
- When `review` transitions back to `browse`, a default `filter` appears again.
- `registration` remains the same object of the flow execution.

**Do not use state IDs or template URLs as proof that old data still exists.** Lifetimes are governed by the flow execution and state transitions.

## 14. `viewScope` vs. Other Scopes: How to Choose?

| Scope | Conceptual lifetime | Good fit |
| --- | --- | --- |
| `requestScope` | Single request processing | Temporary values during event handling |
| `flashScope` | Short-lived messages/data across render/transition | Newly generated notifications |
| **`viewScope`** | One entry and active stay in a view-state | Filter objects, page index, search results |
| `flowScope` | Start to end of one flow execution | `RegistrationDraft`, step-confirmed selections |
| `conversationScope` | Conversation spanning parent/child flows | Data intentionally shared across flows |
| HTTP session | Across the HTTP session | Security context and essential session state |
| Database | Beyond flow lifetime | Committed registrations or long-lived drafts |

A few guiding questions:

- Is the data needed after the user clicks **Next**? If yes, consider `flowScope`.
- Does the data only help the current screen paginate or re-render? `viewScope` usually fits.
- Is the data only needed within one request and then discarded? Use `requestScope` or an action local variable.
- Must the data recover after session expiration? You need durable storage and authorization checks on recovery.
- Does the data belong to a transactional resource/service? Never store transactions or connections in view scope.

**Do not confuse Web Flow `viewScope` with JSF `@ViewScoped`.** They have separate lifecycle managers. When using Spring Faces/JSF, verify how Web Flow view-states, JSF view state, and component lifecycles integrate before assuming the two scopes behave identically.

## 15. Browser Back, Multiple Tabs, Stale Executions, and Error Recovery

An execution can be stored using snapshots in a repository. When a user clicks the browser Back button, an older HTML page or execution key may be submitted. That differs from sending an `edit` event so the flow formally transitions from `review` back to `browse`.

Three cases to keep separate:

1. **Staying in the same view-state:** view-local variables continue working across matching requests.
2. **Leaving the view-state and returning via transition:** old variables do not belong to the new entry.
3. **Restoring history/old snapshots:** may show historical data if the repository supports it; never assume that data is fresh or safe to commit without re-validation.

**Two independent tabs** should start two separate executions if separate drafts are required. Duplicating a tab that shares the same execution URL lets both tabs mutate the same execution/snapshot; you do not get two isolated `viewScope` instances. Test concurrency and stale requests under your real configuration.

Once an execution expires, `viewScope` is not a recovery store. Guide the user to start a new flow or open a saved draft with proper authorization checks. Never silently execute a write operation from an expired URL carrying a `confirm` event.

### Technical Errors Do Not Change Business Rules

If the search service times out in `on-render`, do not tell the user "no courses found." That is a technical failure and requires appropriate error handling and messaging. If the user picks a course that is now full, that is a business outcome such as `unavailable` returned by the service. Keep events, exceptions, and recovery paths clearly separated.

## 16. Memory, Serialization, and Data to Keep Out of `viewScope`

Spring Web Flow may persist executions between requests. With default implementations, data in view scope needs to be **serializable** when snapshots are stored.

Prefer:

- Small JavaBeans or DTOs, implementing `Serializable` when required by configuration.
- Filters, page index, UI selection state.
- Bounded result lists that can be re-queried.
- Non-sensitive data needed for display.

Avoid storing:

- `EntityManager`, `Connection`, open transactions, streams, or sockets.
- Large JPA entity graphs or lazy proxies that are hard to serialize.
- Tens of thousands of query rows when only one page is displayed.
- Security tokens or sensitive secrets not needed by the view.
- Committed business results as if they were temporary UI state.

In the example, `filter` is a small DTO; `viewScope.results` can hold a single bounded page of items. If results are large, store only the filter criteria and re-query on render to avoid memory bloat.

**Note on `@Autowired` inside `<var>`:** Spring Web Flow has mechanisms to restore autowired references in flow/view variables upon resume depending on integration, but a cleaner design keeps **models as plain data** and invokes services as Spring beans from actions. Avoid putting services, connections, or request objects into `CourseFilter` without a compelling reason.

## 17. Testing the Lifecycle of Variables Declared in `view-state`

A good test must prove **when variables are created and destroyed**, not just assert the final screen.

| ID | Scenario | Expectation |
| --- | --- | --- |
| T1 | Start flow into `browse` | Fresh `filter` with empty keyword, level `ALL`, page `0` |
| T2 | Send `search` event | Remains in `browse`; `filter.keyword` updates and page resets |
| T3 | Send `nextPage` event | Remains in `browse`; `pageIndex` increments in same view |
| T4 | Send `previousPage` event | `pageIndex` decrements and never goes negative |
| T5 | Search without selecting a course | Not blocked by `choose` validator if search skips validation |
| T6 | Send `choose` with no ID selected | Stays in `browse` and displays error message |
| T7 | Send `choose` with valid ID | Transitions to `review`; `registration` receives the ID |
| T8 | At `review` | Relies only on `registration`, not old `filter` |
| T9 | Send `edit` back to `browse` | Creates new `filter`; `registration` keeps the ID |
| T10 | Form submits non-allowlisted field | Cannot mutate internal properties via binding |
| T11 | `on-render` runs after search/pagination | Service receives updated filter/page and returns matching results |
| T12 | Ajax partial update | Right fragments returned, new execution URL handled properly |
| T13 | Send event with old execution key | System handles stale/expired state per policy |
| T14 | Two independent flow executions | `viewScope` variables never mix across users/tabs |
| T15 | Scope data snapshotted | No serialization errors on save/restore |
| T16 | Click `cancel` on invalid form | Can cancel because bind/validate are disabled |
| T17 | Service confirms course is full | Returns business outcome, does not rely on stale `viewScope` data |
| T18 | Send `confirm` twice | Service enforces idempotency |

Pseudocode illustrating the scenario:

```text
startFlow("catalogRegistration")
  -> state == browse
  -> viewScope.filter.keyword == ""
  -> viewScope.filter.pageIndex == 0

submitEvent("search", keyword="spring", level="BEGINNER")
  -> state == browse
  -> viewScope.filter.keyword == "spring"
  -> viewScope.filter.pageIndex == 0

submitEvent("nextPage")
  -> state == browse
  -> viewScope.filter.pageIndex == 1

submitEvent("choose", selectedCourseId="COURSE-101")
  -> state == review
  -> flowScope.registration.selectedCourseId == "COURSE-101"

submitEvent("edit")
  -> state == browse
  -> viewScope.filter.keyword == ""
  -> viewScope.filter.pageIndex == 0
  -> flowScope.registration.selectedCourseId == "COURSE-101"
```

This is **pseudocode describing expected outcomes**, not an actual test framework API. When implementing, use Spring Web Flow's flow test support alongside a mock catalog service to assert states, events, and scopes. Verifying JSP binding/rendering and Ajax contracts requires HTTP or browser integration tests; verifying transactions and idempotency requires dedicated service/database tests.

### Testing Re-Initialization on Return

To verify a view-local variable versus a flow variable, record `filter.pageIndex` before clicking Choose. After moving to `review` and returning to `browse` via `edit`, assert `filter.pageIndex` resets to its default value while `registration.selectedCourseId` still holds the previously selected ID.

If `filter` retains the old `pageIndex` without explicit copying from `flowScope` or intentional snapshot restoration, check whether `<var name="filter">` was accidentally placed under `<flow>` or a shared session attribute was used.

## 18. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Declaring `filter` under root `<flow>` | Filter outlives the screen longer than intended | Move `<var>` inside `view-state` |
| Storing `selectedCourseId` only in `viewScope` | Selection lost when transitioning to review | Copy ID into `flowScope` before transitioning |
| Using `to="browse"` for in-place pagination | May exit/re-enter state and reset variables | Use a transition without `to` |
| Setting `model="filter"` without a valid bean/class | Cannot instantiate or bind object | Check constructor, classpath, scope, and view factory |
| Omitting `<binder>` | Clients can modify unintended properties | Allowlist permitted fields |
| Setting `validate="true"` on every event | Search blocked before a course is picked | Configure validation per event/state |
| Querying in both transition and `on-render` | Duplicate service calls, possible inconsistent results | Pick one place to load data |
| Treating `viewScope` as a permanent cache | Stale data, rising memory usage | Keep DTOs small, reload when needed |
| JSP has fragment IDs but no Ajax renderer | Partial updates do not work | Configure compatible renderer and client protocol |
| Sharing a session key across two tabs | Multiple executions overwrite each other | Rely on execution-scoped flow/view scopes |
| Relying on browser Back to keep variables | State/history may become invalid | Use controlled event transitions |
| Treating every timeout as "no courses available" | Hides technical failures, misleads users | Separate business outcomes from exceptions |
| Trusting `viewScope` values when committing | Risk writing with stale data | Re-validate inside the service transaction |

The lesson is not only about `<var>` syntax: **designing variable lifecycles properly** gives flows clean drafts, avoids carrying dead data, and makes multi-step navigation easy to test.

## 19. Practice Exercise: Local Variable for Consultation Schedule Filters

Build a booking flow with `chooseService` → `chooseSlot` → `review` → `completed`.

Requirements:

1. In `chooseSlot`, declare `<var name="slotFilter" class="..."/>` inside the view-state, not at the flow level.
2. `slotFilter` contains `date`, `period`, `pageIndex`, and `selectedSlotId`.
3. Data from the slot-search service is stored in `viewScope.availableSlots` for rendering the current list.
4. The `filter` and `nextPage` events are in-place transitions without `to`; they update the filter and render the matching fragments.
5. The `choose` event transfers only `selectedSlotId` to a `booking` model in `flowScope`.
6. In `review`, display only booking data; do not access `slotFilter` from the exited view-state.
7. When clicking Edit from `review`, `slotFilter` is re-initialized. If you want to preserve the chosen date, design a separate `flowScope` variable and explain why.
8. Add a validator for `choose`, and test invalid form input as well as `cancel`.
9. In the confirmation service, re-verify slot availability, user permissions, and idempotency.
10. Write tests for Ajax pagination, stale executions, browser Back, and two independent flow executions.

Expected deliverables: state diagram, flow XML, JavaBeans, views with events, data-scope table, test scenarios, and a short explanation of the lifecycle.

## 20. Checklist and References

- [ ] Distinguished between `<var>` under `<flow>` and `<var>` inside `<view-state>`.
- [ ] View-local variables serve only a single entry into the view-state.
- [ ] View variable classes support instantiation and serialization.
- [ ] Model binding uses the local variable name and a binder allowlist.
- [ ] Search/pagination events are handled in place when preserving view scope.
- [ ] Avoided mechanically using self-transitions with `to` instead of internal transitions.
- [ ] Data needed in review is moved into flow scope before leaving the state.
- [ ] Service results stored in `viewScope` are display-only, never treated as committed results.
- [ ] Re-entering a view-state initializes fresh view-local data.
- [ ] Did not confuse Web Flow `viewScope` with JSF `@ViewScoped`.
- [ ] CSRF, authorization, transactions, and idempotency are handled at the right layers.
- [ ] Tested states/scopes, binding/validation, fragment rendering, browser history, and expiration.

References by version:

- [Spring Web Flow Reference Guide — View scope and Allocating View Variables](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/) (**Rendering Views → View scope** section).
- [Spring Web Flow Reference Guide — Variable Scopes](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/) (**Variable Scopes** section).
- [Spring Web Flow 2.5.x — Rendering Views](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/views.html) for legacy project comparison.

**Conclusion:** to create a variable that **exists only within a single `view-state`**, place `<var>` **inside the `<view-state>` definition**; to store action results for that screen, use `viewScope.<variable-name>`. In-place events can keep using these variables, while upon leaving the state, any data needed in later steps must be explicitly copied to an appropriate scope. This boundary lets Spring Web Flow manage forms, navigation, Ajax, and recovery predictably.
