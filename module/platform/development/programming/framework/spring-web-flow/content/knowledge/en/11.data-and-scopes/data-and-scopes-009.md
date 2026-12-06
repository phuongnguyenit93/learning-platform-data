# Choosing Scopes Based on Data Lifetime and Access Scope

## 1. Start Scope Selection from Lifetime and Data Ownership

In Spring Web Flow, a journey can pass through many states and HTTP requests. Data entered on the first screen may still be needed on the confirmation screen; a notification only needs to display on the next screen; another value is meaningful only while processing a single request. Putting all data in the same place causes flows to retain data too long, leak state across journeys, or lose data before it is needed.

Spring Web Flow provides scopes to bound the lifetime and visibility of data inside a flow execution. Commonly used scopes include:

- `requestScope`: data needed only within the request currently being processed.
- `flashScope`: short-lived data carried forward to the next view-state.
- `viewScope`: data belonging only to a single view-state.
- `flowScope`: data belonging to an entire flow execution.
- `conversationScope`: shared data within a conversation, including the parent flow and its subflows.

This lesson belongs to the **Data and Scopes** chapter of the **SPRING_WEB_FLOW** module. The goal is choosing scopes based on data lifetime and access rights when designing multi-step journeys with states, events, transitions, and subflows. Proper scope selection supports form binding, validation, Spring MVC integration, testing, and error recovery.

Start with two questions:

1. **Until when must the data exist?** One request, one view-state, the whole flow, or the whole conversation?
2. **Who needs access to that data?** Only the current handler, one screen, the current flow, or parent flow plus subflows?

Pick the narrowest scope that satisfies both requirements. Keeping data alive longer or sharing it more widely must have an explicit business justification.

## 2. Lifecycle and Reach of Each Scope

### 2.1. `requestScope` — Within a Single HTTP Request

`requestScope` exists while processing a single HTTP request. When the request ends, data in this scope is not kept for the next request.

Use this scope for temporary data serving only the current processing turn, such as:

- Intermediate values computed inside an action.
- Diagnostic info or auxiliary results used solely within the request.
- Temporary data preparing the current response content.

Never put a form draft that crosses multiple screens into `requestScope`. Each button click typically sends a new browser request; data stored only in the previous request will vanish in the next unless placed in a longer-lived scope or suitable data store.

### 2.2. `flashScope` — Short-Lived Transfer to a View-State

`flashScope` carries short-lived data forward to the next view-state. Data in this scope is cleared once the flow enters and renders a view-state, making it fit for messages displayed once or across one screen transition.

Examples:

- A "Draft saved" message.
- Action result details displayed immediately after that action.
- Brief warnings after handling an event.

Never use `flashScope` to retain form data across multiple steps. If the user needs to return to an earlier screen and continue editing the draft, that data belongs in `viewScope` or `flowScope` depending on reach.

### 2.3. `viewScope` — Within a Single View-State

`viewScope` is created when the flow enters a view-state and terminated when the flow leaves that view-state. Suitable data belongs strictly to one screen, such as:

- Filters or temporary selections on a search screen.
- Supporting data serving only one page.
- Display state or form models unneeded once leaving the screen.

If the flow leaves a view-state and later returns, never assume old `viewScope` data still exists. When data must survive across multiple screens, use `flowScope` or save it to durable storage.

### 2.4. `flowScope` — Within a Single Flow Execution

`flowScope` exists from when a flow execution starts until the flow ends. It is the usual choice for temporary business data accumulated over multiple steps, for example:

- A booking draft.
- Recipient details and shipping address in a checkout workflow.
- Product selection choices before confirmation.
- Values needed across multiple view-states of the same flow.

Each flow execution has its own `flowScope`. Two users running the same flow definition, or one user opening two tabs creating two independent executions, must not share each other's drafts.

Flow scope is not long-term storage. When the flow ends, this scope ends. If a confirmed order must remain retrievable in a later login, save it through a repository or business service.

### 2.5. `conversationScope` — Within the Top-Level Conversation

`conversationScope` lives for the duration of Web Flow's top-level conversation. The parent flow and subflows belonging to the same conversation can share data in this scope.

This scope fits when a value genuinely needs to be shared among multiple flows in one journey, for example:

- A journey identifier needed by both parent flow and subflows.
- A result selected in a subflow and needed in subsequent parent flow steps.
- Temporary coordination info used across parts of the same conversation.

`conversationScope` is broader than `flowScope`. Therefore, never dump all data here just to avoid passing parameters. Data that does not need to be shared between parent and child flows belongs in `flowScope` or a narrower scope. When the top-level flow ends, the conversation ends and temporary data in conversation scope reaches the end of its lifecycle.

## 3. Quick-Selection Comparison Table

| Scope | Lifetime | Suitable usage scope | Example |
| --- | --- | --- | --- |
| `requestScope` | One HTTP request | Current processing turn | Auxiliary action result |
| `flashScope` | Short carry-over to the next view-state | Short-term notice | "Saved successfully" |
| `viewScope` | One view-state | One screen | Page search filters |
| `flowScope` | One flow execution | Steps within the same flow | Checkout draft |
| `conversationScope` | Top-level conversation | Parent flow and subflows in the same conversation | Journey reference ID |

You can follow this decision rule:

~~~mermaid
flowchart TD
    A["Need to store data in flow?"] --> B{"Needed only in current request?"}
    B -- "Yes" --> C["requestScope"]
    B -- "No" --> D{"Only passed to next view-state?"}
    D -- "Yes" --> E["flashScope"]
    D -- "No" --> F{"Belongs to a single view-state?"}
    F -- "Yes" --> G["viewScope"]
    F -- "No" --> H{"Needed by multiple flows in same conversation?"}
    H -- "Yes" --> I["conversationScope"]
    H -- "No" --> J["flowScope"]
~~~

If data must outlive the flow, the answer is not picking a broader scope. Persist the data in a database or storage service with the proper lifecycle.

## 4. Example: Multi-Step Booking Process

Suppose a booking flow includes entering passenger details, selecting services, reviewing, and confirming. The draft must persist as the user moves back and forth between screens. A confirmation notice only needs to appear on the result page. Search filters are only needed on the service-selection screen.

Data can be partitioned like this:

| Data | Scope or storage | Reason |
| --- | --- | --- |
| `bookingDraft` | `flowScope` | Must cross multiple view-states in the same flow |
| Temporary filters on service selection page | `viewScope` | Meaningful only on that screen |
| "Draft saved" notice | `flashScope` | Only needs to display on the next view-state |
| Calculation result used only in one request | `requestScope` | No need to keep after request |
| Journey ID shared by parent flow and subflows | `conversationScope` | Multiple flows in the same conversation need access |
| Confirmed booking record | Repository/database | Must outlive the flow |

Abbreviated flow XML example:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">

    <var name="bookingDraft" class="com.example.booking.BookingDraft"/>

    <on-start>
        <evaluate
            expression="bookingService.createDraft(currentUser.id)"
            result="flowScope.bookingDraft"/>
    </on-start>

    <view-state id="passenger" view="booking/passenger">
        <transition on="next" to="services"/>
    </view-state>

    <view-state id="services" view="booking/services">
        <transition on="back" to="passenger"/>
        <transition on="next" to="review"/>
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="confirm" to="complete"/>
        <transition on="edit" to="passenger"/>
    </view-state>

    <end-state id="complete"/>
</flow>
~~~

In this example, `bookingDraft` is created when the flow starts and placed in `flowScope`. View-states continue using that draft. When the user goes back from `review` to `passenger`, the data still belongs to the same flow execution, so leaving a view-state does not lose it.

If `bookingDraft` were placed only in `passenger`'s `viewScope`, the data would disappear once leaving that screen. If placed in `requestScope`, it would vanish after the first request. Neither fits the lifecycle of a multi-step draft.

## 5. Sharing Data Between Parent Flow and Subflow

Subflows typically represent reusable parts of a journey, such as address selection, verification, or shipping method selection. When designing data for a subflow, separate data private to the subflow from data belonging to the whole conversation.

- Data serving only states inside the subflow belongs in the subflow's `flowScope`.
- Data the parent flow must receive should pass in or out through appropriate input/output mappings.
- Data genuinely needed by both parent flow and subflows throughout the conversation can go in `conversationScope`.

For example, a checkout flow keeps `bookingDraft` in flow scope and invokes an address selection subflow. The subflow accepts customer ID as input and returns the selected address. The parent flow assigns the result to `bookingDraft.address`. This clearly delineates which data belongs to the subflow versus the parent flow.

Do not move large objects into conversation scope merely to avoid declaring input/output mappings. Explicit data transfer makes subflows easier to test, reuse, and decouple from the parent flow's internal structure.

## 6. Scopes Determine Lifetime, Not Permission to View Data

A dangerous misconception is assuming that data in `flowScope` or `conversationScope` can only be accessed by an authorized user. Scopes determine where data is held and how long it lives; they **do not replace authentication and authorization**.

For example, a flow might keep `customerId` in `flowScope`. That does not prove the request sender is permitted to view or edit that customer's data. Before reading or updating business records, the service must still authenticate the user and verify resource ownership.

Apply these principles:

- Obtain user identity from the application's authentication layer, never trusting a browser-submitted `userId`.
- Enforce access checks in the service or business layer on every read, edit, confirmation, or cancellation.
- Verify the current user is permitted to act on the referenced booking/order.
- Never treat a flow execution key, conversation ID, or scope name as proof of authorization.
- Never put passwords, access tokens, integration secrets, or sensitive payment data into scopes just for convenience.
- Store only minimal necessary data in flow state; manage sensitive or bulky data elsewhere and reference it by ID.

Three concepts can be separated:

| Concept | Question it answers | Mechanism |
| --- | --- | --- |
| Lifetime | How long does data live? | Scope |
| Access scope inside flow | Which parts of the flow need the data? | Scope, input/output mapping |
| Business authorization | Is the current user permitted to act? | Authentication, authorization, ownership checks |

If a subflow can access `conversationScope`, that only means subflows in the same conversation can read data placed there. Services must still verify user permissions before executing actions affecting real records.

## 7. Distinguishing Web Flow Scopes from Spring Bean Scopes

Names can cause confusion. Spring Web Flow scopes manage data of a flow execution or conversation. Spring bean scopes define the lifecycle of container-managed bean instances.

| Concept | Example | Purpose |
| --- | --- | --- |
| Web Flow `flowScope` | `flowScope.bookingDraft` | Hold data for one flow execution |
| Web Flow `conversationScope` | `conversationScope.journeyId` | Share data within one conversation |
| Spring bean `singleton` | `@Service BookingService` | One bean instance per `ApplicationContext` |
| Spring bean `request` | Request-scoped bean declaration | One instance per HTTP request |
| Spring bean `session` | Session-scoped bean declaration | One instance per HTTP session |

A singleton service can be called concurrently by many flow executions. Therefore, a service must never store a user's current draft in a mutable field. Pass the draft as a method parameter or keep it in the appropriate flow scope.

Likewise, `HttpSession` is not synonymous with `conversationScope`. One session can hold multiple flow executions, such as when a user opens multiple tabs. Each execution needs isolated state; conversation scope is the data boundary of one specific Web Flow conversation shared with its subflows.

## 8. Common Mistakes When Choosing Scopes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Placing a multi-step draft in `requestScope` | Data vanishes on the next request | Use `flowScope` |
| Placing a one-time notice in `flowScope` | Old notice lingers longer than needed | Use `flashScope` |
| Placing single-page data in `conversationScope` | Data lives and shares more widely than needed | Use `viewScope` |
| Using `conversationScope` instead of input/output mapping | Subflow secretly depends on parent flow data | Pass data explicitly; share conversation only with clear justification |
| Storing long-term business records in `flowScope` | Data disappears when flow finishes | Save via repository or data service |
| Treating scopes as authorization mechanisms | Users can act on resources they do not own if services skip checks | Verify identity and ownership in the business layer |
| Using mutable fields on singleton services for current data | Concurrent requests or flows overwrite each other | Pass data via parameters or execution-specific scopes |

## 9. Testing Lifecycle and Access Control

Scope tests must verify that data survives for the right window and cannot be misused outside its boundaries.

### 9.1. Lifecycle Tests

- Write data to `requestScope`, finish the request, and verify the next request does not rely on the old value.
- Write a message to `flashScope`, enter the next view-state, and verify the message displays once per flash lifecycle.
- Write data to `viewScope`, leave the view-state, and verify view data is no longer assumed to exist.
- Write a draft to `flowScope`, cross multiple transitions, and verify data remains until the flow ends.
- Write a value to `conversationScope`, call a subflow, and verify flows in the same conversation can read it; end the top-level flow and verify the conversation ends.

### 9.2. Multi-Execution Isolation Tests

Start two flow executions from the same flow definition. Assign two distinct drafts, then interleave events and state transitions. Each execution must proceed with its own draft.

Also test one user opening two tabs. When two tabs represent two independent executions, temporary data in one tab must never overwrite data in the other.

### 9.3. Authorization Tests

Have users A and B access the same flow. Verify:

- A can read or update only bookings A is allowed to access.
- B cannot use A's ID or execution key to access A's data.
- Tampering with `customerId` in input data cannot bypass ownership checks.
- Subflows do not skip authorization checks just because data resides in `conversationScope`.

### 9.4. Recovery Tests

Test behavior when the session expires, the flow execution no longer exists, or the user replays an old event. The flow should show a controlled message and provide a clean restart path. Never recover a sensitive draft solely from browser-submitted data.

## 10. Decision Process Before Adding a Variable to a Flow

Before adding a variable or object to a flow, follow these steps:

1. **Identify the data owner.** Does the data belong to one request, one screen, one flow execution, one conversation, or durable business storage?
2. **Identify the final moment it is needed.** After the request, after the view-state, after the flow, or after the conversation ends?
3. **Identify which components need access.** Only the current action, current view, states within the flow, or subflows too?
4. **Pick the narrowest scope.** Widen visibility only when there is an explicit sharing requirement.
5. **Check business authorization.** Identify which service enforces user identity and ownership checks.
6. **Audit stored data.** Strip secrets, oversized objects, and data that can be re-queried instead of cached.
7. **Write tests.** Verify lifecycle, multi-execution isolation, subflows, and access control.

For example, the booking draft lives in `flowScope`; service-screen filters live in `viewScope`; result notices live in `flashScope`; the journey ID shared by parent and subflows lives in `conversationScope`; and the confirmed booking is persisted via a repository. The service verifies the current user is permitted to modify the booking before saving.

## 11. Self-Check

- Where should data used only in a single request go? `requestScope`.
- Where should a notification displayed on the next view-state go? `flashScope`.
- Where should a filter serving only one screen go? `viewScope`.
- Where should a draft crossing multiple states of the same flow go? Usually `flowScope`.
- Where should data used by both parent flow and subflows in one conversation go? `conversationScope`, if its lifetime and sharing boundaries truly match.
- Does flow scope guarantee the user owns the data? No. The service must verify permissions and ownership.
- Should a confirmed order be stored only in flow scope? No. Persist it in durable storage.
- Should two executions share a draft just because they run the same flow definition? No. Each execution must isolate its state.

Choosing the right scope keeps flow data alive just long enough and only within the needed reach. Pairing scopes with business-layer authorization lets Spring Web Flow support multi-step journeys that are safer, easier to test, and easier to recover.
