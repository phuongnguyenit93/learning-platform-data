# `conversationScope` and Shared Data Between Parent and Child Flows

In a multi-step process, a parent flow can invoke one or more subflows to handle specialized tasks: adding a guest to a booking, verifying an address, selecting a payment method, or confirming shipping details. These flows may need to read and update shared data within the same journey.

Spring Web Flow provides **`conversationScope`** for that scenario. This scope is created when a **top-level flow** starts, shared across the top-level flow and all subflows belonging to that conversation, and destroyed when the top-level flow ends. Thus parent and child flows can share a journey context without passing every variable through every input/output mapping.

However, `conversationScope` is not shared storage across all flows in the same HTTP session. Each top-level flow has its own conversation; only child flows within that same journey tree share that conversation. This lesson explains its lifecycle, visibility, how to combine `conversationScope` with input/output mappings, and how to test so data never leaks into another journey.

This lesson belongs to the **Data and Scopes** chapter of the **SPRING_WEB_FLOW** module. The module teaches how to model web journeys using states, events, transitions, and subflows, alongside form binding, validation, scope/session management, Spring MVC integration, and error recovery. `conversationScope` is part of journey data design: picking the right scope lets parent–child flows coordinate while preserving boundaries between independent runs.

## 1. Scenario: Parent Flow Invokes a Subflow to Add a Guest

Suppose a user creates a booking. The parent flow manages the overall journey:

~~~text
booking
  details
    ↓
  review
    ↓ addGuest
  createGuest (subflow)
    ↓ guestCreated
  review
    ↓ confirm
  confirmation
~~~

The parent flow owns the booking draft and decides when to finalize. The `createGuest` subflow only collects, validates, and creates a new guest. Along the way, both flows may need certain shared context such as:

- The active journey identifier.
- The locale selected for the whole process.
- A correlation ID for logging related steps.
- Which subtasks have already completed.
- Coordination choices used by both parent and child flows.

If every subflow had to accept and return every orchestration detail, input/output mappings would grow long and hard to maintain. If you put everything into a shared HTTP session key, independent journeys belonging to the same user could overwrite each other.

`conversationScope` addresses the exact middle ground: **shared across one top-level conversation and its subflows**.

~~~mermaid
flowchart TD
    S["HTTP session"] --> A["Top-level conversation A"]
    S --> B["Top-level conversation B"]
    A --> PA["Parent flow: booking A"]
    A --> CA["Subflow createGuest A"]
    A --> VA["Subflow verifyAddress A"]
    B --> PB["Parent flow: booking B"]
    B --> CB["Subflow createGuest B"]
    PA --- CA
    PA --- VA
    PB --- CB
    CA -. "same conversation A" .- VA
~~~

Flow A and Flow B can run within the same HTTP session, yet each top-level flow has its own conversation. Subflows of A share data with A; subflows of B share data with B.

## 2. What Is `conversationScope`?

**`conversationScope`** is one of the data scopes managed by Spring Web Flow. Per the reference guide:

- The scope is allocated when a **top-level flow** starts.
- The scope is shared by the top-level flow and all subflows belonging to that conversation.
- The scope is destroyed when the top-level flow ends.
- With the default implementation, conversation data is stored in the HTTP session; objects stored here should typically implement `Serializable` to support session replication.

A variable can be read/written via EL by specifying the scope explicitly:

~~~xml
<set name="conversationScope.workflowId"
     value="'booking-journey-001'"/>
~~~

Or by storing the result of an expression:

~~~xml
<evaluate expression="journeyContextFactory.create()"
          result="conversationScope.journeyContext"/>
~~~

The property name after the dot is chosen by your application. In these examples, `workflowId` and `journeyContext` are application data, while `conversationScope` is SWF's scope.

### 2.1. Lifecycle Tied to the Top-Level Flow

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant P as Top-level flow
    participant C as Subflow
    participant S as conversationScope

    B->>P: Start flow
    P->>S: Allocate conversation
    P->>S: Set shared journey context
    P->>C: Start subflow
    C->>S: Read shared context
    C->>S: Update shared progress
    C-->>P: Return outcome
    P->>S: Read updated progress
    P->>C: Start another subflow
    C->>S: Read same conversation context
    C-->>P: Return outcome
    P->>S: Conversation remains available
    P-->>B: Top-level flow ends
    P->>S: Conversation is destroyed
~~~

When a subflow ends, `conversationScope` **is not destroyed** as long as the parent flow is still running. The parent flow can continue reading data the subflow just updated and then invoke another subflow in the same conversation.

When the top-level flow ends, `conversationScope` ends with it. Do not rely on it to store information needed after the workflow finishes.

## 3. Distinguishing `conversationScope` from Other Scopes

Each scope has a distinct lifecycle and purpose. Pick a scope by asking: **how long must this data exist, and which flows share it?**

| Scope | Lifecycle | Usage scope | Example |
|---|---|---|---|
| `flowScope` | From when a flow instance starts until that flow ends | One specific flow | Draft owned by parent flow or subflow |
| `viewScope` | From entering a view-state until leaving that state | One view-state | Supporting data for a single screen |
| `requestScope` | Within the corresponding flow invocation/request | Temporary processing | Value taken from request for current processing |
| `flashScope` | Temporary across a render; cleared after view render | Short-term message/context | Post-action message |
| `conversationScope` | From when top-level flow starts until top-level flow ends | Top-level flow and all its subflows | Parent–child shared journey context |
| HTTP session attributes | Across HTTP session lifecycle | Requests/flows sharing the session per app logic | UI preferences or session metadata |

Crucially, **a child flow's `flowScope` is not the parent flow's `flowScope`**. Each flow has its own scope. If a child flow needs `bookingId`, pass an input. If it needs to return a newly created `Guest`, declare an output. If the whole flow tree needs to read/write a shared orchestration context, `conversationScope` is the right fit.

### 3.1. `conversationScope` Is Not the Entire HTTP Session

In the default implementation, conversation-scoped objects reside in the HTTP session, but that does not make them session-wide data. SWF still binds them to the lifecycle of a single conversation.

For example, the same user opens two booking journeys in two tabs:

- Booking A has `conversationScope` A.
- Booking B has `conversationScope` B.
- Subflow `createGuest` A uses `conversationScope` A.
- Subflow `createGuest` B uses `conversationScope` B.

Never place a key like `currentBookingDraft` into `conversationScope` assuming every tab sees the same value. Two independent top-level flows have separate conversations.

### 3.2. Do Not Confuse It with Global Variables

`conversationScope` is also not a static field, a singleton bean, or an application-wide cache. A singleton service invoked by multiple requests may serve multiple conversations, but mutable state stored on singleton fields will be shared unintentionally.

Keep journey state in SWF-managed scopes or keyed business storage; singleton services should receive data via method parameters.

## 4. Which Data Should Be Shared Between Parent and Child Flows?

Data suitable for `conversationScope` typically has these traits:

- Multiple flows in the same journey need to read or update it.
- Its lifecycle ends when the top-level flow finishes.
- It does not need to become durable business data.
- It contains no hard-to-serialize runtime resources.
- It is safe to share across the entire subflow tree.

Examples:

| Data | Suitable storage | Reason |
|---|---|---|
| Journey correlation ID | `conversationScope` | Parent and subflows share it when logging |
| Locale chosen for the entire journey | `conversationScope` or appropriate context | Multiple subflows need the same locale |
| List of completed tasks | `conversationScope` | Parent reads progress after child finishes |
| Booking draft owned by parent flow | Parent's `flowScope` | Subflow does not need to own the whole draft |
| Guest input form owned by subflow | Child's `flowScope` | Only the child manages this form |
| Errors displayed in a view | `viewScope` or message context | Serves only the current screen |
| Post-redirect message | `flashScope` | Needed only short-term |
| Confirmed booking | Database/service | Must outlive the conversation |
| `EntityManager`, request/response, service beans | Do not store in `conversationScope` | Runtime resources unsuitable for saved flow state |

A practical rule: if data must survive after the user closes the tab, the session expires, or the app restarts, persist it in a database or durable store. `conversationScope` manages data only for the currently running journey.

## 5. Initializing Context in the Parent Flow

Suppose the application defines a shared DTO:

~~~java
import java.io.Serializable;
import java.util.ArrayList;
import java.util.List;

public class BookingJourneyContext implements Serializable {

    private static final long serialVersionUID = 1L;

    private String correlationId;
    private String locale;
    private List<String> completedTasks = new ArrayList<>();

    public String getCorrelationId() {
        return correlationId;
    }

    public void setCorrelationId(String correlationId) {
        this.correlationId = correlationId;
    }

    public String getLocale() {
        return locale;
    }

    public void setLocale(String locale) {
        this.locale = locale;
    }

    public List<String> getCompletedTasks() {
        return completedTasks;
    }

    public void setCompletedTasks(List<String> completedTasks) {
        this.completedTasks = completedTasks;
    }
}
~~~

The parent flow can create the context at startup:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="booking"
         class="com.example.booking.BookingDraft"/>

    <on-start>
        <evaluate expression="bookingService.createDraft(currentUser.name)"
                  result="flowScope.booking"/>

        <evaluate expression="journeyContextFactory.create()"
                  result="conversationScope.journeyContext"/>
    </on-start>

    <view-state id="review"
                view="booking/review"
                model="booking">
        <transition on="addGuest" to="addGuest"/>
        <transition on="confirm" to="confirmation"/>
    </view-state>

    <!-- subflow-state declared in the next section -->

</flow>
~~~

This example assumes `bookingService` and `journeyContextFactory` beans are registered. The context is created once when the top-level flow starts; subflows invoked later can read the same object via `conversationScope`.

Do not re-initialize `journeyContext` in every subflow if the goal is preserving shared progress. If a child replaces the entire context with a new object, the parent will see that replacement; clearly define which flow is allowed to create or replace the context.

### 5.1. Using a Single Namespaced Object

Instead of placing a dozen scattered keys:

~~~text
conversationScope.locale
conversationScope.correlationId
conversationScope.lastTask
conversationScope.completedTasks
conversationScope.currentBooking
conversationScope.currentPayment
~~~

group orchestration data into one meaningful object:

~~~text
conversationScope.journeyContext
~~~

This avoids naming collisions across subflows, simplifies type checking, and clarifies what truly forms the shared context.

## 6. Subflow Reading and Updating `conversationScope`

The parent flow calls the `createGuest` subflow. It passes `bookingId` through input mapping, while the orchestration context is shared directly via `conversationScope`.

Parent flow:

~~~xml
<subflow-state id="addGuest"
               subflow="createGuest">
    <input name="bookingId"
           value="flowScope.booking.id"/>

    <transition on="guestCreated"
                to="review">
        <evaluate expression="flowScope.booking.guests.add(currentEvent.attributes.guest)"/>
    </transition>

    <transition on="creationCancelled"
                to="review"/>
</subflow-state>
~~~

Child flow:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="bookingId"
           type="long"
           required="true"/>

    <var name="guest"
         class="com.example.booking.GuestDraft"/>

    <view-state id="details"
                view="guest/details"
                model="guest">
        <transition on="save" to="recordGuest"/>
        <transition on="cancel" to="cancelled"
                    bind="false"
                    validate="false"/>
    </view-state>

    <action-state id="recordGuest">
        <evaluate expression="guestService.createGuest(bookingId, guest)"
                  result="flowScope.savedGuest"/>

        <evaluate expression="journeyProgressAction.markCompleted(conversationScope.journeyContext, 'createGuest')"/>

        <transition to="guestCreated"/>
    </action-state>

    <end-state id="guestCreated">
        <output name="guest"
                value="flowScope.savedGuest"/>
    </end-state>

    <end-state id="cancelled"/>
</flow>
~~~

These XML snippets demonstrate input/output mapping and child access to `conversationScope`. The example assumes `guestService` returns a `Guest`, `journeyProgressAction` updates the context, and the beans are registered in the Spring context. Method signatures and expression evaluation must match your project's SWF configuration.

The helper action can be written as:

~~~java
public class JourneyProgressAction {

    public void markCompleted(
            BookingJourneyContext context,
            String taskName) {

        if (!context.getCompletedTasks().contains(taskName)) {
            context.getCompletedTasks().add(taskName);
        }
    }
}
~~~

Once the subflow returns the `guestCreated` outcome, the parent flow can read:

~~~xml
<transition on="guestCreated" to="review">
    <evaluate expression="flowScope.booking.guests.add(currentEvent.attributes.guest)"/>
    <evaluate expression="bookingAuditService.recordCompletedTasks(conversationScope.journeyContext.completedTasks)"/>
</transition>
~~~

Key distinctions:

- `bookingId` is passed via the input contract and becomes an input of the child flow.
- `Guest` is returned through the end-state's output attribute.
- `journeyContext` is read/written via `conversationScope` because it belongs to the shared scope of the entire conversation.
- The `guest` draft and `savedGuest` live in the child's `flowScope` and do not automatically enter the parent's `flowScope`.

## 7. `conversationScope` vs. Input/Output Mapping: Which to Choose?

Both mechanisms can coexist in one design, solving different needs.

**Input/output mapping** expresses the contract between caller and callee. The parent flow states explicitly what data the child needs and what result it returns.

**`conversationScope`** provides shared context for the entire flow tree inside one top-level conversation. It suits orchestration metadata used by many subflows without repeating mappings at every call site.

| Criterion | Input/output mapping | `conversationScope` |
|---|---|---|
| Goal | Explicit contract between two flows | Shared context within one conversation |
| Data entering child | Declared `input` | Child reads shared context |
| Data returned | `end-state` `output` | Child updates shared context |
| Scope | Caller/callee pair | Top-level flow and all subflows |
| Readability | Explicit, easy to see dependencies | Must know which keys are shared |
| Coupling | Explicit contract | Flows depend on context structure |
| Best suited for | `bookingId`, `Guest`, verification result | `correlationId`, `locale`, overall progress |

### 7.1. Prefer Explicit Contracts for Business Data

If a child needs a `bookingId`, pass `bookingId` via `input` instead of forcing the child to know the structure of a large context object.

If a child creates a `Guest`, return `Guest` via `output` instead of having the parent read an ambiguously owned shared key.

Keep `conversationScope` for data that genuinely needs broad sharing across the flow tree, such as a correlation ID or progress tracking. Do not turn it into a grab bag of every variable, as that couples every child flow to every other.

### 7.2. Do Not Pass an Entire Entity When an ID Suffices

A child flow that only needs to look up a booking can accept `bookingId` instead of receiving the whole entity. The service reloads the record and checks permissions. This reduces coupling and avoids keeping large objects in flow state.

When using `conversationScope` to share a mutable object, any child flow can modify that object. Restrict mutations via clear APIs/services and avoid having multiple subflows edit overlapping data simultaneously.

## 8. Nested Subflow Levels Still Share the Same Conversation

A parent flow can invoke a child, which in turn invokes a grandchild:

~~~text
booking (top-level)
  └── addGuest (subflow)
        └── verifyGuestIdentity (subflow)
~~~

All three flows belong to the same conversation. Therefore:

- `booking` has its own `flowScope`.
- `addGuest` has its own `flowScope`.
- `verifyGuestIdentity` has its own `flowScope`.
- All three see the `conversationScope` of the top-level `booking` flow.

~~~mermaid
flowchart TD
    C["booking's conversationScope"] --> P["Flow booking"]
    C --> A["Subflow addGuest"]
    C --> V["Subflow verifyGuestIdentity"]
    P --> PF["booking flowScope"]
    A --> AF["addGuest flowScope"]
    V --> VF["verifyGuestIdentity flowScope"]
~~~

If `verifyGuestIdentity` updates a shared field in `journeyContext`, `addGuest` and `booking` can read the new value once the child flow returns. Still, `verifyGuestIdentity`'s `flowScope` ends with the child's lifecycle; local child variables are not copied automatically into the parent's `flowScope`.

### 8.1. Ending a Child Does Not End the Conversation

The child's end-state returns an outcome to the parent. The parent continues along the matching transition. `conversationScope` stays alive until the top-level flow reaches an end-state.

That is why you should not wipe the entire `journeyContext` in every child's `on-end`. If a child clears shared context upon finishing, subsequent subflows or the parent flow can lose data.

### 8.2. When a Child Is Cancelled

If a child ends with a `cancelled` outcome, the parent receives that event and decides whether to continue, allow edits, or cancel the whole journey. `conversationScope` still belongs to the parent. To mark a task as cancelled, update a specific status field rather than deleting the shared context.

## 9. Multiple Top-Level Flows in the Same HTTP Session

Suppose a user opens two tabs and starts two new bookings. Both requests share the same HTTP session cookie, yet each top-level flow launch creates its own conversation.

~~~mermaid
flowchart TD
    H["User's HTTP session"] --> A["Conversation A"]
    H --> B["Conversation B"]
    A --> A1["booking A flowScope"]
    A --> A2["createGuest A"]
    A --> AC["conversationScope A"]
    B --> B1["booking B flowScope"]
    B --> B2["createGuest B"]
    B --> BC["conversationScope B"]
~~~

There is no sharing between `conversationScope` A and B. A child of A cannot use `conversationScope` to read B's context.

This distinguishes it from an attribute stored directly in the HTTP session: a plain session attribute can be read/written by multiple conversations if the app uses a shared key. `conversationScope` is managed by SWF per conversation.

### 9.1. Do Not Use `conversationScope` as an Account-Wide Shopping Cart

If the business requirement is a single shopping cart shared across tabs, sessions, or devices, that is durable application data. Store the cart in a database/cache keyed by user identity with proper access control.

`conversationScope` lives only for one active top-level flow journey; it cannot satisfy account-wide sharing requirements.

## 10. Serialization, Session Replication, and Large Data

Under the default implementation, conversation-scoped objects are stored in the HTTP session. SWF must persist execution state between requests; environments with session replication or distributed sessions typically require objects compatible with serialization.

A DTO used in a conversation should:

- Implement `Serializable`.
- Contain simple data types or objects that are also serializable.
- Avoid holding references to `ServletRequest`/`Response`, streams, connections, `EntityManager`, or open resources.
- Avoid holding entire large entity graphs.
- Avoid storing unnecessary sensitive data.
- Stay small and short-lived.

Example of what not to store:

~~~java
public class BadJourneyContext implements Serializable {
    private HttpServletRequest request;
    private EntityManager entityManager;
    private DataSource dataSource;
}
~~~

These fields are runtime resources unfit for conversation state. Store a correlation ID, booking ID, or small DTO instead, and let services acquire resources when needed.

### 10.1. Even a `Serializable` Entity May Still Be Unsuitable

An entity implementing `Serializable` does not mean you should put the entire entity graph into `conversationScope`. Entities can drag along lazy proxies, large collections, cyclic relationships, or data mutated outside the execution. Upon resume, the object may be stale or incompatible with a newly deployed application version.

Usually you should keep **IDs and needed form data** in flow state, while the service loads fresh entities inside a transaction and checks authorization before acting.

### 10.2. Session Replication and Rolling Deployments

If sessions replicate across nodes, conversation objects must serialize on the source node and deserialize on the target node. When deploying a new release, changes to DTO classes can render older sessions incompatible.

Consider:

- DTO versioning and `serialVersionUID`.
- Maximum lifetime of flows/conversations.
- Strategy for invalidating sessions or handling old executions on deploy.
- Session payload size.
- Sticky sessions or distributed session repositories matching your deployment architecture.

Never treat `conversationScope` as long-term storage across deployments.

## 11. Mutable Shared Context and Concurrent Requests

Because the parent flow and subflows access the same `conversationScope`, a mutable object inside it can be modified by multiple flows. This is convenient, but also introduces coupling and race-condition risks if concurrent requests arrive.

Example:

~~~java
context.getCompletedTasks().add("createGuest");
context.getCompletedTasks().add("verifyAddress");
~~~

If two updates happen concurrently, a non-thread-safe collection can suffer lost updates or data corruption depending on how the repository/application handles requests.

Guidelines:

1. Prefer updating conversation state sequentially step by step through the flow.
2. Use action/service helpers rather than letting every view mutate the context directly.
3. Avoid having two subflows mutate the same mutable structure concurrently.
4. If asynchronous processing exists, use proper synchronization or transactional persistence.
5. Never assume the flow execution repository and conversation object automatically provide all concurrency guarantees your application needs.

### 11.1. Duplicating a Tab Does Not Create a New Conversation If Resuming the Same Execution

If a user duplicates a URL containing the same flow's execution key, both tabs may resume the same execution/conversation or related snapshots. They do not automatically receive independent `conversationScope`s just by being two browser tabs.

To start an independent journey, launch a new top-level flow. SWF then creates a fresh conversation matching that flow's lifecycle.

### 11.2. Do Not Store Authorization State in Context as Long-Term Proof

You may store a role snapshot or permission-check result for UI display, but services must re-check authorization before side effects. Permissions can be revoked, and bookings can change owner or tenant. `conversationScope` is not a security boundary.

## 12. Combining `conversationScope` with Lifecycle Hooks

A flow definition can initialize the context in `on-start` and update/summarize data on completion.

Example:

~~~xml
<on-start>
    <evaluate expression="journeyContextFactory.create()"
              result="conversationScope.journeyContext"/>
</on-start>
~~~

Subflow updates progress:

~~~xml
<action-state id="recordCompletion">
    <evaluate expression="journeyProgressAction.markCompleted(conversationScope.journeyContext, 'verifyAddress')"/>
    <transition to="verified"/>
</action-state>
~~~

Top-level flow can record a summary before ending:

~~~xml
<end-state id="completed">
    <on-entry>
        <evaluate expression="bookingAuditService.recordJourneySummary(conversationScope.journeyContext)"/>
    </on-entry>
</end-state>
~~~

The `end-state` snippet only illustrates where an audit call can sit. When business data and audit logs must commit together, place them inside an appropriate transactional service; do not rely on lifecycle hooks to replace transaction coordination.

### 12.1. Cleaning Up at the Right Level

If a child finishes only one part of the work, do not clear `conversationScope`. When the top-level flow ends, SWF manages the lifecycle and destroys the conversation. There is no need to manually delete every key just to free the scope, unless the application has a specific reason to purge sensitive data earlier.

If part of the context must be cleared before completion, do so intentionally via a service/action and test cancel/error branches.

## 13. Testing Parent–Child Data Sharing

A test that merely calls a service method and asserts object mutation does not prove `conversationScope` works. You must run the parent flow, invoke the subflow, and observe data on both sides.

### 13.1. Core Scenario

| Step | Action | Expected result |
|---|---|---|
| 1 | Start top-level `booking` | Creates `conversationScope` A |
| 2 | Parent flow sets `journeyContext` | Parent can read context |
| 3 | Parent invokes `createGuest` | Child starts inside conversation A |
| 4 | Child reads `journeyContext` | Sees the exact context created by parent |
| 5 | Child updates `completedTasks` | Shared context reflects the task |
| 6 | Child returns `guestCreated` and `guest` output | Parent receives event and output |
| 7 | Parent reads `journeyContext` | Sees updates written by child |
| 8 | Parent invokes `verifyAddress` | Second subflow reads the same context |
| 9 | Parent finishes | Conversation A is destroyed per lifecycle |

### 13.2. Flow Execution Tests

Use the flow execution test support for your SWF version to load the real parent flow and subflows. Do not just call DTO setters and conclude scope sharing works.

Tests should verify:

- Parent creates context before invoking child.
- Child reads the exact context created by parent.
- Child updates context and parent sees the change after the outcome.
- Child `flowScope` stays isolated from parent `flowScope`.
- Child output appears in the current event on the parent's transition.
- Ending the child does not end the conversation.
- Ending the top-level flow ends the conversation.

Helper names and APIs to access `FlowSession` depend on your version's test support; use harnesses such as `AbstractXmlFlowExecutionTests` or integration tests matching your real configuration instead of relying on a hypothetical `MockFlowSession`.

### 13.3. Testing Two Independent Conversations in the Same Session

Another critical test:

1. Create one HTTP session.
2. Start top-level flow A.
3. Start top-level flow B from a fresh entry URL using the same session.
4. Set context A to `journey-A` and context B to `journey-B`.
5. Invoke A's child and B's child.
6. Assert A's child reads `journey-A` and B's child reads `journey-B`.
7. Update context in A; assert B does not change.
8. End A; assert B can still proceed if B's execution/session remains valid.

Do not use two separate `MockHttpSession` instances for this test; you need the same session to prove conversation isolation.

### 13.4. Testing Serialization

If production replicates sessions:

- Serialize the context DTO and deserialize it back.
- Check collections, nested DTOs, and custom types.
- Verify no references to runtime resources remain.
- Test restoring the session on another node if your deployment supports it.
- Check old sessions during rolling deployments if compatibility is required.

## 14. Common Mistakes and Troubleshooting

### 14.1. Child Cannot See Data Parent Placed in `flowScope`

**Cause:** `flowScope` is private to each flow. Children do not automatically inherit parent `flowScope`.

**Fix:** pass needed data via `input`, or place shared context in `conversationScope` if multiple subflows genuinely need it.

### 14.2. Parent Cannot See Child's Local Variable After Child Ends

**Cause:** child `flowScope` ends with the child. Local variables are not automatically promoted into the parent.

**Fix:** declare `output` on the child's `end-state` and read via `currentEvent.attributes`, or update `conversationScope` if it is shared context.

### 14.3. Child Modifies `conversationScope` but Parent Does Not See It

Check:

- Do parent and child truly belong to the same top-level conversation?
- Did the child write to the right `conversationScope` key?
- Did code create a brand-new context object in the child instead of mutating the existing one?
- Is the child running as an independent top-level flow rather than a subflow?
- Was the change written before the child returned its outcome?

### 14.4. Data Disappears After Child Ends

The application may have stored data in child `flowScope` or `viewScope` and expected it to survive past `end-state`. Move continuing data to `output` or `conversationScope` before the child finishes.

### 14.5. Data Leaks Unintentionally Between Two Tabs

Code may have used an HTTP session attribute or a mutable singleton field instead of `conversationScope`, or both tabs actually resumed the same execution key.

Inspect flow launch logic, execution URLs, where context is read/written, and singleton beans. Two separately launched top-level flows must have separate conversations.

### 14.6. Session Serialization Fails

Usually caused by storing non-serializable objects or runtime resources in context. Use small DTOs, IDs, and simple types; never store requests, responses, connections, or entity managers.

### 14.7. Context Grows Larger with Every Subflow

If every child appends full requests, entities, or histories into `conversationScope`, the session can bloat. Keep only essential orchestration data; store business history in the database.

### 14.8. Subflows Overwrite Shared Keys

Multiple children may use generic names like `status`, `result`, or `currentItem`. Use a clearly namespaced DTO and meaningful property names, such as `journeyContext.addressVerificationStatus`.

## 15. Hands-On Exercise: Sharing Context in a Booking Workflow

Create a top-level `booking` flow and two subflows `createGuest` and `verifyAddress`.

**Parent flow needs to:**

- Create the booking draft in `flowScope`.
- Create `journeyContext` in `conversationScope`.
- Invoke `createGuest` passing `bookingId` via `input`.
- Receive `Guest` via the end-state's `output`.
- Read the progress recorded by the child in `journeyContext`.
- Invoke `verifyAddress` within the same conversation.
- End the top-level flow after confirmation.

**Subflow `createGuest` needs to:**

- Receive `bookingId` via `input`.
- Keep the guest form in its own `flowScope`.
- Create the `Guest` via service.
- Update `completedTasks` in `conversationScope`.
- Return `Guest` via an `output` attribute.
- Avoid clearing conversation context when the child ends.

**Subflow `verifyAddress` needs to:**

- Read `correlationId` and `locale` from `conversationScope`.
- Accept address or `bookingId` via `input` under an explicit contract.
- Return `verified` or `rejected` outcome.
- Update verification status in `journeyContext`.

**Tests:**

1. Verify parent and child read the same `journeyContext`.
2. Verify child `flowScope` does not contain parent's booking draft unless passed as input.
3. Verify parent receives `Guest` via output.
4. Verify ending the child leaves the conversation intact.
5. Verify two top-level flows in the same HTTP session do not share context.
6. Verify ending the top-level flow ends the conversation.
7. Test context serialization.
8. Test child cancellation and verify parent can still proceed according to outcome.
9. Test session timeout and verify conversation is not treated as durable data.
10. Verify the service still checks permissions and booking state before writing.

### Self-Check Questions

**1. When is `conversationScope` created and destroyed?** Created when a top-level flow starts and destroyed when that top-level flow ends.

**2. Which flows share `conversationScope`?** The top-level flow and all subflows within its conversation, including nested subflows.

**3. Do two top-level flows in the same HTTP session share `conversationScope`?** No. Each top-level flow has its own conversation.

**4. Is a child's `flowScope` the same as the parent's `flowScope`?** No. Each flow instance has its own `flowScope`.

**5. When should you use input/output mapping instead of `conversationScope`?** When data is a specific input or result of a flow invocation; explicit contracts reduce coupling.

**6. Why avoid storing a full entity graph in `conversationScope`?** Because flow data may be stored in sessions/repositories; large objects or proxies serialize poorly and can go stale.

**7. Does ending a child end the conversation?** No, as long as the parent keeps running. The conversation ends only when the top-level flow ends.

**8. Is `conversationScope` durable storage?** No. It serves an active journey; long-lived data must be saved in the business persistence layer.

**9. Why test two conversations in the same HTTP session?** To prove conversation scopes stay isolated even when the session cookie is shared.

## 16. Pre-Deployment Checklist

- [ ] Identified the top-level flow creating the conversation.
- [ ] Identified which subflows belong to the same conversation.
- [ ] Only genuinely shared data resides in `conversationScope`.
- [ ] Per-flow drafts remain in their appropriate `flowScope`.
- [ ] Data passed into children uses `input` mapping.
- [ ] Child results return via `output`/`end-state`.
- [ ] `conversationScope` is not used as a catch-all bag for every app variable.
- [ ] Context has clear namespacing and strong data types.
- [ ] Conversation DTOs support serialization required by repository/session deployment.
- [ ] No servlet requests/responses, connections, `EntityManager`s, or runtime resources stored.
- [ ] No large entity graphs or unnecessary sensitive data stored.
- [ ] `conversationScope` is not confused with HTTP session attributes.
- [ ] `conversationScope` is not used to share data across independent top-level flows.
- [ ] Scopes are not treated as proof of authorization.
- [ ] Mutable context updates are controlled; concurrent requests considered.
- [ ] Child cancel/end does not wipe shared context while parent runs.
- [ ] Tests cover parent-child sharing, `flowScope` isolation, and two conversations in one session.
- [ ] Serialization/session replication tested if required by the environment.
- [ ] Data needed after the top-level flow is persisted in the persistence layer.

**Takeaway:** `conversationScope` is created per **top-level flow**, shared with the parent flow and all its subflows, and ends alongside the top-level flow. `flowScope` stays private to each flow instance; input/output mapping forms the explicit contract for passing data between caller and child. Use `conversationScope` for shared orchestration context, keep per-flow drafts in `flowScope`, and persist long-term business data in services/databases. That way, child flows coordinate cleanly without mixing independent journeys of the same user.

### References

- [Spring Web Flow 2.5.1 Reference — Variable Scopes and Calling Subflows](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/defining-flows.html)
- [Spring Web Flow 2.5.x Reference — Defining Flows](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/defining-flows.html)
- [Spring Web Flow 3.0 Reference — Defining Flows](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/)
