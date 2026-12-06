# `viewScope` and Data Living Within a Single View-State

In the **Data and Scopes** chapter of **Spring Web Flow**, choosing the right storage scope is just as important as designing states, events, and transitions. The same booking flow may need to keep a **registration draft** across multiple steps, while the list of **currently displayed time slots** only has meaning on the slot-selection screen. Putting both into the same scope keeps data alive too long, makes refreshing harder, and breeds confusion about lifecycle.

**`viewScope`** addresses the need to retain data **for as long as a view-state remains active**. It fits screen presentation data, pagination state, filters, or query results used to re-render the same view. Upon leaving the view-state, the `viewScope` data from that state entry is no longer a reliable store; if the user later returns to that state, Web Flow creates a new view context.

This lesson belongs to the **SPRING_WEB_FLOW** module, targeting the ability to model multi-step journeys with states/events/transitions, manage form binding and validation, scopes/sessions, Spring MVC integration, and error recovery. After this lesson, you will be able to:

1. Distinguish `viewScope` from `requestScope`, `flashScope`, `flowScope`, `conversationScope`, and HTTP session.
2. Identify when view scope is created, reused, and terminated in a `view-state` lifecycle.
3. Write an XML flow using `viewScope` for display lists, `flowScope` for the draft, and an internal transition to refresh data.
4. Avoid confusing Spring Web Flow's `viewScope` with JSF `@ViewScoped` or a plain Spring MVC single-request `Model`.
5. Test data retention within the same state, scope disposal upon leaving the state, returning to the screen, error handling, and timeouts.

## 1. One Screen Needing Two Groups of Data with Different Lifecycles

Suppose a consultation booking application has three steps:

- `enterDetails`: enter name, email, and desired service.
- `chooseSlot`: view available time slots and choose one.
- `review`: review the draft and confirm.

In `chooseSlot`, the user may click **Refresh schedule** several times without leaving the screen. The list of available slots may change after each refresh. When clicking **Next**, the flow transitions to `review`; the user does not need to carry dozens of slot objects onto the review page, only the **selected slot ID**.

We have two groups of data:

| Data | Needed across multiple view-states? | Suitable scope |
| --- | --- | --- |
| Name, email, selected service ID | Yes: details → slot → review | `flowScope` |
| Selected time slot ID | Yes: slot → review → confirm | `flowScope` |
| List of available slots being rendered | No: primarily used in `chooseSlot` | `viewScope` |
| Current page of the slot list | No: only for display in `chooseSlot` | `viewScope` |
| Binding errors of a single HTTP request | Short-lived, for handling/rendering messages | Binding/message context and appropriate request/view scope |
| Confirmed booking | Yes: must survive after the flow ends | Service/database |

Practical rule: **data that must survive transitions to other view-states belongs in flow scope or durable storage; data serving only rendering/interaction in one view-state can go in view scope**.

Data in `viewScope` can be reused across **multiple HTTP requests** as long as those requests are handled within **the same entry into the view-state**. Thus `viewScope` is broader than `requestScope`, yet narrower than `flowScope`.

## 2. Lifecycle of `viewScope`

`viewScope` belongs to **an active view-state inside a flow execution**, not to a JSP template or a physical URL by itself.

Basic progression:

1. The flow enters `view-state` `chooseSlot`.
2. Web Flow initializes the `viewScope` area for this state entry.
3. Actions/hooks on the view-state can put data into the scope; the view uses that data to render.
4. An event handled **within the same state**, without leaving the view-state, can continue reading/writing view scope data.
5. When a transition moves to `review` or another state, the scope tied to `chooseSlot` is ended/removed from the active view context.
6. When the user returns from `review` to `chooseSlot`, that is **a new state entry**; view-local data must be initialized again.

```mermaid
stateDiagram-v2
    [*] --> enterDetails
    enterDetails --> chooseSlot: next
    chooseSlot --> chooseSlot: refresh [stay in state]
    chooseSlot --> review: next
    chooseSlot --> enterDetails: back
    review --> chooseSlot: editSlot
    review --> submitBooking: confirm
    submitBooking --> completed: success
    submitBooking --> unavailable: unavailable
    unavailable --> chooseSlot: changeSlot
    completed --> [*]

    note right of chooseSlot
        viewScope.availableSlots
        viewScope.pageIndex
        serve only the slot screen
    end note

    note right of review
        booking in flowScope
        remains; chooseSlot's
        viewScope list is not kept
    end note
```

**Notation note:** the arrow `chooseSlot → chooseSlot` in the diagram conceptually represents "refresh while staying on the slot-selection screen". In XML, use a **transition without `to`** to handle the event in place without exiting and re-entering the view-state. Writing an explicit `to="chooseSlot"` transition can trigger **state exit and re-entry**, re-initializing view scope. The two approaches are not equivalent in lifecycle even though both show the same screen.

### Does `viewScope` Last Only for One Render?

No. If the user sends an Ajax event to filter a list, paginate, or refresh inside the same view-state, view scope can live across those requests to retain the filters and displayed results. This distinguishes it from `requestScope`, which serves only a single request processing cycle.

### Does Returning to the Same URL Preserve `viewScope`?

Do not assume so. The determining factor is **the active executing state** and the snapshots/executions managed by Web Flow, not the visible URL string alone. The browser Back button may show a cached HTML page or an older snapshot depending on the repository; it is no guarantee that the old view scope is still live. Design an explicit `editSlot` event to return to `chooseSlot` and reload needed view-local data.

## 3. Comparing `viewScope` with Other Scopes

| Scope | Typical lifetime | Suitable uses | Do not use for |
| --- | --- | --- | --- |
| `requestScope` | One flow-processing request | Temporary values from handling a single event | Data needed when the next request arrives |
| `flashScope` | Short-lived around a transition/render per Web Flow rules | Post-action messages | Multi-step drafts or long-lived data |
| **`viewScope`** | During a single entry and interaction within one `view-state` | Selection lists, screen filters, pagination state | Drafts that must appear across multiple view-states |
| `flowScope` | Throughout one flow execution | Order draft, selections carried to review | Heavy render datasets used only on one screen |
| `conversationScope` | Across a conversation including parent/child flows per config | Data genuinely shared across a subflow chain | Screen-specific UI data |
| HTTP session | Across the web session, usually broader than a flow execution | Login context managed by the security layer | Multi-tab drafts under a single fixed key |
| Database | Beyond flow and session lifecycles | Confirmed bookings, long-term recoverable drafts | Transient UI state needing no durability |

Both `flowScope` and `viewScope` are Web Flow-managed scopes within an execution context. `conversationScope` behaves differently when subflows are involved; do not assume all child flow data belongs in conversation scope. `sessionScope` is a broader HTTP session concept, not the default place for every wizard variable.

**Never put large objects in scope merely for convenience.** Scopes may participate in flow execution snapshotting, storage, and restoration. Huge lists, JPA entities attached to a persistence context, or non-serializable resources can cause memory, serialization, or stale-data issues.

## 4. Accessing `viewScope` in Web Flow Expressions

In flow XML, you can read/write view scope using expression syntax, for example:

```xml
<evaluate expression="slotCatalogService.findAvailable(booking.serviceId)"
          result="viewScope.availableSlots"/>
```

Here:

- `slotCatalogService` is a Spring bean provided by the application.
- `booking` is the model holding user-entered data, declared as a flow variable.
- `viewScope.availableSlots` is the destination storing the list for the current screen.
- `<evaluate>` must be placed in a Web Flow context where actions are allowed, such as `on-entry`, `on-render`, or a transition.

Web Flow exposes scopes to the expression language. Short-hand variable resolution and how data gets exposed to your view technology can vary with resolver configuration, so **never confuse XML syntax `viewScope.availableSlots` with a guarantee that every JSP/JSF automatically accesses that exact name**. When authoring views, verify what data the adapter/view renderer actually exposes.

In a Java action, you can interact with it through `RequestContext`:

```java
import org.springframework.webflow.execution.RequestContext;

public class SlotViewAction {

    private final SlotCatalogService slotCatalogService;

    public SlotViewAction(SlotCatalogService slotCatalogService) {
        this.slotCatalogService = slotCatalogService;
    }

    public void reloadSlots(RequestContext context) {
        BookingDraft booking =
            (BookingDraft) context.getFlowScope().get("booking");

        context.getViewScope().put(
            "availableSlots",
            slotCatalogService.findAvailable(booking.getServiceId())
        );
    }
}
```

`SlotCatalogService` and `BookingDraft` are application-defined types. `getViewScope()` accesses the scope of the active view-state; do not call such logic from an action outside a view-state context and assume valid view scope data is always available.

## 5. End-to-End Example: Time-Slot Selection Screen

Build a consultation booking flow:

- `enterDetails` collects name, email, and service.
- `chooseSlot` displays currently bookable time slots.
- The `refresh` event reloads the list **without changing state**.
- The `next` event saves the chosen slot into `booking` and moves to `review` if valid.
- The `editSlot` event from `review` returns to `chooseSlot`, causing the screen to reload available slots for the current status.
- `confirm` calls the booking service. The service must re-check conditions and permissions at the transaction boundary, because data displayed in view scope may have become stale.

Scope selection table:

| Variable | Placement | Who updates it? |
| --- | --- | --- |
| `booking.fullName`, `booking.email`, `booking.serviceId` | `flowScope` via model `booking` | Details form step |
| `booking.slotId` | `flowScope` via model `booking` | Slot selection form |
| `viewScope.availableSlots` | `chooseSlot`'s `viewScope` | List-loading / refresh action |
| `viewScope.displayPage` | `chooseSlot`'s `viewScope` | Internal pagination event, if present |
| Confirmed booking | Database | Booking service inside a transaction |

Do not stuff `availableSlots` into `BookingDraft` just to render the form; it is *system-queried data* with a different lifecycle than the user's `slotId` choice.

## 6. Draft Model Living in `flowScope`

A minimal JavaBean:

```java
package com.example.booking;

import java.io.Serializable;
import java.util.UUID;

public class BookingDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    private String fullName;
    private String email;
    private String serviceId;
    private String slotId;

    // Used to prevent duplicate processing upon confirmation.
    private final String requestId = UUID.randomUUID().toString();

    public BookingDraft() {}

    public String getFullName() { return fullName; }
    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getEmail() { return email; }
    public void setEmail(String email) {
        this.email = email;
    }

    public String getServiceId() { return serviceId; }
    public void setServiceId(String serviceId) {
        this.serviceId = serviceId;
    }

    public String getSlotId() { return slotId; }
    public void setSlotId(String slotId) {
        this.slotId = slotId;
    }

    public String getRequestId() { return requestId; }
}
```

In XML:

```xml
<var name="booking" class="com.example.booking.BookingDraft"/>
```

With this flow variable declaration, `booking` persists across execution states. Leaving `chooseSlot` preserves `booking.slotId` for display on `review`. In contrast, `viewScope.availableSlots` may be discarded and must not be treated as the source of truth for confirmation.

**`requestId` is a server-generated value.** Do not include it in `<binder>` or trust a client-submitted value as an authentication key. The service can use this key to ensure one logical request does not write twice when users resubmit events after a timeout.

## 7. XML Definition: Initializing `viewScope` on Entering a View-State

The example below is a complete flow skeleton. It assumes a `slotCatalogService` bean to query slots, `bookingAction` to persist the transaction, and an appropriate validator for the model.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="enterDetails">

    <var name="booking" class="com.example.booking.BookingDraft"/>

    <view-state id="enterDetails"
                view="booking/details"
                model="booking">
        <binder>
            <binding property="fullName"/>
            <binding property="email"/>
            <binding property="serviceId"/>
        </binder>

        <transition on="next" to="chooseSlot"
                    bind="true" validate="true"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <view-state id="chooseSlot"
                view="booking/choose-slot"
                model="booking">

        <!-- Load only when entering the slot selection step. -->
        <on-entry>
            <evaluate
                expression="slotCatalogService.findAvailable(booking.serviceId)"
                result="viewScope.availableSlots"/>
        </on-entry>

        <binder>
            <binding property="slotId"/>
        </binder>

        <!-- No 'to': keeps the same view-state/viewScope. -->
        <transition on="refresh"
                    bind="false" validate="false">
            <evaluate
                expression="slotCatalogService.findAvailable(booking.serviceId)"
                result="viewScope.availableSlots"/>
            <render fragments="slotList"/>
        </transition>

        <!-- Only a valid selection advances to review. -->
        <transition on="next" to="review"
                    bind="true" validate="true"/>

        <transition on="back" to="enterDetails"
                    bind="false" validate="false"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="editSlot" to="chooseSlot"/>
        <transition on="editDetails" to="enterDetails"/>
        <transition on="confirm" to="reserve"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <action-state id="reserve">
        <evaluate expression="bookingAction.reserve(booking)"/>
        <transition on="success" to="completed"/>
        <transition on="unavailable" to="slotUnavailable"/>
        <transition on="retryableFailure" to="retryView"/>
    </action-state>

    <view-state id="slotUnavailable" view="booking/unavailable">
        <transition on="changeSlot" to="chooseSlot"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <view-state id="retryView" view="booking/retry">
        <transition on="retry" to="reserve"/>
        <transition on="editSlot" to="chooseSlot"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <end-state id="completed" view="booking/completed"/>
    <end-state id="cancelled" view="booking/cancelled"/>
</flow>
```

Key points:

- `booking` is a flow-scoped draft, so its data survives moving to `review` or going back to edit.
- `<on-entry>` of `chooseSlot` loads the list only when **entering** that screen. Returning from review re-queries the list.
- The `refresh` transition **omits `to`**. It executes in place, updating `viewScope.availableSlots` and requesting rendering of the `slotList` fragment instead of moving to another state.
- `next` binds and validates `booking.slotId`; on failure, the view-state stays rendered with the appropriate context.
- `back` and `cancel` skip binding/validation so the user can leave a partially filled screen.
- `reserve` must not assume a `slotId` that appeared in the rendered list is still available at confirmation time.

**Example caveat:** view and fragment names depend on your actual Spring MVC view resolver/rendering technology. `<render fragments="slotList"/>` does not automatically split a JSP into a fragment merely because an HTML tag has that ID. You need a view renderer supporting partial rendering and an Ajax client handling responses according to the protocol.

### Why Not Use `to="chooseSlot"` for the Refresh Button?

A transition with a target can execute state exit and re-entry logic, altering `on-exit`, `on-entry`, and view scope lifecycles. For an operation that only reloads a list on the open screen, we intentionally use an internal transition **without a target**. This clarifies the intent "refresh current view data" rather than "restart the screen".

### What If the List Must Refresh on Every Render?

You can use `<on-render>` to run an action before every render of the view-state, for example:

```xml
<view-state id="chooseSlot" view="booking/choose-slot">
    <on-render>
        <evaluate
            expression="slotCatalogService.findAvailable(booking.serviceId)"
            result="viewScope.availableSlots"/>
    </on-render>

    <transition on="refresh">
        <render fragments="slotList"/>
    </transition>
</view-state>
```

**This is an alternative option**, not XML to paste alongside the main `chooseSlot` example. `on-render` suits cases where fresh data must load before **every** render, including after validation errors or Ajax updates. In exchange, repeated render requests may call the service multiple times. If the query is expensive, load in `on-entry` and refresh explicitly with a `refresh` event as in the main example.

## 8. Illustrating the JSP View and Screen-Only Data

Assuming the Spring MVC/Web Flow view resolver exposes `availableSlots` (from view scope) to the rendered view model, `choose-slot.jsp` can use Spring Form Tags:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>

<h1>Select Consultation Time Slot</h1>

<form:form modelAttribute="booking"
           action="${flowExecutionUrl}"
           method="post">

    <div id="slotList">
        <label for="slotId">Available Time Slots</label>
        <form:select id="slotId" path="slotId">
            <form:option value="" label="-- Select a time --"/>
            <form:options items="${availableSlots}"
                          itemValue="id"
                          itemLabel="displayLabel"/>
        </form:select>
        <form:errors path="slotId" cssClass="field-error"/>
    </div>

    <button type="submit" name="_eventId_refresh">
        Refresh Schedule
    </button>

    <button type="submit" name="_eventId_next">
        Review
    </button>

    <button type="submit" name="_eventId_back">
        Back
    </button>
</form:form>
```

This example assumes each element of `availableSlots` has `id` and `displayLabel`, defined by your application's DTO. **How view scope is exposed to the JSP model depends on the view adapter/resolver**, so verify that `availableSlots` actually reaches the JSP. Never fake a request attribute with a literal string and conclude view scope works.

Specifically, `booking.slotId` is bound and kept in the draft for advancing to `review`. The `availableSlots` list only assists the user's choice on the current screen.

If the Refresh button submits as a **standard form POST**, the page may re-render full HTML. To replace only the `slotList` region via Ajax, configure a view renderer and JavaScript/JSF compatible with `<render fragments="slotList"/>`; a DOM ID alone does not create Ajax automatically.

### Do Not Put `viewScope` Data into Hidden Inputs to Carry Across States

A bad practice is rendering the entire `availableSlots` list as hidden fields and relying on the submitted payload for confirmation. That bloats the form and lets clients alter derived data. Instead, send only the required `slotId`; the service re-checks validity and availability at confirmation.

## 9. Ensuring Screen Data Stays Valid Through Binding and Validation

With `model="booking"` and `chooseSlot`'s binder allowlist:

- The form on this screen may update only `slotId`.
- `next` can run appropriate validation. If `slotId` is empty or nonexistent, the view must stay and display errors.
- `refresh` has `bind="false" validate="false"`, meaning users can reload the list even before picking a valid slot.
- `back` and `cancel` can also skip validation to avoid trapping users on an invalid form.

There is a UX detail to decide: because `refresh` does not bind request fields, **a slot selection changed in the DOM before clicking Next may not yet be written to the model**. If the user selects a slot and clicks Refresh, the control may revert to its prior value after rendering. That is an intentional consequence of the binding policy, not a `viewScope` bug.

If product requirements demand preserving the tentative choice on refresh, you can:

1. Bind `slotId` on the refresh event without running unnecessary validations, while handling conversion errors cleanly.
2. Save the tentative choice in client state during DOM updates, then synchronize it in a controlled way.
3. Let users confirm their choice before refreshing or show a warning when unsaved selection changes would be overwritten.

Either way, never treat `availableSlots` in view scope as the source of truth for seat availability at commit time. The list can change between requests.

## 10. `viewScope` in Internal Transitions and When Returning

Distinguish these scenarios:

| Scenario | Leaves `chooseSlot`? | Expectation for `viewScope.availableSlots` |
| --- | --- | --- |
| Initial transition from `enterDetails` to `chooseSlot` | Fresh entry | Created/loaded in `on-entry` |
| Clicking `refresh` on transition without `to` | No | Same scope, list gets updated |
| Clicking `next` to move to `review` | Yes | Slot screen's scope ends |
| From `review`, clicking `editSlot` back to `chooseSlot` | Re-entry | Fresh view scope, `on-entry` queries a fresh list |
| Clicking `back` to `enterDetails` | Yes | Slot list is not kept as flow data |
| Execution ends or expires | Flow can no longer continue normally | View scope is not durable storage |

Looking only at the view ID `chooseSlot`, it is easy to assume data should remain whenever returning to the same ID. However, **a state ID is not a permanent cache key**. Think in terms of *state entry* and *execution lifecycle*.

### Comparing Transitioning to the Current State vs. Staying in State

The configuration below specifies an explicit target:

```xml
<transition on="reset" to="chooseSlot"/>
```

Depending on state-transition behavior, it can exit and re-enter `chooseSlot`, re-initializing view scope and re-running `on-entry`. For logic intended to preserve view scope, prefer an internal transition **without `to`** like the `refresh` example and write tests verifying data is retained.

## 11. `viewScope` vs. JSF `@ViewScoped` Are Two Different Mechanisms

Similar names can cause confusion when integrating **Spring Web Flow with JSF**:

| Criterion | Web Flow `viewScope` | JSF `@ViewScoped` |
| --- | --- | --- |
| Managed by | Spring Web Flow | JSF/CDI or JSF managed-bean mechanism |
| Conceptual boundary | One entry into a `view-state` of a flow execution | Lifecycle of a JSF view/component tree per JSF spec |
| Referenced in flow XML | `viewScope.someValue` | Not a drop-in replacement syntax |
| Dependencies | Flow execution and repository/snapshots | JSF `FacesContext`, view state saving |
| Leaving Web Flow state | State's view scope ends | JSF bean lifecycle depends on JSF navigation/view state |
| Best suited for | Temporary display data of a flow step | JSF UI bean state per JSF design |

Do not assume a JSF `@ViewScoped` bean and a Web Flow `viewScope.someValue` entry are created and destroyed at the exact same moment. With `Facelets`, verify how Spring Faces/JSF integration bridges the two lifecycles, especially across Ajax partial updates, browser Back, and JSF `ViewState` expiration.

When using JSP/Spring MVC, JSF `@ViewScoped` is not a corresponding mechanism for holding Web Flow data; use Web Flow scopes or Spring MVC models within their proper boundaries.

## 12. Snapshots, Browser Back, and Two Tabs

Spring Web Flow can store execution state to continue requests and support certain browser history behaviors. Repository configuration, retained snapshot counts, and execution storage strategies affect how scope data is restored.

Separate three cases:

1. **Flow running, currently in `chooseSlot`:** `viewScope` can persist across multiple requests inside the same view-state.
2. **Left `chooseSlot`:** logically in the flow, the previous state entry's view-local scope is no longer where data is expected to live.
3. **Browser Back to an old snapshot:** if the repository allows snapshot restoration, older data may reappear in a historical context; never treat that as proof the data is fresh or grants authority to confirm a transaction.

Do not use `availableSlots` read from an old snapshot to assume a slot is still open. Before booking, the service must re-check availability inside a transaction or appropriate concurrency mechanism.

### Do Two Tabs Have Separate `viewScope`s?

If the user **launches two independent flow executions**, each execution has its own scopes. But if they **duplicate an open tab** and both tabs send requests with the same execution URL/key, two clients may be mutating **the same execution** or related snapshots. Web Flow does not automatically turn tab duplication into two independent wizard sessions.

Test concurrent requests and stale snapshots against your actual setup. Never store lists or drafts under a fixed session attribute for all tabs; that makes cross-tab data mixing much more likely.

## 13. Memory, Stale Data, and Objects to Avoid Storing

`viewScope` is useful, but it is neither a multi-user cache nor durable storage.

**Data suitable for `viewScope`:**

- Small selection lists for re-rendering the screen.
- Moderately sized search/pagination results while the user remains on the same step.
- Filters or presentation state needed across a few requests inside the view-state.
- Temporary UI messages or flags per screen design.

**Data to avoid:**

- `EntityManager`, `Connection`, `InputStream`, transactions, or open resources.
- Huge lists or object graphs with complex circular references.
- JPA entities still attached to a persistence context or uninitialized lazy proxies that cannot be restored safely.
- Authentication tokens or security data unnecessary for rendering.
- Business records that must outlive the flow.
- "Available slots" snapshots treated as unverified proof at commit time.

If the repository stores snapshots via serialization, objects in scope must satisfy your real configuration's serialization requirements. Use simple DTOs holding only genuinely needed data. For large datasets, view scope can store **query criteria and page numbers** instead of the entire list, calling the service to fetch data per render as needed.

### Volatile Data Must Be Refreshed Intentionally

If `on-entry` queries only once, available slots can go stale while the user lingers on the page. Add a `refresh` event or choose `on-render` if every render requires fresh data. Even with continuous refreshes, race conditions can still happen right before confirmation—the service remains the final check.

## 14. Error Cases When Using `viewScope`

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Moving to review loses `availableSlots` | Data was stored in `chooseSlot`'s `viewScope` | If truly needed across screens, move essential data to `flowScope` or re-query |
| Returning to `chooseSlot` shows empty list | Not initialized in `on-entry` for the new entry | Reload view-local data upon state entry |
| Refresh loses page/filter | Used a transition with `to="chooseSlot"`, causing new state entry | Use an internal transition, verify scope lifecycle |
| Refresh does not update data | `on-entry` ran only once | Re-run action on refresh transition or in `on-render` |
| Refresh shows old dropdown value | Transition sets `bind="false"` | Choose binding policy for the event and handle unsaved input |
| List renders broken after refresh | View renderer does not support specified fragment | Check adapter/partial-rendering contract |
| Slow screen or bloated session | Oversized lists/objects in scope/snapshots | Keep DTOs small, paginate, re-query |
| Two tabs share data | Shared session attribute or same execution key | Isolate executions/drafts and test concurrency |
| Browser Back brings back old data | Caching or historical snapshots | Check server state, re-validate business data |
| Books a slot that is already full | Trusted rendered `availableSlots` | Re-verify availability inside the transaction |
| After timeout, `viewScope` is missing | Execution expired or evicted from repository | Restart/recover draft via a safe workflow |
| Unit tests pass but JSP lacks the list | View scope not exposed via view model | Verify resolver, attribute names, and render integration |

**Distinguish business errors from technical errors:** if the slot became full by confirmation time, that may be an `unavailable` business outcome routing back to slot selection. If the database times out, that is a technical error; do not convert every timeout into "no slots available". The retry screen must reuse the same request key and idempotency policy to avoid creating duplicate bookings.

## 15. Testing the Lifecycle of `viewScope`

A Web Flow test suite must observe both **state IDs** and **scope contents** instead of inspecting only the final HTML.

| ID | Scenario | Expected result |
| --- | --- | --- |
| T1 | Start flow | State `enterDetails`; slot list for `chooseSlot` not yet present |
| T2 | Valid `next` from `enterDetails` | Enters `chooseSlot`; `viewScope.availableSlots` is populated |
| T3 | `refresh` event without `to` | Remains `chooseSlot`; list updates; scope remains usable |
| T4 | `next` event with valid slot | Moves to `review`; `booking.slotId` is in flow scope |
| T5 | In `review`, try accessing old `chooseSlot` list | Must not rely on old view scope as live data |
| T6 | `review` → `editSlot` | Fresh entry into `chooseSlot`; `on-entry` re-queries slots |
| T7 | `back` event from `chooseSlot` | Moves to `enterDetails`; draft keeps entered details |
| T8 | `cancel` event when form is invalid | Ends cleanly; not blocked by validation |
| T9 | Slot sells out at confirmation time | Service returns `unavailable`; no duplicate booking |
| T10 | Ajax refresh | List fragment updates according to protocol |
| T11 | Browser Back or old execution key | History/expiration handled per policy; stale data not trusted |
| T12 | Two independent flow executions | `viewScope` and `flowScope` do not mix data |
| T13 | Two concurrent requests on same execution | No corrupted UI updates or invalid writes |
| T14 | Repository snapshot/serialization | Scoped DTOs meet storage/restoration requirements |

Test pseudo-code (not directly executable framework API):

```text
startFlow("booking")
  -> assertState("enterDetails")

submit("next", fullName="Lan", email="lan@example.com",
       serviceId="CONSULT-01")
  -> assertState("chooseSlot")
  -> assertViewScope("availableSlots", nonEmpty)
  -> assertFlowScope("booking.serviceId", "CONSULT-01")

firstList = getViewScope("availableSlots")
mockCatalogReturns(updatedSlots)
submit("refresh")
  -> assertState("chooseSlot")
  -> assertViewScope("availableSlots", updatedSlots)

submit("next", slotId="SLOT-01")
  -> assertState("review")
  -> assertFlowScope("booking.slotId", "SLOT-01")

mockCatalogReturns(freshSlots)
submit("editSlot")
  -> assertState("chooseSlot")
  -> assertViewScope("availableSlots", freshSlots)
  -> assertFlowScope("booking.slotId", "SLOT-01")
```

In real tests, use Spring Web Flow's flow test support to start flows, trigger events, and inspect states/scopes; mock `slotCatalogService` to return different results across state entries. Add dedicated HTTP/view tests to verify JSP/JSF actually receives variables exposed by the renderer. For the booking action, add transaction/idempotency integration tests because scope unit tests cannot prove concurrency safety.

### Test Distinguishing `on-entry` and `on-render`

A helpful test counts how many times `slotCatalogService.findAvailable(...)` is invoked:

- Moving from `enterDetails` to `chooseSlot`: called **once** by `on-entry`.
- Re-rendering the same state without a refresh event: with `on-entry` only, not re-invoked by default.
- Clicking `refresh`: called one more time by the transition's action.
- Leaving to `review` and returning via `editSlot`: called one more time by `on-entry` on the new state entry.

If replaced with `on-render`, expected call counts differ: it runs before applicable renders. Tests must reflect the chosen mechanism rather than merely asserting "the list is always present".

## 16. Extended Practice Exercise

Extend the booking flow with a `chooseSpecialist` screen before `chooseSlot`:

1. `chooseSpecialist` displays a list of specialists in `viewScope.specialists`.
2. The user picks `specialistId`, saved into `flowScope.booking` before moving to slot selection.
3. `chooseSlot` loads slots based on `booking.specialistId`.
4. A `filterDate` event refreshes the slot list within the same view-state without altering the booking draft.
5. Returning from `review` to `chooseSpecialist` and picking another specialist must clear or re-validate the old `booking.slotId` to avoid keeping an invalid selection.
6. If the specialist stops accepting bookings, the confirmation service returns the appropriate business outcome; never display cached data as a guarantee.
7. If the execution expires, allow restarting or recovering a draft with authorization checks, never using an old event key to write.

Expected deliverables: state diagram, scope table per variable, flow XML with `on-entry` and internal transitions, view templates, lifecycle test scenarios, and transaction boundary notes.

## 17. Checklist and Conclusion

- [ ] Identify which data lives only inside a single view-state.
- [ ] Use `viewScope` for local render/filter/pagination data.
- [ ] Use `flowScope` for drafts traveling across multiple steps.
- [ ] Understand `requestScope` does not span subsequent requests.
- [ ] Distinguish an internal transition without `to` from a state exit/re-entry transition.
- [ ] Know that `on-entry` and `on-render` refresh data at different times.
- [ ] Re-initialize needed view-local data when returning to a view-state.
- [ ] Never treat a list in view scope as committed business truth.
- [ ] Do not confuse Web Flow `viewScope` with JSF `@ViewScoped`.
- [ ] Never rely on snapshots or browser Back to guarantee data freshness.
- [ ] Never store heavy/unsuitable resources in scope.
- [ ] Test in-place refresh, screen transitions, back navigation, session expiration, and two tabs.
- [ ] Have the service enforce authorization, transactions, and duplicate-write protection on confirmation.

**Conclusion:** `viewScope` is a tool for holding **data tied to a single entry and interaction within a view-state**, not a store for the entire wizard. Combined properly with `flowScope`, internal transitions, `on-entry`/`on-render`, binding, and validation, you can update a screen multiple times without losing context while avoiding carrying temporary display data across unrelated steps. Clear scope lifecycle design also makes Spring Web Flow's handling of browser history, Ajax, errors, and recovery far easier to test.
