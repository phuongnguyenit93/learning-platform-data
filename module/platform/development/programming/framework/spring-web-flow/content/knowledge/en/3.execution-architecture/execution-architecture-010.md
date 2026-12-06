# ConversationManager and Managing Conversations

In the **Execution Architecture** chapter, this lesson explains how Spring Web Flow manages a web interaction spanning multiple requests. A journey such as booking an appointment, registering for a service, or processing an application typically involves multiple screens, may invoke subflows, and must keep data consistent throughout. If each controller stores state and decides the next step on its own, navigation logic quickly fragments.

Spring Web Flow models journeys using flows, states, events, and transitions. Beyond orchestrating those steps, the framework also needs a mechanism to manage the lifecycle of an interaction. **ConversationManager** handles this job: creating, finding, ending, and coordinating access to conversations. Understanding its role helps you pick the right scopes for data, handle multiple tabs or concurrent requests, and recover flows when a session expires.

## 1. Why Do We Need Conversation Management?

Imagine a user booking an appointment online:

1. Select a service and time slot.
2. Enter participant details.
3. Verify details via a subflow.
4. Review all selections.
5. Confirm and complete.

Each step may correspond to a separate HTTP request. The user may navigate back to an earlier step, reload the page, enter a subflow, or open another journey in a new tab. The application needs to keep the appointment draft across all steps while knowing when that journey starts and ends.

If all data is stored in the request, it vanishes after the current request. If everything goes into the HTTP session, independent journeys in the same session can accidentally share data. If controllers manually maintain a state map, the application must solve identification, expiration, concurrent access, and cleanup itself.

A conversation provides a clearly scoped lifecycle for a group of related flow executions. Flow executions within the same conversation can share data in conversation scope. `ConversationManager` manages the lifecycle and access to that scope; the flow engine remains responsible for executing states, firing events, and applying transitions.

## 2. Distinguishing Flow Execution, Conversation, and ConversationManager

These concepts are related yet solve different problems.

| Component | Responsibility | Example in Appointment Journey |
|---|---|---|
| Flow | Defines journey structure: states, events, transitions, actions, and subflows | Steps to pick slot, verify, review |
| Flow execution | One specific run of a flow; carries execution state to resume across requests | One user's current booking run |
| Conversation | Group of related flow executions sharing conversation scope and interaction lifecycle | Booking flow together with verification subflow |
| `FlowExecutionRepository` | Saves and restores flow execution state across requests | Restores the right state when user sends the next request |
| `ConversationManager` | Creates, looks up, ends, and coordinates access to conversations | Manages the conversation holding the shared data scope |

The architectural relationship can be visualized as follows:

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Spring MVC / FlowHandlerAdapter"]
    B --> C["FlowExecutor"]
    C --> D["Flow execution"]
    D --> E["Flow states and transitions"]
    D --> F["FlowExecutionRepository<br/>saves and restores executions"]
    D --> G["ConversationManager"]
    G --> H["Conversation"]
    H --> I["conversationScope"]
    E --> J["Subflow"]
    J --> I
~~~

The diagram shows responsibilities at a conceptual level; internal call details depend on the Spring Web Flow version and configuration.

**Flow execution** answers "which state is this flow run currently in?" **Conversation** answers "which related flow runs belong to the same interaction and what data do they share?" **`ConversationManager`** is the abstraction managing conversations. It does not decide whether a user moves from one state to another; that belongs to the flow definition and flow engine.

Nor is `FlowExecutionRepository` synonymous with `ConversationManager`. The repository is responsible for saving/restoring flow executions. `ConversationManager` is responsible for managing the conversation used by related executions. In Web Flow's architecture, the repository collaborates with the conversation manager to associate execution state with the right conversation.

## 3. Lifecycle of a Conversation

The lifecycle is usually tied to the root flow of a journey:

1. **Start:** When a root flow is launched, the framework creates or opens a corresponding conversation. The conversation has its own identifier so the framework can find it in subsequent requests.
2. **Continue:** Each subsequent request is routed to the flow executor. The framework restores the flow execution, accesses the corresponding conversation, and handles events and transitions.
3. **Run subflow:** A subflow participates in the same interaction and can use data in conversation scope. The subflow still has its own flow scope for its internal state.
4. **Normal completion:** When the root flow ends, the conversation is ended and resources attached to it can be released.
5. **Abnormal termination:** The user may close the browser, the session may expire, or a request may be unable to resume the conversation. The application must handle missing conversations and guide the user toward an actionable step, such as starting over or restoring a record from durable storage.

Ending a subflow normally only returns an event to its caller. Completing a subflow does not necessarily end the root flow's conversation. This allows a journey to invoke multiple subflows while keeping shared data inside the same interaction scope.

A conversation ID helps the framework locate the right conversation. Never treat this ID as proof of authentication or authorization to access business data. Every read or update on user records, orders, and resources must still enforce permission checks in the business layer.

## 4. What Does ConversationManager Do?

`ConversationManager` provides an abstraction point enabling the framework to manage conversations without coupling flow definitions directly to a specific storage mechanism. The manager's contract centers around key operations:

- Starting a conversation with required parameter details.
- Looking up a conversation by identifier.
- Ending a conversation when the journey completes or is cancelled.
- Parsing an encoded identifier to obtain a `ConversationId`.
- Granting access to a conversation object, which provides locking and unlocking mechanisms to coordinate concurrent access.

In Spring Web Flow's API, common types around this contract are **`ConversationManager`**, **`Conversation`**, **`ConversationId`**, and **`ConversationParameters`**. Exact API shapes and implementation configuration details should be checked against the Spring Web Flow version used by your application.

Web application implementations commonly bind conversations to the HTTP session. For instance, Spring Web Flow provides an implementation named **`SessionBindingConversationManager`**. This implementation fits when interaction lifecycles align with the user's session. An application should only replace the implementation when specific requirements arise around storage, session distribution, conversation limits, or lifecycle policies.

The framework typically handles conversation creation and access during flow execution. Therefore, ordinary business code should work with flow scope and conversation scope via Web Flow mechanisms rather than calling `ConversationManager` directly in every controller or building a custom conversation store.

### Access Locking and Concurrent Requests

A user can fire two requests almost simultaneously: double-clicking a button, opening the same flow in two tabs, or reloading the page before the prior request finishes. If two requests mutate the same conversation's data simultaneously, state can be overwritten or transitions can become inconsistent.

A conversation supports access locking so the framework coordinates operations on the same conversation. Locking helps prevent two requests from updating execution state at the exact same instant. However, conversation locking does not replace business idempotency. For example, operations creating payments or reservations still need unique request IDs, state checks, and database constraints to prevent duplicate execution.

## 5. Choosing the Right Scope for Data

`ConversationManager` manages conversations; data should be placed in the scope matching the lifecycle the application expects. Picking the wrong scope is a common cause of lost data or unintended sharing.

| Scope | Lifecycle and Scope | Appropriate Data |
|---|---|---|
| `requestScope` | One HTTP request | Temporary info used only while handling the request |
| `viewScope` | While a `view-state` is active | Data specific to the current screen |
| `flashScope` | Temporary data carried forward to the next render in the flow | Short-lived completion or error notices |
| `flowScope` | Within a single flow execution | Forms or data belonging only to that flow |
| `conversationScope` | Across the entire conversation, shareable between root flow and subflows | Booking draft shared across multiple steps |
| `sessionScope` | Within the HTTP session, potentially spanning multiple conversations | Session-wide preferences or shared info |

For example, fields entered specifically inside a verification subflow can live in the subflow's `flowScope`. A booking draft that both the root flow and subflow must read can live in `conversationScope`. Login info or session-wide shared data belongs to a different mechanism and should not be dumped into `conversationScope` merely for convenience.

Conversation scope is not durable persistence. When the session or conversation expires, data in that scope may disappear. If users need to resume a record hours later or after logging back in, persist the draft to a database under a business identifier, and have the flow reload it after authentication and authorization checks.

## 6. Example: Sharing a Draft Between Root Flow and Subflow

Suppose a booking flow needs to maintain a draft throughout the process. A participant verification subflow needs to read that draft, while only the root flow decides when to finalize the booking.

The flow snippet below illustrates initializing data in conversation scope and calling a subflow:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow" id="booking">

    <on-start>
        <set name="conversationScope.bookingDraft"
             value="bookingService.createDraft()" />
    </on-start>

    <view-state id="chooseSlot" view="booking/choose-slot">
        <transition on="continue" to="verifyGuest" />
    </view-state>

    <subflow-state id="verifyGuest" subflow="guest-verification">
        <transition on="verified" to="review" />
        <transition on="cancelled" to="chooseSlot" />
    </subflow-state>

    <view-state id="review" view="booking/review">
        <transition on="confirm" to="complete" />
    </view-state>

    <end-state id="complete" view="booking/complete" />

</flow>
~~~

In this example:

- When the root flow starts, the service creates a draft and places it in **`conversationScope.bookingDraft`**.
- The **`chooseSlot`** state collects the time-slot selection.
- The **`guest-verification`** subflow handles the verification step. The subflow has its own `flowScope`, yet can read the draft from the shared interaction's `conversationScope`.
- When the subflow returns the **`verified`** event, the root flow advances to the review step.
- When the user confirms, the root flow transitions to the end-state and completes the journey.

Inside the subflow, the draft can be referenced via the expression **`conversationScope.bookingDraft`**. For data used strictly inside the subflow, store it in the subflow's `flowScope`. That makes data-sharing boundaries explicit in the design.

The example above only illustrates state and scope organization. A real application still needs flow registry declarations, flow executor configuration, and Spring MVC integration matching the framework version in use. The draft-creating service must also check the current user and enforce business rules.

## 7. Designing Safe and Maintainable Conversations

A conversation should hold the minimum data needed to continue the journey. Helpful principles include:

- **Keep data short-lived:** Only put into conversation scope what truly needs to be shared across steps within a single journey.
- **Store references instead of huge objects:** For existing records or orders, prefer storing IDs and loading data via permission-checked services. Avoid storing large entities or object graphs in the session.
- **Never store sensitive secrets:** Never keep passwords, full credentials, or payment card data in conversation scope. Use short-lived tokens or dedicated secure storage when business rules require it.
- **Define clear end points:** The root flow needs sensible completion and cancellation paths. Clean up temporary data when the conversation ends.
- **Handle expiration deliberately:** If the conversation no longer exists, display a clear message and guide the user to restart or recover from a durable draft. Never expose stack traces or generic error pages.
- **Protect write operations:** Enforce authorization checks, transactions, data constraints, and idempotency on side-effecting operations such as reserving slots, placing orders, or processing payments.
- **Account for multi-node deployments:** If conversations rely on the HTTP session, configure session affinity or appropriate shared/replicated session mechanisms. Check data serializability if infrastructure requires serialized sessions.
- **Set appropriate timeouts:** Conversations living too long consume resources and retain stale data. Expiration windows should align with journey completion times and security policies.

Never use `ConversationManager` as a business data store replacing the database. The manager handles interaction lifecycles; data that must outlive the interaction must be persisted through the application's persistence layer.

## 8. Testing Lifecycle and Failure Scenarios

Testing only that individual transitions reach the right state is insufficient. You must verify that data stays in the intended scope and conversations end at the right time.

| Scenario | What to Verify |
|---|---|
| Launch root flow | Conversation is created and initial draft appears in the right scope |
| Transition across multiple states | Conversation-scoped data persists across requests |
| Invoke subflow | Subflow reads shared data; subflow's `flowScope` remains isolated |
| Subflow ends | Event returns to calling flow; root flow's conversation stays usable |
| Root flow ends | Conversation ends and temporary data is released per implementation |
| Two concurrent requests | State is not corrupted by overlapping updates; business actions do not execute twice |
| Session or conversation expires | Application handles missing conversation with an appropriate recovery flow |
| User opens two journeys | Data from the two conversations never mixes |
| Unauthorized user | Knowing a conversation ID does not allow accessing another user's business data |

You can test flows through the flow executor using a simulated request environment while mocking business services to verify events and data. For integration, add tests running through Spring MVC to confirm requests route properly, executions restore, and expired sessions are handled as expected.

For concurrency scenarios, test both the flow layer and the business layer. A test verifying that a second request waits for a lock is not enough to prove reservations cannot duplicate; also test unique constraints or idempotency checks where data is persisted.

## 9. When Should You Replace ConversationManager?

Start with Spring Web Flow's preconfigured implementation. Only consider replacing it when concrete operational requirements arise, such as:

- Needing a conversation storage policy different from the current session setup.
- Needing to adjust limits on active conversations or lifetimes.
- Needing integration with infrastructure-level session management.
- Needing locking or lifecycle behavior tailored to a specialized deployment environment.

Before configuring a different implementation, verify the API and configuration hooks of your exact Spring Web Flow version. Do not build a custom `ConversationManager` just to store a few extra data fields; that is normally solved via scopes or business services. If the requirement is to persist drafts across multiple login sessions, design explicit draft persistence rather than stretching conversations indefinitely.

## 10. Design and Review Workflow

When building a multi-step journey, follow this sequence:

1. Identify the root flow, states, events, and subflows.
2. Determine which data belongs only to a single request, a single view-state, a single flow execution, or the entire conversation.
3. Put data shared between root flow and subflows into `conversationScope`; keep internal data in `flowScope`.
4. Let the flow executor and repository manage resuming flow executions across requests; let `ConversationManager` manage conversation lifecycles.
5. Define completion, cancellation, and handling for expired sessions/conversations.
6. Test multiple tabs, concurrent requests, access permissions, and data cleanup.
7. Replace the `ConversationManager` implementation only when storage or operational needs prove it necessary.

`ConversationManager` is an important infrastructure piece in Spring Web Flow's execution architecture. By clearly distinguishing conversations from flow executions and picking scopes according to true data lifecycles, applications can organize multi-step journeys and subflows cleanly while reducing bugs caused by mis-shared or lost state across requests.
