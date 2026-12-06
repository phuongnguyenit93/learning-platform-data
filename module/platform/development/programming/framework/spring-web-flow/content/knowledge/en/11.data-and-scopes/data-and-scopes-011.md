# Beans Scoped to Flow, View, and Conversation

In Spring Web Flow, a multi-step journey must retain data across multiple screens while also releasing it at the right time. For example, a booking process may keep a draft throughout the flow, keep temporary selection lists only while the user is on one screen, and share booking context with a payment subflow. Spring Web Flow provides **flow**, **view**, and **conversation** scopes to represent those three lifecycles.

This lesson belongs to the **Data and Scopes** chapter of the **SPRING_WEB_FLOW** module. You will learn how to choose a scope for each object, initialize data from service beans, share context with subflows, and test that one flow execution's data never leaks into another journey.

## Expected Outcomes

After this lesson, you will be able to:

- Distinguish the lifecycles of **`flowScope`**, **`viewScope`**, and **`conversationScope`**.
- Store form data and drafts at flow scope.
- Keep temporary state serving only a single `view-state`.
- Share context between a parent flow and subflows within the same conversation.
- Distinguish data objects in Web Flow scopes from Spring-managed service beans.
- Choose suitable data to store, avoiding non-restorable resources inside a flow execution.
- Test initialization, retention, and termination of data per scope.

## 1. Three Scopes Solving Three Different Lifecycles

A flow execution can cross multiple view-states and invoke subflows. Not all data needs to live equally long. Start by asking: until when must this data survive?

| Scope | Lifecycle | Use cases |
|---|---|---|
| **`viewScope`** | While the flow execution stays in a specific `view-state`; discarded when leaving that state. | Temporary filters, selected tab, suggestion lists, or screen-specific UI state. |
| **`flowScope`** | Throughout the current flow execution, from flow start until flow end. | Drafts, form data, selection choices needed across multiple steps. |
| **`conversationScope`** | Throughout the conversation opened by the top-level flow; shared with subflows in that conversation. | Shared context needed by both parent flow and multiple subflows, such as a process ID or selected user context. |

You can visualize the nested scopes like this:

~~~mermaid
flowchart TD
    C[Root flow conversation] --> F[Root flow execution]
    C --> S[Subflow execution]
    F --> FS[Root flow's flowScope]
    F --> V[Current view-state's viewScope]
    S --> SS[Subflow's own flowScope]
    S --> SV[Subflow view-state's viewScope]
    C --> CS[Shared conversationScope]
~~~

Each flow execution has its own **`flowScope`**. When a parent flow invokes a subflow, the subflow has its own **`flowScope`**, yet stays inside the root flow's conversation so it can access the shared **`conversationScope`**. Each active view-state has its own **`viewScope`**.

An easy rule to remember: data needed across multiple steps belongs in **`flowScope`**; data serving only the current screen belongs in **`viewScope`**; data shared between the root flow and subflows within the same journey belongs in **`conversationScope`**.

## 2. Distinguishing Web Flow Scopes from Spring Bean Scopes

The names **`flowScope`**, **`viewScope`**, and **`conversationScope`** refer to data regions managed by Spring Web Flow inside a flow execution. They are accessed in flow expressions and inside the view context provided by Web Flow.

This differs from bean lifecycles in the Spring ApplicationContext. For instance, a service bean such as **`bookingService`** is typically a singleton Spring bean responsible for business logic. Data specific to one booking returned by the service can be saved into **`flowScope.booking`**. Never turn a service into a shared stateful object just to hold one user's data.

Example:

~~~xml
<evaluate expression="bookingService.createDraft()"
          result="flowScope.booking"/>
~~~

In the expression above:

- **`bookingService`** is a Spring-managed bean invoked to create a draft.
- **`createDraft()`** returns the data object for one journey.
- **`flowScope.booking`** holds that result inside the current flow execution.

If two users start the flow simultaneously, each flow execution receives its own **`booking`** object. The service bean can remain a singleton as long as it holds no per-request or per-user state.

Never store user data in a mutable field on a singleton service, for example:

~~~java
// Unsafe design example for per-flow data
@Service
public class BookingService {
    private BookingDraft currentBooking;
}
~~~

Flow executions can run concurrently. If multiple users write to **`currentBooking`** simultaneously, data will overwrite across users. Let services execute business logic and return data objects; let the flow execution hold each object in the right scope.

## 3. Using `flowScope` for Journey-Wide Data

Suppose a booking process has these steps:

1. Enter guest details and check-in date.
2. Review information.
3. Choose a payment method in a subflow.
4. Complete the booking.

The draft must persist from the first step until the process finishes. You can initialize the draft in the **`on-start`** event and store it in **`flowScope`**:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <on-start>
        <evaluate expression="bookingService.createDraft()"
                  result="flowScope.booking"/>
    </on-start>

    <view-state id="edit" view="booking/edit" model="booking">
        <transition on="continue" to="review"/>
    </view-state>

    <view-state id="review" view="booking/review" model="booking">
        <transition on="change" to="edit"/>
        <transition on="pay" to="payment"/>
    </view-state>

    <subflow-state id="payment" subflow="payment">
        <input name="bookingId" value="flowScope.booking.id"/>
        <transition on="paid" to="completed"/>
        <transition on="cancel" to="review"/>
    </subflow-state>

    <end-state id="completed" view="booking/completed"/>
</flow>
~~~

**`on-start`** runs when the flow execution begins. The result of **`bookingService.createDraft()`** is placed in **`flowScope.booking`**, allowing both view-states **`edit`** and **`review`** to share that draft.

The attribute **`model="booking"`** lets the view-state use **`booking`** as its form model. Fields in JSP can bind to properties such as **`guestName`**, **`checkInDate`**, or **`numberOfGuests`**. When the **`change`** transition returns the user from **`review`** to **`edit`**, the data stays intact in that execution's flow scope.

You can declare a flow variable using **`var`** if you want Web Flow to instantiate an object from a specified class:

~~~xml
<var name="booking" class="com.example.booking.BookingDraft"/>
~~~

A flow variable declared this way resides in **`flowScope`**. Initializing via **`evaluate`** fits when calling a factory or service to build initial data; **`var`** fits objects directly instantiable via a default constructor. Pick one clear initialization strategy to avoid accidentally creating two drafts for the same flow.

### What Should Be Placed in `flowScope`

Store data meaningful across the journey, such as:

- Form objects accumulated across multiple steps.
- The draft ID or active transaction ID being processed.
- Choices the user may review or revise at an earlier step.
- Business check results needed in subsequent states.

Do not place live resource objects in flow scope, such as **`HttpServletRequest`**, **`InputStream`**, open JDBC connections, or **`EntityManager`**. Those objects have lifecycles tied to a request or external resources; they are unfit for a flow execution that may pause and later resume.

When a flow execution is snapshotted or restored from a repository, objects in scope must be compatible with the configured storage mechanism. In environments requiring execution serialization, use serializable DTOs and avoid retaining proxies or non-serializable resources. A common pattern is keeping identifiers and needed form fields, then reloading business entities from services when resuming the flow.

## 4. Using `viewScope` for Screen-Specific State

Suppose a room-selection screen has a list of room types, amenity filters, and an active tab. This information serves only the room-selection screen. Once the user leaves the view-state for the review screen, it does not need to live across the whole flow.

You can prepare view-state data when entering the screen:

~~~xml
<view-state id="chooseRoom"
            view="booking/choose-room">

    <on-entry>
        <evaluate expression="roomService.loadAvailableFilters()"
                  result="viewScope.availableFilters"/>
        <set name="viewScope.selectedTab" value="'all'"/>
    </on-entry>

    <transition on="select" to="review"/>
    <transition on="back" to="edit"/>
</view-state>
~~~

In this example, **`availableFilters`** and **`selectedTab`** belong to **`viewScope`**. The view can use them to render filters and the active tab. When the flow leaves **`chooseRoom`**, that state's view scope ends. If the user returns later, **`on-entry`** runs again and a fresh view scope is created.

This is especially handy for recomputable data such as option lists or display state. Conversely, if the user's room selection must persist when moving to review and returning, that selection belongs in **`flowScope`**, because it is business data for the entire journey.

A single view can use both scopes together:

- **`viewScope.availableFilters`**: filter list needed only while picking a room.
- **`flowScope.booking.selectedRoomId`**: chosen room ID, retained through confirmation.

Separating them avoids polluting business objects with transient UI state while preventing critical user choices from disappearing across state transitions.

## 5. Using `conversationScope` to Share with Subflows

When a root flow invokes a subflow, the two flow executions have independent **`flowScope`**s. If a piece of data genuinely needs to be shared among flows within the same conversation, store it in **`conversationScope`**.

For example, the booking flow creates a shared context:

~~~xml
<on-start>
    <evaluate expression="bookingService.createDraft()"
              result="flowScope.booking"/>
    <evaluate expression="conversationContextFactory.create()"
              result="conversationScope.context"/>
</on-start>
~~~

The payment subflow can reuse that context:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="bookingId"/>

    <on-start>
        <evaluate expression="paymentService.prepare(
                    bookingId, conversationScope.context)"
                  result="flowScope.payment"/>
    </on-start>

    <view-state id="selectMethod" view="payment/select">
        <transition on="submit" to="process"/>
        <transition on="cancel" to="cancel"/>
    </view-state>

    <action-state id="process">
        <evaluate expression="paymentService.charge(flowScope.payment)"/>
        <transition to="paid"/>
    </action-state>

    <end-state id="paid"/>
    <end-state id="cancel"/>
</flow>
~~~

In the parent flow, the **`subflow-state`** element passes **`bookingId`** via input mapping. The subflow receives that input, while **`conversationScope.context`** is the conversation's shared context. The **`payment`** object is stored in the subflow's own **`flowScope`** because it belongs solely to payment processing.

Think carefully before placing data in conversation scope. Data there outlives a single subflow's flow scope and can be accessed by multiple subflows. If you only need to pass a few values from parent flow to subflow, input mappings and output mappings usually express dependencies more cleanly. Use conversation scope only for context genuinely shared throughout the conversation.

Conversation is not synonymous with the entire HTTP session. Two independently launched root flows have separate conversations; never use **`conversationScope`** as a global store across all tabs or all users. When the root flow finishes, the conversation finishes and data in that scope is released per the execution lifecycle.

## 6. Choosing Scopes for a Real-World Workflow

For the booking example, data can be distributed as follows:

| Data | Suggested scope | Reason |
|---|---|---|
| Booking draft | **`flowScope`** | Needed across entry, review, and payment steps. |
| Guest name, check-in date | **`flowScope`** | Business data editable by the user before confirmation. |
| Active tab on room screen | **`viewScope`** | Serves only the UI of the room-selection view-state. |
| Recomputable room filter list | **`viewScope`** | Can be reloaded whenever the user enters the screen. |
| Shared context for booking and payment | **`conversationScope`** | Needed by both the root flow and payment subflow. |
| Payment subflow's own internal result | Subflow's **`flowScope`** | Need not exist in the parent flow as internal subflow state. |

Before choosing a scope, ask yourself:

1. Does the data still need to exist after the user leaves the current screen?
2. Does the data need to survive across multiple states of the same flow execution?
3. Do other subflows need to read or update this data?
4. When the flow ends, can the data be completely released?
5. Can the object be snapshotted or restored under your deployment mechanism?

If data is only for presenting one view, prefer view scope. If data is part of the current workflow, use flow scope. If multiple flow executions within the same conversation must share a context, consider conversation scope.

## 7. Testing Lifecycle and Data Isolation

A scope configuration may work on the first screen yet break when the user goes back, opens a subflow, or starts a second flow. Therefore, tests should cover the full lifecycle instead of merely verifying that one view renders.

| Scenario | What to verify |
|---|---|
| Launch root flow | **`flowScope.booking`** is created for the new execution; **`conversationScope.context`** initializes once for the conversation. |
| Transition from **`edit`** to **`review`** | Draft data remains available in flow scope. |
| Leave **`chooseRoom`** and return | Old view scope data is gone; UI state is recreated via **`on-entry`**. |
| Invoke payment subflow | Subflow has its own **`flowScope`** yet can read shared conversation context. |
| Launch another root flow | New flow's draft and conversation context are isolated from the previous flow. |
| End root flow | Conversation ends; temporary data is no longer held as active state. |
| Restore execution from snapshot | Essential data restores cleanly under the configured storage mechanism. |

In integration tests, run two flow executions with different data and verify each execution reads and updates only its own draft. For subflows, verify shared data appears in conversation scope while subflow internal variables are never confused with parent flow data.

Also test returning to earlier states. Business selections placed in **`flowScope`** must remain intact; filters placed only in **`viewScope`** can re-initialize. That behavior is intentional when lifecycles are chosen properly.

## 8. Common Design Mistakes

| Symptom | Likely cause | Fix |
|---|---|---|
| Form data vanishes after state transition | Long-lived data placed in **`viewScope`**. | Move business data to **`flowScope`**. |
| Subflow cannot see parent flow data | Assumed **`flowScope`** is shared across two flow executions. | Pass explicit `input`/`output` or use **`conversationScope`** for shared data. |
| User A sees User B's data | Journey-specific data stored in a mutable singleton field or static field. | Put data in flow execution scope; keep services stateless. |
| Stale UI state reappears when re-entering screen | Used a scope broader than the needed lifetime. | Put view-specific state in **`viewScope`**. |
| Flow execution fails to restore | Scoped object is incompatible with snapshot/serialization mechanism. | Keep serializable DTOs and IDs; reload resources from services. |
| Conversation holds too much data | Used conversation scope as long-term storage. | Keep only shared journey context; persist long-term data in the business layer. |

Never place passwords, secret tokens, or unnecessary sensitive data into scopes simply because scopes are convenient. Scopes hold execution state; they do not replace secret management, authorization, or secure storage in the application.

## 9. Principles for Sustainable Scope Usage

Choose the narrowest scope that matches the data's true lifecycle. That ensures data is released early, reduces state needing restoration, and prevents flow steps from depending on variables that are no longer relevant.

Keep service beans focused on business logic and let Spring manage bean lifecycles. Per-journey data belongs in Spring Web Flow scopes using clear, restorable data objects. Use **`flowScope`** for cross-step drafts, **`viewScope`** for screen-specific state, and **`conversationScope`** for context shared between the root flow and its subflows.

When designing subflows, prefer explicit input parameters and output results. Share conversation scope only when steps genuinely need a common context. Organizing data this way gives every flow clear boundaries, keeps tests reliable, and simplifies maintenance as the web journey grows with new steps.
